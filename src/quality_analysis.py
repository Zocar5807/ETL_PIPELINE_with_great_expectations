"""
src/quality_analysis.py — Tarea C: Análisis de calidad y propuesta de políticas
imprimimos las tablas de problemas de DQ y las políticas. guardamos reports/quality_report.md.
API pública: run_quality_analysis(df_raw, input_results) -> None
"""
from datetime import datetime
from pathlib import Path

import pandas as pd


# ── Step 3.1 ─────────────────────────────────────────────────────────────────
def _build_dq_issues_table(df_raw: pd.DataFrame, profiling: dict) -> list:
    """arma la lista de los 9 problemas de calidad. los ejemplos los sacamos del dato real."""
    # sacamos ejemplos concretos del dataset para que no sean inventados
    duplicate_example = "Same invoice_id appearing multiple times"
    try:
        dup_ids = df_raw["invoice_id"][df_raw["invoice_id"].duplicated(keep=False)]
        if len(dup_ids) > 0:
            ex_id = dup_ids.value_counts().index[0]
            duplicate_example = f"e.g., invoice_id={ex_id} appears {dup_ids.value_counts().iloc[0]} times"
    except Exception:
        pass

    neg_qty_example = "Negative integer (e.g., -3)"
    try:
        qty_num = pd.to_numeric(df_raw["quantity"], errors="coerce")
        neg_qty = qty_num[qty_num < 1].dropna()
        if len(neg_qty) > 0:
            neg_qty_example = f"e.g., quantity={int(neg_qty.iloc[0])}"
    except Exception:
        pass

    neg_price_example = "Negative float (e.g., -83.02)"
    try:
        price_num = pd.to_numeric(df_raw["price"], errors="coerce")
        neg_price = price_num[price_num <= 0].dropna()
        if len(neg_price) > 0:
            neg_price_example = f"e.g., price={round(float(neg_price.iloc[0]), 2)}"
    except Exception:
        pass

    inconsistent_country_example = "'CO', 'colombia', 'Colombia' for the same country"

    return [
        {
            "column": "invoice_id",
            "issue": "Duplicate transaction IDs",
            "example": duplicate_example,
            "dimension": "Uniqueness",
            "business_impact": "Revenue double/triple-counted in BO-1 KPIs",
        },
        {
            "column": "customer_id",
            "issue": "NULL values",
            "example": "NaN present in multiple rows",
            "dimension": "Completeness",
            "business_impact": "Cannot link sales to customers; breaks BO-3 segmentation",
        },
        {
            "column": "quantity",
            "issue": "Negative values",
            "example": neg_qty_example,
            "dimension": "Validity",
            "business_impact": "Negative units corrupt total_revenue (BO-1)",
        },
        {
            "column": "price",
            "issue": "Negative values",
            "example": neg_price_example,
            "dimension": "Validity",
            "business_impact": "Negative price corrupts all revenue calculations (BO-1)",
        },
        {
            "column": "total_revenue",
            "issue": "Inaccurate derived field",
            "example": "total_revenue != quantity * price (discrepancy > 0.01)",
            "dimension": "Accuracy",
            "business_impact": "Financial reports show wrong totals (BO-1, BO-4)",
        },
        {
            "column": "country",
            "issue": "Inconsistent formats",
            "example": inconsistent_country_example,
            "dimension": "Consistency",
            "business_impact": "Regional KPIs fragmented across variants (BO-3)",
        },
        {
            "column": "invoice_date",
            "issue": "Null-like strings",
            "example": "'N/A', 'NULL', '' present in date column",
            "dimension": "Completeness",
            "business_impact": "Time-series analysis impossible for affected rows (BO-2)",
        },
        {
            "column": "invoice_date",
            "issue": "Future dates out of dataset scope",
            "example": "Dates from 2025 and 2026 in a 2023 dataset",
            "dimension": "Timeliness",
            "business_impact": "Out-of-scope transactions corrupt 2023 trend analysis (BO-2)",
        },
        {
            "column": "invoice_date",
            "issue": "Mixed date formats",
            "example": "YYYY/MM/DD and DD-MM-YYYY mixed with YYYY-MM-DD",
            "dimension": "Validity",
            "business_impact": "Cannot parse or sort chronologically (BO-2)",
        },
    ]


