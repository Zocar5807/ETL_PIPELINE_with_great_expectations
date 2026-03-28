"""
src/validate_input.py — Tarea B: Validación de datos de entrada
armamos la retail_input_suite, corremos la validación sobre los datos crudos y generamos Data Docs.
API pública: run_validate_input(df_raw) -> dict con resultados
"""
import warnings

import pandas as pd

from src.constants import PRODUCT_CATALOG, VALID_COUNTRIES
from src.ge_helpers import (
    _build_validator,
    _extract_failure_rates,
    _get_ge_context,
    _run_checkpoint,
)

warnings.filterwarnings("ignore", category=UserWarning, module="great_expectations")


# ── Step 2.2 ─────────────────────────────────────────────────────────────────
def _prepare_dataframe_for_validation(df_raw: pd.DataFrame) -> pd.DataFrame:
    """
    casteamos las columnas numéricas a float y agregamos _revenue_discrepancy antes de validar.
    GE necesita que el dtype de la columna coincida con los min/max que le pasamos.
    """
    df_val = df_raw.copy()
    # pasamos a numérico con errors='coerce' para que los valores raros queden como NaN
    # (esos NaN van a fallar las expectativas, que es justo lo que queremos ver)
    df_val["quantity"] = pd.to_numeric(df_val["quantity"], errors="coerce")
    df_val["price"] = pd.to_numeric(df_val["price"], errors="coerce")
    df_val["total_revenue"] = pd.to_numeric(df_val["total_revenue"], errors="coerce")
    # columna auxiliar para revisar si total_revenue == qty * price
    try:
        df_val["_revenue_discrepancy"] = (
            df_val["total_revenue"] - df_val["quantity"] * df_val["price"]
        ).abs()
    except Exception:
        df_val["_revenue_discrepancy"] = float("nan")
    return df_val


# ── Step 2.3 ─────────────────────────────────────────────────────────────────
def _build_input_suite(validator) -> None:
    """agrega todas las expectativas a la suite de entrada y la guarda en el json."""

    # completitud: estas columnas no pueden tener nulos
    validator.expect_column_values_to_not_be_null(
        "customer_id",
        meta={"dimension": "Completeness", "BO": "BO-3"}
    )
    validator.expect_column_values_to_not_be_null(
        "invoice_date",
        meta={"dimension": "Completeness", "BO": "BO-2"}
    )

    # unicidad: no puede haber dos facturas con el mismo id
    validator.expect_column_values_to_be_unique(
        "invoice_id",
        meta={"dimension": "Uniqueness", "BO": "BO-1"}
    )

    # validez numérica: cantidad y precio tienen que ser positivos
    validator.expect_column_values_to_be_between(
        "quantity", min_value=1, max_value=None,
        meta={"dimension": "Validity", "BO": "BO-1"}
    )
    validator.expect_column_values_to_be_between(
        "price", min_value=0.01, max_value=None,
        meta={"dimension": "Validity", "BO": "BO-1"}
    )

    # validez de dominio: el producto tiene que estar en el catálogo conocido
    validator.expect_column_values_to_be_in_set(
        "product", value_set=list(PRODUCT_CATALOG),
        meta={"dimension": "Validity", "BO": "BO-3"}
    )

    # exactitud: la discrepancia de revenue tiene que ser prácticamente cero
    validator.expect_column_values_to_be_between(
        "_revenue_discrepancy", min_value=0.0, max_value=0.01,
        meta={"dimension": "Accuracy", "BO": "BO-1"}
    )

    # consistencia: el país tiene que ser uno de los cuatro válidos
    validator.expect_column_values_to_be_in_set(
        "country", value_set=list(VALID_COUNTRIES),
        meta={"dimension": "Consistency", "BO": "BO-3"}
    )

    # temporalidad: solo revisamos el formato acá (datos crudos son strings)
    # el rango de fechas se valida en la suite de salida, cuando ya son datetime
    validator.expect_column_values_to_match_regex(
        "invoice_date",
        regex=r"^\d{4}-\d{2}-\d{2}$",
        meta={
            "dimension": "Timeliness", "BO": "BO-2",
            "note": "Range check applied in output suite only, after datetime parsing"
        }
    )

    # guardamos la suite, con discard_failed_expectations=False para no perder ninguna
    validator.save_expectation_suite(discard_failed_expectations=False)


# ── Step 2.4 ─────────────────────────────────────────────────────────────────
def _print_failure_rate_table(failure_rates: list, dq_score: float) -> None:
    """imprime la tablita con los resultados de cada expectativa y el DQ Score total."""
    print("\n" + "=" * 90)
    print("INPUT VALIDATION RESULTS")
    print("=" * 90)
    header = f"{'Expectation':<45} {'Column':<22} {'Pass%':>6}  {'Fail%':>6}  {'Failed':>8}"
    print(header)
    print("-" * 90)
    passed_count = 0
    for r in failure_rates:
        status = "PASS" if r["passed"] else "FAIL"
        print(
            f"[{status}] {r['expectation']:<43} {r['column']:<22} "
            f"{r['pass_pct']:>6.1f}%  {r['fail_pct']:>6.1f}%  {r['unexpected_count']:>8}"
        )
        if r["passed"]:
            passed_count += 1
    print("-" * 90)
    print(f"Result: {passed_count} of {len(failure_rates)} expectations PASSED")
    print(f"DQ Score (Input): {dq_score:.1f}%")
    print("=" * 90)


# ── Step 2.5 ─────────────────────────────────────────────────────────────────
def run_validate_input(df_raw: pd.DataFrame) -> dict:
    """
    arma la retail_input_suite, valida los datos crudos y genera los Data Docs.
    retorna:
        input_results: dict con las tasas de fallo por expectativa y el DQ Score general
    """
    print("\n[B] INPUT VALIDATION (GE)")
    print("-" * 40)

    # B1 — preparamos el df con los casteos y la columna auxiliar
    df_val = _prepare_dataframe_for_validation(df_raw)

    # B2 — construimos el validator con GE
    context = _get_ge_context()
    validator = _build_validator(
        context, df_val,
        datasource_name="retail_datasource",
        asset_name="raw_retail",
        suite_name="retail_input_suite"
    )

    # B3 — agregamos las expectativas y guardamos la suite en el json
    _build_input_suite(validator)
    print("Input suite built and saved: great_expectations/expectations/retail_input_suite.json")

    # B4/B5 — corremos el checkpoint, generamos Data Docs y extraemos las tasas de fallo
    results = _run_checkpoint(context, validator, "retail_input_checkpoint")
    context.build_data_docs()
    failure_rates = _extract_failure_rates(results)

    # calculamos el DQ Score como porcentaje de expectativas que pasaron
    dq_score_input = (
        sum(r["passed"] for r in failure_rates) / len(failure_rates) * 100
        if failure_rates else 0.0
    )

    # B6 — mostramos la tabla de resultados
    _print_failure_rate_table(failure_rates, dq_score_input)

    print("Data Docs built: great_expectations/uncommitted/data_docs/local_site/index.html")

    # B7 — devolvemos el dict con todo para que main.py y las tareas siguientes lo usen
    return {
        "failure_rates": failure_rates,
        "dq_score_input": dq_score_input,
        "suite_path": "great_expectations/expectations/retail_input_suite.json",
        "data_docs_path": "great_expectations/uncommitted/data_docs/local_site/index.html",
    }
