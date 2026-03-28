"""
src/dimensional_model.py — Tarea G: Modelado dimensional (esquema estrella)
armamos todas las tablas de dimensiones y la tabla de hechos. verificamos integridad referencial.
API pública: run_dimensional_model(df_transformed) -> dict con las tablas
"""
from datetime import datetime
from pathlib import Path

import pandas as pd


# ── Step 7.1 ─────────────────────────────────────────────────────────────────
def _build_dim_product(df_transformed: pd.DataFrame) -> pd.DataFrame:
    """dim_product: sacamos los productos únicos y les asignamos un id sustituto."""
    dim_product = (
        df_transformed[["product"]].drop_duplicates()
        .rename(columns={"product": "product_name"})
        .reset_index(drop=True)
    )
    dim_product.insert(0, "product_id", range(1, len(dim_product) + 1))
    print(f"  dim_product: {len(dim_product)} rows")
    print(dim_product.head())
    return dim_product


# ── Step 7.2 ─────────────────────────────────────────────────────────────────
def _build_dim_customer(df_transformed: pd.DataFrame) -> pd.DataFrame:
    """dim_customer: clientes únicos, customer_key es solo un alias de customer_id."""
    dim_customer = (
        df_transformed[["customer_id"]].drop_duplicates()
        .reset_index(drop=True)
    )
    dim_customer["customer_key"] = dim_customer["customer_id"]
    print(f"  dim_customer: {len(dim_customer)} unique customers")
    return dim_customer


# ── Step 7.3 ─────────────────────────────────────────────────────────────────
def _build_dim_location(df_transformed: pd.DataFrame) -> pd.DataFrame:
    """dim_location: los 4 países con su id sustituto. fallamos si no son exactamente 4."""
    dim_location = (
        df_transformed[["country"]].drop_duplicates()
        .reset_index(drop=True)
    )
    dim_location.insert(0, "location_id", range(1, len(dim_location) + 1))
    assert len(dim_location) == 4, (
        f"Expected exactly 4 countries, got {len(dim_location)}: "
        f"{dim_location['country'].tolist()}"
    )
    print(f"  dim_location: {len(dim_location)} rows")
    print(dim_location)
    return dim_location


# ── Step 7.4 ─────────────────────────────────────────────────────────────────
def _build_dim_date() -> pd.DataFrame:
    """dim_date: los 365 días del 2023, todos, no solo los que aparecen en el dataset."""
    all_dates = pd.date_range("2023-01-01", "2023-12-31", freq="D")
    dim_date = pd.DataFrame({
        "date_id": [int(d.strftime("%Y%m%d")) for d in all_dates],
        "full_date": all_dates.strftime("%Y-%m-%d"),
        "year": all_dates.year,
        "month": all_dates.month,
        "month_name": all_dates.strftime("%B"),
        "day_of_week": all_dates.dayofweek,
        "day_name": all_dates.strftime("%A"),
    })
    assert len(dim_date) == 365, f"Expected 365 rows, got {len(dim_date)}"
    assert dim_date["date_id"].min() == 20230101
    assert dim_date["date_id"].max() == 20231231
    print(f"  dim_date: {len(dim_date)} rows (all of 2023)")
    print("  First row:", dim_date.iloc[0].to_dict())
    print("  Last row :", dim_date.iloc[-1].to_dict())
    return dim_date


