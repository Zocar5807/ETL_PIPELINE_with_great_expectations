"""
src/clean.py — Tarea D: Limpieza de datos
aplicamos las 7 operaciones de limpieza en el orden exacto que pide el enunciado.
API pública: run_clean(df_raw) -> df_clean
"""
from pathlib import Path

import pandas as pd

from src.constants import CLEAN_PATH, NULL_LIKE_DATES


# ── Step 4.1 ─────────────────────────────────────────────────────────────────
def _snapshot(df: pd.DataFrame, label: str) -> dict:
    """tomamos una foto del estado del df para comparar antes y después."""
    return {
        "label": label,
        "row_count": len(df),
        "null_counts": df.isnull().sum().to_dict(),
    }


# ── Step 4.2 ─────────────────────────────────────────────────────────────────
def _op1_recalculate_revenue(df: pd.DataFrame) -> tuple:
    """
    operación 1: recalculamos total_revenue donde la discrepancia sea mayor a 0.01.
    corregimos el valor pero NO borramos ninguna fila.
    """
    df["quantity_num"] = pd.to_numeric(df["quantity"], errors="coerce")
    df["price_num"] = pd.to_numeric(df["price"], errors="coerce")
    df["total_revenue_num"] = pd.to_numeric(df["total_revenue"], errors="coerce")

    # máscara de filas donde el revenue no cuadra
    revenue_mask = (
        df["quantity_num"].notna()
        & df["price_num"].notna()
        & df["total_revenue_num"].notna()
        & ((df["total_revenue_num"] - df["quantity_num"] * df["price_num"]).abs() > 0.01)
    )
    corrected_count = int(revenue_mask.sum())

    # sobreescribimos total_revenue con qty * price redondeado
    df.loc[revenue_mask, "total_revenue"] = (
        df.loc[revenue_mask, "quantity_num"] * df.loc[revenue_mask, "price_num"]
    ).round(4).astype(str)

    # limpiamos las columnas auxiliares que creamos
    df.drop(columns=["quantity_num", "price_num", "total_revenue_num"], inplace=True)
    return df, corrected_count


# ── Step 4.3 ─────────────────────────────────────────────────────────────────
def _op2_drop_duplicates(df: pd.DataFrame) -> tuple:
    """operación 2: sacamos los invoice_id duplicados, nos quedamos con el primero que apareció."""
    before = len(df)
    df = df.drop_duplicates(subset=["invoice_id"], keep="first")
    return df, before - len(df)


# ── Step 4.4 ─────────────────────────────────────────────────────────────────
def _op3_drop_negative_quantity(df: pd.DataFrame) -> tuple:
    """operación 3: borramos filas donde quantity < 1 (negativas y ceros también)."""
    before = len(df)
    qty_num = pd.to_numeric(df["quantity"], errors="coerce")
    df = df[qty_num >= 1]
    return df, before - len(df)


# ── Step 4.5 ─────────────────────────────────────────────────────────────────
def _op4_drop_negative_price(df: pd.DataFrame) -> tuple:
    """operación 4: borramos filas donde price <= 0."""
    before = len(df)
    price_num = pd.to_numeric(df["price"], errors="coerce")
    df = df[price_num > 0]
    return df, before - len(df)


# ── Step 4.6 ─────────────────────────────────────────────────────────────────
def _op5_drop_null_customer_id(df: pd.DataFrame) -> tuple:
    """operación 5: borramos filas donde customer_id es NaN o string vacío."""
    before = len(df)
    df = df[
        df["customer_id"].notna()
        & (df["customer_id"].astype(str).str.strip() != "")
    ]
    return df, before - len(df)


# ── Step 4.7 ─────────────────────────────────────────────────────────────────
def _op6_drop_null_like_dates(df: pd.DataFrame) -> tuple:
    """operación 6: borramos filas donde invoice_date es un string tipo nulo o NaN real."""
    before = len(df)
    null_like_set = NULL_LIKE_DATES
    df = df[~df["invoice_date"].astype(str).str.strip().isin(null_like_set)]
    df = df[df["invoice_date"].notna()]
    return df, before - len(df)


