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

from ui import badge, esc, icon, link_button, msg, page_setup, section, table
from backend.reports import PHONE_RE   # ui.py puts the repo root on the path

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
METRICS = os.path.join(ROOT, "models", "metrics.json")
SHOWN = 5          # report cards shown before "show older"

page_setup("Dashboard")


def html(s: str):
    """Raw HTML on one line, so markdown never reads indents as code or $ as maths."""
    st.markdown(" ".join(s.split()).replace("$", "&#36;"), unsafe_allow_html=True)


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


# Privacy: the database keeps full reports (so "seen before" can match repeat scams),
# but this public page never shows phone numbers, in the text or as a "sender".
def is_phone(handle: str) -> bool:
    return handle.startswith("+65")


def hide_phones(text: str) -> str:
    return PHONE_RE.sub("[phone hidden]", text)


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


def stat(icon_name: str, label: str, value, foot: str = "", bar: float = None,
         colour: str = "#2AABEE") -> str:
    bar_html = (f"<div class='mc-bar'><i style='width:{bar:.0%};background:{colour}'></i></div>"
                if bar is not None else "")
    foot_html = f"<div class='f'>{foot}</div>" if foot else ""
    return (f"<div class='mc-stat'><div class='l'>{icon(icon_name, 15)}{label}</div>"
            f"<div class='v'>{value}</div>{bar_html}{foot_html}</div>")


def report_card(r: dict) -> str:
    level = r["level"] or ""
    meta = [badge(level),
            f"<span class='m'>{icon('clock', 13)}{ago(r['created_at'])}</span>",
            f"<span class='m'>{icon('send', 13)}via {esc(str(r['channel']).capitalize())}</span>"]
    if r["times"] > 1:
        meta.append(f"<span class='m hot'>{icon('repeat', 13)}Reported {r['times']} times</span>")
    text = hide_phones(r["text"].strip())
    text = text[:280] + ("…" if len(text) > 280 else "")
    names = sorted(h for h in r["handles"] if not is_phone(h))
    if names:
        sender = ("<div class='mc-sender'>" + icon("user", 14) + "<span>Reported sender</span>"
                  + "".join(f"<b>{esc(h)}</b>" for h in names) + "</div>")
    elif r["handles"]:
        sender = ("<div class='mc-sender none'>" + icon("user", 14)
                  + "<span>Sender's phone number hidden for privacy</span></div>")
    else:
        sender = ("<div class='mc-sender none'>" + icon("user", 14)
                  + "<span>No username: this message was pasted, not forwarded</span></div>")
    tags = [f"<span class='mc-tag ask'>{icon('alert', 12)}{esc(x[0].upper() + x[1:])}</span>"
             for x in (r.get("behaviours") or "").split(",") if x]
    return (f"<div class='mc-rep {level.lower()}'><div class='mc-rep-top'>{''.join(meta)}</div>{sender}"
            f"<div class='mc-rep-body'>{esc(text).replace(chr(10), '<br>')}</div>"
            f"<div class='mc-rep-foot'>{''.join(tags)}</div></div>")


# ---- 1. what is this --------------------------------------------------------
html(f"""
<div class='mc-brand'><div class='mc-logo'>{icon('shield', 20)}</div><b>MuleCheck</b>
  <span class='mc-live'><i></i>Live</span></div>
<div class='mc-h1'>Stop money mule scams <span>before</span> they start.</div>
<div class='mc-lead'>Scammers recruit Singapore youth as money mules through fake jobs and online
"love". Anyone can forward a suspicious message to <b>{msg.BOT_HANDLE}</b> on Telegram for an
instant check. Every report shows up here, so everyone can see which senders and tricks are going
around right now.</div>
<div class='mc-steps'>
  <div class='mc-stepc'><div class='n'>{icon('send', 20)}<small>01</small></div>
    <b>Forward it</b><p>Send the job offer, DM or a screenshot to the bot.</p></div>
  <div class='mc-stepc'><div class='n'>{icon('search', 20)}<small>02</small></div>
    <b>Get a verdict</b><p>High risk, check first or looks normal, with the red flags and what
    happens if you say yes.</p></div>
  <div class='mc-stepc'><div class='n'>{icon('megaphone', 20)}<small>03</small></div>
    <b>Report it</b><p>It lands here, and the next person who gets it is warned it was seen
    before.</p></div>
</div>
""")
c1, c2, _ = st.columns([1.1, 1, 1.4])
with c1:
    link_button(f"Try {msg.BOT_HANDLE}", msg.BOT_URL, type="primary", icon=":material/send:")
with c2:
    link_button("Report to ScamShield", msg.SCAMSHIELD_URL, icon=":material/local_police:")


