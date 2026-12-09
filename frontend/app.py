"""MuleCheck website. Run from this folder:  streamlit run app.py

Youth use the Telegram bot; this site is the web checker, the SafeJobs feed
and the live view of what everyone has reported.
"""
import streamlit as st

pg = st.navigation([
    st.Page("views/check.py", title="Check a message", icon="🔍", default=True),
    st.Page("views/safejobs.py", title="SafeJobs", icon="✅"),
    st.Page("views/live_reports.py", title="Live Reports", icon="📡"),
    st.Page("views/results.py", title="Results", icon="📈"),
])
pg.run()
