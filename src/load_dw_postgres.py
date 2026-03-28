"""
src/load_dw_postgres.py — BONUS: Load to PostgreSQL Data Warehouse
Reads POSTGRES_URL from environment variable.
Only runs if POSTGRES_URL is set — otherwise skips gracefully.
"""
import os

import pandas as pd
from dotenv import load_dotenv

load_dotenv()


def run_load_dw_postgres(dims: dict) -> None:
    """
    Load all dimension and fact tables into PostgreSQL.
    Requires POSTGRES_URL environment variable.
    """
    postgres_url = os.environ.get("POSTGRES_URL")
    if not postgres_url:
        print("POSTGRES_URL not set — skipping PostgreSQL load (bonus script).")
        return

    try:
        from sqlalchemy import create_engine, text
    except ImportError:
        print("SQLAlchemy not available — skipping PostgreSQL load.")
        return

    print("\n[H-BONUS] LOAD TO POSTGRESQL")
    print("-" * 40)

    try:
        engine = create_engine(postgres_url)

        # DDL with explicit FK constraints (PostgreSQL enforces them)
        ddl_statements = [
            """
            CREATE TABLE IF NOT EXISTS dim_date (
                date_id INTEGER PRIMARY KEY,
                full_date VARCHAR(10),
                year INTEGER,
                month INTEGER,
                month_name VARCHAR(20),
                day_of_week INTEGER,
                day_name VARCHAR(20)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS dim_product (
                product_id INTEGER PRIMARY KEY,
                product_name VARCHAR(100)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS dim_customer (
                customer_id BIGINT PRIMARY KEY,
                customer_key BIGINT
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS dim_location (
                location_id INTEGER PRIMARY KEY,
                country VARCHAR(50)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS fact_sales (
                sale_id INTEGER PRIMARY KEY,
                invoice_id BIGINT,
                product_id INTEGER REFERENCES dim_product(product_id),
                customer_id BIGINT REFERENCES dim_customer(customer_id),
                location_id INTEGER REFERENCES dim_location(location_id),
                date_id INTEGER REFERENCES dim_date(date_id),
                quantity INTEGER,
                price FLOAT,
                total_revenue FLOAT
            )
            """,
        ]

        with engine.connect() as conn:
            for stmt in ddl_statements:
                conn.execute(text(stmt))
            conn.commit()

        load_order = [
            ("dim_date", dims["dim_date"]),
            ("dim_product", dims["dim_product"]),
            ("dim_customer", dims["dim_customer"]),
            ("dim_location", dims["dim_location"]),
            ("fact_sales", dims["fact_sales"]),
        ]

        for table_name, df in load_order:
            df.to_sql(table_name, engine, if_exists="replace", index=False)
            count = pd.read_sql(f"SELECT COUNT(*) as n FROM {table_name}", engine).iloc[0, 0]
            print(f"  {table_name}: {count:,} rows loaded")

        print("PostgreSQL load complete.")

    except Exception as e:
        print(f"PostgreSQL load failed: {e}")
        raise
