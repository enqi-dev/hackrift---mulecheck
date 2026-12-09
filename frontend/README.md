# MuleCheck frontend (Streamlit)

```
cd frontend
pip install -r requirements.txt
streamlit run app.py
```

Runs on a **mock checker** by default. To use the real backend:

```
MULECHECK_API_URL=http://localhost:8000 streamlit run app.py
```

The backend must implement `POST /check`; the JSON contract is documented at the top of `api_client.py`.

Pages (set in `app.py`): **Check a message** (landing page, text or screenshot), **SafeJobs**, **Live Reports**, **Results**.
SafeJobs uses `backend/safejobs.py`, the same feed as the bot's `/jobs`.
Youth-facing extras (recruiter practice, "already said yes?") live in the Telegram bot as `/practice` and `/help`.
The Telegram link defaults to https://t.me/MuleCheckBot; override it with `MULECHECK_BOT_URL`.
