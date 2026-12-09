"""MuleCheck dashboard. Run from the repo root:

    python -m streamlit run frontend/app.py

One tab: live reports, senders to flag, and the numbers behind the checker.
The product itself is the Telegram bot, @MuleCheckBot.
"""
import streamlit as st

pg = st.navigation([
    st.Page("views/dashboard.py", title="Dashboard", icon="📡", default=True),
])
pg.run()
