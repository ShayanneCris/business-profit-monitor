import os
import tempfile

os.environ["PROFIT_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

from fastapi.testclient import TestClient

from main import app, build_alerts, enrich, forecast_next_month

client = TestClient(app)


def test_enrich_calculates_profit_and_margin():
    record = enrich({"month": "2026-12", "revenue": 1000, "expenses": 700})
    assert record["profit"] == 300
    assert record["margin_percent"] == 30.0


def test_import_sample_and_summary():
    response = client.post("/api/import-sample")
    assert response.status_code == 200
    assert response.json()["imported_months"] == 8

    summary = client.get("/api/summary").json()
    assert summary["months_tracked"] == 8
    assert summary["total_revenue"] == 78040
    assert summary["total_profit"] == 78040 - 56500
    assert summary["best_month"] == "2026-09"


def test_alerts_detect_expense_spike_and_low_margin():
    months = client.get("/api/months").json()
    types = {alert["type"] for alert in build_alerts(months)}
    assert "expense_spike" in types  # November expenses jumped
    assert "low_margin" in types


def test_forecast_uses_trend():
    records = [enrich({"month": f"2026-0{i}", "revenue": 1000 + i * 100, "expenses": 500})
               for i in range(1, 5)]
    forecast = forecast_next_month(records)
    assert forecast["estimated_profit"] == 1000.0
    assert forecast["monthly_trend"] == 100.0


def test_add_month_rejects_bad_format():
    response = client.post("/api/months", json={
        "month": "December", "revenue": 1000, "expenses": 500,
    })
    assert response.status_code == 422


def test_dashboard_loads():
    response = client.get("/")
    assert response.status_code == 200
    assert "Business Profit Monitor" in response.text
