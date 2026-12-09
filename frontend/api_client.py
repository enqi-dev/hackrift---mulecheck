"""Thin client for the MuleCheck backend.

Three modes, picked automatically:
  1. API   - MULECHECK_API_URL is set (e.g. http://localhost:8000): call the FastAPI backend
  2. LOCAL - no URL, but ../backend exists: run the same engine inside this app
             (one command, no second terminal needed)
  3. MOCK  - neither works: keyword rules below, so the UI never breaks

Agreed /check contract
----------------------
POST {API}/check   body: {"text": "<ad text>"}
returns:
{
  "level":      "RED" | "AMBER" | "GREEN",
  "score":      0-100,
  "reasons":    [{"label": str, "evidence": str}],
  "questions":  [str],            # shown for AMBER
  "timeline":   [{"step": str, "detail": str}],   # shown for RED
  "safe_reply": str,              # message to back out safely
  "seen_count": int               # times this (or a similar) ad was reported
}
"""
import os
import re
import sys

import requests

API_URL = os.getenv("MULECHECK_API_URL", "").rstrip("/")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_engine = None
_engine_error = None


def get_engine():
    """Load the real engine once (trains in a few seconds). None if it can't load."""
    global _engine, _engine_error
    if _engine is None and _engine_error is None:
        try:
            if ROOT not in sys.path:
                sys.path.insert(0, ROOT)
            from backend.engine import MuleCheckEngine
            _engine = MuleCheckEngine()
        except Exception as e:  # missing packages or data
            _engine_error = str(e)
    return _engine

TIMELINE = [
    ("Money arrives", "Scam money lands in your bank account."),
    ("Account frozen", "The bank freezes your account and restricts your services."),
    ("Police investigation", "You are called in as a suspected money mule."),
    ("Charged", "You can be charged under the CDSA. Penalties can include jail, fines or caning."),
]

SAFE_REPLY = (
    "Hi, thanks for the offer but I'm not comfortable with this. "
    "I won't be using my bank account, SIM or Singpass for anyone else. "
    "Please don't contact me again."
)

# (label, regex) - always RED. Mock only; the real rules live in the backend.
MULE_RULES = [
    ("Receive and pass on money through your account",
     r"(receive|transfer|forward).{0,40}(money|funds|payment)|per transfer"),
    ("Hand over your bank account, card or login",
     r"(bank|atm|debit) (account|card)|internet banking|\bpaynow\b"),
    ("Give away your Singpass, OTP or NRIC",
     r"singpass|\botp\b|\bnric\b(?!\w)"),
    ("Sell or register SIM cards", r"\bsim\b.{0,20}(card|register|sell)|register.{0,20}\bsim\b"),
    ("Collect or deliver cash or parcels", r"(collect|deliver|pick ?up).{0,30}(cash|parcel|package)"),
    ("Open accounts for someone", r"open.{0,20}(account|crypto|wallet)"),
]
PRESSURE = r"urgent|limited slots|don'?t tell|confidential|no experience|easy money|dm now|act now"
CONTACT_ONLY = r"@\w+"


def _mock_check(text: str) -> dict:
    low = text.lower()
    reasons = []
    for label, pat in MULE_RULES:
        m = re.search(pat, low)
        if m:
            reasons.append({"label": label, "evidence": m.group(0)})
    mule = bool(reasons)

    soft = []
    m = re.search(PRESSURE, low)
    if m:
        soft.append({"label": "Pressure or secrecy wording", "evidence": m.group(0)})
    if re.search(CONTACT_ONLY, low) and not re.search(r"address|interview|pte|ltd", low):
        soft.append({"label": "Only a chat handle, no company or interview",
                     "evidence": re.search(CONTACT_ONLY, low).group(0)})
    pay = re.search(r"\$\s?(\d{2,5})\s*(?:/|per)\s*(day|week|hour|hr)", low)
    if pay and (pay.group(2).startswith("h") and int(pay.group(1)) > 40
                or pay.group(2) == "day" and int(pay.group(1)) > 300
                or pay.group(2) == "week" and int(pay.group(1)) > 700):
        soft.append({"label": "Pay far above normal for part-time work", "evidence": pay.group(0)})

    score = min(100, (60 if mule else 0) + 25 * len(soft) + (10 * len(reasons) if mule else 0))
    level = "RED" if mule or score >= 60 else "AMBER" if score >= 25 else "GREEN"
    return {
        "level": level,
        "score": score,
        "reasons": reasons + soft,
        "questions": [
            "What is the company's full name, UEN and address?",
            "Can I interview in person or on video before starting?",
            "Will I ever handle money, parcels or accounts that are not mine?",
        ] if level == "AMBER" else [],
        "timeline": [{"step": s, "detail": d} for s, d in TIMELINE] if level == "RED" else [],
        "safe_reply": SAFE_REPLY if level != "GREEN" else "",
        "seen_count": 14 if level == "RED" else 0,
    }


def check_ad(text: str) -> dict:
    if API_URL:
        r = requests.post(f"{API_URL}/check", json={"text": text}, timeout=30)
        r.raise_for_status()
        return r.json()
    eng = get_engine()
    return eng.check(text) if eng else _mock_check(text)


def mode() -> str:
    if API_URL:
        return "api"
    return "local" if get_engine() else "mock"


def using_mock() -> bool:
    return mode() == "mock"
