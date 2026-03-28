"""
src/constants.py — constantes compartidas del pipeline ETL.
todos los módulos importan de acá, no repitas estas cosas en otro lado.
"""
from pathlib import Path

# ── PRODUCT_CATALOG ────────────────────────────────────────────────────────
# los 8 productos que existen en el dataset, los sacamos corriendo extract primero
PRODUCT_CATALOG: frozenset = frozenset({
    "Mouse",
    "Printer",
    "Monitor",
    "Phone",
    "Laptop",
    "Headphones",
    "Keyboard",
    "Tablet",
})

# ── COUNTRY NORMALIZATION ──────────────────────────────────────────────────
# diccionario para estandarizar todos los nombres raros de países al nombre correcto
COUNTRY_MAP: dict = {
    # variantes de Colombia
    "colombia": "Colombia",
    "COLOMBIA": "Colombia",
    "Colombia": "Colombia",
    "CO": "Colombia",
    "co": "Colombia",
    # variantes de Ecuador
    "ecuador": "Ecuador",
    "ECUADOR": "Ecuador",
    "Ecuador": "Ecuador",
    "EC": "Ecuador",
    "ec": "Ecuador",
    # variantes de Peru
    "peru": "Peru",
    "PERU": "Peru",
    "Peru": "Peru",
    "PE": "Peru",
    "pe": "Peru",
    "perú": "Peru",
    "Perú": "Peru",
    # variantes de Chile
    "chile": "Chile",
    "CHILE": "Chile",
    "Chile": "Chile",
    "CL": "Chile",
    "cl": "Chile",
}

# países válidos después de normalizar
VALID_COUNTRIES: frozenset = frozenset({"Colombia", "Ecuador", "Peru", "Chile"})

# ── NULL-LIKE DATE STRINGS ─────────────────────────────────────────────────
# strings que en realidad son nulos disfrazados en la columna de fechas
NULL_LIKE_DATES: frozenset = frozenset({"N/A", "NULL", "null", "na", "NA", "None", "none", ""})

# ── FILE PATHS ─────────────────────────────────────────────────────────────
# rutas de todos los archivos que el pipeline lee o escribe
RAW_PATH = Path("data/raw/retail_etl_dataset.csv")
CLEAN_PATH = Path("data/processed/retail_clean.csv")
TRANSFORMED_PATH = Path("data/processed/retail_transformed.csv")
DW_PATH = Path("data/processed/data_warehouse.db")
