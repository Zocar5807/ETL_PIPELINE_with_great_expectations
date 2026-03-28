"""
src/extract.py — Tarea A: Extracción y Perfilamiento
cargamos el csv crudo, registramos el datasource en GE y calculamos las métricas de perfil.
API pública: run_extract() -> (df_raw, profiling)
"""
import json
import re
import warnings
from pathlib import Path

import pandas as pd

from src.constants import RAW_PATH
from src.ge_helpers import _get_ge_context

warnings.filterwarnings("ignore", category=UserWarning, module="great_expectations")


# ── Step 1.2 ─────────────────────────────────────────────────────────────────
def _load_raw_data() -> pd.DataFrame:
    """cargamos el csv sin tocarle nada, todo como string para no perder los errores."""
    df = pd.read_csv(RAW_PATH, dtype=str)
    print(f"\nLoaded: {RAW_PATH}")
    print(f"  Shape : {df.shape}")
    print(f"  Columns: {df.columns.tolist()}")
    print("\nFirst 5 rows:")
    print(df.head())
    return df


# ── Step 1.3 ─────────────────────────────────────────────────────────────────
def _register_ge_datasource(context, df: pd.DataFrame) -> None:
    """registramos el datasource de pandas en GE, acá no validamos nada todavía."""
    datasource = context.sources.add_or_update_pandas(name="retail_datasource")
    datasource.add_dataframe_asset(name="raw_retail")
    print("GE datasource registered successfully")


# ── Step 1.4 ─────────────────────────────────────────────────────────────────
def _compute_profiling(df: pd.DataFrame) -> dict:
    """calcula las 13 métricas de perfil. los counts son int para que el json no se queje."""

    # --- forma y tipos básicos ---
    shape = df.shape
    dtypes = {col: str(dt) for col, dt in df.dtypes.to_dict().items()}
    memory_bytes = int(df.memory_usage(deep=True).sum())

    # --- valores nulos por columna ---
    null_counts = {col: int(v) for col, v in df.isnull().sum().to_dict().items()}
    null_pcts = {col: round(float(v), 2)
                 for col, v in (df.isnull().sum() / len(df) * 100).to_dict().items()}

    # --- cardinalidad de producto y país ---
    product_nunique = int(df["product"].nunique())
    product_value_counts = {str(k): int(v)
                             for k, v in df["product"].value_counts().to_dict().items()}
    country_nunique = int(df["country"].nunique())
    country_value_counts = {str(k): int(v)
                             for k, v in df["country"].value_counts().to_dict().items()}

    # --- estadísticas de las columnas numéricas (primero las pasamos a float) ---
    num_cols = ["quantity", "price", "total_revenue"]
    numeric_stats = {}
    for col in num_cols:
        s = pd.to_numeric(df[col], errors="coerce")
        numeric_stats[col] = {
            "min": float(s.min()) if not s.isna().all() else None,
            "max": float(s.max()) if not s.isna().all() else None,
            "mean": round(float(s.mean()), 4) if not s.isna().all() else None,
            "median": float(s.median()) if not s.isna().all() else None,
            "std": round(float(s.std()), 4) if not s.isna().all() else None,
        }

    # --- cuántos invoice_id están duplicados ---
    duplicate_invoice_count = int(df["invoice_id"].duplicated().sum())

    # --- cuántas filas tienen total_revenue != qty * price ---
    try:
        qty = pd.to_numeric(df["quantity"], errors="coerce")
        price = pd.to_numeric(df["price"], errors="coerce")
        rev = pd.to_numeric(df["total_revenue"], errors="coerce")
        revenue_discrepancy_count = int((abs(rev - qty * price) > 0.01).sum())
    except Exception:
        revenue_discrepancy_count = 0

    # --- distribución de formatos de fecha ---
    dates = df["invoice_date"].fillna("")
    fmt_yyyy_mm_dd = int(dates.str.match(r"^\d{4}-\d{2}-\d{2}$").sum())
    fmt_yyyy_slash = int(dates.str.match(r"^\d{4}/\d{2}/\d{2}$").sum())
    fmt_dd_mm_yyyy = int(dates.str.match(r"^\d{2}-\d{2}-\d{4}$").sum())
    fmt_other = int(len(dates) - fmt_yyyy_mm_dd - fmt_yyyy_slash - fmt_dd_mm_yyyy)
    date_format_distribution = {
        "YYYY-MM-DD": fmt_yyyy_mm_dd,
        "YYYY/MM/DD": fmt_yyyy_slash,
        "DD-MM-YYYY": fmt_dd_mm_yyyy,
        "other": fmt_other,
    }

    # --- fechas futuras (solo las YYYY-MM-DD, contamos las que pasan de 2023-12-31) ---
    valid_date_mask = dates.str.match(r"^\d{4}-\d{2}-\d{2}$")
    valid_dates = pd.to_datetime(dates[valid_date_mask], format="%Y-%m-%d", errors="coerce")
    future_date_count = int((valid_dates > pd.Timestamp("2023-12-31")).sum())

    # --- strings que parecen nulos en la columna de fechas ---
    null_like_set = {"N/A", "NULL", "null", "na", "NA", "None", "none", ""}
    null_like_date_count = int(
        df["invoice_date"].apply(
            lambda x: str(x).strip() in null_like_set if pd.notna(x) else True
        ).sum()
    )

    profiling = {
        "shape": {"rows": int(shape[0]), "cols": int(shape[1])},
        "dtypes": dtypes,
        "memory_bytes": memory_bytes,
        "null_counts": null_counts,
        "null_pcts": null_pcts,
        "product_nunique": product_nunique,
        "product_value_counts": product_value_counts,
        "country_nunique": country_nunique,
        "country_value_counts": country_value_counts,
        "numeric_stats": numeric_stats,
        "duplicate_invoice_count": duplicate_invoice_count,
        "revenue_discrepancy_count": revenue_discrepancy_count,
        "date_format_distribution": date_format_distribution,
        "future_date_count": future_date_count,
        "null_like_date_count": null_like_date_count,
    }
    return profiling


