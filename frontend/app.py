"""MuleCheck dashboard. Run from the repo root:

    python -m streamlit run frontend/app.py

One tab: live reports, senders to flag, and the numbers behind the checker.
The product itself is the Telegram bot, @MuleCheckBot.
"""
import streamlit as st

from bot_runner import start_bot_once

# Online only: also run @MuleCheckBot in this process (off unless MULECHECK_RUN_BOT=1).
start_bot_once()

pg = st.navigation([
    st.Page("views/dashboard.py", title="Dashboard", icon="📡", default=True),
])
pg.run()
