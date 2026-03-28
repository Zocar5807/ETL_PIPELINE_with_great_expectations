"""
src/validate_output.py — Tarea F: Validación de salida (punto de control del pipeline)
armamos la retail_output_suite y validamos los datos transformados.
si algo falla acá el pipeline se muere, es la compuerta de calidad antes del DW.
API pública: run_validate_output(df_transformed, input_results) -> dict con resultados
"""
import json
import warnings
from pathlib import Path

import pandas as pd

from src.constants import PRODUCT_CATALOG, VALID_COUNTRIES
from src.ge_helpers import (
    _build_validator,
    _extract_failure_rates,
    _get_ge_context,
    _run_checkpoint,
)

warnings.filterwarnings("ignore", category=UserWarning, module="great_expectations")


# ── Step 6.1 ─────────────────────────────────────────────────────────────────
def _prepare_output_dataframe(df_transformed: pd.DataFrame) -> pd.DataFrame:
    """agregamos la columna auxiliar de discrepancia de revenue para revisar exactitud."""
    df_val = df_transformed.copy()
    try:
        df_val["_revenue_discrepancy"] = (
            df_val["total_revenue"] - df_val["quantity"] * df_val["price"]
        ).abs()
    except Exception:
        df_val["_revenue_discrepancy"] = float("nan")
    return df_val


# ── Step 6.2 ─────────────────────────────────────────────────────────────────
def _build_output_suite(validator) -> None:
    """
    agrega todas las expectativas a la suite de salida y la guarda.
    todas deben pasar al 100% porque los datos ya están limpios y transformados.
    """
    # completitud: estas tres columnas no pueden tener nulos en los datos limpios
    validator.expect_column_values_to_not_be_null(
        "invoice_id", meta={"dimension": "Completeness", "BO": "BO-1"}
    )
    validator.expect_column_values_to_not_be_null(
        "customer_id", meta={"dimension": "Completeness", "BO": "BO-3"}
    )
    validator.expect_column_values_to_not_be_null(
        "invoice_date", meta={"dimension": "Completeness", "BO": "BO-2"}
    )

    # unicidad: no pueden quedar duplicados después de la limpieza
    validator.expect_column_values_to_be_unique(
        "invoice_id", meta={"dimension": "Uniqueness", "BO": "BO-1"}
    )

    # validez numérica: valores positivos en todas las columnas clave
    validator.expect_column_values_to_be_between(
        "quantity", min_value=1, meta={"dimension": "Validity", "BO": "BO-1"}
    )
    validator.expect_column_values_to_be_between(
        "price", min_value=0.01, meta={"dimension": "Validity", "BO": "BO-1"}
    )
    validator.expect_column_values_to_be_between(
        "total_revenue", min_value=0.01, meta={"dimension": "Validity", "BO": "BO-1"}
    )
    validator.expect_column_values_to_be_between(
        "month", min_value=1, max_value=12, meta={"dimension": "Validity", "BO": "BO-2"}
    )

    # validez de dominio: país, producto y bin tienen que estar en los conjuntos válidos
    validator.expect_column_values_to_be_in_set(
        "country", value_set=list(VALID_COUNTRIES),
        meta={"dimension": "Consistency", "BO": "BO-3"}
    )
    validator.expect_column_values_to_be_in_set(
        "product", value_set=list(PRODUCT_CATALOG),
        meta={"dimension": "Validity", "BO": "BO-3"}
    )
    validator.expect_column_values_to_be_in_set(
        "revenue_bin", value_set=["Low", "Medium", "High"],
        meta={"dimension": "Validity", "BO": "BO-1"}
    )

    # exactitud: el revenue calculado tiene que coincidir con qty * price
    validator.expect_column_values_to_be_between(
        "_revenue_discrepancy", min_value=0.0, max_value=0.01,
        meta={"dimension": "Accuracy", "BO": "BO-1"}
    )

    # temporalidad: acá sí revisamos el rango porque invoice_date ya es datetime (no string)
    validator.expect_column_values_to_be_between(
        "invoice_date",
        min_value="2023-01-01",
        max_value="2023-12-31",
        meta={"dimension": "Timeliness", "BO": "BO-2"}
    )

    # guardamos la suite en el json
    validator.save_expectation_suite(discard_failed_expectations=False)


