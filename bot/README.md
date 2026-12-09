# MuleCheck on Telegram

Two programs. Both work for users on Telegram web, desktop and mobile, because users only see messages.

| Program | What it does | Run |
|---|---|---|
| **Group bot** | Sits in groups. When someone posts a mule ad it replies under it with the reasons and two buttons ("What happens to you", "Safe reply"). Silent for normal chat and safe ads. In a private chat it checks anything you paste or forward. | `python -m bot.group_bot` |
| **Patrol** | Reads the public channels in `channels.txt`. GREEN ads go to the SafeJobs channel, AMBER ads go there with questions to ask, RED ads are held back and logged. | `python -m bot.patrol` |

## One-time setup
1. **Make the bot:** in Telegram open **@BotFather**, send `/newbot`, copy the token.
2. **Let it read groups:** @BotFather → `/setprivacy` → pick your bot → **Disable**. (Or make the bot a group admin.)
3. **Make the SafeJobs channel:** create a public channel, add the bot as an **admin** with "Post messages".
4. **Keys:** add to your private `config.py` (see `config_TEMPLATE.py`), or set as environment variables:
   ```
   BOT_TOKEN = "123456:ABC..."
   SAFEJOBS_CHANNEL = "@your_channel"
   ```
   Patrol also needs your existing `api_id` / `api_hash` and the `session.session` login from the collector.
5. **Install:** `pip install -r backend/requirements.txt` (engine) and, for Patrol, `pip install -r bot/requirements.txt`.

## Run (from the repo root)
```bash
python -m bot.group_bot            # then add the bot to a group and post a test ad
python -m bot.patrol --dry-run     # shows what Patrol would post, posts nothing
python -m bot.patrol --once        # one real pass
python -m bot.patrol               # keep running, every 5 minutes
```
Add `AMBER_REPLY=1` to make the group bot also answer AMBER ads. To use the FastAPI backend instead of loading the engine inside the bot, set `MULECHECK_API_URL=http://localhost:8000`.

## Rules the bots follow
- Group messages shorter than 40 characters, or without a pay/job/bank/Singpass cue, are never scored.
- One warning per group every 15 s, and the same ad only once per 24 h.
- Message text is not stored or logged. Only the result is kept in memory for the buttons.
- Patrol reads public channels only, slowly, and removes phone numbers from reposted ads. Each post links to the original.
- RED ads are not reported to ScamShield automatically. They go to `data/patrol_red_log.csv` for a person to report.

## Known limits
- A bot only sees groups it was added to. It cannot read private DMs between a user and a recruiter.
- A false RED in a group is a public mistake. Test on your own group first and watch `AMBER_REPLY` before turning it on.
- Not yet tested against live Telegram or the real engine; the logic was checked with a fake Telegram server and a stub scorer.
