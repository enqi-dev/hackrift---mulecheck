# MuleCheck Telegram bot

Youth forward or paste a job ad or chat to the bot and get:
🔴/🟠/🟢 result · the warning signs with the exact words · **"what happens to you"** timeline ·
💬 safe reply · 📣 one-tap **Report** · 👥 **"seen before"** if other users reported it (even reworded).

| Command | What it does |
|---|---|
| *(forward / paste)* | Check the message |
| `/jobs` or `/jobs event` | Real part-time jobs, already checked (the same feed as the SafeJobs channel) |
| `/practice` | Chat with a fake recruiter, then see the tricks they used |
| `/help` | Already said yes? What to do now |
| `/stop` | Leave practice mode |

## Set up (once)
1. In Telegram, message **@BotFather**, send `/newbot`, pick a name, and copy the token.
2. In `config.py` (repo root, never uploaded), add: `TELEGRAM_BOT_TOKEN = "123456:ABC..."`
3. Install:
   ```
   pip install -r backend/requirements.txt
   ```
4. Screenshots are switched off for now. To turn them on, set `MULECHECK_SCREENSHOTS=1` and install Tesseract once: `brew install tesseract` (Mac) or the
   [Windows installer](https://github.com/UB-Mannheim/tesseract/wiki). Without it the bot still works on text.

## Run (from the repo root)
```
python bot/telegram_bot.py
```
No server or public URL needed (it polls Telegram). Only **one** copy of the bot can run per token.

## How it fits with the website
```
Telegram bot ─┐
              ├─► backend/service.py ─► data/reports.db ─► Live dashboard (frontend/, refreshes every 5 s)
FastAPI API ──┘   (same engine)        (shared reports)
```
A report made in Telegram shows up on the dashboard within 5 seconds, and makes the next check of
the same (or a reworded) message say *"Seen before"*. Reports are saved on the laptop running the
bot, so run the dashboard (`python -m streamlit run frontend/app.py`) on that same laptop.

## Group chats (optional)
Add the bot to a group. It stays silent unless a message is **RED**.
For it to read group messages: @BotFather → `/setprivacy` → choose the bot → **Disable**.

## Demo script
1. Forward the "concert crew $500/week" ad → 🔴 RED + timeline → tap **📣 Report it**.
2. Forward a reworded copy → *"👥 Seen before: reported 1 time"* + *"🚩 @handle was reported"*.
3. Show the dashboard on the laptop: the report and the sender's username appear within 5 seconds.

## Privacy
Reported messages are stored in `data/reports.db` (git-ignored). The bot never messages anyone
except the person who wrote to it.

## SafeJobs channel and Patrol (`bot/patrol.py`)
Youth follow one channel that has every part-time job with the mule ads removed. Patrol reads the
public channels in `channels.txt` and, for each new job ad (scored by the same `MuleCheckService`):

| Result | What Patrol does |
|---|---|
| 🟢 GREEN | Posts it to the SafeJobs channel, with a link to the original post |
| 🟡 AMBER | Posts it with the warning signs and "ask them" questions |
| 🔴 RED | Does **not** post it. Logs it to `data/patrol_red_log.csv` so a person can report it to ScamShield (nothing is reported automatically) |

Phone numbers are removed from reposted ads. Only public channels are read, slowly.

**Set up:** create a public channel, add the bot as an **admin** with "Post messages", and put
`SAFEJOBS_CHANNEL = "@your_channel"` in `config.py`. Patrol also needs the `api_id` / `api_hash` and
`session.session` login you already use for `scripts/collect_ads_multi.py`, plus `pip install telethon`.

```
python -m bot.patrol --dry-run     # shows what it would post, posts nothing
python -m bot.patrol --once        # one real pass
python -m bot.patrol               # keep running, every 5 minutes
```

## Quiet in groups
In groups the bot only checks messages that are at least 40 characters and look like a job ad or a
money/ID request (`bot/group_filter.py`), skips an ad it has already seen in the last 24 h, and warns at
most once per group every 15 seconds. Message text is not stored (only a hash, in memory).
