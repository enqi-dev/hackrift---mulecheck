"""MuleCheck dashboard: the one tab.

Top to bottom it answers the questions a visitor (or a judge) has:
  1. What is this?            -> one sentence + the 3-step flow + Telegram button
  2. What is going on now?    -> live numbers, senders to flag, what scams ask for
  3. What exactly was sent?   -> latest reports (same message reported twice = one card)
  4. Can I trust the checker? -> test results on real cases it never saw

Every report (Telegram or web) lands in the shared database. Senders are
identified by username: @handles read from the message, or the Telegram
username of whoever originally sent a forwarded message.
"""
import json
import os
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

from api_client import get_stats
from ui import DOT, card, link_button, md, msg, page_setup, table

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
METRICS = os.path.join(ROOT, "models", "metrics.json")
SHOWN = 5          # report cards shown before "show older"

page_setup("Dashboard")


def ago(iso: str) -> str:
    """'2026-12-09T14:19:36+00:00' -> '3 min ago'. Stored in UTC, so no timezone mix-ups."""
    try:
        t = datetime.fromisoformat(str(iso))
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        s = int((datetime.now(timezone.utc) - t).total_seconds())
    except ValueError:
        return str(iso)[:16]
    if s < 60:
        return "just now"
    for size, unit in ((86400, "day"), (3600, "hour"), (60, "min")):
        if s >= size:
            n = s // size
            return f"{n} {unit}{'s' if n > 1 and unit != 'min' else ''} ago"


def group_reports(recent: list) -> list:
    """Newest first; the same message reported again becomes one card with a count."""
    out, seen = [], {}
    for r in recent:                      # already newest first
        key = " ".join(r["text"].split()).lower()
        if key in seen:
            g = seen[key]
            g["times"] += 1
            g["handles"] |= set((r.get("handles") or "").split())
            continue
        g = dict(r, times=1, handles=set((r.get("handles") or "").split()))
        seen[key] = g
        out.append(g)
    return out


def report_card(r: dict):
    chips = [f"<span class='mc-dot'>{DOT.get(r['level'], '⬜')}</span><b>{r['level'] or '—'}</b>",
             f"<span class='mc-chip'>🕒 {ago(r['created_at'])}</span>",
             f"<span class='mc-chip'>via {r['channel']}</span>"]
    if r["times"] > 1:
        chips.append(f"<span class='mc-chip mc-hot'>📣 reported {r['times']}×</span>")
    chips += [f"<span class='mc-chip'>👤 {h}</span>" for h in sorted(r["handles"])]
    with card():
        st.markdown(" ".join(chips), unsafe_allow_html=True)
        text = r["text"].strip()
        st.markdown(md(text[:280] + ("…" if len(text) > 280 else "")))
        if r.get("behaviours"):
            st.caption("⚠️ Asks you to: " + " · ".join(x for x in r["behaviours"].split(",") if x))


# ---- 1. what is this --------------------------------------------------------
st.markdown("# 🛡️ MuleCheck: live scam reports")
st.markdown(
    "Scammers recruit Singapore youth as **money mules** through fake jobs and online "
    f"\"love\". Anyone can forward a suspicious message to **{msg.BOT_HANDLE}** on Telegram "
    "for an instant check. When they tap **Report it**, it shows up here, so everyone can "
    "see which senders and tricks are going around right now.")
st.markdown(
    "<div class='mc-flow'>"
    "<div class='mc-step'><div class='big'>📩</div><b>Forward</b><br>a job offer, DM or screenshot to the bot</div>"
    "<div class='mc-arrow'>→</div>"
    "<div class='mc-step'><div class='big'>🔎</div><b>Get a verdict</b><br>🔴 / 🟠 / 🟢, the red flags, and what happens if you say yes</div>"
    "<div class='mc-arrow'>→</div>"
    "<div class='mc-step'><div class='big'>📣</div><b>Report it</b><br>it lands here, and the next person gets a "
    "\"seen before\" warning</div>"
    "</div>", unsafe_allow_html=True)
c1, c2, _ = st.columns([1.2, 1, 1.3])
with c1:
    link_button(f"💬 Try it: open {msg.BOT_HANDLE}", msg.BOT_URL, type="primary")
