"""Turn a /check result into short Telegram messages (HTML parse mode)."""
import html
import re

HELPLINE = "ScamShield helpline <b>1799</b>"
PHONE = re.compile(r"(\+65[\s-]?)?(?<!\d)[689]\d{3}[\s-]?\d{4}(?!\d)")
ICON = {"RED": "🔴", "AMBER": "🟡", "GREEN": "🟢"}


def esc(s):
    return html.escape(str(s), quote=False)


def clip(s, n):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def reasons_block(res, limit=4):
    lines = []
    for r in res.get("reasons", [])[:limit]:
        ev = f' <i>("{esc(clip(r["evidence"], 60))}")</i>' if r.get("evidence") else ""
        lines.append(f"• {esc(r['label'])}{ev}")
    return "\n".join(lines)


def group_warning(res):
    """Reply posted under a RED ad in a group."""
    return (
        "🔴 <b>MuleCheck: this looks like money mule recruitment</b>\n\n"
        f"{reasons_block(res)}\n\n"
        "Lending your bank account, Singpass/OTP, SIM card or handling cash for others is a crime "
        "in Singapore, even if you are paid or never knew.\n"
        f"Don't reply. Unsure? Call {HELPLINE}."
    )


def amber_note(res):
    qs = "\n".join(f"• {esc(q)}" for q in res.get("questions", []))
    return (
        "🟡 <b>MuleCheck: check the terms before you apply</b>\n\n"
        f"{reasons_block(res)}\n\n"
        f"<b>Ask them first:</b>\n{qs}"
    )


def full_result(res):
    """Private-chat answer for any level."""
    level = res["level"]
    if level == "GREEN":
        return "🟢 <b>Looks normal</b>\n\nI found no mule warning signs. Still never share your bank login, Singpass or OTP."
    if level == "RED":
        return group_warning(res).replace("Don't reply. ", "Don't reply. Use the buttons below. ")
    return amber_note(res)


def timeline_text(res):
    steps = res.get("timeline") or []
    if not steps:
        return "No timeline for this one."
    body = "\n".join(f"{i}. <b>{esc(s['step'])}</b>: {esc(s['detail'])}" for i, s in enumerate(steps, 1))
    return f"⚠️ <b>What can happen to you</b>\n\n{body}"


def safe_reply_text(res):
    reply = res.get("safe_reply") or ""
    if not reply:
        return "No reply needed."
    return f"💬 <b>A safe way to back out</b> (copy and send):\n\n<code>{esc(reply)}</code>\n\nThen stop replying. In too deep? Call {HELPLINE}."


def buttons(key):
    return {"inline_keyboard": [[
        {"text": "What happens to you", "callback_data": f"tl:{key}"},
        {"text": "Safe reply", "callback_data": f"sr:{key}"},
    ]]}


def redact_phones(text):
    return PHONE.sub("[phone: see original post]", text)


def channel_post(ad_text, res, link):
    """SafeJobs channel post for a GREEN or AMBER ad. Phone numbers are removed."""
    body = esc(clip(redact_phones(ad_text), 1500))
    if res["level"] == "GREEN":
        head = "🟢 <b>SAFE JOB</b> (no mule warning signs found)"
        extra = ""
    else:
        head = "🟡 <b>CHECK THE TERMS FIRST</b>"
        qs = "\n".join(f"• {esc(q)}" for q in res.get("questions", []))
        extra = f"\n\n{reasons_block(res, 3)}\n\n<b>Ask them:</b>\n{qs}"
    tail = f'\n\n🔗 <a href="{esc(link)}">Original post</a> (contact details are there)' if link else ""
    return f"{head}\n\n{body}{extra}{tail}"
