# MuleCheck backend (real checker)

This replaces the **mock** checker in `frontend/api_client.py` with the real one.

## How it decides
1. **Rules** find the 6 mule behaviours and quote the exact words (e.g. *"transfer it to my boss"*).
2. **ML model** (TF-IDF + logistic regression, trained on `data/final/mulecheck_data.csv` plus the 1,605 synthetic rows in `data/ml/mulecheck_ml_ready_v3.csv` (v2 + benign and mule chat)) gives a risk score and catches new wording.
3. **Look-alikes** count similar RED examples (`seen_count`) and find the closest real police/news case.

| Result | When |
|---|---|
| 🔴 RED | A mule behaviour is found, a love interest asks you to send money, or the model is very sure |
| 🟠 AMBER | Warning signs only (pressure, very high pay, chat contact only) |
| 🟢 GREEN | Nothing found |

## Run it (2 terminals)

**Terminal 1: backend** (from the repo root)
```
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000
```
Check it at http://localhost:8000/docs

**Terminal 2: dashboard** (from the repo root)
Windows (Command Prompt):
```
set MULECHECK_API_URL=http://localhost:8000
python -m streamlit run frontend/app.py
```
Mac / Linux:
```
export MULECHECK_API_URL=http://localhost:8000
python -m streamlit run frontend/app.py
```

You don't need the API for the demo: without `MULECHECK_API_URL` the dashboard loads the checker itself.

## Extra fields
Besides the agreed `/check` contract, the backend also returns `behaviours`, `model_probability` and `similar_real_case`. The frontend can ignore them, or show the real case as proof.

## Reports and screenshots
- `POST /report` `{"text": ..., "handle": optional}` adds a user report to `data/reports.db`.
- `/check` also returns `reports_total`, `reports_7d`, `handles` and `handle_reports` from that database
  (matched by character n-grams, so reworded copies still count).
- `GET /stats` gives the numbers for the live dashboard (counts, reported senders, latest reports).
- `backend/ocr.py` reads screenshots (needs Tesseract: `brew install tesseract`). Switched off in the bot for now; set `MULECHECK_SCREENSHOTS=1` to turn it on.
- The Telegram bot (`bot/telegram_bot.py`) uses the same `backend/service.py`, so it shares all of this.