# ---- 2 + 3. live -------------------------------------------------------------
@st.fragment(run_every=5)
def live():
    from api_client import get_stats
    stats = get_stats()
    html(section("activity", "Right now", "Updates every 5 seconds from the reports the bot collects."))
    if stats is None:
        st.warning("The live numbers need the real checker running in this app "
                   "(pip install -r backend/requirements.txt).")
        return

    senders = stats.get("senders_total", len(stats["top_handles"]))
    html("<div class='mc-stats'>"
         + stat("megaphone", "Scams reported", stats["total"])
         + stat("clock", "In the last 24 hours", stats["last_24h"])
         + stat("flag", "Senders flagged", senders)
         + "</div>")

    if not stats["total"]:
        html(f"<div class='mc-empty' style='margin-top:12px'>No reports yet. Forward a scam "
             f"message to <b>{msg.BOT_HANDLE}</b> and tap <b>Report it</b>. It appears here "
             f"within 5 seconds.</div>")
        return

    left, right = st.columns(2, gap="large")
    with left:
        html(section("flag", "Reported sender usernames",
                     "Recruiters and love-scam senders named in reports. Anyone who checks a "
                     "message from them is warned. Phone numbers are counted but never shown."))
        named = [h for h in stats["top_handles"] if not is_phone(h["handle"])]
        if named:
            top = pd.DataFrame(named)
            top["last_seen"] = top["last_seen"].map(ago) if "last_seen" in top else ""
            table(top[["handle", "n", "last_seen"]], column_config={
                "handle": st.column_config.TextColumn("Sender"),
                "n": st.column_config.ProgressColumn(
                    "Reports", format="%d", min_value=0, max_value=int(top["n"].max())),
                "last_seen": st.column_config.TextColumn("Last reported"),
            })
        else:
            html("<div class='mc-empty'>No usernames in the reports yet.</div>")
    with right:
        html(section("alert", "What they ask you to do",
                     "Going along with any of these makes you a money mule, which is a crime."))
        if stats["behaviours"]:
            beh = pd.DataFrame(list(stats["behaviours"].items()), columns=["what", "n"])
            beh["what"] = beh["what"].str[0].str.upper() + beh["what"].str[1:]
            table(beh, column_config={
                "what": st.column_config.TextColumn("They ask you to"),
                "n": st.column_config.ProgressColumn(
                    "Reports", format="%d", min_value=0, max_value=int(beh["n"].max())),
            })
        else:
            html("<div class='mc-empty'>The reports so far are love scams asking for your own "
                 "money.</div>")

    html(section("inbox", "Latest reports",
                 "Newest first. The sender is whoever sent or posted the scam, never the person "
                 "who reported it."))
    cards = group_reports(stats["recent"])
    html("".join(report_card(r) for r in cards[:SHOWN]))
    if len(cards) > SHOWN:
        with st.expander(f"Show {len(cards) - SHOWN} older reports"):
            html("".join(report_card(r) for r in cards[SHOWN:]))


live()


# ---- 4. can I trust it --------------------------------------------------------
html(section("check", "Can you trust the checker?",
             "Tested on real messages it never saw while learning. It would rather say "
             "<b>check first</b> than call a real job a scam."))
try:
    with open(METRICS, encoding="utf-8") as f:
        b = json.load(f)["B_real_world"]
    o, src = b["overall"], b["by_source"]
    love = src.get("real_case/love_scam/RED")
    caught, ads = o["tp"] + o["fn"], o["fp"] + o["tn"]
    cards = [stat("shield", "Real scam cases caught", f"{o['tp']}<small>/ {caught}</small>",
                  "Singapore police and news cases", o["tp"] / caught, "#2AABEE"),
             stat("check", "False alarms on real jobs", f"{o['fp']}<small>/ {ads}</small>",
                  "Real ads from SG Telegram channels and job boards", o["fp"] / ads, "#22c55e")]
    if love:
        cards.append(stat("alert", "Love scams caught",
                          f"{love['correct']}<small>/ {love['n']}</small>",
                          "The hardest kind: the ask comes after weeks of chatting",
                          love["accuracy"], "#f5a623"))
    html("<div class='mc-stats'>" + "".join(cards) + "</div>")
except (OSError, KeyError, ValueError, ZeroDivisionError):
    st.caption("Test results not found (models/metrics.json).")

html(f"<div class='mc-foot'>Need help now? Anti-Scam Helpline <b>{msg.HELPLINE}</b> · "
     f"Emergency <b>{msg.EMERGENCY}</b> · MuleCheck gives guidance, not legal advice.</div>")
