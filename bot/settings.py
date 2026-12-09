"""Settings for the bots. Environment variables win; config.py (git-ignored) is the fallback.

  TELEGRAM_BOT_TOKEN token from @BotFather (same one bot/telegram_bot.py uses)  (required)
  SAFEJOBS_CHANNEL   e.g. @mulecheck_safejobs or -100123456789   (Patrol only)
  MULECHECK_API_URL  e.g. http://localhost:8000 - use the FastAPI backend
                     instead of loading the engine inside the bot (optional)
  AMBER_REPLY        1 = group bot also replies to AMBER ads (default 0: RED only)
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _from_config(name):
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    try:
        import config
        return getattr(config, name, None)
    except ImportError:
        return None


def get(name, default=None):
    value = os.getenv(name)
    if value in (None, ""):
        value = _from_config(name)
    return default if value in (None, "") else value


def require(name):
    value = get(name)
    if not value or str(value).startswith("PASTE_"):
        raise SystemExit(f"Missing {name}. Set it as an environment variable or in config.py (see config_TEMPLATE.py).")
    return str(value)
