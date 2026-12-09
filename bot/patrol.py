"""MuleCheck Patrol: reads public Telegram job channels and fills the SafeJobs channel.

For every new job ad in channels.txt:
    GREEN -> posted to SafeJobs
    AMBER -> posted to SafeJobs with the warning signs and "questions to ask"
    RED   -> NOT posted. Logged to data/patrol_red_log.csv (channel, link, reasons) so a human
             can report it to ScamShield (there is no automatic report).

Run from the repo root:
    python -m bot.patrol --dry-run     # print what would happen, post nothing
    python -m bot.patrol --once        # one pass, then exit
    python -m bot.patrol               # loop every 5 minutes

Needs: config.py with api_id / api_hash (same Telethon login as scripts/collect_ads_multi.py),
TELEGRAM_BOT_TOKEN, and SAFEJOBS_CHANNEL (the bot must be an admin of that channel with "Post messages").
Only PUBLIC channels are read, gently, and phone numbers are removed from reposted ads.
"""
import argparse
import csv
import json
import os
import re
import time

from . import render, settings
from .tg import TelegramAPI, TelegramError

STATE_FILE = os.path.join(settings.ROOT, "data", "patrol_state.json")
RED_LOG = os.path.join(settings.ROOT, "data", "patrol_red_log.csv")
CHANNEL_FILE = os.path.join(settings.ROOT, "channels.txt")
FIRST_RUN_LIMIT = 30        # on the first pass only look at the latest posts
PER_PASS_LIMIT = 100
POST_DELAY = 4              # seconds between channel posts (Telegram allows ~20 per minute)
MIN_LEN = 60
AD_CUES = re.compile(r"\$\s?\d|\bsalary\b|\bhiring\b|\bvacanc|\bcrew\b|part.?time|\bearn\b|\bcommission\b", re.I)


def load_channels(path=CHANNEL_FILE):
    out = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(re.sub(r"^(https?://)?t\.me/", "", line).strip("/@"))
    return out


def load_state():
    try:
        return json.load(open(STATE_FILE))
    except (OSError, ValueError):
        return {}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    json.dump(state, open(STATE_FILE, "w"))


def log_red(channel, link, res):
    new = not os.path.exists(RED_LOG)
    os.makedirs(os.path.dirname(RED_LOG), exist_ok=True)
    with open(RED_LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "channel", "link", "score", "reasons"])
        w.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), channel, link, res.get("score"),
                    "; ".join(r["label"] for r in res.get("reasons", []))])


def process_ad(text, channel, link, checker, api, target, dry_run=False, log=log_red):
    """Score one ad and act on it. Returns 'skipped', 'posted_green', 'posted_amber' or 'blocked_red'."""
    if len(text) < MIN_LEN or not AD_CUES.search(text):
        return "skipped"          # announcements, chatter, etc.
    res = checker.check(text)
    level = res["level"]
    if level == "RED":
        if not dry_run:
            log(channel, link, res)
        return "blocked_red"
    if not dry_run:
        api.send_message(target, render.channel_post(text, res, link))
        time.sleep(POST_DELAY)
    return "posted_green" if level == "GREEN" else "posted_amber"


def fetch_new(client, channel, last_id):
    """New text posts in a public channel, oldest first: [(id, text, link)]."""
    limit = PER_PASS_LIMIT if last_id else FIRST_RUN_LIMIT
    msgs = [m for m in client.iter_messages(channel, limit=limit, min_id=last_id or 0) if m.id and m.text]
    return [(m.id, m.text, f"https://t.me/{channel}/{m.id}") for m in sorted(msgs, key=lambda m: m.id)]


def run_pass(client, channels, checker, api, target, dry_run):
    state = load_state()
    counts = {}
    for ch in channels:
        try:
            posts = fetch_new(client, ch, state.get(ch))
        except Exception as e:
            print(f"[{ch}] could not read: {type(e).__name__}: {e}")
            continue
        for mid, text, link in posts:
            try:
                outcome = process_ad(text, ch, link, checker, api, target, dry_run)
            except TelegramError as e:
                print(f"[{ch}] post failed ({e}); will retry next pass")
                break                   # keep state.get(ch) unchanged so this post is retried
            counts[outcome] = counts.get(outcome, 0) + 1
            if dry_run and outcome != "skipped":
                print(f"  {outcome:13} {link}")
            state[ch] = mid
        time.sleep(3)                   # be gentle with Telegram between channels
    if not dry_run:
        save_state(state)
    print("pass done:", counts or "nothing new")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="one pass then exit")
    ap.add_argument("--dry-run", action="store_true", help="score ads and print outcomes, post and save nothing")
    ap.add_argument("--interval", type=int, default=300, help="seconds between passes")
    a = ap.parse_args()

    from telethon.sync import TelegramClient          # same dependency as scripts/collect_ads_multi.py
    from .checker import get_checker
    api = TelegramAPI(settings.require("TELEGRAM_BOT_TOKEN"))
    target = settings.require("SAFEJOBS_CHANNEL")
    api_id, api_hash = int(settings.require("api_id")), settings.require("api_hash")
    checker, channels = get_checker(), load_channels()
    os.chdir(settings.ROOT)                              # so "session.session" is found
    with TelegramClient("session", api_id, api_hash) as client:
        while True:
            run_pass(client, channels, checker, api, target, a.dry_run)
            if a.once or a.dry_run:
                break
            time.sleep(a.interval)


if __name__ == "__main__":
    main()
