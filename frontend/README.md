# MuleCheck dashboard (Streamlit)

One tab, top to bottom:

1. **What is this**: one sentence, the forward → verdict → report flow, and
   buttons to open **@MuleCheckBot** (the product) and ScamShield.
2. **Right now**: live counts, the **senders to flag** (usernames, how often,
   when last reported) and what the scams ask you to do.
3. **Latest reports**: newest first; the same message reported again is one
   card marked "reported N×".
4. **Can you trust the checker?**: results on real cases kept out of training
   (`models/metrics.json`).

Works on Streamlit 1.36+ (old installs such as Anaconda's 1.39 included).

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
