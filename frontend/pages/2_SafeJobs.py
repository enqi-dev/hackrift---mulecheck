import streamlit as st

from api_client import check_ad
from ui import COLORS, page_setup

page_setup("SafeJobs")
st.title("✅ SafeJobs")
st.caption("Sample ads for layout. Replace SAMPLE_ADS with the Patrol agent output (e.g. raw_ads.csv).")

SAMPLE_ADS = [
    {"channel": "SgPartTimeAgency", "text": "Event crew $14/hour, Sat-Sun, Suntec. Interview at 1 Raffles Blvd, ABC Events Pte Ltd."},
    {"channel": "sgparttimers", "text": "Retail assistant $13/hour at Jurong Point. Apply with resume to hr@retailco.sg"},
    {"channel": "sgparttimers", "text": "Admin assistant $18/hour, flexible. Contact @jobs_sg to apply."},
    {"channel": "unknown", "text": "Easy $600/week! Receive money in your bank account then transfer. DM @fastcash now"},
]

show = st.multiselect("Show", ["GREEN", "AMBER", "RED"], default=["GREEN", "AMBER"])
blocked = 0
for ad in SAMPLE_ADS:
    res = check_ad(ad["text"])
    if res["level"] == "RED":
        blocked += 1
    if res["level"] not in show:
        continue
    with st.container(border=True):
        st.markdown(
            f"<span style='color:{COLORS[res['level']]};font-weight:700'>● {res['level']}</span> "
            f"&nbsp; <small>t.me/{ad['channel']}</small>", unsafe_allow_html=True)
        st.write(ad["text"])
        if res["level"] == "AMBER":
            with st.expander("Questions to ask before applying"):
                for q in res["questions"]:
                    st.markdown(f"- {q}")
        if res["level"] == "RED":
            st.error("Blocked and reported to ScamShield.")

st.sidebar.metric("Ads blocked this session", blocked)
