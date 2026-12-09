"""Shared look and feel for the MuleCheck companion site.

Dark, mobile-first, one accent colour (Telegram blue #2AABEE), big rounded
cards, and a Telegram-style chat used on the Try it page. All user-facing
reply wording comes from bot/messages.py so the site and the bot agree.
"""
import html
import os
import re
import sys

import streamlit as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from bot import messages as msg  # noqa: E402  (single source of bot wording)

ACCENT = "#2AABEE"
COLORS = {"RED": "#e74c3c", "AMBER": "#f5a623", "GREEN": "#22c55e"}
DOT = {"RED": "🔴", "AMBER": "🟠", "GREEN": "🟢"}

CSS = f"""
<style>
/* mobile-first: one narrow column of content even on desktop */
section.main .block-container {{ max-width: 780px; padding-top: 1.2rem; padding-bottom: 4rem; }}
@media (max-width: 768px) {{ section.main .block-container {{ padding-left: 0.8rem; padding-right: 0.8rem; }} }}

/* big rounded cards */
[data-testid="stVerticalBlock"] {{ gap: 0.6rem; }}
div[data-testid="stForm"], .mc-card {{
    background: #17212b; border: 1px solid #22303f; border-radius: 18px;
    padding: 1.1rem 1.2rem; margin-bottom: 0.6rem; }}
[data-testid="stExpander"] {{ border-radius: 14px !important; border: 1px solid #22303f; }}
[data-testid="stMetric"] {{ background: #17212b; border: 1px solid #22303f;
    border-radius: 18px; padding: 0.9rem 1.1rem; }}

/* big stat numbers */
.mc-big {{ font-size: 2.2rem; font-weight: 800; line-height: 1.1; color: {ACCENT}; }}
.mc-big small {{ font-size: 0.95rem; font-weight: 500; color: #9fb4c4; display: block; margin-top: 0.3rem; }}

/* telegram-style chat */
.mc-chat {{ display: flex; flex-direction: column; gap: 10px; margin: 0.6rem 0 1rem; }}
.mc-bub {{ max-width: 82%; border-radius: 16px; padding: 10px 14px; font-size: 0.95rem;
    line-height: 1.45; word-wrap: break-word; }}
.mc-user {{ background: {ACCENT}; color: #ffffff; align-self: flex-end;
    border-bottom-right-radius: 4px; white-space: pre-wrap; }}
.mc-bot  {{ background: #1c2a3a; color: #eaf2f8; align-self: flex-start;
    border-bottom-left-radius: 4px; }}
.mc-bub a {{ color: {ACCENT}; }}
.mc-bot b {{ color: #ffffff; }}
.mc-bot .why {{ color: #f0b7b0; }}
.mc-time {{ font-size: 0.7rem; color: #8aa0b4; align-self: center; }}

/* pills / chips */
.mc-chip {{ display: inline-block; background: #1c2a3a; border: 1px solid #2c3e50;
    border-radius: 999px; padding: 2px 10px; font-size: 0.78rem; color: #b9cbd9; margin-right: 6px; }}
.mc-dot {{ font-size: 1.05rem; }}
.mc-hot {{ background: #3a1f1c; border-color: #e74c3c; color: #ffb4a8; }}

/* flow diagram */
.mc-flow {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: stretch; margin: 1rem 0; }}
.mc-step {{ flex: 1 1 180px; background: #17212b; border: 1px solid {ACCENT}66;
    border-radius: 16px; padding: 12px 14px; text-align: center; font-size: 0.9rem; }}
.mc-step .big {{ font-size: 1.6rem; }}
.mc-arrow {{ align-self: center; color: {ACCENT}; font-size: 1.4rem; font-weight: 700; }}
@media (max-width: 640px) {{ .mc-arrow {{ display: none; }} }}
</style>
"""


def esc(s) -> str:
    return html.escape(str(s or ""), quote=False)


def md(text: str) -> str:
    """Markdown-safe text: $ is escaped so prices never become maths."""
    return str(text or "").replace("$", "\\$")