# ── Step 1.5 ─────────────────────────────────────────────────────────────────
def _print_profiling_table(df: pd.DataFrame, profiling: dict) -> None:
    """imprime la tabla de perfilamiento formateada con estadísticas extra por columna."""
    print("\n" + "=" * 80)
    print("DATA PROFILING SUMMARY")
    print("=" * 80)

    header = f"{'Column':<20} {'Dtype':<10} {'Nulls':>7} {'Null%':>7}  {'Extra'}"
    print(header)
    print("-" * 80)

    for col in df.columns:
        null_c = profiling["null_counts"].get(col, 0)
        null_p = profiling["null_pcts"].get(col, 0.0)
        extras = []
        if col == "product":
            extras.append(f"cardinality={profiling['product_nunique']}")
        elif col == "country":
            extras.append(f"cardinality={profiling['country_nunique']}")
        elif col in profiling["numeric_stats"]:
            ns = profiling["numeric_stats"][col]
            extras.append(
                f"min={ns['min']} max={ns['max']} mean={ns['mean']} std={ns['std']}"
            )
        dtype_str = profiling["dtypes"].get(col, "?")
        print(f"{col:<20} {dtype_str:<10} {null_c:>7} {null_p:>6.2f}%  {', '.join(extras)}")

    print("\n" + "-" * 80)
    print("ADDITIONAL DIAGNOSTICS")
    print(f"  Duplicate invoice_id count   : {profiling['duplicate_invoice_count']}")
    print(f"  Revenue discrepancy count    : {profiling['revenue_discrepancy_count']}")
    print(f"  Null-like date strings       : {profiling['null_like_date_count']}")
    print(f"  Future date count (>2023)    : {profiling['future_date_count']}")
    print("\n  Date format distribution:")
    for fmt, cnt in profiling["date_format_distribution"].items():
        print(f"    {fmt:<15}: {cnt}")
    print("=" * 80)


# ── Step 1.6 ─────────────────────────────────────────────────────────────────
def _print_unique_products(df: pd.DataFrame) -> None:
    """muestra los productos únicos para que los copies al PRODUCT_CATALOG de constants.py."""
    unique_products = df["product"].dropna().unique().tolist()
    print("\n" + "=" * 60)
    print("UNIQUE PRODUCTS:", unique_products)
    print("\nACTION REQUIRED: Update PRODUCT_CATALOG in src/constants.py with the values above")
    print("=" * 60)


# ── Step 1.7 ─────────────────────────────────────────────────────────────────
def run_extract() -> tuple:
    """
    carga el csv crudo, registra el datasource en GE y calcula el perfil del dataset.
    retorna:
        df_raw: el dataframe sin tocar
        profiling: diccionario con todas las métricas calculadas
    """
    print("\n[A] EXTRACT & PROFILING")
    print("-" * 40)

    # A1 — cargamos el archivo crudo
    df_raw = _load_raw_data()

    # A2 — registramos el datasource en GE
    try:
        context = _get_ge_context()
        _register_ge_datasource(context, df_raw)
    except Exception as e:
        print(f"  WARNING: GE registration issue: {e}")
        raise

    # A3 — calculamos el perfil del dataset
    profiling = _compute_profiling(df_raw)

    # A4 — imprimimos la tabla de perfil
    _print_profiling_table(df_raw, profiling)

    # A5 — guardamos el json con los resultados de perfilamiento
    reports_dir = Path("reports")
    reports_dir.mkdir(exist_ok=True)
    profiling_path = reports_dir / "profiling_results.json"
    with open(profiling_path, "w") as f:
        json.dump(profiling, f, indent=2)
    print(f"\nProfiling results saved to {profiling_path}")

    # A6 — mostramos los productos únicos para actualizar constants.py
    _print_unique_products(df_raw)

    return df_raw, profiling
