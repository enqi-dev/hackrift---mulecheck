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


# ---- dashboard look: line icons (Lucide-style, drawn inline so nothing loads) ----
_ICON_PATHS = {
    "shield": '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>',
    "send": '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    "megaphone": '<path d="m3 11 18-5v12L3 14v-3z"/><path d="M11.6 16.8a3 3 0 1 1-5.8-1.6"/>',
    "flag": '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><path d="M4 22v-7"/>',
    "alert": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "inbox": '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
    "check": '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="M22 4 12 14.01l-3-3"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
    "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "repeat": '<path d="m17 2 4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="m7 22-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/>',
    "activity": '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
}


def icon(name: str, size: int = 16) -> str:
    return (f"<svg class='mc-ic' width='{size}' height='{size}' viewBox='0 0 24 24' fill='none' "
            f"stroke='currentColor' stroke-width='2' stroke-linecap='round' "
            f"stroke-linejoin='round'>{_ICON_PATHS[name]}</svg>")


LEVEL_BADGE = {"RED": ("High risk", "red"), "AMBER": ("Check first", "amber"),
               "GREEN": ("Looks normal", "green")}


def badge(level: str) -> str:
    text, cls = LEVEL_BADGE.get(level, (level or "Unknown", "grey"))
    return f"<span class='mc-badge mc-{cls}'><span class='mc-led'></span>{text}</span>"


def section(icon_name: str, title: str, sub: str = "") -> str:
    sub_html = f"<div class='mc-sub'>{sub}</div>" if sub else ""
    return (f"<div class='mc-sec'><div class='mc-sec-h'>{icon(icon_name, 18)}<span>{title}</span>"
            f"</div>{sub_html}</div>")


