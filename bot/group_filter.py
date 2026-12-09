"""Keeps the Telegram bot quiet in groups unless there is something worth saying.

Used by bot/telegram_bot.py. Pure Python, no Telegram imports.

  should_check(chat_id, text)  False for short messages, messages that don't look like an ad or a
                               money/ID request, and the same text seen in the last 24 h.
  may_warn(chat_id)            False if this group was warned in the last 15 s (stops floods).
Message text is never stored; only a hash is kept in memory.
"""
import hashlib
import re
import time

MIN_LEN = 40
COOLDOWN_SECONDS = 15
SEEN_TTL = 24 * 3600
MAX_SEEN = 5000
AD_CUES = re.compile(
    r"\$\s?\d|\bsalary\b|\bpay(?:ing|ment|s)?\b|\bhiring\b|\bjob\b|\bearn\b|\bcommission\b|part.?time|"
    r"\bcrew\b|\bapply\b|\bbank (?:account|card)|\bsingpass\b|\botp\b|\bnric\b|\bsim card", re.I)


class GroupFilter:
    def __init__(self, clock=time.time):
        self.clock = clock
        self.seen = {}          # text hash -> time
        self.last_warn = {}     # chat_id -> time

    def should_check(self, chat_id, text):
        text = (text or "").strip()
        if len(text) < MIN_LEN or not AD_CUES.search(text):
            return False
        now = self.clock()
        digest = hashlib.sha1(" ".join(text.lower().split()).encode()).hexdigest()
        if now - self.seen.get((chat_id, digest), -SEEN_TTL) < SEEN_TTL:
            return False
        self.seen[(chat_id, digest)] = now
        if len(self.seen) > MAX_SEEN:
            self.seen = {k: t for k, t in self.seen.items() if now - t < SEEN_TTL}
        return True

    def may_warn(self, chat_id):
        now = self.clock()
        if now - self.last_warn.get(chat_id, -COOLDOWN_SECONDS) < COOLDOWN_SECONDS:
            return False
        self.last_warn[chat_id] = now
        return True
