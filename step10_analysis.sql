-- 1. Business Overview KPIs (Subqueries + Joins + Aggregations)
SELECT
    ROUND(COALESCE((SELECT SUM(payment_value) FROM order_payments), 0), 2) AS total_revenue,
    (SELECT COUNT(*) FROM orders) AS total_orders,
    (SELECT COUNT(*) FROM customers) AS total_customers,
    (SELECT COUNT(*) FROM sellers) AS total_sellers,
    ROUND(COALESCE((
        SELECT AVG(order_total)
        FROM (
            SELECT o.order_id, SUM(COALESCE(op.payment_value, 0)) AS order_total
            FROM orders o
            LEFT JOIN order_payments op ON o.order_id = op.order_id
            GROUP BY o.order_id
        )
    ), 0), 2) AS avg_order_value,
    ROUND(COALESCE((SELECT AVG(review_score) FROM order_reviews), 0), 2) AS avg_review_score;

-- 2. Monthly Revenue Trend with Cumulative & 3-Month Rolling Average (CTE + Window Functions)
WITH monthly_rev AS (
    SELECT
        strftime('%Y-%m', o.order_purchase_timestamp) AS order_month,
        COUNT(DISTINCT o.order_id) AS order_count,
        ROUND(SUM(COALESCE(op.payment_value, 0)), 2) AS monthly_revenue,
        ROUND(AVG(COALESCE(op.payment_value, 0)), 2) AS avg_order_value
    FROM orders o
    LEFT JOIN order_payments op ON o.order_id = op.order_id
    WHERE o.order_purchase_timestamp IS NOT NULL
      AND TRIM(o.order_purchase_timestamp) != ''
    GROUP BY strftime('%Y-%m', o.order_purchase_timestamp)
)
SELECT
    order_month,
    order_count,
    monthly_revenue,
    avg_order_value,
    ROUND(SUM(monthly_revenue) OVER (ORDER BY order_month), 2) AS cumulative_revenue,
    ROUND(AVG(monthly_revenue) OVER (
        ORDER BY order_month
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 2) AS rolling_3m_revenue
FROM monthly_rev
ORDER BY order_month;

-- 3. Category & Top Product Performance (Joins + GROUP BY + HAVING + Window Rank)
SELECT
    COALESCE(ct.product_category_name_english, p.product_category_name, 'uncategorized') AS category_name,
    COUNT(DISTINCT oi.order_id) AS orders_count,
    COUNT(oi.order_item_id) AS units_sold,
    ROUND(SUM(oi.price + oi.freight_value), 2) AS gross_revenue,
    ROUND(AVG(r.review_score), 2) AS avg_review_score,
    RANK() OVER (ORDER BY SUM(oi.price + oi.freight_value) DESC) AS revenue_rank
FROM order_items oi
LEFT JOIN products p ON oi.product_id = p.product_id
LEFT JOIN category_translation ct ON p.product_category_name = ct.product_category_name
LEFT JOIN order_reviews r ON oi.order_id = r.order_id
GROUP BY COALESCE(ct.product_category_name_english, p.product_category_name, 'uncategorized')
HAVING COUNT(oi.order_item_id) >= 1
ORDER BY gross_revenue DESC;

-- 4. Repeat vs. New Customers & Above-Average Spenders (CTE + Subquery + Window)
WITH customer_spend AS (
    SELECT
        o.customer_id,
        COUNT(DISTINCT o.order_id) AS order_count,
        ROUND(SUM(COALESCE(op.payment_value, 0)), 2) AS total_spending
    FROM orders o
    LEFT JOIN order_payments op ON o.order_id = op.order_id
    GROUP BY o.customer_id
)
SELECT
    customer_id,
    order_count,
    CASE WHEN order_count > 1 THEN 'Repeat' ELSE 'New' END AS customer_type,
    total_spending,
    DENSE_RANK() OVER (ORDER BY total_spending DESC) AS spend_rank
FROM customer_spend
WHERE total_spending >= (SELECT AVG(total_spending) FROM customer_spend)
ORDER BY total_spending DESC, order_count DESC;

-- 5. Seller Revenue & Review Rating Summary (Joins + GROUP BY + HAVING + ORDER BY)
SELECT
    s.seller_id,
    COUNT(DISTINCT oi.order_id) AS orders_fulfilled,
    COUNT(oi.order_item_id) AS items_sold,
    ROUND(SUM(oi.price + oi.freight_value), 2) AS seller_revenue,
    ROUND(AVG(r.review_score), 2) AS avg_review_score
FROM sellers s
LEFT JOIN order_items oi ON s.seller_id = oi.seller_id
LEFT JOIN order_reviews r ON oi.order_id = r.order_id
GROUP BY s.seller_id
HAVING COUNT(oi.order_item_id) >= 1
ORDER BY seller_revenue DESC;

-- 6. Delivery Time, Delay & Review Score by Status (WHERE + GROUP BY + Aggregations)
SELECT
    o.order_status,
    COUNT(DISTINCT o.order_id) AS order_count,
    ROUND(AVG(julianday(o.order_delivered_customer_date) - julianday(o.order_purchase_timestamp)), 2) AS avg_delivery_days,
    ROUND(AVG(julianday(o.order_delivered_customer_date) - julianday(o.order_estimated_delivery_date)), 2) AS avg_delay_days,
    SUM(CASE
        WHEN julianday(o.order_delivered_customer_date) > julianday(o.order_estimated_delivery_date)
        THEN 1 ELSE 0
    END) AS delayed_orders,
    SUM(CASE
        WHEN o.order_delivered_customer_date IS NOT NULL
         AND julianday(o.order_delivered_customer_date) <= julianday(o.order_estimated_delivery_date)
        THEN 1 ELSE 0
    END) AS on_time_or_early_orders,
    ROUND(AVG(r.review_score), 2) AS avg_review_score
FROM orders o
LEFT JOIN order_reviews r ON o.order_id = r.order_id
WHERE o.order_status IS NOT NULL
GROUP BY o.order_status
ORDER BY order_count DESC;
