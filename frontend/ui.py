"""Shared UI helpers."""
import streamlit as st

from api_client import using_mock

COLORS = {"RED": "#d93025", "AMBER": "#f9a825", "GREEN": "#1e8e3e"}
LABELS = {
    "RED": "RED: likely mule or scam recruitment",
    "AMBER": "AMBER: possibly legit, check the terms",
    "GREEN": "GREEN: looks normal",
}


def page_setup(title: str):
    st.set_page_config(page_title=f"MuleCheck | {title}", page_icon="🛡️", layout="wide")
    if using_mock():
        st.sidebar.warning("Demo mode: using a mock checker. Set MULECHECK_API_URL to use the real API.")


def badge(level: str, score: int | None = None):
    text = LABELS[level] + (f"  ·  score {score}" if score is not None else "")
    st.markdown(
        f"<div style='background:{COLORS[level]};color:white;padding:16px 20px;"
        f"border-radius:10px;font-size:1.25rem;font-weight:700'>{text}</div>",
        unsafe_allow_html=True,
    )


def render_result(res: dict):
    badge(res["level"], res.get("score"))
    st.write("")
    left, right = st.columns(2)
    with left:
        st.subheader("Why")
        if res["reasons"]:
            for r in res["reasons"]:
                st.markdown(f"- **{r['label']}**  \n  matched: `{r['evidence']}`")
        else:
            st.write("No warning signs found.")
        if res.get("seen_count"):
            st.error(f"Seen before: this ad (or one very similar) was reported {res['seen_count']} times this week.")
        if res.get("questions"):
            st.subheader("Questions to ask the recruiter")
            for q in res["questions"]:
                st.markdown(f"- {q}")
    with right:
        if res.get("timeline"):
            st.subheader("What happens to you")
            for i, t in enumerate(res["timeline"], 1):
                st.markdown(f"**{i}. {t['step']}**  \n{t['detail']}")
        if res.get("safe_reply"):
            st.subheader("Safe exit: reply to back out")
            st.code(res["safe_reply"], language=None)
    if res["level"] == "RED":
        st.info("Already involved or sent details? See the **In too deep?** page. "
                "You can report this to ScamShield or call the Anti-Scam Helpline 1799.")
