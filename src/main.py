"""
main.py — Orquestador del pipeline ETL
corre las tareas A -> I en secuencia. se detiene si la validación de salida (Tarea F) falla.
todos los scripts deben ejecutarse desde el directorio raíz del proyecto.
"""
import json
import os
from pathlib import Path

# nos aseguramos de que el cwd sea siempre la raíz del proyecto, sin importar desde dónde se llame
os.chdir(Path(__file__).parent.parent)

from src.extract import run_extract
from src.validate_input import run_validate_input
from src.quality_analysis import run_quality_analysis
from src.clean import run_clean
from src.transform import run_transform
from src.validate_output import run_validate_output
from src.dimensional_model import run_dimensional_model
from src.load_dw import run_load_dw
from src.analysis import run_analysis


def main():
    print("\n" + "=" * 60)
    print("ETL PIPELINE -- LAB 4")
    print("Universidad Autonoma de Occidente")
    print("=" * 60)

    try:
        print("\n[A] Extract & Profile")
        df_raw, profiling = run_extract()

        print("\n[B] Input Validation (GE)")
        input_results = run_validate_input(df_raw)

        print("\n[C] DQ Analysis & Policy Proposal")
        run_quality_analysis(df_raw, input_results)

        print("\n[D] Cleaning")
        df_clean = run_clean(df_raw)

        print("\n[E] Transformation")
        df_transformed = run_transform(df_clean)

        print("\n[F] Output Validation (GE) -- PIPELINE GATE")
        output_results = run_validate_output(df_transformed, input_results)
        # run_validate_output lanza RuntimeError si alguna expectativa falla

        # guardamos los scores de DQ para que la gráfica de analysis.py los pueda leer
        dq_scores = {
            "input": input_results["dq_score_input"],
            "output": output_results["dq_score_output"],
        }
        Path("reports").mkdir(exist_ok=True)
        with open("reports/dq_scores.json", "w") as f:
            json.dump(dq_scores, f, indent=2)

        print("\n[G] Dimensional Modeling")
        dims = run_dimensional_model(df_transformed)

        print("\n[H] Load to Data Warehouse")
        run_load_dw(dims)

        print("\n[I] Business Analysis")
        run_analysis()

        print("\n" + "=" * 60)
        print("PIPELINE COMPLETE")
        print(f"  Input DQ Score:  {dq_scores['input']:.1f}%")
        print(f"  Output DQ Score: {dq_scores['output']:.1f}%")
        print("=" * 60)

    except Exception as e:
        print(f"\nPipeline FAILED: {type(e).__name__}: {e}")
        raise


if __name__ == "__main__":
    main()