DASH_CSS = f"""
<style>
[data-testid="stDecoration"] {{ display: none; }}
h1, h2, h3, .mc-sec-h {{ letter-spacing: -0.01em; }}
.mc-ic {{ vertical-align: -3px; flex-shrink: 0; }}
.mc-muted {{ color: #8aa0b4; }}

/* hero */
.mc-brand {{ display: flex; align-items: center; gap: 10px; margin-bottom: 1.4rem; }}
.mc-logo {{ width: 36px; height: 36px; border-radius: 10px; display: grid; place-items: center;
    background: linear-gradient(135deg, {ACCENT}, #1d7fc0); color: #fff; }}
.mc-brand b {{ font-size: 1.15rem; }}
.mc-live {{ margin-left: auto; display: inline-flex; align-items: center; gap: 6px; font-size: 0.75rem;
    font-weight: 600; letter-spacing: 0.06em; text-transform: uppercase; color: #22c55e;
    border: 1px solid #22c55e55; background: #22c55e14; border-radius: 999px; padding: 3px 10px; }}
.mc-live i {{ width: 7px; height: 7px; border-radius: 50%; background: #22c55e;
    animation: mcpulse 1.6s infinite; }}
@keyframes mcpulse {{ 0% {{ box-shadow: 0 0 0 0 #22c55e88; }} 70% {{ box-shadow: 0 0 0 7px #22c55e00; }}
    100% {{ box-shadow: 0 0 0 0 #22c55e00; }} }}
.mc-h1 {{ font-size: 2.3rem; font-weight: 800; line-height: 1.15; margin: 0 0 0.6rem; }}
.mc-h1 span {{ color: {ACCENT}; }}
.mc-lead {{ font-size: 1.05rem; color: #b9cbd9; line-height: 1.6; max-width: 640px; }}

/* how it works */
.mc-steps {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin: 1.4rem 0 0.4rem; }}
.mc-stepc {{ background: #17212b; border: 1px solid #22303f; border-radius: 16px; padding: 16px; }}
.mc-stepc .n {{ display: flex; align-items: center; justify-content: space-between; color: {ACCENT};
    margin-bottom: 10px; }}
.mc-stepc .n small {{ color: #5f7488; font-weight: 700; font-size: 0.8rem; }}
.mc-stepc b {{ display: block; margin-bottom: 4px; }}
.mc-stepc p {{ margin: 0; font-size: 0.88rem; color: #8aa0b4; line-height: 1.5; }}

/* section headers */
.mc-sec {{ margin: 2.2rem 0 0.7rem; }}
.mc-sec-h {{ display: flex; align-items: center; gap: 9px; font-size: 1.3rem; font-weight: 700; }}
.mc-sec-h .mc-ic {{ color: {ACCENT}; }}
.mc-sub {{ color: #8aa0b4; font-size: 0.9rem; margin-top: 4px; line-height: 1.5; }}

/* stat cards */
.mc-stats {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }}
.mc-stat {{ background: #17212b; border: 1px solid #22303f; border-radius: 16px; padding: 16px 18px; }}
.mc-stat .l {{ display: flex; align-items: center; gap: 7px; color: #8aa0b4; font-size: 0.85rem; }}
.mc-stat .v {{ font-size: 2rem; font-weight: 800; margin-top: 6px; line-height: 1.1; }}
.mc-stat .v small {{ font-size: 1rem; font-weight: 600; color: #8aa0b4; margin-left: 4px; }}
.mc-stat .f {{ font-size: 0.8rem; color: #8aa0b4; margin-top: 6px; line-height: 1.4; }}
.mc-bar {{ height: 6px; background: #22303f; border-radius: 99px; margin-top: 10px; overflow: hidden; }}
.mc-bar i {{ display: block; height: 100%; border-radius: 99px; }}

/* report cards */
.mc-rep {{ background: #17212b; border: 1px solid #22303f; border-radius: 16px; padding: 16px 18px;
    margin-bottom: 10px; }}
.mc-rep.red {{ border-left: 3px solid #e74c3c; }}
.mc-rep.amber {{ border-left: 3px solid #f5a623; }}
.mc-rep.green {{ border-left: 3px solid #22c55e; }}
.mc-rep-top {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; font-size: 0.82rem;
    color: #8aa0b4; }}
.mc-rep-top span.m {{ display: inline-flex; align-items: center; gap: 5px; }}
.mc-rep-top .hot {{ color: #ff8a7a; font-weight: 600; }}
.mc-rep-body {{ margin: 12px 0 10px; color: #eaf2f8; line-height: 1.55;
    font-size: 0.95rem; }}
.mc-sender {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; margin-top: 12px;
    padding: 8px 12px; border-radius: 10px; background: #2AABEE14; border: 1px solid #2AABEE33;
    font-size: 0.88rem; color: #8aa0b4; }}
.mc-sender .mc-ic {{ color: #2AABEE; }}
.mc-sender b {{ color: #eaf2f8; }}
.mc-sender.none {{ background: transparent; border-style: dashed; border-color: #2c3e50; }}
.mc-sender.none .mc-ic {{ color: #5f7488; }}
.mc-rep-foot {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.mc-tag {{ display: inline-flex; align-items: center; gap: 5px; font-size: 0.78rem; border-radius: 8px;
    padding: 3px 9px; background: #1c2a3a; color: #b9cbd9; border: 1px solid #2c3e50; }}
.mc-tag.ask {{ background: #e74c3c14; border-color: #e74c3c44; color: #ffb4a8; }}

/* level badge */
.mc-badge {{ display: inline-flex; align-items: center; gap: 6px; font-weight: 700; font-size: 0.78rem;
    border-radius: 999px; padding: 3px 10px; }}
.mc-led {{ width: 7px; height: 7px; border-radius: 50%; background: currentColor; }}
.mc-red {{ color: #ff7b6b; background: #e74c3c1f; }}
.mc-amber {{ color: #f5b84a; background: #f5a6231f; }}
.mc-green {{ color: #4ade80; background: #22c55e1f; }}
.mc-grey {{ color: #b9cbd9; background: #1c2a3a; }}

.mc-empty {{ border: 1px dashed #2c3e50; border-radius: 16px; padding: 22px; text-align: center;
    color: #8aa0b4; }}
.mc-foot {{ margin-top: 3rem; padding-top: 1rem; border-top: 1px solid #22303f; color: #5f7488;
    font-size: 0.82rem; }}

@media (max-width: 640px) {{
    .mc-steps, .mc-stats {{ grid-template-columns: 1fr; }}
    .mc-h1 {{ font-size: 1.8rem; }}
}}
</style>
"""


def esc(s) -> str:
    return html.escape(str(s or ""), quote=False)


def md(text: str) -> str:
    """Markdown-safe text: $ is escaped so prices never become maths."""
    return str(text or "").replace("$", "\\$")


def page_setup(title: str):
    st.set_page_config(page_title=f"MuleCheck · {title}", page_icon="🛡️", layout="wide")
    st.markdown(CSS + DASH_CSS, unsafe_allow_html=True)
    with st.sidebar:
        st.markdown(f"<div class='mc-brand'><div class='mc-logo'>{icon('shield', 20)}</div>"
                    f"<b>MuleCheck</b></div>", unsafe_allow_html=True)
        link_button(f"Open {msg.BOT_HANDLE}", msg.BOT_URL, type="primary", icon=":material/send:")
        st.caption(f"Need help now? Anti-Scam Helpline **{msg.HELPLINE}** · "
                   f"Emergency **{msg.EMERGENCY}**")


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
