"""Run the Telegram bot inside the dashboard process (for the deployed link).

Online (Streamlit Community Cloud) there is only one process, so the bot runs in a
background thread next to the dashboard. They share one checker and one reports
database, so a report made in Telegram appears on the dashboard within 5 seconds.

Off by default. It only starts when both are set (Streamlit secrets or env vars):
    TELEGRAM_BOT_TOKEN = "123456:ABC..."
    MULECHECK_RUN_BOT  = "1"
On a laptop you normally run `python bot/telegram_bot.py` instead. Never run both:
Telegram allows only one copy of a bot per token.
"""
import asyncio
import logging
import os
import sys
import threading

import streamlit as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

log = logging.getLogger("mulecheck.bot_runner")


def _setting(name: str) -> str:
    val = os.getenv(name, "")
    if not val:
        try:
            val = str(st.secrets.get(name, ""))
        except Exception:          # no secrets file on a laptop
            val = ""
    return val.strip()


@st.cache_resource(show_spinner=False)
def start_bot_once():
    """Start the bot in a background thread, once per server. Returns a status string."""
    if _setting("MULECHECK_RUN_BOT") != "1":
        return "off"
    token = _setting("TELEGRAM_BOT_TOKEN")
    if not token or token.startswith("PASTE"):
        return "no token"

    try:                           # a bot problem must never take the dashboard down
        from telegram import Update
        import bot.telegram_bot as tb
        from api_client import get_service
        from backend.safejobs import SafeJobsFeed

        svc = get_service()        # the same checker the dashboard uses
        if svc is None:
            return "checker failed to load"
        tb.service = svc
        tb.feed = SafeJobsFeed(svc)
    except Exception as e:
        print(f"MuleCheck bot not started: {e!r}", flush=True)
        return f"error: {e!r}"

    def run():
        asyncio.set_event_loop(asyncio.new_event_loop())
        try:
            app = tb.build_app(token)
            print("MuleCheck bot is running inside the dashboard.", flush=True)
            # stop_signals=None: signal handlers only work in the main thread
            app.run_polling(allowed_updates=Update.ALL_TYPES, stop_signals=None, close_loop=False)
        except Exception as e:     # show it in the cloud logs instead of dying silently
            print(f"MuleCheck bot stopped: {e!r}", flush=True)

    threading.Thread(target=run, name="mulecheck-bot", daemon=True).start()
    return "running"
