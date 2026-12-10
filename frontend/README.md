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

For privacy the page never shows phone numbers: they appear as `[phone hidden]` in
report text and are left out of the sender list (the database keeps them for "seen before").

Reports arrive from the bot (and any web client) into the shared
`data/reports.db`; the dashboard refreshes every 5 seconds. Senders are
identified from @handles in the message or from the Telegram username of
whoever originally sent the forwarded message. User-facing wording shared
with the bot lives in `bot/messages.py`.

## Deploy online (Streamlit Community Cloud)

One deployment runs **both** the dashboard and @MuleCheckBot (the bot runs in a
background thread, `frontend/bot_runner.py`), so they share one reports database.

1. share.streamlit.io → sign in with GitHub → **Create app** → *Deploy a public app from GitHub*.
2. Repository `enqi-dev/hackrift---mulecheck`, branch `main`, main file path `frontend/app.py`.
3. **Advanced settings → Secrets**:
   ```toml
   TELEGRAM_BOT_TOKEN = "123456:ABC..."
   MULECHECK_RUN_BOT = "1"
   ```
4. Deploy. The first load takes about a minute (installing, then training the checker).

`frontend/requirements.txt` and `frontend/packages.txt` (Tesseract, for screenshots) are
installed automatically. **Stop any bot running on a laptop first**: Telegram allows only one
copy per token. Free apps sleep after a long time with no visitors, which also stops the bot;
opening the link wakes it. Reports saved online reset when the app restarts.
