"""MuleCheck Telegram bot.

Forward a job ad or chat -> RED / AMBER / GREEN, the warning signs,
"what happens to you", a safe reply and a one-tap Report button.

Run from the repo root (no API server needed, it loads the same engine directly):
    pip install -r backend/requirements.txt
    python bot/telegram_bot.py

Token: put TELEGRAM_BOT_TOKEN in config.py (or set it as an environment variable).
Reports go into data/reports.db, which the Streamlit "Live Reports" page also reads.
"""
import asyncio
import html
import logging
import os
import re
import sys
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from telegram import InlineKeyboardButton as Btn, InlineKeyboardMarkup, Update  # noqa: E402
from telegram.constants import ChatType  # noqa: E402
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler,  # noqa: E402
                          ContextTypes, MessageHandler, filters)

from backend.ocr import image_to_text, ocr_available  # noqa: E402
from backend.safejobs import SafeJobsFeed  # noqa: E402
from bot.group_filter import GroupFilter  # noqa: E402
from backend.service import MuleCheckService  # noqa: E402
from bot.messages import (EMOJI, HELP_DISCLAIMER, HELP_HEAD, HELP_NOW,  # noqa: E402
                          PRACTICE, PRACTICE_INTRO, TITLE, WELCOME,
                          practice_end)

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("mulecheck-bot")

SCAMSHIELD_URL = "https://www.scamshield.gov.sg/"
WEB_URL = os.getenv("MULECHECK_WEB_URL", "")   # public https link to the dashboard (optional)


def help_html() -> str:
    steps = "\n".join(f"{i}. <b>{esc(t)}</b> {esc(d)}" for i, (t, d) in enumerate(HELP_NOW, 1))
    return (f"🆘 <b>{HELP_HEAD}</b>\n\n{steps}\n\n"
            f"<i>{HELP_DISCLAIMER}</i>")


# Training scenarios for /practice: PRACTICE + intro/end text live in bot/messages.py

service: MuleCheckService = None   # loaded in main()
feed: SafeJobsFeed = None          # loaded in main()
JOBS_PER_PAGE = 3
group_filter = GroupFilter()       # keeps the bot quiet in groups (length, ad cues, repeats, cooldown)


# ---------------------------------------------------------------------- helpers
def esc(s) -> str:
    return html.escape(str(s or ""), quote=False)


def origin_handle(msg) -> str | None:
    """Who originally wrote a forwarded message (usually the recruiter)."""
    o = msg.forward_origin
    if not o:
        return None
    if o.type == "user":
        u = o.sender_user
        if msg.from_user and u.id == msg.from_user.id:
            return None                     # they forwarded their own message: not a recruiter
        return f"@{u.username.lower()}" if u.username else f"tg:{u.id}"
    if o.type == "hidden_user":
        return o.sender_user_name           # user hid their account: we only get the name
    chat = getattr(o, "chat", None) or getattr(o, "sender_chat", None)
    if chat:
        return f"@{chat.username.lower()}" if chat.username else chat.title
    return None


def format_result(r: dict, from_screenshot: bool = False) -> str:
    lvl = r["level"]
    out = [f"{EMOJI[lvl]} <b>{lvl}: {TITLE[lvl]}</b>  ·  risk {r['score']}/100"]
    if from_screenshot:
        out.append("<i>(read from your screenshot)</i>")

    if r.get("reports_total") or r.get("handle_reports"):
        out.append("")
        if r.get("reports_total"):
            week = f", {r['reports_7d']} this week" if r.get("reports_7d") else ""
            out.append(f"👥 <b>Seen before:</b> reported {r['reports_total']} time(s){week}")
        for h, n in (r.get("handle_reports") or {}).items():
            out.append(f"🚩 <b>{esc(h)}</b> was reported {n} time(s) by other users")

    if r["reasons"]:
        out.append("\n<b>Warning signs</b>")
        for x in r["reasons"][:6]:
            out.append(f"• {esc(x['label'])}: <i>“{esc(x['evidence'])[:80]}”</i>")

    if r["timeline"]:
        out.append("\n<b>⏳ What happens to you if you say yes</b>")
        for i, t in enumerate(r["timeline"], 1):
            out.append(f"{i}. <b>{esc(t['step'])}</b>: {esc(t['detail'])}")

    if r["questions"]:
        out.append("\n<b>❓ Ask them before you agree</b>")
        out += [f"• {esc(q)}" for q in r["questions"]]

    case = r.get("similar_real_case")
    if case and case.get("source_url"):
        out.append(f"\n📰 <a href=\"{html.escape(case['source_url'])}\">A real Singapore case like this</a>")

    if lvl == "GREEN":
        out.append("\nNo money mule signs found. Still never share your bank account, Singpass or OTP.")
    return "\n".join(out)[:4000]   # Telegram limit is 4096


