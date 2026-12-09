import streamlit as st

from ui import page_setup

page_setup("Home")

st.title("🛡️ MuleCheck")
st.markdown(
    "#### Youth don't want to check jobs. They want to find jobs.\n"
    "MuleCheck gives you part-time jobs with the money-mule ads already removed, "
    "and checks messages from recruiters or people you met online."
)

c1, c2, c3, c4, c5 = st.columns(5)
c1.page_link("pages/1_Check_an_Ad.py", label="Check a message", icon="🔍")
c2.page_link("pages/2_SafeJobs.py", label="SafeJobs feed", icon="✅")
c3.page_link("pages/3_Recruiter_Simulator.py", label="Recruiter Simulator", icon="🎭")
c4.page_link("pages/4_Results.py", label="Results", icon="📈")
c5.page_link("pages/6_Live_Reports.py", label="Live Reports", icon="📡")

st.divider()
st.markdown(
    "**RED** = mule or scam, blocked  ·  **AMBER** = check the terms first  ·  **GREEN** = looks normal\n\n"
    "Being a money mule is a criminal offence in Singapore, even if you did not know."
)
