import sqlite3
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Cart2Insights Dashboard", page_icon="🛒", layout="wide")

DB_PATH = Path(r"C:\Users\User\Cart2Insights\database\cart2insights.db")
if not DB_PATH.exists():
    DB_PATH = Path("database/cart2insights.db")

@st.cache_data(ttl=120)
def get_schema(db_str: str) -> dict[str, set[str]]:
    with sqlite3.connect(db_str) as conn:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';")]
        return {t: {c[1] for c in conn.execute(f"PRAGMA table_info({t});")} for t in tables}

@st.cache_data(ttl=120)
def query_df(db_str: str, sql: str, params: tuple = ()) -> pd.DataFrame:
    with sqlite3.connect(db_str) as conn:
        return pd.read_sql_query(sql, conn, params=params)

st.title("🛒 Cart2Insights — E-Commerce Analytics Dashboard")

if not DB_PATH.exists():
    st.error(f"Database not found at: {DB_PATH}")
    st.stop()

schema = get_schema(str(DB_PATH))
if "orders" not in schema:
    st.error("Missing 'orders' table in cart2insights.db")
    st.stop()

orders_df = query_df(str(DB_PATH), "SELECT * FROM orders;")
payments_df = query_df(str(DB_PATH), "SELECT * FROM order_payments;") if "order_payments" in schema else pd.DataFrame()
items_df = query_df(str(DB_PATH), "SELECT * FROM order_items;") if "order_items" in schema else pd.DataFrame()
reviews_df = query_df(str(DB_PATH), "SELECT * FROM order_reviews;") if "order_reviews" in schema else pd.DataFrame()
products_df = query_df(str(DB_PATH), "SELECT * FROM products;") if "products" in schema else pd.DataFrame()

if not payments_df.empty and "payment_value" in payments_df.columns:
    rev_by_order = payments_df.groupby("order_id", as_index=False)["payment_value"].sum().rename(columns={"payment_value": "order_revenue"})
    work = orders_df.merge(rev_by_order, on="order_id", how="left")
    work["order_revenue"] = work["order_revenue"].fillna(0.0)
else:
    work = orders_df.copy()
    work["order_revenue"] = 0.0

if not reviews_df.empty and "review_score" in reviews_df.columns:
    rev_score = reviews_df.groupby("order_id", as_index=False)["review_score"].mean().rename(columns={"review_score": "avg_review_score"})
    work = work.merge(rev_score, on="order_id", how="left")
else:
    work["avg_review_score"] = None

if "order_purchase_timestamp" in work.columns:
    work["purchase_dt"] = pd.to_datetime(work["order_purchase_timestamp"], errors="coerce")
    work["order_month"] = work["purchase_dt"].dt.to_period("M").astype(str)
else:
    work["order_month"] = "Unknown"

if "order_delivered_customer_date" in work.columns and "purchase_dt" in work.columns:
    deliv_dt = pd.to_datetime(work["order_delivered_customer_date"], errors="coerce")
    work["delivery_days"] = (deliv_dt - work["purchase_dt"]).dt.total_seconds() / 86400.0
else:
    work["delivery_days"] = None

if "order_delivered_customer_date" in work.columns and "order_estimated_delivery_date" in work.columns:
    deliv_dt = pd.to_datetime(work["order_delivered_customer_date"], errors="coerce")
    est_dt = pd.to_datetime(work["order_estimated_delivery_date"], errors="coerce")
    work["delivery_delay"] = (deliv_dt - est_dt).dt.total_seconds() / 86400.0
else:
    work["delivery_delay"] = None

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "1. Business Overview",
    "2. Sales Analysis",
    "3. Customer Analysis",
    "4. Seller & Product",
    "5. Delivery Analysis",
    "6. Customer Experience",
])

with tab1:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Revenue", f"${work['order_revenue'].sum():,.2f}")
    c2.metric("Total Orders", f"{len(work):,}")
    c3.metric("Avg Order Value", f"${work['order_revenue'].mean():,.2f}")
    c4.metric("Avg Review Score", f"{work['avg_review_score'].mean():.2f}" if work["avg_review_score"].notna().any() else "N/A")
    st.dataframe(work.head(100), width="stretch", hide_index=True)

with tab2:
    monthly = work.groupby("order_month", as_index=False)["order_revenue"].sum().sort_values("order_month")
    monthly["rolling_3m"] = monthly["order_revenue"].rolling(3, min_periods=1).mean()
    st.line_chart(monthly.set_index("order_month")[["order_revenue", "rolling_3m"]], width="stretch")
    st.dataframe(monthly, width="stretch", hide_index=True)

with tab3:
    if "customer_id" in work.columns:
        cust = work.groupby("customer_id", as_index=False).agg(orders=("order_id", "count"), spend=("order_revenue", "sum"))
        cust["segment"] = cust["orders"].apply(lambda n: "Repeat" if n > 1 else "New")
        st.bar_chart(cust["segment"].value_counts(), width="stretch")
        st.dataframe(cust.sort_values("spend", ascending=False).head(50), width="stretch", hide_index=True)
    else:
        st.info("No customer_id column found.")

with tab4:
    if not items_df.empty and "seller_id" in items_df.columns:
        rev_col = "price" if "price" in items_df.columns else None
        sellers = items_df.groupby("seller_id", as_index=False).agg(
            orders=("order_id", "nunique"),
            items=("order_id", "count"),
            revenue=(rev_col, "sum") if rev_col else ("order_id", "count"),
        ).sort_values("revenue", ascending=False)
        st.dataframe(sellers, width="stretch", hide_index=True)
    else:
        st.info("No seller/item records available.")

with tab5:
    if work["delivery_delay"].notna().any():
        d = work.dropna(subset=["delivery_delay"]).copy()
        d["status"] = d["delivery_delay"].apply(lambda x: "Delayed" if x > 0 else "On-Time / Early")
        st.bar_chart(d["status"].value_counts(), width="stretch")
        st.dataframe(d[["order_id", "delivery_days", "delivery_delay", "avg_review_score"]].head(100), width="stretch", hide_index=True)
    else:
        st.info("No valid delivery timestamps found in this extract.")

with tab6:
    if not reviews_df.empty and "review_score" in reviews_df.columns:
        st.bar_chart(reviews_df["review_score"].value_counts().sort_index(), width="stretch")
        st.dataframe(reviews_df.head(100), width="stretch", hide_index=True)
    else:
        st.info("No review scores found in this extract.")
