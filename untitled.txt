Cart2Insights/
├── data/
│   ├── raw/                  # Original 9 CSVs (add to .gitignore!)
│   └── processed/            # Cleaned CSVs ready for SQL ingestion
├── database/
│   ├── schema.sql            # DDL statements (CREATE TABLE, PKs, FKs)
│   └── analytical_queries.sql# Saved SQL queries (CTEs, Window functions)
├── notebooks/
│   ├── 01_eda_and_cleaning.ipynb
│   ├── 02_feature_engineering.ipynb
│   └── 03_statistical_testing.ipynb
├── src/
│   ├── db_connection.py      # SQLAlchemy engine using .env variables
│   ├── data_loader.py        # Automated ETL script to push CSVs to MySQL
│   └── stats_utils.py        # Reusable T-Test, ANOVA, and Chi-Square functions
├── app/
│   └── dashboard.py          # Interactive Streamlit application
├── .env.example              # Template for DB credentials (DB_HOST, DB_USER, etc.)
├── .gitignore                # Ignore .env, data/raw/*, __pycache__
├── requirements.txt          # pandas, sqlalchemy, pymysql, scipy, streamlit, plotly
└── README.md                 # Project overview, ER diagram image, setup & key insights