# ── Step 6.3 ─────────────────────────────────────────────────────────────────
def _build_comparison_table(input_results: dict, output_failure_rates: list) -> list:
    """
    armamos la tabla comparativa: pass% del dato crudo vs pass% del dato limpio.
    cada fila queda como RESOLVED, NEW, FAIL u OK según lo que pasó.
    """
    # índice de los resultados de entrada para cruzarlos rápido
    input_lookup = {}
    for r in input_results.get("failure_rates", []):
        key = (r["expectation"], r["column"])
        input_lookup[key] = r["pass_pct"]

    comparison = []
    for r in output_failure_rates:
        key = (r["expectation"], r["column"])
        raw_pass_pct = input_lookup.get(key, None)

        if raw_pass_pct is None:
            status = "NEW"
            raw_display = "N/A"
        elif r["pass_pct"] == 100.0 and raw_pass_pct < 100.0:
            status = "RESOLVED"
            raw_display = f"{raw_pass_pct:.1f}%"
        elif r["pass_pct"] < 100.0:
            status = "FAIL"
            raw_display = f"{raw_pass_pct:.1f}%" if raw_pass_pct is not None else "N/A"
        else:
            status = "OK"
            raw_display = f"{raw_pass_pct:.1f}%" if raw_pass_pct is not None else "N/A"

        comparison.append({
            "expectation": r["expectation"],
            "column": r["column"],
            "raw_pass_pct": raw_display,
            "clean_pass_pct": f"{r['pass_pct']:.1f}%",
            "status": status,
        })
    return comparison


def _print_comparison_table(comparison: list, dq_score_input: float, dq_score_output: float) -> None:
    """imprime la tabla comparativa crudo vs limpio con los DQ Scores al final."""
    print("\n" + "=" * 100)
    print("OUTPUT VALIDATION — INPUT vs. OUTPUT COMPARISON")
    print("=" * 100)
    header = f"{'Expectation':<45} {'Column':<22} {'Raw%':>8} {'Clean%':>8} {'Status'}"
    print(header)
    print("-" * 100)
    for row in comparison:
        print(
            f"{row['expectation']:<45} {row['column']:<22} "
            f"{row['raw_pass_pct']:>8} {row['clean_pass_pct']:>8} [{row['status']}]"
        )
    print("-" * 100)
    print(f"  DQ Score Input  : {dq_score_input:.1f}%")
    print(f"  DQ Score Output : {dq_score_output:.1f}%")
    print("=" * 100)


# ── Step 6.4 ─────────────────────────────────────────────────────────────────
def _check_pipeline_gate(failure_rates: list) -> None:
    """
    si alguna expectativa falla lanzamos RuntimeError y el pipeline se detiene.
    esto es la compuerta que evita que datos sucios entren al data warehouse.
    """
    failed = [r for r in failure_rates if not r["passed"]]
    if failed:
        failed_names = [
            f"{r['expectation']}({r['column']}) — pass%={r['pass_pct']:.1f}%"
            for r in failed
        ]
        raise RuntimeError(
            f"Output validation FAILED. Pipeline halted.\n"
            f"Failed expectations:\n" + "\n".join(f"  - {n}" for n in failed_names)
        )
    print("OUTPUT VALIDATION PASSED -- pipeline continues")


# ── Step 6.5 ─────────────────────────────────────────────────────────────────
def run_validate_output(df_transformed: pd.DataFrame, input_results: dict) -> dict:
    """
    arma la retail_output_suite y valida los datos transformados.
    lanza RuntimeError si alguna expectativa falla (para el pipeline).
    retorna:
        output_results: dict con tabla comparativa y DQ Scores
    """
    print("\n[F] OUTPUT VALIDATION (GE) -- PIPELINE GATE")
    print("-" * 40)

    # preparamos el df con la columna de discrepancia de revenue
    df_val = _prepare_output_dataframe(df_transformed)

    # construimos el validator
    context = _get_ge_context()
    validator = _build_validator(
        context, df_val,
        datasource_name="retail_datasource",
        asset_name="transformed_retail",
        suite_name="retail_output_suite"
    )

    # agregamos las expectativas y guardamos la suite
    _build_output_suite(validator)
    print("Output suite built and saved: great_expectations/expectations/retail_output_suite.json")

    # corremos el checkpoint y generamos Data Docs
    results = _run_checkpoint(context, validator, "retail_output_checkpoint")
    context.build_data_docs()
    failure_rates = _extract_failure_rates(results)

    # punto de control: si algo falla acá el pipeline se muere
    _check_pipeline_gate(failure_rates)

    # armamos la tabla comparativa crudo vs limpio
    comparison = _build_comparison_table(input_results, failure_rates)

    # calculamos el DQ Score de salida
    dq_score_output = (
        sum(r["passed"] for r in failure_rates) / len(failure_rates) * 100
        if failure_rates else 0.0
    )
    dq_score_input = input_results.get("dq_score_input", 0.0)

    # imprimimos la comparación
    _print_comparison_table(comparison, dq_score_input, dq_score_output)

    # guardamos los scores en el json para usarlos en la gráfica de DQ
    dq_scores = {
        "input": round(dq_score_input, 2),
        "output": round(dq_score_output, 2),
    }
    Path("reports").mkdir(exist_ok=True)
    with open("reports/dq_scores.json", "w") as f:
        json.dump(dq_scores, f, indent=2)
    print(f"DQ scores saved to reports/dq_scores.json")

    return {
        "failure_rates": failure_rates,
        "dq_score_output": dq_score_output,
        "comparison_table": comparison,
        "suite_path": "great_expectations/expectations/retail_output_suite.json",
    }
