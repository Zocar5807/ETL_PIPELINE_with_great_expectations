"""
src/ge_helpers.py — funciones compartidas de Great Expectations.
las importan validate_input.py y validate_output.py, así no repetimos código.
"""
import warnings

warnings.filterwarnings("ignore", category=UserWarning, module="great_expectations")


def _get_ge_context():
    """arrancamos el contexto de GE, esto busca el great_expectations.yml en el proyecto."""
    import great_expectations as gx
    context = gx.get_context()
    return context


def _build_validator(context, df, datasource_name: str, asset_name: str, suite_name: str):
    """
    arma un validator de GE para un dataframe que tenemos en memoria.
    usamos add_or_update_ en todo para que funcione bien si el pipeline corre varias veces.
    """
    import great_expectations as gx

    # paso 1: registramos (o actualizamos) el datasource de pandas
    datasource = context.sources.add_or_update_pandas(name=datasource_name)

    # paso 2: registramos (o actualizamos) el asset del dataframe
    data_asset = datasource.add_dataframe_asset(name=asset_name)

    # paso 3: armamos el batch request, acá le pasamos el dataframe real
    batch_request = data_asset.build_batch_request(dataframe=df)

    # paso 4: creamos (o actualizamos) la suite de expectativas
    context.add_or_update_expectation_suite(suite_name)

    # paso 5: obtenemos el validator con el batch y la suite
    validator = context.get_validator(
        batch_request=batch_request,
        expectation_suite_name=suite_name,
    )
    return validator


def _run_checkpoint(context, validator, checkpoint_name: str):
    """crea o actualiza el checkpoint y lo corre. devuelve los resultados de validación."""
    checkpoint = context.add_or_update_checkpoint(
        name=checkpoint_name,
        validator=validator,
    )
    results = checkpoint.run()
    return results


def _extract_failure_rates(results) -> list:
    """
    convierte los resultados del checkpoint en una lista de dicts con:
    nombre de la expectativa, % de pass, % de fail y conteo de elementos.
    """
    rows = []
    for validation_result in results.list_validation_results():
        for result in validation_result.results:
            expectation_type = result.expectation_config.expectation_type
            column = result.expectation_config.kwargs.get("column", "table")
            success = bool(result.success)
            stats = result.result

            element_count = stats.get("element_count", 0)
            unexpected_count = stats.get("unexpected_count", 0)

            # calculamos el porcentaje de filas que pasan la expectativa
            if element_count > 0:
                pass_pct = round((1 - unexpected_count / element_count) * 100, 2)
            else:
                pass_pct = 100.0 if success else 0.0

            rows.append({
                "expectation": expectation_type,
                "column": column,
                "passed": success,
                "pass_pct": pass_pct,
                "fail_pct": round(100 - pass_pct, 2),
                "unexpected_count": int(unexpected_count),
                "element_count": int(element_count),
            })
    return rows
