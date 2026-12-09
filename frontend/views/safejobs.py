"""SafeJobs: real Telegram part-time ads, with mule ads filtered out.

The feed itself lives in backend/safejobs.py, so the Telegram bot's /jobs shows the same jobs.
If users report a recruiter's handle, that recruiter's ads are blocked here straight away.
"""
import streamlit as st

from api_client import get_safejobs
from ui import COLORS, EMOJI, TELEGRAM_URL, page_setup

page_setup("SafeJobs")
st.title("✅ SafeJobs")
st.caption("Real part-time ads collected from public SG Telegram job channels. "
           f"Every ad is checked first. Mule ads are hidden. Also on Telegram: send /jobs to "
           f"[MuleCheck]({TELEGRAM_URL}).")

with st.spinner("Checking every ad..."):
    feed = get_safejobs()
if feed is None:
    st.warning("SafeJobs needs the real checker running in this app (install backend/requirements.txt).")
    st.stop()

counts = feed.counts()
c1, c2, c3 = st.columns(3)
c1.metric("🟢 Looks normal", counts["GREEN"])
c2.metric("🟠 Check first", counts["AMBER"])
c3.metric("🔴 Blocked", counts["RED"],
          help="Mule ads, plus ads from recruiters that MuleCheck users have reported.")
if counts["blocked_by_reports"]:
    st.info(f"🚩 {counts['blocked_by_reports']} ad(s) blocked because users reported the recruiter.")

f1, f2 = st.columns([1, 2])
show = f1.multiselect("Show", ["GREEN", "AMBER", "RED"], default=["GREEN", "AMBER"])
search = f2.text_input("Search jobs", placeholder="e.g. event, retail, tuition")

view = feed.jobs(tuple(show), search)
PAGE = 20
st.write(f"{len(view)} ads")
for _, ad in view.head(st.session_state.get("jobs_shown", PAGE)).iterrows():
    with st.container(border=True):
        st.markdown(
            f"<span style='color:{COLORS[ad['level']]};font-weight:700'>{EMOJI[ad['level']]} {ad['level']}</span>"
            f" &nbsp; <small>{ad['channel']}</small>", unsafe_allow_html=True)
        text = ad["text"][:600] + ("..." if len(ad["text"]) > 600 else "")
        st.markdown(text.replace("$", "\\$"))
        if ad["level"] == "AMBER":
            with st.expander("Why check first, and what to ask"):
                for r in ad["reasons"]:
                    st.markdown(f"- {r['label']} (`{r['evidence']}`)")
                for q in ad["questions"]:
                    st.markdown(f"- ❓ {q}")
        if ad["level"] == "RED":
            if ad["reported"]:
                st.error("Blocked: users reported this recruiter (" + ", ".join(ad["reported"]) + ")")
            else:
                st.error("Blocked: " + "; ".join(r["label"] for r in ad["reasons"][:2]))
if len(view) > st.session_state.get("jobs_shown", PAGE):
    if st.button("Show more"):
        st.session_state.jobs_shown = st.session_state.get("jobs_shown", PAGE) + PAGE
        st.rerun()

st.caption("Phone numbers in the ads were replaced with [PHONE] for privacy.")
