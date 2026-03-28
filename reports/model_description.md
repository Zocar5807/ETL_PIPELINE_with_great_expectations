# Dimensional Model Description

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

### fact_sales (3382,) rows)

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

### dim_product (8 rows)

| Column | Type | Description |
|--------|------|-------------|
| product_id | INT | Surrogate primary key |
| product_name | VARCHAR | Canonical product name |

### dim_customer (500 rows)

| Column | Type | Description |
|--------|------|-------------|
| customer_id | INT | Natural key (also PK) |
| customer_key | INT | Alias for customer_id |

### dim_location (4 rows)

| Column | Type | Description |
|--------|------|-------------|
| location_id | INT | Surrogate primary key |
| country | VARCHAR | Country name (Colombia, Ecuador, Peru, Chile) |

### dim_date (365 rows — all 365 days of 2023)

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
