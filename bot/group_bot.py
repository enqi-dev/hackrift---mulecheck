"""MuleCheck group bot: watches the groups it is added to and warns under mule ads.

Run from the repo root:
    BOT_TOKEN=123:abc python -m bot.group_bot

Setup (once, in @BotFather):  /setprivacy -> Disable   (so the bot can read group messages)
Then add the bot to a group. Making it an admin also works instead of disabling privacy.

Behaviour
  group / supergroup  ad-like message scored RED   -> reply with the warning + 2 buttons
                      (AMBER too when AMBER_REPLY=1; GREEN is never answered)
                      reply to any message with /check -> full answer on demand
  private chat        any text -> full answer (paste or forward fallback)
Message text is never stored or logged. Only the result is cached, in memory, for the buttons.
"""
import hashlib
import re
import time
from collections import OrderedDict

from . import render, settings
from .tg import TelegramAPI, TelegramError

MIN_LEN = 40              # shorter group messages are ignored
COOLDOWN_SECONDS = 15     # at most one auto-warning per group per 15 s
SEEN_TTL = 24 * 3600      # same ad reposted within 24 h gets one warning only
CACHE_SIZE = 500
# A group message must look like an ad (pay, job words, or a money/ID request) before we score it,
# so ordinary chat is never flagged.
AD_CUES = re.compile(
    r"\$\s?\d|\bsalary\b|\bpay(?:ing|ment|s)?\b|\bhiring\b|\bjob\b|\bearn\b|\bcommission\b|part.?time|"
    r"\bcrew\b|\bapply\b|\bbank (?:account|card)|\bsingpass\b|\botp\b|\bnric\b|\bsim card", re.I)

START_TEXT = (
    "👋 <b>MuleCheck</b> helps you spot money mule job ads.\n\n"
    "• <b>In a group:</b> add me and I'll warn under ads that ask you to lend your bank account, "
    "Singpass/OTP, SIM card or handle cash.\n"
    "• <b>Here:</b> paste or forward any ad or message and I'll tell you if it looks safe.\n"
    "• <b>Jobs only:</b> follow the SafeJobs channel for part-time jobs with the mule ads removed.\n\n"
    f"Already involved? Stop, tell your bank and call {render.HELPLINE}."
)


class GroupBot:
    def __init__(self, api, checker, amber_reply=False, clock=time.time):
        self.api, self.checker, self.amber_reply, self.clock = api, checker, amber_reply, clock
        self.cache = OrderedDict()      # "chat:msg" -> check result (for the buttons)
        self.last_warn = {}             # chat_id -> time
        self.seen = {}                  # text hash -> time
        self.offset = None
        self.me = None

    # ------------------------------------------------------------ routing
    def handle_update(self, u):
        if "callback_query" in u:
            return self.on_callback(u["callback_query"])
        m = u.get("message")
        if m:
            return self.on_message(m)

    def on_message(self, m):
        text = (m.get("text") or m.get("caption") or "").strip()
        chat = m["chat"]
        if not text or (m.get("from") or {}).get("is_bot"):
            return
        private = chat["type"] == "private"
        cmd = text.split()[0].split("@")[0].lower() if text.startswith("/") else None

        if cmd in ("/start", "/help"):
            return self.api.send_message(chat["id"], START_TEXT)
        if cmd in ("/check", "/mulecheck"):
            target = (m.get("reply_to_message") or {})
            body = (target.get("text") or target.get("caption") or text.partition(" ")[2]).strip()
            if not body:
                return self.api.send_message(chat["id"], "Reply to an ad with /check, or send /check followed by the text.",
                                             reply_to=m["message_id"])
            return self.answer_full(chat["id"], m["message_id"], body)
        if cmd:
            return
        if private:
            return self.answer_full(chat["id"], m["message_id"], text)
        return self.auto_check(chat["id"], m["message_id"], text)

    # ------------------------------------------------------------ answers
    def answer_full(self, chat_id, msg_id, text):
        res = self.checker.check(text)
        key = self.remember(chat_id, msg_id, res)
        markup = render.buttons(key) if res["level"] == "RED" else None
        self.api.send_message(chat_id, render.full_result(res), reply_to=msg_id, reply_markup=markup)

    def auto_check(self, chat_id, msg_id, text):
        """Passive mode in groups: stay silent unless there is something to warn about."""
        if len(text) < MIN_LEN or not AD_CUES.search(text):
            return
        now = self.clock()
        digest = hashlib.sha1(text.lower().encode()).hexdigest()
        if now - self.seen.get(digest, -SEEN_TTL) < SEEN_TTL:
            return
        self.seen[digest] = now
        if len(self.seen) > 5000:
            self.seen = {k: t for k, t in self.seen.items() if now - t < SEEN_TTL}
        res = self.checker.check(text)
        level = res["level"]
        if level == "GREEN" or (level == "AMBER" and not self.amber_reply):
            return
        if now - self.last_warn.get(chat_id, 0) < COOLDOWN_SECONDS:
            return
        self.last_warn[chat_id] = now
        if level == "RED":
            key = self.remember(chat_id, msg_id, res)
            self.api.send_message(chat_id, render.group_warning(res), reply_to=msg_id, reply_markup=render.buttons(key))
        else:
            self.api.send_message(chat_id, render.amber_note(res), reply_to=msg_id)

    def remember(self, chat_id, msg_id, res):
        key = f"{chat_id}:{msg_id}"
        self.cache[key] = res
        while len(self.cache) > CACHE_SIZE:
            self.cache.popitem(last=False)
        return key

    def on_callback(self, cb):
        kind, _, key = (cb.get("data") or "").partition(":")
        res = self.cache.get(key)
        msg = cb.get("message") or {}
        chat_id = (msg.get("chat") or {}).get("id")
        if res is None or kind not in ("tl", "sr") or chat_id is None:
            return self.api.answer_callback(cb["id"], "This has expired. Send the ad to me in a private chat to check again.")
        self.api.answer_callback(cb["id"])
        text = render.timeline_text(res) if kind == "tl" else render.safe_reply_text(res)
        self.api.send_message(chat_id, text, reply_to=msg.get("message_id"))

    # ------------------------------------------------------------ main loop
    def run(self):
        self.me = self.api.get_me()
        print(f"MuleCheck group bot running as @{self.me.get('username')}. Ctrl+C to stop.")
        while True:
            try:
                for u in self.api.get_updates(self.offset):
                    self.offset = u["update_id"] + 1
                    try:
                        self.handle_update(u)
                    except TelegramError as e:      # e.g. bot was removed from the chat
                        print(f"Telegram error: {e}")
                    except Exception as e:          # never let one bad message stop the bot
                        print(f"Error handling update {u.get('update_id')}: {type(e).__name__}: {e}")
            except KeyboardInterrupt:
                raise
            except Exception as e:
                print(f"Polling error: {type(e).__name__}: {e}. Retrying in 5 s.")
                time.sleep(5)


def main():
    from .checker import get_checker
    api = TelegramAPI(settings.require("BOT_TOKEN"))
    checker = get_checker()
    GroupBot(api, checker, amber_reply=str(settings.get("AMBER_REPLY", "0")) == "1").run()


if __name__ == "__main__":
    main()
