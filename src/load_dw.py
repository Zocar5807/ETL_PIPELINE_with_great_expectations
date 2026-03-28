"""
src/load_dw.py — Tarea H: Carga al data warehouse SQLite
cargamos todas las dimensiones y la tabla de hechos en SQLite en el orden correcto.
API pública: run_load_dw(dims) -> None
"""
import sqlite3

import pandas as pd

from src.constants import DW_PATH


# ── Step 8.1 ─────────────────────────────────────────────────────────────────
def _load_table(conn: sqlite3.Connection, table_name: str, df: pd.DataFrame) -> None:
    """cargamos un dataframe en una tabla de SQLite y verificamos el conteo de filas."""
    df.to_sql(table_name, conn, if_exists="replace", index=False)
    count = pd.read_sql(f"SELECT COUNT(*) as n FROM {table_name}", conn).iloc[0, 0]
    print(f"  {table_name}: {count:,} rows loaded")


# ── Step 8.2 ─────────────────────────────────────────────────────────────────
def run_load_dw(dims: dict) -> None:
    """
    carga todas las dimensiones y fact_sales al DW de SQLite en orden seguro para las FK.
    orden: dim_date -> dim_product -> dim_customer -> dim_location -> fact_sales
    imprime la verificación de filas por cada tabla.
    """
    print("\n[H] LOAD TO DATA WAREHOUSE")
    print("-" * 40)

    DW_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DW_PATH)
    try:
        # cargamos primero las tablas padre para respetar el orden de dependencias
        load_order = [
            ("dim_date", dims["dim_date"]),
            ("dim_product", dims["dim_product"]),
            ("dim_customer", dims["dim_customer"]),
            ("dim_location", dims["dim_location"]),
            ("fact_sales", dims["fact_sales"]),
        ]
        for table_name, df in load_order:
            _load_table(conn, table_name, df)

        conn.commit()
    finally:
        conn.close()

    print(f"\nData warehouse saved to {DW_PATH}")
