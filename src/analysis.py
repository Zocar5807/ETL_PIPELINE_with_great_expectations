"""
src/analysis.py — Tarea I: Análisis de negocio y visualizaciones
consultamos el DW en SQLite y generamos las 7 gráficas requeridas.
API pública: run_analysis() -> None
"""
import json
import sqlite3
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # backend sin interfaz gráfica, para que funcione en headless
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from src.constants import DW_PATH

warnings.filterwarnings("ignore")

REPORTS_DIR = Path("reports")
REPORTS_DIR.mkdir(exist_ok=True)


# ── Step 9.1 ─────────────────────────────────────────────────────────────────
def _get_db_connection() -> sqlite3.Connection:
    """abrimos la conexión al data warehouse SQLite."""
    return sqlite3.connect(DW_PATH)


def _query(conn: sqlite3.Connection, sql: str) -> pd.DataFrame:
    """ejecutamos el SQL y devolvemos el resultado como dataframe."""
    return pd.read_sql(sql, conn)


# ── Step 9.2 ─────────────────────────────────────────────────────────────────
def _setup_chart_style() -> None:
    """configuramos el estilo base de las gráficas: tamaño, dpi y grilla."""
    # usamos rcParams directo en lugar de plt.style.use() porque en Python 3.14
    # ese método tiene un bug de recursión infinita con deepcopy
    plt.rcParams["figure.figsize"] = (10, 6)
    plt.rcParams["figure.dpi"] = 150
    plt.rcParams["font.size"] = 11
    plt.rcParams["axes.grid"] = True
    plt.rcParams["grid.alpha"] = 0.3
    plt.rcParams["axes.spines.top"] = False
    plt.rcParams["axes.spines.right"] = False


# ── Step 9.3 ─────────────────────────────────────────────────────────────────
def _save_chart(filename: str) -> None:
    """ajustamos el layout, guardamos la figura y cerramos para liberar memoria."""
    plt.tight_layout()
    plt.savefig(REPORTS_DIR / filename, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"Saved: reports/{filename}")


# ── Step 9.4 ─────────────────────────────────────────────────────────────────
def _chart1_revenue_by_country(conn: sqlite3.Connection) -> None:
    """BO-1: revenue total por país en barras horizontales, ordenado de mayor a menor."""
    sql = """
    SELECT l.country, ROUND(SUM(f.total_revenue), 2) as revenue
    FROM fact_sales f
    JOIN dim_location l ON f.location_id = l.location_id
    GROUP BY l.country
    ORDER BY revenue DESC
    """
    df = _query(conn, sql)
    fig, ax = plt.subplots()
    bars = ax.barh(df["country"], df["revenue"], color="steelblue")
    ax.set_xlabel("Total Revenue (USD)")
    ax.set_ylabel("Country")
    ax.set_title("Total Revenue by Country (Clean Data)")
    # anotamos el valor al lado de cada barra
    for bar, val in zip(bars, df["revenue"]):
        ax.text(bar.get_width() * 1.005, bar.get_y() + bar.get_height() / 2,
                f"${val:,.0f}", va="center", fontsize=9)
    ax.invert_yaxis()
    _save_chart("revenue_by_country.png")


# ── Step 9.5 ─────────────────────────────────────────────────────────────────
def _chart2_revenue_distribution_by_product(conn: sqlite3.Connection) -> None:
    """BO-1: distribución del revenue por producto en boxplot, vemos outliers también."""
    sql = """
    SELECT p.product_name, f.total_revenue
    FROM fact_sales f
    JOIN dim_product p ON f.product_id = p.product_id
    """
    df = _query(conn, sql)
    fig, ax = plt.subplots(figsize=(12, 6))
    products = df["product_name"].unique()
    data = [df[df["product_name"] == p]["total_revenue"].values for p in products]
    ax.boxplot(data, labels=products, showfliers=True)
    ax.set_xlabel("Product")
    ax.set_ylabel("Total Revenue (USD)")
    ax.set_title("Revenue Distribution by Product")
    plt.xticks(rotation=45, ha="right")
    _save_chart("revenue_distribution_by_product.png")


