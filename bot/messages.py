"""Every word MuleCheck says to a user, in one place.

Both the Telegram bot (bot/telegram_bot.py) and the website (frontend/)
import from here, so the bot and the site can never drift apart.
Plain strings only: the bot wraps them in Telegram HTML, the site in markdown/HTML.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.engine import LOVE_SAFE_REPLY, SAFE_REPLY, TIMELINE  # noqa: E402

BOT_HANDLE = "@MuleCheckBot"
BOT_URL = "https://t.me/MuleCheckBot"
SCAMSHIELD_URL = "https://www.scamshield.gov.sg/"
HELPLINE = "1799"          # Anti-Scam Helpline
EMERGENCY = "999"

EMOJI = {"RED": "🔴", "AMBER": "🟠", "GREEN": "🟢"}
TITLE = {"RED": "Likely money mule / scam",
         "AMBER": "Could be real, check the terms first",
         "GREEN": "Looks normal"}

# ---------------------------------------------------------------- help (/help)
HELP_NOW = [
    ("Stop", "Stop all transfers and stop replying to the recruiter."),
    ("Don't delete", "Don't delete the chats. Screenshot them as evidence."),
    ("Call your bank", "Tell them your account may be misused."),
    ("Change passwords", "Change your Singpass and banking passwords."),
    ("Report", "Report to the police (police.gov.sg, or 999 if urgent) and call the "
               "Anti-Scam Helpline 1799."),
    ("Tell a trusted adult", "You are not the first person this has happened to."),
]
HELP_DISCLAIMER = "MuleCheck gives guidance, not legal advice."
HELP_HEAD = "Already said yes? You can still act."

WELCOME = (
    "Got a job offer or a message asking you to use your bank account, Singpass or SIM?\n\n"
    "Forward it to me, paste it, or send a screenshot. I'll tell you if it's a "
    "money mule trap and what would happen to you.\n\n"
    "/jobs  real part-time jobs, already checked (try /jobs event)\n"
    "/practice  chat with a fake recruiter and spot the tricks\n"
    "/help  already said yes? what to do now"
)

SHORT_TEXT_HINT = "Forward me the whole job ad or chat message, or send a screenshot."
PRACTICE_INTRO = (
    "Practice mode\nI'll pretend to be a scammer. Reply like you normally would, "
    "and watch for the warning signs. Type /stop to quit.\n\n"
    "Training only. Nothing here is a real offer."
)

# ------------------------------------------------------------- practice (/practice)
PRACTICE = {
    "job": {
        "name": "💼 Telegram job recruiter",
        "script": [
            "Hi! I saw your profile. Want to earn $300 a day, no experience needed?",
            "Easy job. You just lend me your bank account to receive some payments. 😊",
            "Don't worry, it's safe. Send me your Singpass login and OTP so I can set it up.",
            "Slots are limited, I need an answer in 10 minutes. Don't tell your parents, it's confidential.",
        ],
        "signs": ["Promises high pay for no experience", "Asks to use your bank account",
                  "Asks for Singpass or OTP", "Pressure and secrecy"],
    },
    "love": {
        "name": "💔 Online partner (love scam)",
        "script": [
            "Good morning dear ❤️ I can't stop thinking about you. I'm an engineer working overseas.",
            "My company pays me from abroad but my bank here is blocked. Can I send the money to your account?",
            "Then just transfer it to my agent, and keep some for yourself. I trust only you.",
            "Please don't tell your family yet, they won't understand us. I need it done today.",
        ],
        "signs": ["Never met in person, quick 'love'", "Wants to use your bank account",
                  "Asks you to pass the money on", "Pressure and secrecy"],
    },
}

def practice_end(scenario: str) -> str:
    s = PRACTICE[scenario]
    signs = "\n".join(f"Message {i}: {x}" for i, x in enumerate(s["signs"], 1))
    return ("End of practice. Here are the tricks they used:\n\n" + signs +
            "\n\nIn real life: don't reply, block them, and report. "
            "Forward me any real message to check it, or /practice to try again.")


# ------------------------------------------------------------------ safe replies
SAFE_REPLY_TEXT = SAFE_REPLY               # "Hi, thanks for the offer but ..."
LOVE_SAFE_REPLY_TEXT = LOVE_SAFE_REPLY     # "I care about you, but ..."
SAFE_REPLY_HINT = "Copy and send this, then block them:"

REPORT_THANKS_FIRST = ("Reported. The next person who gets this message will be warned. "
                       "To also tell the police, report it on ScamShield or call 1799.")
REPORT_THANKS_AGAIN = "You're the first to report it. Thank you!"
