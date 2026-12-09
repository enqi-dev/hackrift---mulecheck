"""Formatting for SafeJobs channel posts (HTML parse mode)."""
import html
import re

PHONE = re.compile(r"(\+65[\s-]?)?(?<!\d)[689]\d{3}[\s-]?\d{4}(?!\d)")


def esc(s):
    return html.escape(str(s), quote=False)


def clip(s, n):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def reasons_block(res, limit=3):
    lines = []
    for r in res.get("reasons", [])[:limit]:
        ev = f' <i>("{esc(clip(r["evidence"], 60))}")</i>' if r.get("evidence") else ""
        lines.append(f"• {esc(r['label'])}{ev}")
    return "\n".join(lines)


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
        extra = f"\n\n{reasons_block(res)}\n\n<b>Ask them:</b>\n{qs}"
    tail = f'\n\n🔗 <a href="{html.escape(link)}">Original post</a> (contact details are there)' if link else ""
    return f"{head}\n\n{body}{extra}{tail}"
