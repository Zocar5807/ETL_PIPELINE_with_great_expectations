"""
src/transform.py — Tarea E: Transformación
aplicamos todas las transformaciones al dataset limpio. nunca se borran filas acá.
API pública: run_transform(df_clean) -> df_transformed
"""
from pathlib import Path

import pandas as pd

from src.constants import COUNTRY_MAP, PRODUCT_CATALOG, TRANSFORMED_PATH, VALID_COUNTRIES


# ── Step 5.1 ─────────────────────────────────────────────────────────────────
def _t1_standardize_country(df: pd.DataFrame) -> pd.DataFrame:
    """T1: mapeamos todos los nombres raros de países al nombre correcto con el diccionario."""
    df["country"] = df["country"].map(COUNTRY_MAP).fillna(df["country"].str.title())
    # verificamos que no quedaron valores raros después de normalizar
    invalid = df[~df["country"].isin(VALID_COUNTRIES)]["country"].unique()
    if len(invalid) > 0:
        print(f"  WARNING: Unrecognized country values after standardization: {invalid.tolist()}")
    return df


# ── Step 5.2 ─────────────────────────────────────────────────────────────────
def _parse_date_string(val) -> pd.Timestamp:
    """probamos 3 formatos de fecha en orden. si ninguno funciona devolvemos NaT."""
    if pd.isna(val) or str(val).strip() == "":
        return pd.NaT
    val = str(val).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return pd.to_datetime(val, format=fmt)
        except (ValueError, TypeError):
            continue
    return pd.NaT


# ── Step 5.3 ─────────────────────────────────────────────────────────────────
def _t2_parse_invoice_date(df: pd.DataFrame) -> pd.DataFrame:
    """T2: convertimos los strings de fecha a datetime usando _parse_date_string."""
    df["invoice_date"] = df["invoice_date"].apply(_parse_date_string)
    nat_count = df["invoice_date"].isna().sum()
    if nat_count > 0:
        print(f"  WARNING: {nat_count} invoice_date values could not be parsed (NaT after transform).")
    else:
        print(f"  invoice_date: all values parsed successfully (0 NaT)")
    return df


# ── Step 5.4 ─────────────────────────────────────────────────────────────────
def _t3_extract_date_components(df: pd.DataFrame) -> pd.DataFrame:
    """T3: sacamos año, mes y día de la semana del invoice_date ya parseado."""
    df["year"] = df["invoice_date"].dt.year.astype("Int64")
    df["month"] = df["invoice_date"].dt.month.astype("Int64")
    df["day_of_week"] = df["invoice_date"].dt.dayofweek.astype("Int64")  # 0=Lun, 6=Dom
    return df


# ── Step 5.5 ─────────────────────────────────────────────────────────────────
def _t4_cast_customer_id(df: pd.DataFrame) -> pd.DataFrame:
    """T4: pasamos customer_id a Int64 con soporte de nulos."""
    df["customer_id"] = pd.to_numeric(df["customer_id"], errors="coerce").astype("Int64")
    return df


# ── Step 5.6 ─────────────────────────────────────────────────────────────────
def _t5_normalize_product(df: pd.DataFrame) -> pd.DataFrame:
    """T5: limpiamos espacios y ponemos el producto en title case. avisamos si hay uno raro."""
    df["product"] = df["product"].str.strip().str.title()
    unknown = df[~df["product"].isin(PRODUCT_CATALOG)]["product"].unique()
    if len(unknown) > 0:
        print(f"  WARNING: Product values not in PRODUCT_CATALOG: {unknown.tolist()}")
    return df


# ── Step 5.7 ─────────────────────────────────────────────────────────────────
def _t6_cast_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
    """T6: casteamos quantity, price, total_revenue e invoice_id a sus tipos correctos."""
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").astype("Int64")
    df["price"] = pd.to_numeric(df["price"], errors="coerce").astype(float)
    df["total_revenue"] = pd.to_numeric(df["total_revenue"], errors="coerce").astype(float)
    df["invoice_id"] = pd.to_numeric(df["invoice_id"], errors="coerce").astype("Int64")
    return df


# ── Step 5.8 ─────────────────────────────────────────────────────────────────
def _t7_create_revenue_bin(df: pd.DataFrame) -> pd.DataFrame:
    """T7: creamos los bines de revenue por cuantiles, los tres niveles son Low/Medium/High."""
    df["revenue_bin"] = pd.qcut(
        df["total_revenue"],
        q=3,
        labels=["Low", "Medium", "High"],
        duplicates="drop",
    )
    df["revenue_bin"] = df["revenue_bin"].astype(str)
    print(f"  revenue_bin distribution: {df['revenue_bin'].value_counts().to_dict()}")
    return df


# ── Step 5.9 ─────────────────────────────────────────────────────────────────
def run_transform(df_clean: pd.DataFrame) -> pd.DataFrame:
    """
    aplica las 7 transformaciones al dataset limpio. nunca se borran filas.
    guarda retail_transformed.csv.
    retorna:
        df_transformed: dataframe con todas las transformaciones aplicadas
    """
    print("\n[E] TRANSFORMATION")
    print("-" * 40)

    rows_before = len(df_clean)
    df = df_clean.copy()

    # T1 — estandarizamos los países
    df = _t1_standardize_country(df)
    print(f"  T1 country standardized: {df['country'].unique().tolist()}")

    # T2 — parseamos las fechas a datetime
    df = _t2_parse_invoice_date(df)

    # T3 — extraemos los componentes de fecha
    df = _t3_extract_date_components(df)
    print(f"  T3 date components added: year, month, day_of_week")

    # T4 — casteamos customer_id a Int64
    df = _t4_cast_customer_id(df)

    # T5 — normalizamos el nombre del producto
    df = _t5_normalize_product(df)

    # T6 — casteamos todas las columnas numéricas
    df = _t6_cast_numeric_columns(df)
    print(f"  T6 numeric columns cast: quantity(Int64), price(float64), total_revenue(float64), invoice_id(Int64)")

    # T7 — creamos los bines de revenue
    df = _t7_create_revenue_bin(df)

    rows_after = len(df)

    # verificamos que la transformación no se llevó ninguna fila de más
    assert rows_before == rows_after, (
        f"FATAL: Transformation dropped rows! Before={rows_before}, After={rows_after}"
    )

    print(f"\n  Transformation summary: {rows_before} rows in, {rows_after} rows out (unchanged)")
    print(f"  invoice_date dtype: {df['invoice_date'].dtype}")
    print(f"  month range: [{df['month'].min()} - {df['month'].max()}]")
    print(f"  country unique values: {sorted(df['country'].unique().tolist())}")
    print(f"  revenue_bin unique values: {sorted(df['revenue_bin'].unique().tolist())}")

    # guardamos el csv transformado
    TRANSFORMED_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(TRANSFORMED_PATH, index=False)
    print(f"Transformed data saved to {TRANSFORMED_PATH} ({rows_after:,} rows)")

    return df
