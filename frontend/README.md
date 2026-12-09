# MuleCheck dashboard (Streamlit)

One tab: live reports of scams users reported, the recruiter / love-scam
**senders to flag** (usernames), what the scams ask for, and the checker's
headline numbers. The product itself is the Telegram bot, **@MuleCheckBot**.

Run from the **repo root** (the dark theme in `.streamlit/config.toml` is
picked up there):

```
python -m streamlit run frontend/app.py
```

Reports arrive from the bot (and any web client) into the shared
`data/reports.db`; the dashboard refreshes every 5 seconds. Senders are
identified from @handles in the message or from the Telegram username of
whoever originally sent the forwarded message. User-facing wording shared
with the bot lives in `bot/messages.py`.
