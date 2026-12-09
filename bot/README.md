# MuleCheck Telegram bot

Youth forward a job ad or chat (or send a **screenshot**) to the bot and get:
🔴/🟠/🟢 result · the warning signs with the exact words · **"what happens to you"** timeline ·
💬 safe reply · 📣 one-tap **Report** · 👥 **"seen before"** if other users reported it (even reworded).

| Command | What it does |
|---|---|
| *(forward / paste / screenshot)* | Check the message |
| `/jobs` or `/jobs event` | Real part-time jobs, already checked (same feed as the SafeJobs page) |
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
4. For screenshots, install Tesseract once: `brew install tesseract` (Mac) or the
   [Windows installer](https://github.com/UB-Mannheim/tesseract/wiki). Without it the bot still works on text.

## Run (from the repo root)
```
python bot/telegram_bot.py
```
No server or public URL needed (it polls Telegram). Only **one** copy of the bot can run per token.

## How it fits with the website
```
Telegram bot ─┐                                   ┌─ Website: Check page (+ screenshot upload, Report button)
              ├─► backend/service.py ─► data/reports.db ◄─┤
FastAPI API ──┘   (same engine)        (shared reports)   └─ Website: 📡 Live Reports (refreshes every 5 s)
```
A report made in Telegram shows up on the **Live Reports** page within 5 seconds, and makes the
next check of the same (or a reworded) message say *"Seen before"*.

## Group chats (optional)
Add the bot to a group. It stays silent unless a message is **RED**.
For it to read group messages: @BotFather → `/setprivacy` → choose the bot → **Disable**.

## Demo script
1. Forward the "concert crew $500/week" ad → 🔴 RED + timeline → tap **📣 Report it**.
2. Forward a reworded copy → *"👥 Seen before: reported 1 time"* + *"🚩 @handle was reported"*.
3. Show the **📡 Live Reports** page on the laptop: the report and the handle appear live.

## Privacy
Reported messages are stored in `data/reports.db` (git-ignored). The bot never messages anyone
except the person who wrote to it.
