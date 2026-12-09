"""Minimal Telegram Bot API client (standard library only).

Works the same for every Telegram client (web, desktop, mobile) because the bot
runs on a server and users only see its messages.
"""
import json
import time
import urllib.error
import urllib.request


class TelegramError(Exception):
    def __init__(self, message, code=None, retry_after=None):
        super().__init__(message)
        self.code = code
        self.retry_after = retry_after


def _http_post(url, payload, timeout):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:      # Telegram answers errors with a JSON body
        try:
            return json.load(e)
        except Exception:
            raise TelegramError(f"HTTP {e.code}", code=e.code)


class TelegramAPI:
    def __init__(self, token, transport=None):
        self.base = f"https://api.telegram.org/bot{token}/"
        self.transport = transport or _http_post

    def call(self, method, http_timeout=30, **params):
        params = {k: v for k, v in params.items() if v is not None}     # Telegram rejects nulls
        for attempt in range(2):
            data = self.transport(self.base + method, params, http_timeout)
            if data.get("ok"):
                return data["result"]
            retry = (data.get("parameters") or {}).get("retry_after")
            if data.get("error_code") == 429 and retry is not None and attempt == 0:
                time.sleep(min(int(retry) + 1, 60))      # flood control: wait, then retry once
                continue
            raise TelegramError(data.get("description", "unknown error"), data.get("error_code"), retry)

    # ---- the few methods we need
    def get_me(self):
        return self.call("getMe")

    def get_updates(self, offset=None, timeout=25):
        """Long poll. `timeout` is how long Telegram holds the request open."""
        return self.call("getUpdates", http_timeout=timeout + 10, offset=offset, timeout=timeout,
                         allowed_updates=["message", "callback_query"])

    def send_message(self, chat_id, text, reply_to=None, reply_markup=None):
        p = {"chat_id": chat_id, "text": text[:4096], "parse_mode": "HTML",
             "link_preview_options": {"is_disabled": True}}
        if reply_to:
            p["reply_parameters"] = {"message_id": reply_to, "allow_sending_without_reply": True}
        if reply_markup:
            p["reply_markup"] = reply_markup
        return self.call("sendMessage", **p)

    def answer_callback(self, callback_id, text=""):
        return self.call("answerCallbackQuery", callback_query_id=callback_id, text=text[:200])
