"""Business Profit Monitor.

Importa vendas e despesas mensais de um CSV, calcula lucro e margem,
estima o próximo mês e gera alertas automáticos para o dono do negócio.
Os nomes das rotas e campos ficam em inglês (clientes de fora);
os comentários ficam em português para estudo.
"""

import csv
import os
import sqlite3
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).parent
DB_PATH = Path(os.environ.get("PROFIT_DB_PATH", BASE_DIR / "profit.db"))
SAMPLE_CSV = BASE_DIR / "sample_data.csv"

# Limites dos alertas — personalize aqui e veja o painel mudar.
LOW_MARGIN_PERCENT = 15.0        # margem abaixo disso gera alerta
PROFIT_DROP_PERCENT = 20.0       # queda de lucro acima disso gera alerta
EXPENSE_SPIKE_PERCENT = 30.0     # aumento de despesas acima disso gera alerta

app = FastAPI(title="Business Profit Monitor")


class MonthRecord(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$", examples=["2026-12"])
    revenue: float = Field(ge=0)
    expenses: float = Field(ge=0)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS monthly_records (
                month TEXT PRIMARY KEY,
                revenue REAL NOT NULL,
                expenses REAL NOT NULL
            )
            """
        )


def save_record(record: MonthRecord) -> None:
    init_db()
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO monthly_records (month, revenue, expenses) VALUES (?, ?, ?) "
            "ON CONFLICT(month) DO UPDATE SET revenue=excluded.revenue, "
            "expenses=excluded.expenses",
            (record.month, record.revenue, record.expenses),
        )


def load_records() -> list[dict]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT month, revenue, expenses FROM monthly_records ORDER BY month"
        ).fetchall()
    return [enrich(dict(row)) for row in rows]


def enrich(record: dict) -> dict:
    """Adiciona lucro e margem a um registro mensal."""
    profit = round(record["revenue"] - record["expenses"], 2)
    margin = round(profit / record["revenue"] * 100, 2) if record["revenue"] else 0.0
    return {**record, "profit": profit, "margin_percent": margin}


def forecast_next_month(records: list[dict]) -> dict:
    """Estima o lucro do próximo mês por regressão linear simples.

    É uma estimativa pela tendência dos meses anteriores, não uma promessa.
    """
    if len(records) < 2:
        return {"estimated_profit": None, "basis": "not enough months yet"}
    profits = [r["profit"] for r in records]
    n = len(profits)
    xs = list(range(n))
    mean_x = sum(xs) / n
    mean_y = sum(profits) / n
    denominator = sum((x - mean_x) ** 2 for x in xs)
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, profits)) / denominator
    estimate = mean_y + slope * (n - mean_x)
    return {
        "estimated_profit": round(estimate, 2),
        "monthly_trend": round(slope, 2),
        "basis": f"linear trend of the last {n} months (estimate, not a guarantee)",
    }


def build_alerts(records: list[dict]) -> list[dict]:
    alerts = []
    for previous, current in zip(records, records[1:]):
        if current["margin_percent"] < LOW_MARGIN_PERCENT:
            alerts.append({
                "month": current["month"],
                "type": "low_margin",
                "message": f"Margin fell to {current['margin_percent']}% in {current['month']}.",
            })
        if previous["profit"] > 0:
            drop = (previous["profit"] - current["profit"]) / previous["profit"] * 100
            if drop > PROFIT_DROP_PERCENT:
                alerts.append({
                    "month": current["month"],
                    "type": "profit_drop",
                    "message": f"Profit dropped {round(drop, 1)}% in {current['month']}.",
                })
        if previous["expenses"] > 0:
            spike = (current["expenses"] - previous["expenses"]) / previous["expenses"] * 100
            if spike > EXPENSE_SPIKE_PERCENT:
                alerts.append({
                    "month": current["month"],
                    "type": "expense_spike",
                    "message": f"Expenses jumped {round(spike, 1)}% in {current['month']}.",
                })
    return alerts


@app.get("/api/months")
def list_months():
    return load_records()


@app.post("/api/months", status_code=201)
def add_month(record: MonthRecord):
    save_record(record)
    return enrich(record.model_dump())


@app.post("/api/import-sample")
def import_sample():
    """Importa o sample_data.csv (troque pelos dados reais do cliente)."""
    if not SAMPLE_CSV.exists():
        raise HTTPException(status_code=404, detail="sample_data.csv not found")
    imported = 0
    with SAMPLE_CSV.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            save_record(MonthRecord(
                month=row["month"],
                revenue=float(row["revenue"]),
                expenses=float(row["expenses"]),
            ))
            imported += 1
    return {"imported_months": imported}


@app.get("/api/summary")
def summary():
    records = load_records()
    total_revenue = round(sum(r["revenue"] for r in records), 2)
    total_expenses = round(sum(r["expenses"] for r in records), 2)
    total_profit = round(total_revenue - total_expenses, 2)
    return {
        "months_tracked": len(records),
        "total_revenue": total_revenue,
        "total_expenses": total_expenses,
        "total_profit": total_profit,
        "overall_margin_percent": round(total_profit / total_revenue * 100, 2)
        if total_revenue else 0.0,
        "best_month": max(records, key=lambda r: r["profit"])["month"] if records else None,
        "forecast": forecast_next_month(records),
        "alerts": build_alerts(records),
    }


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return (BASE_DIR / "dashboard.html").read_text(encoding="utf-8")
