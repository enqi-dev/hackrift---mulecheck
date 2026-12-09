"""Shared UI helpers."""
import html

import streamlit as st

from api_client import mode

COLORS = {"RED": "#d93025", "AMBER": "#f9a825", "GREEN": "#1e8e3e"}
EMOJI = {"RED": "🔴", "AMBER": "🟠", "GREEN": "🟢"}
LABELS = {
    "RED": "RED: likely money mule or scam",
    "AMBER": "AMBER: could be real, check the terms first",
    "GREEN": "GREEN: looks normal",
}


def page_setup(title: str):
    st.set_page_config(page_title=f"MuleCheck | {title}", page_icon="🛡️", layout="wide")
    m = mode()
    if m == "mock":
        st.sidebar.warning("Demo mode: using a simple keyword checker. "
                           "Install backend/requirements.txt to use the real one.")
    elif m == "local":
        st.sidebar.success("Real checker on (trained on our dataset).")
    else:
        st.sidebar.success("Real checker on (API).")
    st.sidebar.caption("Scam help: call the Anti-Scam Helpline **1799**. Emergency: **999**.")


def badge(level: str, score: int | None = None):
    text = f"{EMOJI[level]} {LABELS[level]}" + (f"  ·  risk {score}/100" if score is not None else "")
    st.markdown(
        f"<div style='background:{COLORS[level]};color:white;padding:16px 20px;"
        f"border-radius:10px;font-size:1.25rem;font-weight:700'>{text}</div>",
        unsafe_allow_html=True,
    )


def highlight(text: str, reasons: list) -> str:
    """Return the message as HTML with the risky words marked."""
    out = html.escape(text)
    for r in reasons:
        ev = (r.get("evidence") or "").strip()
        if len(ev) < 3 or ev.startswith("model risk") or ev == "chat contact only":
            continue
        low = out.lower()
        i = low.find(html.escape(ev).lower())
        if i >= 0:
            j = i + len(html.escape(ev))
            out = out[:i] + f"<mark style='background:#ffd54f;color:black'>{out[i:j]}</mark>" + out[j:]
    return out.replace("\n", "<br>")


def render_result(res: dict, text: str = ""):
    badge(res["level"], res.get("score"))
    st.write("")
    if text and res["reasons"]:
        st.markdown(
            f"<div style='border:1px solid #555;border-radius:8px;padding:12px'>{highlight(text, res['reasons'])}</div>",
            unsafe_allow_html=True)
        st.caption("Yellow = the words that worried us.")
    left, right = st.columns(2)
    with left:
        st.subheader("Why")
        if res["reasons"]:
            for r in res["reasons"]:
                st.markdown(f"- **{r['label']}**  \n  matched: `{r['evidence']}`")
        else:
            st.write("No warning signs found.")
        if res.get("reports_total"):
            week = f", {res['reports_7d']} this week" if res.get("reports_7d") else ""
            st.error(f"👥 Reported by users {res['reports_total']} time(s){week} (or a reworded copy).")
        for h, n in (res.get("handle_reports") or {}).items():
            st.error(f"🚩 {h} was reported {n} time(s) by other users.")
        if res.get("seen_count"):
            st.warning(f"Similar to {res['seen_count']} known scam messages in our database.")
        if res.get("questions"):
            st.subheader("Ask the recruiter first")
            for q in res["questions"]:
                st.markdown(f"- {q}")
    with right:
        if res.get("timeline"):
            st.subheader("If you say yes, this is what happens")
            for i, t in enumerate(res["timeline"], 1):
                st.markdown(f"**{i}. {t['step']}**  \n{t['detail']}")
        if res.get("safe_reply"):
            st.subheader("Safe reply (copy and send)")
            st.code(res["safe_reply"], language=None)

    case = res.get("similar_real_case")
    if case:
        with st.expander("📰 A real case like this one"):
            st.write(case["text"])
            if case.get("source_url"):
                st.markdown(f"[Read the source]({case['source_url']})")
    if res["level"] == "RED":
        st.info("Already involved or sent details? See the **In too deep?** page. "
                "Report it on ScamShield or call the Anti-Scam Helpline 1799.")
