"""MuleCheck website. Run from this folder:  streamlit run app.py

Three pages only. Youth use the Telegram bot; this site is the web checker
plus the live view of what everyone has reported.
"""
import streamlit as st

pg = st.navigation([
    st.Page("pages/check.py", title="Check a message", icon="🔍", default=True),
    st.Page("pages/live_reports.py", title="Live Reports", icon="📡"),
    st.Page("pages/results.py", title="Results", icon="📈"),
])
pg.run()