# ── Step 4.8 ─────────────────────────────────────────────────────────────────
def _op7_drop_future_dates(df: pd.DataFrame) -> tuple:
    """
    operación 7: borramos filas donde invoice_date > 2023-12-31.
    también se van las fechas que no se pudieron parsear (quedan NaT).
    """
    before = len(df)
    parsed_dates = pd.to_datetime(df["invoice_date"], errors="coerce", infer_datetime_format=True)
    # sacamos tanto las fechas futuras como las que no se pudieron leer
    future_mask = parsed_dates > pd.Timestamp("2023-12-31")
    nat_mask = parsed_dates.isna()
    df = df[~future_mask & ~nat_mask]
    return df, before - len(df)


# ── Step 4.9 ─────────────────────────────────────────────────────────────────
def _print_cleaning_summary(log: dict, nulls_before: dict, nulls_after: dict) -> None:
    """imprime el resumen de limpieza con conteos antes y después de cada operación."""
    print("\n" + "=" * 60)
    print("CLEANING SUMMARY")
    print("=" * 60)
    print(f"  Rows before cleaning : {log['rows_before']:>8,}")
    print(f"  Rows after cleaning  : {log['rows_after']:>8,}")
    print(f"  Total rows removed   : {log['rows_total_removed']:>8,}")
    print()
    print("  Operations:")
    print(f"    Op1 Revenue corrected  : {log.get('total_revenue_corrected', 0):>6,} (rows kept, value fixed)")
    print(f"    Op2 Duplicates removed : {log.get('duplicates_removed', 0):>6,}")
    print(f"    Op3 Negative qty       : {log.get('negative_quantity_dropped', 0):>6,}")
    print(f"    Op4 Negative price     : {log.get('negative_price_dropped', 0):>6,}")
    print(f"    Op5 Null customer_id   : {log.get('null_customer_id_dropped', 0):>6,}")
    print(f"    Op6 Null-like dates    : {log.get('null_like_date_dropped', 0):>6,}")
    print(f"    Op7 Future dates       : {log.get('future_date_dropped', 0):>6,}")
    print()
    print("  Null counts before vs. after:")
    print(f"    {'Column':<20} {'Before':>8} {'After':>8}")
    print(f"    {'-'*38}")
    for col in nulls_before:
        before = nulls_before.get(col, 0)
        after = nulls_after.get(col, 0)
        print(f"    {col:<20} {before:>8} {after:>8}")
    print("=" * 60)


# ── Step 4.10 ────────────────────────────────────────────────────────────────
def run_clean(df_raw: pd.DataFrame) -> pd.DataFrame:
    """
    aplica las 7 operaciones de limpieza en el orden obligatorio.
    imprime el resumen antes/después y guarda retail_clean.csv.
    retorna:
        df_clean: dataframe limpio
    """
    print("\n[D] CLEANING")
    print("-" * 40)

    df = df_raw.copy()
    log = {}

    # foto del estado inicial
    rows_before = len(df)
    nulls_before = df.isnull().sum().to_dict()

    # op 1: corregimos revenue donde no cuadra (sin borrar filas)
    df, log["total_revenue_corrected"] = _op1_recalculate_revenue(df)

    # op 2: sacamos los invoice_id duplicados
    df, log["duplicates_removed"] = _op2_drop_duplicates(df)

    # op 3: borramos cantidades negativas
    df, log["negative_quantity_dropped"] = _op3_drop_negative_quantity(df)

    # op 4: borramos precios negativos o cero
    df, log["negative_price_dropped"] = _op4_drop_negative_price(df)

    # op 5: borramos filas sin customer_id
    df, log["null_customer_id_dropped"] = _op5_drop_null_customer_id(df)

    # op 6: borramos fechas que son strings nulos disfrazados
    df, log["null_like_date_dropped"] = _op6_drop_null_like_dates(df)

    # op 7: borramos fechas fuera del rango 2023
    df, log["future_date_dropped"] = _op7_drop_future_dates(df)

    # foto del estado final
    rows_after = len(df)
    nulls_after = df.isnull().sum().to_dict()
    log["rows_before"] = rows_before
    log["rows_after"] = rows_after
    log["rows_total_removed"] = rows_before - rows_after

    # mostramos el resumen de todo lo que se hizo
    _print_cleaning_summary(log, nulls_before, nulls_after)

    # guardamos el csv limpio
    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CLEAN_PATH, index=False)
    print(f"Cleaned data saved to {CLEAN_PATH} ({rows_after:,} rows)")

    return df