def result_buttons(key: str, level: str):
    if level == "GREEN":
        rows = [[Btn("📣 Report anyway", callback_data=f"report:{key}")]]
    else:
        rows = [[Btn("💬 Safe reply", callback_data=f"reply:{key}"),
                 Btn("📣 Report it", callback_data=f"report:{key}")],
                [Btn("🚔 Report to police (ScamShield)", url=SCAMSHIELD_URL)],
                [Btn("🆘 I already said yes", callback_data="help")]]
        if level == "RED":
            rows.append([Btn("✅ Show me safe jobs instead", callback_data="jobs:0")])
    return InlineKeyboardMarkup(rows)


async def run_check(update: Update, ctx: ContextTypes.DEFAULT_TYPE, text: str, from_screenshot=False):
    msg = update.effective_message
    private = msg.chat.type == ChatType.PRIVATE
    if not private and not group_filter.should_check(msg.chat_id, text):
        return   # groups: ignore chatter, short messages and repeats
    handle = origin_handle(msg)
    r = await asyncio.to_thread(service.check, text, handle)
    if not private and r["level"] != "RED":
        return   # in group chats, stay quiet unless it's RED
    if not private and not group_filter.may_warn(msg.chat_id):
        return   # at most one warning per group every 15 s
    key = uuid.uuid4().hex[:10]   # callback_data is limited to 64 bytes, so keep the text here
    ctx.bot_data[key] = {"text": text, "handle": handle, "reply": r["safe_reply"], "reported": False}
    await msg.reply_html(format_result(r, from_screenshot), reply_markup=result_buttons(key, r["level"]),
                         disable_web_page_preview=True)


# ---------------------------------------------------------------------- handlers
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = f"🛡️ <b>MuleCheck</b>\n\n{esc(WELCOME)}"
    rows = [[Btn("📊 Live reports", url=WEB_URL)]] if WEB_URL.startswith("https://") else None
    await update.message.reply_html(text, reply_markup=InlineKeyboardMarkup(rows) if rows else None)


async def help_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_html(help_html())


async def send_jobs(msg, ctx: ContextTypes.DEFAULT_TYPE, offset: int = 0):
    search = ctx.user_data.get("jobs_q", "")
    view = await asyncio.to_thread(feed.jobs, ("GREEN", "AMBER"), search)
    if view.empty:
        return await msg.reply_html(f"No checked jobs match <b>{esc(search)}</b>. Try /jobs on its own.")
    page = view.iloc[offset:offset + JOBS_PER_PAGE]
    head = f"✅ <b>SafeJobs</b>{f' for “{esc(search)}”' if search else ''}: real ads from SG Telegram " \
           f"job channels, already checked. Mule ads are hidden.\n"
    parts = [head]
    for i, (_, ad) in enumerate(page.iterrows(), offset + 1):
        text = re.sub(r"\n\s*\n+", "\n", ad["text"].strip())   # drop blank lines
        text = esc(text[:350] + ("…" if len(text) > 350 else ""))
        block = f"<b>{i}. {EMOJI[ad['level']]} {ad['level']}</b>  <i>{esc(ad['channel'])}</i>\n{text}"
        if ad["level"] == "AMBER" and ad["questions"]:
            block += f"\n❓ <i>Ask first: {esc(ad['questions'][0])}</i>"
        parts.append(block)
    parts.append(f"<i>Showing {offset + 1}-{offset + len(page)} of {len(view)}. "
                 f"Never give anyone your bank account, Singpass or OTP, even for a real job.</i>")
    nxt = offset + JOBS_PER_PAGE
    kb = InlineKeyboardMarkup([[Btn("➡️ More jobs", callback_data=f"jobs:{nxt}")]]) if nxt < len(view) else None
    await msg.reply_html("\n\n".join(parts)[:4000], reply_markup=kb, disable_web_page_preview=True)