def page_setup(title: str):
    st.set_page_config(page_title=f"MuleCheck · {title}", page_icon="🛡️", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    with st.sidebar:
        st.markdown(f"## 🛡️ MuleCheck")
        link_button(f"Try it on Telegram: {msg.BOT_HANDLE}", msg.BOT_URL, type="primary")
        st.caption(f"Scam help: Anti-Scam Helpline **{msg.HELPLINE}** · Emergency **{msg.EMERGENCY}**")


# width="stretch" only exists from Streamlit 1.46; older installs (e.g. Anaconda's
# 1.39) crash on it, and newer ones warn about use_container_width. Support both.
NEW_ST = tuple(int(x) for x in st.__version__.split(".")[:2]) >= (1, 46)


def link_button(label: str, url: str, **kw):
    """Full-width link button on old and new Streamlit."""
    if NEW_ST:
        return st.link_button(label, url, width="stretch", **kw)
    return st.link_button(label, url, use_container_width=True, **kw)


def table(df, **kw):
    """Full-width dataframe without the index column, on old and new Streamlit."""
    if NEW_ST:
        return st.dataframe(df, width="stretch", hide_index=True, **kw)
    return st.dataframe(df, use_container_width=True, hide_index=True, **kw)


def card():
    return st.container(border=True)


def user_bubble(text: str) -> str:
    return f"<div class='mc-bub mc-user'>{esc(text)}</div>"


def _mark(text_html: str, reasons: list) -> str:
    """Wrap each piece of matched evidence in a red highlight, like the old Check page."""
    out = text_html
    for r in reasons or []:
        ev = (r.get("evidence") or "").strip()
        if len(ev) < 3 or ev.startswith("model risk") or ev == "chat contact only":
            continue
        needle = html.escape(ev)
        i = out.lower().find(needle.lower())
        if i >= 0:
            j = i + len(needle)
            out = (out[:i] +
                   f"<mark style='background:#e74c3c;color:#fff;border-radius:4px;padding:0 3px'>"
                   f"{out[i:j]}</mark>" + out[j:])
    return out


def user_bubble_checked(text: str, reasons: list) -> str:
    """The user's message, with the risky words highlighted under them."""
    body = _mark(html.escape(text).replace("\n", "<br>"), reasons)
    return (f"<div class='mc-bub mc-user' style='background:#8e2b22'>{body}</div>")



def bot_bubble(inner_html: str) -> str:
    return f"<div class='mc-bub mc-bot'>{inner_html}</div>"


def result_html(r: dict) -> str:
    """A check result, formatted like the bot's reply (same words, bot/messages.py)."""
    lvl = r["level"]
    out = [f"{msg.EMOJI[lvl]} <b>{lvl}: {esc(msg.TITLE[lvl])}</b> · risk {r.get('score', 0)}/100"]
    if r.get("reports_total"):
        out.append(f"👥 Seen before: reported {r['reports_total']} time(s) by other users")
    if r["reasons"]:
        out.append("<b>Warning signs</b>")
        for x in r["reasons"][:6]:
            out.append(f"• {esc(x['label'])} — <i>“{esc(x['evidence'])[:80]}”</i>")
    if r.get("timeline"):
        out.append("<b>What happens to you if you say yes</b>")
        out += [f"{i}. <b>{esc(t['step'])}</b>: {esc(t['detail'])}" for i, t in enumerate(r["timeline"], 1)]
    if r.get("questions"):
        out.append("<b>Ask them before you agree</b>")
        out += [f"• {esc(q)}" for q in r["questions"]]
    case = r.get("similar_real_case")
    if case and case.get("source_url"):
        out.append(f"📰 <a href='{esc(case['source_url'])}'>A real Singapore case like this</a>")
    if lvl == "GREEN":
        out.append("No money mule signs found. Still never share your bank account, Singpass or OTP.")
    return "<br>".join(out)


def help_html() -> str:
    steps = "<br>".join(f"<b>{i}. {esc(t)}</b> {esc(d)}" for i, (t, d) in enumerate(msg.HELP_NOW, 1))
    return (f"🆘 <b>{esc(msg.HELP_HEAD)}</b><br><br>{steps}<br><br>"
            f"<i>{esc(msg.HELP_DISCLAIMER)}</i>")


PAY_RE = re.compile(r"\$\s?[\d][\d,\.]*(?:\s?(?:/|per\s|a\s)\s?\w+)?")


def pay_tag(text: str) -> str:
    m = PAY_RE.search(text)
    return f"💵 {m.group(0).strip()}" if m else ""