with c2:
    link_button("🚔 Report to ScamShield", msg.SCAMSHIELD_URL)


# ---- 2 + 3. live -------------------------------------------------------------
@st.fragment(run_every=5)
def live():
    stats = get_stats()
    if stats is None:
        st.warning("The live numbers need the real checker running in this app "
                   "(pip install -r backend/requirements.txt).")
        return

    st.markdown("## 📡 Right now")
    st.caption("Updates every 5 seconds from the reports database the bot writes to.")
    m1, m2, m3 = st.columns(3)
    m1.metric("📣 Scams reported", stats["total"])
    m2.metric("🕒 In the last 24 hours", stats["last_24h"])
    m3.metric("🚩 Senders flagged", stats.get("senders_total", len(stats["top_handles"])),
              help="Different recruiter / love-scam usernames named in reports.")

    if not stats["total"]:
        st.info(f"Nothing reported yet. Forward a scam message to {msg.BOT_HANDLE} on "
                "Telegram and tap **Report it**. It appears here within 5 seconds.")
        return

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("### 🚩 Senders to flag")
        st.caption("Usernames from the reported messages, or whoever first sent a forwarded "
                   "one. Bot users who message them get warned.")
        if stats["top_handles"]:
            top = pd.DataFrame(stats["top_handles"])
            top["last_seen"] = top["last_seen"].map(ago) if "last_seen" in top else ""
            table(top[["handle", "n", "last_seen"]], column_config={
                "handle": st.column_config.TextColumn("Sender"),
                "n": st.column_config.ProgressColumn(
                    "Reports", format="%d", min_value=0, max_value=int(top["n"].max())),
                "last_seen": st.column_config.TextColumn("Last reported"),
            })
        else:
            st.info("No usernames in the reports yet.")
    with right:
        st.markdown("### 🎯 What they ask you to do")
        st.caption("The money-mule move behind each report. Any one of these is a crime "
                   "if you go along with it.")
        if stats["behaviours"]:
            beh = pd.DataFrame(list(stats["behaviours"].items()), columns=["what", "n"])
            beh["what"] = beh["what"].str[0].str.upper() + beh["what"].str[1:]
            table(beh, column_config={
                "what": st.column_config.TextColumn("They ask you to…"),
                "n": st.column_config.ProgressColumn(
                    "Reports", format="%d", min_value=0, max_value=int(beh["n"].max())),
            })
        else:
            st.info("The reports so far are love scams asking for your own money.")

    st.markdown("### 📥 Latest reports")
    st.caption("Newest first. The 👤 sender is who sent or posted the scam, never who reported it.")
    cards = group_reports(stats["recent"])
    for r in cards[:SHOWN]:
        report_card(r)
    if len(cards) > SHOWN:
        with st.expander(f"Show {len(cards) - SHOWN} older reports"):
            for r in cards[SHOWN:]:
                report_card(r)


live()


# ---- 4. can I trust it --------------------------------------------------------
st.markdown("## ✅ Can you trust the checker?")
try:
    with open(METRICS, encoding="utf-8") as f:
        b = json.load(f)["B_real_world"]
    o, src = b["overall"], b["by_source"]
    love = src.get("real_case/love_scam/RED", {})
    caught = o["tp"] + o["fn"]
    a1, a2, a3 = st.columns(3)
    a1.metric("🔴 Real scam cases caught", f"{o['tp']} / {caught}  ({o['tp'] / caught:.0%})",
              help="Singapore police and news cases. The checker never saw them while learning.")
    a2.metric("🟢 False alarms on real job ads", f"{o['fp']} / {o['fp'] + o['tn']}",
              help="Real job ads from Singapore Telegram channels and job boards.")
    if love:
        a3.metric("💔 Love scams caught", f"{love['correct']} / {love['n']}  ({love['accuracy']:.0%})",
                  help="The hardest kind: the ask comes after weeks of chatting.")
    st.caption(f"Tested on {o['n']} real messages kept out of training. It would rather miss "
               "a scam than call a real job a scam, so when in doubt it says 🟠 and tells you "
               "what to ask.")
except (OSError, KeyError, ValueError):
    st.caption("Test results not found (models/metrics.json).")