# ── Step 7.5 ─────────────────────────────────────────────────────────────────
def _build_fact_sales(
    df_transformed: pd.DataFrame,
    dim_product: pd.DataFrame,
    dim_location: pd.DataFrame,
) -> pd.DataFrame:
    """fact_sales: una fila por transacción, con todas las llaves foráneas sustituto."""
    df_fact = df_transformed.copy()

    # hacemos join con las dimensiones para traer los ids sustitutos
    df_fact = df_fact.merge(dim_product, left_on="product", right_on="product_name", how="left")
    df_fact = df_fact.merge(dim_location, on="country", how="left")

    # date_id lo calculamos del invoice_date que ya es datetime
    df_fact["date_id"] = pd.to_datetime(df_fact["invoice_date"]).dt.strftime("%Y%m%d").astype(int)

    # seleccionamos solo las columnas finales en el orden correcto
    fact_sales = df_fact[[
        "invoice_id", "product_id", "customer_id", "location_id",
        "date_id", "quantity", "price", "total_revenue"
    ]].reset_index(drop=True)
    fact_sales.insert(0, "sale_id", range(1, len(fact_sales) + 1))

    print(f"  fact_sales: {len(fact_sales)} rows")
    print(f"  fact_sales schema: {fact_sales.dtypes.to_dict()}")
    return fact_sales


# ── Step 7.6 ─────────────────────────────────────────────────────────────────
def _verify_referential_integrity(
    fact_sales: pd.DataFrame,
    dim_product: pd.DataFrame,
    dim_customer: pd.DataFrame,
    dim_location: pd.DataFrame,
    dim_date: pd.DataFrame,
) -> None:
    """revisamos que todas las llaves foráneas en fact_sales resuelvan en sus dimensiones."""
    issues = []
    if not set(fact_sales["product_id"].dropna()).issubset(set(dim_product["product_id"])):
        issues.append("product_id FK violation in fact_sales")
    if not set(fact_sales["customer_id"].dropna()).issubset(set(dim_customer["customer_id"])):
        issues.append("customer_id FK violation in fact_sales")
    if not set(fact_sales["location_id"].dropna()).issubset(set(dim_location["location_id"])):
        issues.append("location_id FK violation in fact_sales")
    if not set(fact_sales["date_id"].dropna()).issubset(set(dim_date["date_id"])):
        issues.append("date_id FK violation in fact_sales")
    if issues:
        raise ValueError("Referential integrity violations:\n" + "\n".join(issues))
    print("All FK constraints satisfied.")


