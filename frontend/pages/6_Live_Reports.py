"""Live dashboard of reports from Telegram and the web. Refreshes itself every few seconds."""
from datetime import datetime

import pandas as pd
import streamlit as st

from api_client import get_stats
from ui import page_setup

page_setup("Live Reports")
st.title("📡 Live Reports")
st.caption("Every message reported on Telegram or this website goes into one shared database. "
           "The next person who gets the same message, or a reworded copy, is warned.")

LABELS = {
    "receive and pass on money": "Receive and pass on money",
    "hand over bank account or card": "Hand over bank account / card",
    "give Singpass/OTP/NRIC": "Give Singpass / OTP / NRIC",
    "sell or register SIM cards": "Sell or register SIM cards",
    "collect or deliver cash or parcels": "Collect cash or parcels",
    "open accounts for someone": "Open accounts for someone",
}
LEVEL_EMOJI = {"RED": "🔴", "AMBER": "🟠", "GREEN": "🟢"}


def ago(iso: str) -> str:
    secs = (datetime.now(datetime.fromisoformat(iso).tzinfo) - datetime.fromisoformat(iso)).total_seconds()
    if secs < 60:
        return "just now"
    if secs < 3600:
        return f"{int(secs // 60)} min ago"
    if secs < 86400:
        return f"{int(secs // 3600)} h ago"
    return f"{int(secs // 86400)} d ago"


@st.fragment(run_every=5)
def live():
    try:
        s = get_stats()
    except Exception as e:
        st.error(f"Could not load reports: {e}")
        return
    if s is None:
        st.warning("Live reports need the real checker. Install backend/requirements.txt.")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("Reports in total", s["total"])
    c2.metric("Last 24 hours", s["last_24h"])
    c3.metric("Recruiter contacts flagged", len(s["top_handles"]))

    if not s["total"]:
        st.info("No reports yet. Forward a scam to the Telegram bot and tap **📣 Report it**, "
                "or use **Report this message** on the Check page. It will show up here within seconds.")
        return

    left, right = st.columns(2)
    with left:
        st.subheader("🚩 Most reported recruiters")
        if s["top_handles"]:
            st.dataframe(pd.DataFrame(s["top_handles"]).rename(columns={"handle": "Contact", "n": "Reports"}),
                         hide_index=True, use_container_width=True)
        else:
            st.caption("No handles or phone numbers found in reports yet.")
    with right:
        st.subheader("What they asked for")
        if s["behaviours"]:
            b = pd.DataFrame({"Behaviour": [LABELS.get(k, k) for k in s["behaviours"]],
                              "Reports": list(s["behaviours"].values())}).set_index("Behaviour")
            st.bar_chart(b, horizontal=True, color="#d93025")
        else:
            st.caption("No mule behaviours found in reports yet.")

    st.subheader("🕒 Latest reports")
    for r in s["recent"][:10]:
        icon = "📱" if r["channel"] == "telegram" else "🌐"
        head = f"{LEVEL_EMOJI.get(r['level'], '⚪')} {icon} {ago(r['created_at'])}"
        if r.get("handles"):
            head += f"  ·  {r['handles']}"
        with st.container(border=True):
            st.markdown(f"**{head}**")
            preview = r["text"][:280] + ("…" if len(r["text"]) > 280 else "")
            st.markdown(preview.replace("$", "\\$"))   # "$250-$400" would otherwise render as maths
    st.caption(f"Updated {datetime.now().strftime('%H:%M:%S')} · refreshes every 5 seconds")


live()
