"""MuleCheck dashboard: the one tab. Live reports + who to flag.

Every report (Telegram or web) lands in the shared database. Recruiters and
love-scam senders are identified by username: @handles read from the message,
or the Telegram username of whoever originally sent a forwarded message.
"""
import json
import os

import pandas as pd
import streamlit as st

from api_client import get_stats
from ui import DOT, card, md, page_setup

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
METRICS = os.path.join(ROOT, "models", "metrics.json")

page_setup("Dashboard")


@st.fragment(run_every=5)
def live():
    stats = get_stats()
    if stats is None:
        st.warning("The dashboard needs the real checker running in this app "
                   "(install backend/requirements.txt).")
        return

    recent = stats["recent"]

    # ---- headline numbers -------------------------------------------------
    with open(METRICS, encoding="utf-8") as f:
        m = json.load(f)
    b = m["B_real_world"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("📣 Scams reported", stats["total"])
    c2.metric("🕒 Last 24 hours", stats["last_24h"])
    c3.metric("🚩 Senders to flag", len(stats["top_handles"]),
              help="Distinct recruiter / love-scam usernames reported by users.")
    c4.metric("🔴 Real cases caught",
              f"{b['overall']['tp']}/{b['overall']['tp'] + b['overall']['fn']}",
              help="Real Singapore police and news cases the checker flagged RED "
                   "(models/metrics.json).")

    # ---- who to flag ------------------------------------------------------
    st.markdown("## 🚩 Senders to flag")
    st.caption("Usernames taken from the reported messages, or from whoever originally "
               "sent the forwarded message on Telegram. Report these handles to ScamShield "
               "or the platform.")
    if stats["top_handles"]:
        top = pd.DataFrame(stats["top_handles"]).rename(
            columns={"handle": "Sender", "n": "Reports"})
        st.dataframe(top.set_index("Sender"), width=420, hide_index=True)
        st.bar_chart(top.set_index("Sender")["Reports"], horizontal=True)
    else:
        st.info("No sender reported yet. On Telegram, forward a scam message to "
                "@MuleCheckBot and tap **Report it** — the sender's username appears "
                "here within 5 seconds.")

    # ---- what the scams ask for ------------------------------------------
    if stats["behaviours"]:
        st.markdown("## 🎯 What the reported scams ask for")
        beh = pd.Series(stats["behaviours"]).sort_values(ascending=True)
        st.bar_chart(beh, horizontal=True)
        st.caption("The mule behaviour behind every report (labels in SCHEMA.md).")

    # ---- recent reports ---------------------------------------------------
    st.markdown("## 📥 Recent reports")
    st.caption("Newest at the bottom. The sender is who sent or posted the scam, "
               "not who reported it.")
    if not recent:
        st.info("Nothing reported yet. Forward a message to @MuleCheckBot on Telegram "
                "and tap Report it.")
    for r in reversed(recent):
        handles = (r.get("handles") or "").split()
        chips = "".join(f"<span class='mc-chip'>👤 {md(h)}</span>" for h in handles)
        with card():
            st.markdown(
                f"<span class='mc-dot'>{DOT.get(r['level'], '⬜')}</span>"
                f"<b>{r['level'] or '—'}</b>"
                f"<span class='mc-chip'>📣 {r['channel']}</span>"
                f"<span class='mc-chip'>{str(r['created_at'])[:16].replace('T', ' ')}</span>"
                + chips,
                unsafe_allow_html=True)
            st.markdown(md(r["text"][:250] + ("…" if len(r["text"]) > 250 else "")))
            if r.get("behaviours"):
                st.caption("Asks for: " + "; ".join(
                    x for x in r["behaviours"].split(",") if x))


live()