async def jobs(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data["jobs_q"] = " ".join(ctx.args or []).strip()
    await send_jobs(update.message, ctx)


async def practice(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    rows = [[Btn(s["name"], callback_data=f"practice:{k}")] for k, s in PRACTICE.items()]
    intro = PRACTICE_INTRO.replace("Practice mode\n", "", 1)
    await update.message.reply_html(f"🎭 <b>Practice mode</b>\n{esc(intro)}",
                                    reply_markup=InlineKeyboardMarkup(rows))


async def stop(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    ctx.user_data.pop("practice", None)
    await update.message.reply_text("Practice ended. Forward me any real message to check it.")


async def practice_turn(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    p = ctx.user_data["practice"]
    s = PRACTICE[p["scenario"]]
    if p["turn"] < len(s["script"]):
        await update.message.reply_text(f"🎭 {s['script'][p['turn']]}")
        p["turn"] += 1
        return
    ctx.user_data.pop("practice", None)
    await update.message.reply_html("🎭 " + esc(practice_end(p["scenario"])))

async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    in_practice = "practice" in ctx.user_data and msg.chat.type == ChatType.PRIVATE
    if in_practice and not msg.forward_origin:
        return await practice_turn(update, ctx)
    text = msg.text or msg.caption or ""
    if len(text.strip()) < 8:
        return await msg.reply_text("Forward me the whole job ad or chat message, or paste its text.")
    await run_check(update, ctx, text)


async def on_photo(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    private = msg.chat.type == ChatType.PRIVATE
    if not ctx.bot_data.get("ocr"):
        if msg.caption:
            return await run_check(update, ctx, msg.caption)
        if private:
            await msg.reply_text("I can't check pictures yet. Please forward the message, "
                                 "or paste its text here.")
        return
    if private:
        await msg.reply_chat_action("typing")
    photo = msg.photo[-1] if msg.photo else msg.document   # biggest size, or an image sent as a file
    data = bytes(await (await photo.get_file()).download_as_bytearray())
    text = await asyncio.to_thread(image_to_text, data)
    text = "\n".join(t for t in (msg.caption, text) if t)
    if len(text.strip()) < 8:
        if private:
            await msg.reply_text("I couldn't read any text in that picture. Try a clearer screenshot, "
                                 "or paste the text.")
        return
    await run_check(update, ctx, text, from_screenshot=True)


async def on_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    action, _, key = q.data.partition(":")

    if action == "help":
        await q.answer()
        return await q.message.reply_html(help_html())
    if action == "jobs":
        await q.answer()
        if key == "0":
            ctx.user_data["jobs_q"] = ""          # from a RED result's button: show all jobs
        return await send_jobs(q.message, ctx, int(key))
    if action == "practice":
        await q.answer()
        ctx.user_data["practice"] = {"scenario": key, "turn": 1}
        return await q.message.reply_text(f"🎭 {PRACTICE[key]['script'][0]}")

    item = ctx.bot_data.get(key)
    if not item:
        return await q.answer("This result has expired. Please forward the message again.", show_alert=True)
    if action == "reply":
        await q.answer()
        await q.message.reply_html("Copy and send this, then block them:\n\n"
                                   f"<code>{esc(item['reply'])}</code>")
    elif action == "report":
        if item["reported"]:
            return await q.answer("You already reported this one. Thank you!")
        item["reported"] = True
        r = await asyncio.to_thread(service.report, item["text"], item["handle"], "telegram")
        await q.answer("Reported ✅")
        n = r["reports_total"]
        others = f" It has now been reported {n} times." if n > 1 else " You're the first to report it."
        await q.message.reply_html(
            f"✅ <b>Reported.</b>{others} The next person who gets this message will be warned.\n\n"
            f"To also tell the police, report it on <a href=\"{SCAMSHIELD_URL}\">ScamShield</a> "
            "or call <b>1799</b>.", disable_web_page_preview=True)


async def on_error(update, ctx: ContextTypes.DEFAULT_TYPE):
    log.exception("Bot error", exc_info=ctx.error)
    if isinstance(update, Update) and update.effective_message and \
            update.effective_message.chat.type == ChatType.PRIVATE:
        await update.effective_message.reply_text("Sorry, something went wrong. Please try again.")


# ---------------------------------------------------------------------- start
def get_token() -> str:
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        try:
            import config  # repo-root config.py (never uploaded)
            token = getattr(config, "TELEGRAM_BOT_TOKEN", "")
        except ImportError:
            pass
    if not token or token.startswith("PASTE"):
        sys.exit("No bot token. Message @BotFather on Telegram, send /newbot, and put the token in "
                 "config.py as TELEGRAM_BOT_TOKEN = \"...\"")
    return token


def build_app(token: str) -> Application:
    app = Application.builder().token(token).build()
    # Screenshot reading is switched off for now: photos get a "please paste the text" reply
    # (a caption is still checked). Set MULECHECK_SCREENSHOTS=1 to turn it back on.
    app.bot_data["ocr"] = os.environ.get("MULECHECK_SCREENSHOTS") == "1" and ocr_available()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("practice", practice))
    app.add_handler(CommandHandler("jobs", jobs))
    app.add_handler(CommandHandler("stop", stop))
    # New messages only: edited messages and channel posts arrive without update.message
    new = filters.UpdateType.MESSAGE
    app.add_handler(MessageHandler((filters.PHOTO | filters.Document.IMAGE) & new, on_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & new, on_text))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_error_handler(on_error)
    return app


def main():
    global service, feed
    token = get_token()
    log.info("Training the checker...")
    service = MuleCheckService()
    log.info("Checking the SafeJobs ads...")
    feed = SafeJobsFeed(service)
    app = build_app(token)
    log.info("Screenshots (OCR): %s", "on" if app.bot_data["ocr"] else "off")
    log.info("MuleCheck bot is running. Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