# ── Step 7.7 ─────────────────────────────────────────────────────────────────
def _write_model_description_md(dims: dict) -> None:
    """escribe reports/model_description.md con el ERD y la descripción de cada tabla."""
    fact = dims["fact_sales"]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    content = f"""# Dimensional Model Description

**Generated:** {now}
**Model Type:** Star Schema
**Granularity:** 1 row = 1 transaction (invoice × product × customer × date)

---

## Star Schema ERD

```
                    +-----------------+
                    |   dim_product   |
                    +-------+---------+
                    | product_id (PK) |<--+
                    | product_name    |   |
                    +-----------------+   |
                                          |
+---------------+  +-----------------------------------------------------+  +-----------------+
| dim_customer  |  |                  fact_sales                          |  | dim_location    |
+-------+-------+  +-----------------------------------------------------+  +-------+---------+
|customer_id(PK)|<-| sale_id      (PK surrogate)                         |  |location_id (PK) |<-+
|customer_key   |  | invoice_id   (original transaction ID)              |  | country         |  |
+---------------+  | product_id   (FK -> dim_product)               -----+  +-----------------+  |
                   | customer_id  (FK -> dim_customer)                   |                        |
                   | location_id  (FK -> dim_location)  -----------------+------------------------+
                   | date_id      (FK -> dim_date)      --------+
                   | quantity                                   |
                   | price                                      |  +-------------------------+
                   | total_revenue                              |  |       dim_date          |
                   +---------------------------------------------+  +-------------------------+
                                                                   | date_id (PK: YYYYMMDD)  |<+
                                                                   | full_date               |
                                                                   | year                    |
                                                                   | month                   |
                                                                   | month_name              |
                                                                   | day_of_week             |
                                                                   | day_name                |
                                                                   +-------------------------+
```

---

## Table Descriptions

### fact_sales ({len(fact)},) rows)

| Column | Type | Description |
|--------|------|-------------|
| sale_id | INT | Surrogate primary key |
| invoice_id | INT | Original transaction identifier |
| product_id | INT | FK -> dim_product.product_id |
| customer_id | INT | FK -> dim_customer.customer_id |
| location_id | INT | FK -> dim_location.location_id |
| date_id | INT | FK -> dim_date.date_id (YYYYMMDD) |
| quantity | INT | Units purchased |
| price | FLOAT | Unit price at time of sale (USD) |
| total_revenue | FLOAT | quantity * price |

### dim_product ({len(dims['dim_product'])} rows)

| Column | Type | Description |
|--------|------|-------------|
| product_id | INT | Surrogate primary key |
| product_name | VARCHAR | Canonical product name |

### dim_customer ({len(dims['dim_customer'])} rows)

| Column | Type | Description |
|--------|------|-------------|
| customer_id | INT | Natural key (also PK) |
| customer_key | INT | Alias for customer_id |

### dim_location ({len(dims['dim_location'])} rows)

| Column | Type | Description |
|--------|------|-------------|
| location_id | INT | Surrogate primary key |
| country | VARCHAR | Country name (Colombia, Ecuador, Peru, Chile) |

### dim_date ({len(dims['dim_date'])} rows — all 365 days of 2023)

| Column | Type | Description |
|--------|------|-------------|
| date_id | INT | YYYYMMDD integer primary key |
| full_date | VARCHAR | YYYY-MM-DD string |
| year | INT | Calendar year |
| month | INT | Calendar month (1-12) |
| month_name | VARCHAR | Full month name (January...) |
| day_of_week | INT | Day of week (0=Mon, 6=Sun) |
| day_name | VARCHAR | Full day name (Monday...) |

---

## Design Decisions

- **dim_date covers ALL 365 days of 2023**, not just dates in the dataset. This enables complete time-series analysis without gaps.
- **Surrogate keys** (product_id, location_id, sale_id) are sequential integers independent of natural keys.
- **customer_id** serves as both natural and surrogate key since it is already a stable integer.
- **date_id** uses YYYYMMDD integer format for efficient range queries and joins.
- **Referential integrity** verified programmatically before loading to the data warehouse.

---

## Business Objectives Served

| Table | BO | How |
|-------|----|----|
| fact_sales | BO-1 | Exact revenue and quantity for every transaction |
| dim_product | BO-3 | Product name lookup for product-level analytics |
| dim_location | BO-3 | Country lookup for regional KPIs |
| dim_date | BO-2 | Complete time dimension for trend analysis |
| dim_customer | BO-3 | Customer dimension for segmentation |
"""
    Path("reports").mkdir(exist_ok=True)
    Path("reports/model_description.md").write_text(content, encoding="utf-8")
    print("Model description written to reports/model_description.md")


# ── Step 7.8 ─────────────────────────────────────────────────────────────────
def run_dimensional_model(df_transformed: pd.DataFrame) -> dict:
    """
    arma las tablas del modelo estrella a partir de los daticos transformados.
    verifica integridad referencial antes de devolver.
    retorna:
        dims: dict con claves 'dim_product', 'dim_customer', 'dim_location',
              'dim_date' y 'fact_sales'
    """
    print("\n[G] DIMENSIONAL MODELING")
    print("-" * 40)

    # construimos primero las dimensiones, luego la tabla de hechos
    dim_product = _build_dim_product(df_transformed)
    dim_customer = _build_dim_customer(df_transformed)
    dim_location = _build_dim_location(df_transformed)
    dim_date = _build_dim_date()
    fact_sales = _build_fact_sales(df_transformed, dim_product, dim_location)

    dims = {
        "dim_product": dim_product,
        "dim_customer": dim_customer,
        "dim_location": dim_location,
        "dim_date": dim_date,
        "fact_sales": fact_sales,
    }

    # verificamos que no haya violaciones de FK antes de cargar al DW
    _verify_referential_integrity(fact_sales, dim_product, dim_customer, dim_location, dim_date)

    # guardamos la descripción del modelo
    _write_model_description_md(dims)

    return dims