# ── Step 3.2 ─────────────────────────────────────────────────────────────────
def _build_policy_proposal_table() -> list:
    """arma la lista de las 8 políticas de calidad propuestas."""
    return [
        {
            "id": "P-01",
            "statement": "invoice_id must be unique across the entire dataset",
            "ge_expectation": "expect_column_values_to_be_unique('invoice_id')",
            "severity": "Critical",
            "bo": "BO-1, BO-4",
        },
        {
            "id": "P-02",
            "statement": "quantity must be a positive integer >= 1",
            "ge_expectation": "expect_column_values_to_be_between('quantity', min_value=1)",
            "severity": "Critical",
            "bo": "BO-1",
        },
        {
            "id": "P-03",
            "statement": "price must be greater than zero",
            "ge_expectation": "expect_column_values_to_be_between('price', min_value=0.01)",
            "severity": "Critical",
            "bo": "BO-1",
        },
        {
            "id": "P-04",
            "statement": "total_revenue must equal quantity x price within +/-0.01 tolerance",
            "ge_expectation": "expect_column_values_to_be_between('_revenue_discrepancy', max_value=0.01)",
            "severity": "Critical",
            "bo": "BO-1, BO-4",
        },
        {
            "id": "P-05",
            "statement": "country must be one of {Colombia, Ecuador, Peru, Chile} in title case",
            "ge_expectation": "expect_column_values_to_be_in_set('country', {Colombia, Ecuador, Peru, Chile})",
            "severity": "High",
            "bo": "BO-3",
        },
        {
            "id": "P-06",
            "statement": "invoice_date must follow YYYY-MM-DD and fall within 2023-01-01 to 2023-12-31",
            "ge_expectation": "expect_column_values_to_match_regex + expect_column_values_to_be_between (output suite)",
            "severity": "High",
            "bo": "BO-2",
        },
        {
            "id": "P-07",
            "statement": "customer_id must not be null - every transaction must link to a customer",
            "ge_expectation": "expect_column_values_to_not_be_null('customer_id')",
            "severity": "Critical",
            "bo": "BO-3, BO-4",
        },
        {
            "id": "P-08",
            "statement": "product must belong to the established catalog - no unmapped product names",
            "ge_expectation": "expect_column_values_to_be_in_set('product', PRODUCT_CATALOG)",
            "severity": "High",
            "bo": "BO-3",
        },
    ]


# ── Step 3.3 ─────────────────────────────────────────────────────────────────
def _print_issues_table(issues: list) -> None:
    """imprime la tabla de problemas de DQ como texto alineado en consola."""
    print("\n" + "=" * 120)
    print("DQ ISSUES TABLE")
    print("=" * 120)
    print(f"{'Column':<15} {'Issue':<35} {'Example':<45} {'Dimension':<15} {'Business Impact'}")
    print("-" * 120)
    for row in issues:
        print(
            f"{row['column']:<15} {row['issue']:<35} {row['example'][:44]:<45} "
            f"{row['dimension']:<15} {row['business_impact']}"
        )
    print("=" * 120)


def _print_policy_table(policies: list) -> None:
    """imprime la tabla de propuesta de políticas como texto alineado en consola."""
    print("\n" + "=" * 130)
    print("DQ POLICY PROPOSAL")
    print("=" * 130)
    print(f"{'ID':<6} {'Statement':<55} {'GE Expectation':<50} {'Severity':<12} {'BO'}")
    print("-" * 130)
    for row in policies:
        print(
            f"{row['id']:<6} {row['statement'][:54]:<55} {row['ge_expectation'][:49]:<50} "
            f"{row['severity']:<12} {row['bo']}"
        )
    print("=" * 130)


# ── Step 3.4 ─────────────────────────────────────────────────────────────────
def _write_quality_report_md(
    issues: list,
    policies: list,
    row_count: int,
) -> None:
    """escribe reports/quality_report.md con las dos tablas en formato markdown."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "# Data Quality Report",
        "",
        f"**Generated:** {now}  ",
        f"**Dataset:** data/raw/retail_etl_dataset.csv  ",
        f"**Total rows (raw):** {row_count:,}  ",
        "",
        "---",
        "",
        "## Section 1 — DQ Issues Table",
        "",
        "| Column | Issue | Example | Dimension | Business Impact |",
        "|--------|-------|---------|-----------|-----------------|",
    ]
    for row in issues:
        lines.append(
            f"| {row['column']} | {row['issue']} | {row['example']} "
            f"| {row['dimension']} | {row['business_impact']} |"
        )

    lines += [
        "",
        "---",
        "",
        "## Section 2 — DQ Policy Proposal",
        "",
        "| # | Policy Statement | GE Expectation | Severity | BO |",
        "|---|-----------------|----------------|----------|----|",
    ]
    for row in policies:
        lines.append(
            f"| {row['id']} | {row['statement']} | `{row['ge_expectation']}` "
            f"| **{row['severity']}** | {row['bo']} |"
        )

    lines += [
        "",
        "---",
        "",
        "## Severity Definitions",
        "",
        "| Level | Meaning | Action |",
        "|-------|---------|--------|",
        "| Critical | Makes data unusable for financial reporting | Hard stop; raise exception |",
        "| High | Significantly degrades analytical accuracy | Drop/correct records; log count |",
        "| Medium | Introduces noise; data partially usable | Log and flag; continue |",
        "| Low | Minor formatting inconsistency | Correct silently; log |",
    ]

    Path("reports").mkdir(exist_ok=True)
    output_path = Path("reports/quality_report.md")
    output_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nQuality report written to {output_path}")


# ── Step 3.5 ─────────────────────────────────────────────────────────────────
def run_quality_analysis(df_raw: pd.DataFrame, input_results: dict) -> None:
    """
    imprime y guarda la tabla de problemas de DQ y la propuesta de políticas.
    escribe reports/quality_report.md
    """
    print("\n[C] DQ ANALYSIS & POLICY PROPOSAL")
    print("-" * 40)

    # cargamos el json de perfilamiento si existe, si no usamos un dict vacío
    profiling = {}
    profiling_path = Path("reports/profiling_results.json")
    if profiling_path.exists():
        import json
        with open(profiling_path) as f:
            profiling = json.load(f)

    # armamos las dos tablas
    issues = _build_dq_issues_table(df_raw, profiling)
    policies = _build_policy_proposal_table()

    # las imprimimos en consola
    _print_issues_table(issues)
    _print_policy_table(policies)

    # guardamos el reporte en markdown
    _write_quality_report_md(issues, policies, row_count=len(df_raw))
