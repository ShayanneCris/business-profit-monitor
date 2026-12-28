# Business Profit Monitor

A small back-end + dashboard that helps a small business owner see whether
the business is actually making money — before the problem grows.

Import monthly revenue and expenses from a CSV and get:

- **Profit and margin per month**, stored in SQLite
- **A visual dashboard** with totals, a profit chart and the best month
- **Automatic alerts** when margin gets low, profit drops sharply or
  expenses spike
- **A next-month profit estimate** from the recent trend (clearly labelled
  as an estimate, not a guarantee)
- **A REST API** (FastAPI) to add months and read summaries programmatically

## Run it

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Open http://127.0.0.1:8000 and click **Import sample data**, or use the API:

- `POST /api/import-sample` — import `sample_data.csv`
- `POST /api/months` — add one month: `{"month": "2026-12", "revenue": 12100, "expenses": 9800}`
- `GET /api/months` — every month with profit and margin
- `GET /api/summary` — totals, best month, forecast and alerts

## Tests

```bash
python -m pytest
```

6 tests cover profit/margin math, CSV import, alert rules, the forecast,
input validation and the dashboard.

## Tech

Python · FastAPI · SQLite · HTML/CSS/JavaScript · pytest

Built as a portfolio project focused on back-end development and business
automation: turning a spreadsheet a client already has into a monitored
dashboard with alerts.