# ── Step 9.6 ─────────────────────────────────────────────────────────────────
def _chart3_monthly_revenue_trend(conn: sqlite3.Connection) -> None:
    """BO-2: tendencia del revenue mes a mes a lo largo del 2023."""
    sql = """
    SELECT d.month, d.month_name, ROUND(SUM(f.total_revenue), 2) as revenue
    FROM fact_sales f
    JOIN dim_date d ON f.date_id = d.date_id
    GROUP BY d.month, d.month_name
    ORDER BY d.month
    """
    df = _query(conn, sql)
    fig, ax = plt.subplots()
    ax.plot(df["month"], df["revenue"], marker="o", linewidth=2, color="darkorange")
    ax.set_xlabel("Month")
    ax.set_ylabel("Revenue (USD)")
    ax.set_title("Monthly Revenue Trend - 2023")
    ax.set_xticks(df["month"])
    ax.set_xticklabels(df["month_name"], rotation=45, ha="right")
    # etiquetas con el valor encima de cada punto
    for _, row in df.iterrows():
        ax.annotate(f"${row['revenue']:,.0f}",
                    (row["month"], row["revenue"]),
                    textcoords="offset points", xytext=(0, 6),
                    ha="center", fontsize=8)
    _save_chart("monthly_revenue_trend.png")


# ── Step 9.7 ─────────────────────────────────────────────────────────────────
def _chart4_transactions_by_day_of_week(conn: sqlite3.Connection) -> None:
    """BO-2: volumen de transacciones por día de la semana, el pico va en rojo."""
    sql = """
    SELECT d.day_name, d.day_of_week, COUNT(*) as txn_count
    FROM fact_sales f
    JOIN dim_date d ON f.date_id = d.date_id
    GROUP BY d.day_of_week, d.day_name
    ORDER BY d.day_of_week
    """
    df = _query(conn, sql)
    peak_idx = df["txn_count"].idxmax()
    # el día con más transacciones va en rojo, los demás en azul
    colors = ["steelblue" if i != peak_idx else "firebrick" for i in range(len(df))]
    fig, ax = plt.subplots()
    ax.bar(df["day_name"], df["txn_count"], color=colors)
    ax.set_xlabel("Day of Week")
    ax.set_ylabel("Transaction Count")
    ax.set_title("Transaction Volume by Day of Week")
    plt.xticks(rotation=30, ha="right")
    _save_chart("transactions_by_day_of_week.png")


# ── Step 9.8 ─────────────────────────────────────────────────────────────────
def _chart5_top3_products_by_revenue(conn: sqlite3.Connection) -> None:
    """BO-3: top 3 productos por revenue total, barras horizontales con el valor anotado."""
    sql = """
    SELECT p.product_name, ROUND(SUM(f.total_revenue), 2) as revenue
    FROM fact_sales f
    JOIN dim_product p ON f.product_id = p.product_id
    GROUP BY p.product_name
    ORDER BY revenue DESC
    LIMIT 3
    """
    df = _query(conn, sql)
    fig, ax = plt.subplots()
    bars = ax.barh(df["product_name"], df["revenue"], color="mediumseagreen")
    ax.set_xlabel("Total Revenue (USD)")
    ax.set_ylabel("Product")
    ax.set_title("Top 3 Products by Total Revenue")
    for bar, val in zip(bars, df["revenue"]):
        ax.text(bar.get_width() * 1.005, bar.get_y() + bar.get_height() / 2,
                f"${val:,.0f}", va="center", fontsize=9)
    ax.invert_yaxis()
    _save_chart("top_products_by_revenue.png")


# ── Step 9.9 ─────────────────────────────────────────────────────────────────
def _chart6_revenue_share_by_country(conn: sqlite3.Connection) -> None:
    """BO-3: participación de cada país en el revenue total, gráfica de torta."""
    sql = """
    SELECT l.country, ROUND(SUM(f.total_revenue), 2) as revenue
    FROM fact_sales f
    JOIN dim_location l ON f.location_id = l.location_id
    GROUP BY l.country
    """
    df = _query(conn, sql)
    fig, ax = plt.subplots()
    ax.pie(
        df["revenue"],
        labels=df["country"],
        autopct="%1.1f%%",
        startangle=90,
    )
    ax.set_title("Revenue Share by Country")
    _save_chart("revenue_share_by_country.png")


