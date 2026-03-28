# Data Quality Report

**Generated:** 2026-03-27 17:43:42  
**Dataset:** data/raw/retail_etl_dataset.csv  
**Total rows (raw):** 5,100  

---

## Section 1 — DQ Issues Table

| Column | Issue | Example | Dimension | Business Impact |
|--------|-------|---------|-----------|-----------------|
| invoice_id | Duplicate transaction IDs | e.g., invoice_id=29549 appears 6 times | Uniqueness | Revenue double/triple-counted in BO-1 KPIs |
| customer_id | NULL values | NaN present in multiple rows | Completeness | Cannot link sales to customers; breaks BO-3 segmentation |
| quantity | Negative values | e.g., quantity=-2 | Validity | Negative units corrupt total_revenue (BO-1) |
| price | Negative values | e.g., price=-83.03 | Validity | Negative price corrupts all revenue calculations (BO-1) |
| total_revenue | Inaccurate derived field | total_revenue != quantity * price (discrepancy > 0.01) | Accuracy | Financial reports show wrong totals (BO-1, BO-4) |
| country | Inconsistent formats | 'CO', 'colombia', 'Colombia' for the same country | Consistency | Regional KPIs fragmented across variants (BO-3) |
| invoice_date | Null-like strings | 'N/A', 'NULL', '' present in date column | Completeness | Time-series analysis impossible for affected rows (BO-2) |
| invoice_date | Future dates out of dataset scope | Dates from 2025 and 2026 in a 2023 dataset | Timeliness | Out-of-scope transactions corrupt 2023 trend analysis (BO-2) |
| invoice_date | Mixed date formats | YYYY/MM/DD and DD-MM-YYYY mixed with YYYY-MM-DD | Validity | Cannot parse or sort chronologically (BO-2) |

---

## Section 2 — DQ Policy Proposal

| # | Policy Statement | GE Expectation | Severity | BO |
|---|-----------------|----------------|----------|----|
| P-01 | invoice_id must be unique across the entire dataset | `expect_column_values_to_be_unique('invoice_id')` | **Critical** | BO-1, BO-4 |
| P-02 | quantity must be a positive integer >= 1 | `expect_column_values_to_be_between('quantity', min_value=1)` | **Critical** | BO-1 |
| P-03 | price must be greater than zero | `expect_column_values_to_be_between('price', min_value=0.01)` | **Critical** | BO-1 |
| P-04 | total_revenue must equal quantity x price within +/-0.01 tolerance | `expect_column_values_to_be_between('_revenue_discrepancy', max_value=0.01)` | **Critical** | BO-1, BO-4 |
| P-05 | country must be one of {Colombia, Ecuador, Peru, Chile} in title case | `expect_column_values_to_be_in_set('country', {Colombia, Ecuador, Peru, Chile})` | **High** | BO-3 |
| P-06 | invoice_date must follow YYYY-MM-DD and fall within 2023-01-01 to 2023-12-31 | `expect_column_values_to_match_regex + expect_column_values_to_be_between (output suite)` | **High** | BO-2 |
| P-07 | customer_id must not be null - every transaction must link to a customer | `expect_column_values_to_not_be_null('customer_id')` | **Critical** | BO-3, BO-4 |
| P-08 | product must belong to the established catalog - no unmapped product names | `expect_column_values_to_be_in_set('product', PRODUCT_CATALOG)` | **High** | BO-3 |

---

## Severity Definitions

| Level | Meaning | Action |
|-------|---------|--------|
| Critical | Makes data unusable for financial reporting | Hard stop; raise exception |
| High | Significantly degrades analytical accuracy | Drop/correct records; log count |
| Medium | Introduces noise; data partially usable | Log and flag; continue |
| Low | Minor formatting inconsistency | Correct silently; log |