import sqlite3
import pandas as pd

conn = sqlite3.connect('data/processed/data_warehouse.db')

revenue = pd.read_sql('SELECT SUM(total_revenue) FROM fact_sales', conn).iloc[0,0]
rows = pd.read_sql('SELECT COUNT(*) FROM fact_sales', conn).iloc[0,0]

print("=" * 45)
print(f"  Revenue total verificado: ${revenue:,.2f}")
print(f"  Transacciones limpias:    {rows:,}")
print("=" * 45)

for t in ['dim_date','dim_product','dim_customer','dim_location','fact_sales']:
    n = pd.read_sql(f'SELECT COUNT(*) as n FROM {t}', conn).iloc[0,0]
    print(f"  {t:<20}: {n:,} rows")

print("=" * 45)
conn.close()