# ── Step 9.10 ────────────────────────────────────────────────────────────────
def _chart7_dq_score_comparison() -> None:
    """BO-4: DQ Score antes vs después de la limpieza, barras lado a lado."""
    dq_scores_path = Path("reports/dq_scores.json")
    with open(dq_scores_path) as f:
        dq_scores = json.load(f)

    labels = ["Input Data", "Output Data"]
    scores = [dq_scores["input"], dq_scores["output"]]
    colors = ["tomato", "mediumseagreen"]

    fig, ax = plt.subplots()
    bars = ax.bar(labels, scores, color=colors, width=0.4)
    ax.set_ylabel("DQ Score (%)")
    ax.set_ylim(0, 110)
    ax.set_title("Data Quality Score: Before vs. After Cleaning")
    ax.axhline(y=100, color="black", linestyle="--", linewidth=1, label="100% target")
    ax.legend()
    # anotamos el porcentaje encima de cada barra
    for bar, score in zip(bars, scores):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1,
                f"{score:.1f}%", ha="center", va="bottom", fontsize=12)
    _save_chart("dq_score_comparison.png")


# ── Step 9.11 ────────────────────────────────────────────────────────────────
def run_analysis() -> None:
    """
    consulta el DW SQLite para los KPIs y genera las 7 visualizaciones.
    guarda los pngs en reports/.
    """
    print("\n[I] BUSINESS ANALYSIS")
    print("-" * 40)

    _setup_chart_style()

    # generamos las 6 gráficas que necesitan conexión al DW
    conn = _get_db_connection()
    try:
        _chart1_revenue_by_country(conn)
        _chart2_revenue_distribution_by_product(conn)
        _chart3_monthly_revenue_trend(conn)
        _chart4_transactions_by_day_of_week(conn)
        _chart5_top3_products_by_revenue(conn)
        _chart6_revenue_share_by_country(conn)
    finally:
        conn.close()

    # la 7ma gráfica lee el json de scores, no necesita el DW
    _chart7_dq_score_comparison()

    print("\nAll 7 visualizations saved to reports/")

    # imprimimos el resumen de KPIs al final
    conn = _get_db_connection()
    try:
        total_rev = _query(conn, "SELECT ROUND(SUM(total_revenue), 2) as n FROM fact_sales").iloc[0, 0]
        avg_txn = _query(conn, "SELECT ROUND(AVG(total_revenue), 2) as n FROM fact_sales").iloc[0, 0]
        top_country = _query(conn, """
            SELECT l.country FROM fact_sales f
            JOIN dim_location l ON f.location_id = l.location_id
            GROUP BY l.country ORDER BY SUM(f.total_revenue) DESC LIMIT 1
        """).iloc[0, 0]
        peak_month = _query(conn, """
            SELECT d.month_name FROM fact_sales f
            JOIN dim_date d ON f.date_id = d.date_id
            GROUP BY d.month ORDER BY SUM(f.total_revenue) DESC LIMIT 1
        """).iloc[0, 0]
        top_product = _query(conn, """
            SELECT p.product_name FROM fact_sales f
            JOIN dim_product p ON f.product_id = p.product_id
            GROUP BY p.product_name ORDER BY SUM(f.total_revenue) DESC LIMIT 1
        """).iloc[0, 0]
    finally:
        conn.close()

    print("\n" + "=" * 50)
    print("KPI SUMMARY")
    print("=" * 50)
    print(f"  Total Revenue       : ${total_rev:,.2f}")
    print(f"  Avg Transaction     : ${avg_txn:,.2f}")
    print(f"  Top Country         : {top_country}")
    print(f"  Peak Month          : {peak_month}")
    print(f"  Top Product         : {top_product}")
    print("=" * 50)
