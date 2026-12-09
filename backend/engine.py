"""MuleCheck engine: turns a message into RED / AMBER / GREEN.

Three layers, so every answer has a reason a youth can understand:
  1. Rules      - spot the 6 mule behaviours and quote the words that matched
  2. ML model   - TF-IDF + logistic regression trained on data/final/mulecheck_data.csv
                  plus the synthetic rows in data/ml/mulecheck_ml_ready_v3.csv (see read_training_rows)
                  (gives the score, and catches new wording the rules miss)
  3. Look-alike - finds the most similar RED example and real police/news case
                  (gives "seen_count" and a real case as proof)

Output follows the /check contract in frontend/api_client.py.
"""
import csv
import json
import os
import re

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics.pairwise import cosine_similarity

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "final", "mulecheck_data.csv")
DATA_V2 = os.path.join(ROOT, "data", "ml", "mulecheck_ml_ready_v2.csv")
DATA_V3 = os.path.join(ROOT, "data", "ml", "mulecheck_ml_ready_v3.csv")
COLUMNS = ["id", "text", "label", "source", "source_url", "scam_type"]


def read_training_rows(data_path: str = DATA, extra_path: str = None):
    """The main data file, plus the synthetic rows from the newest ml_ready file.

    v2 rewrites Invent mule ads into the real Telegram layout and adds RED/GREEN variants of
    real ads. v3 (a superset of v2) adds short benign chat and short mule chat, which cuts
    false alarms on ordinary messages that merely mention banks, NRIC, SIM cards or parcels
    (scripts/make_v2_data.py, scripts/make_v3_data.py). The main file keeps the real-case
    source URLs. extra_path defaults to v3, then v2; if neither exists the engine trains on
    the main file alone.
    """
    with open(data_path, encoding="utf-8", newline="") as f:
        rows = [{c: r.get(c, "") for c in COLUMNS} for r in csv.DictReader(f)]
    if extra_path is None:
        extra_path = next((p for p in (DATA_V3, DATA_V2) if os.path.exists(p)), None)
    if extra_path and os.path.exists(extra_path):
        known = {r["id"] for r in rows}
        with open(extra_path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["id"] not in known:        # original rows come from the main file
                    rows.append({"id": r["id"], "text": r["text_clean"],
                                 "label": "RED" if r["y_mule"] == "1" else "GREEN",
                                 "source": r["source"], "source_url": "", "scam_type": r["scam_type"]})
    return rows

# The 6 behaviours from SCHEMA.md -> (label shown to the user, regex)
BEHAVIOURS = {
    "receive and pass on money": (
        "Receive and pass on money through your account",
        r"(receive|transfer|forward|send|pass)\w*\b.{0,40}\b(money|funds|payments?|cash|it)\b.{0,40}\b(to|on|back)\b"
        r"|per transfer|keep \d+ ?%|\d+ ?% (commission|cut)|commission per",
    ),
    "hand over bank account or card": (
        "Hand over your bank account, card or login",
        r"(bank|atm|debit|credit) ?(account|card)s?\b.{0,40}(rent|lend|borrow|use|give|send|pass|hand)"
        r"|(rent|lend|borrow|use|give|send|pass|hand|sell|share|sharing|register)\w*\b.{0,30}(bank|atm|debit|credit) ?(account|card)"
        r"|internet banking (login|details|password|credentials)"
        r"|(card|login|password) ?(and|\+|&) ?pin|(give|send|share|tell|provide|hand)\w*\b.{0,25}\bpin\b"
        # an offer of money for an account, e.g. "$1,500 in exchange for a bank account"
        r"|\$\s?[\d,]+\s*(in exchange for|for|per|each)\s+(\w+\s+){0,3}?(bank accounts?|bank cards?|atm cards?|internet banking)"
        r"|\$\s?[\d,]+\s+to\s+(relinquish|surrender|give up|hand over|sell|lend|rent)\b",
    ),
    "give Singpass/OTP/NRIC": (
        "Give away your Singpass, OTP or NRIC",
        # a handover request, not just a mention ("my singpass app keeps logging me out" is fine)
        r"(share|send|give|provide|hand over|submit|forward|screenshot|photo of|key in|tell|pass|lend|sell|rent)\w*\b"
        r".{0,40}\b(singpass|otp|nric|2fa code|verification code)\b"
        r"|(need|require|want)\w* (your|ur|their)\b.{0,20}\b(singpass|otp|nric)\b"
        r"|\b(use|using) (your|ur)\b.{0,15}\b(singpass|otp|nric)\b"
        r"|your\b.{0,15}\b(singpass|nric|otp)\b.{0,25}\b(login|password|credentials|code)\b",
    ),
    "sell or register SIM cards": (
        "Sell or register SIM cards",
        # buying, selling or registering SIMs for someone else; "my new sim card" is your own
        r"(register|sell|buy|rent|collect|hand over|give|pass|sign up|activate|purchase)\w*\b.{0,40}(?<!my )(?<!my new )(?<!my prepaid )\bsims?\b"
        r"|(?<!my )\bsims?\b.{0,30}\b(in your name|under your name|per card|per sim)\b",
    ),
    "collect or deliver cash or parcels": (
        "Collect or deliver cash or parcels",
        # not "pick up my parcel" (your own)
        r"(collect|deliver|pick ?up|receive|re-?send|reship)\w*\b(?!.{0,8}\bmy\b).{0,30}\b(cash|parcels?|packages?)",
    ),
    "open accounts for someone": (
        "Open accounts for someone else",
        # opening accounts FOR someone ("open a savings account for my internship" is fine)
        r"open\w*\b.{0,40}\b(accounts?|wallets?)\b.{0,50}\b(for (me|us|him|her|them|someone|a friend|the company|our company|my boss)|on (our|my|his|her) behalf"
        r"|(give|send|pass|hand)\w* (me|us|them|the))"
        r"|\b(accounts?|wallets?)\b.{0,15}\byou open\b",
    ),
}
SOFT_SIGNALS = [
    ("Pressure or secrecy wording",
     r"urgent|limited slots?|don'?t tell|do not tell|confidential|secret|act now|dm now|asap|today only"),
    ("Easy money with no skills needed", r"no experience|easy money|no skills?|anyone can|work from phone"),
    ("Payment in crypto or gift cards", r"\busdt\b|crypto|bitcoin|gift ?cards?"),
]

TIMELINE = [
    {"step": "Money arrives", "detail": "Scam money lands in your bank account."},
    {"step": "Account frozen", "detail": "The bank freezes your account and restricts your services."},
    {"step": "Police investigation", "detail": "You are called in as a suspected money mule."},
    {"step": "Charged", "detail": "You can be charged under the CDSA. Penalties can include jail, fines or caning."},
]
QUESTIONS = [
    "What is the company's full name, UEN and address?",
    "Can I interview in person or on video before starting?",
    "Will I ever handle money, parcels or accounts that are not mine?",
]
SAFE_REPLY = (
    "Hi, thanks for the offer but I'm not comfortable with this. "
    "I won't be using my bank account, SIM or Singpass for anyone else. "
    "Please don't contact me again."
)
LOVE_SAFE_REPLY = (
    "I care about you, but I won't send, receive or move money for anyone I haven't met in person. "
    "If you really need help, please ask your family or the police where you are."
)
# Scam-awareness posts mention mule words to warn against them ("never share your OTP", "was charged for ...")
AWARE = re.compile(r"\b(scamshield|1799|scam alert|psa|police advisory|advisory|beware|be careful with|"
                   r"never (share|give|send|lend|sell|hand)|we (will )?never ask|(was|were|been) (charged|jailed|fined|arrested))\b")
LOVE_WORDS = r"\b(dear|darling|honey|baby|babe|love you|my love|sweetheart|meet you|our future)\b"


class MuleCheckEngine:
    def __init__(self, data_path: str = DATA, df: pd.DataFrame = None):
        """df lets the Results page train on the train split only (fair test)."""
        if df is None:
            df = pd.DataFrame(read_training_rows(data_path))
        df = df[df["label"].isin(["RED", "GREEN"])].reset_index(drop=True)
        self.df = df
        self.vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
        X = self.vec.fit_transform(df["text"].str.lower())
        self.clf = LogisticRegression(max_iter=2000, class_weight="balanced")
        self.clf.fit(X, (df["label"] == "RED").astype(int))
        self.X = X
        self.red_idx = np.where(df["label"] == "RED")[0]
        self.case_idx = np.where(df["source"] == "real_case")[0]

    # ------------------------------------------------------------------
    def _rules(self, low: str):
        hits = []
        for key, (label, pat) in BEHAVIOURS.items():
            m = re.search(pat, low)
            if m:
                hits.append({"behaviour": key, "label": label, "evidence": m.group(0).strip()})
        soft = []
        for label, pat in SOFT_SIGNALS:
            m = re.search(pat, low)
            if m:
                soft.append({"label": label, "evidence": m.group(0)})
        pay = re.search(r"\$\s?([\d,]{2,6})\s*(?:/|per|a|an)\s*(day|week|hour|hr|task)", low)
        if pay:
            amt, unit = int(pay.group(1).replace(",", "")), pay.group(2)
            if (unit in ("hour", "hr") and amt > 40) or (unit == "day" and amt > 300) \
                    or (unit == "week" and amt > 1200) or (unit == "task" and amt > 100):
                soft.append({"label": "Pay far above normal for part-time work", "evidence": pay.group(0)})
        if re.search(r"(?<![\w.])@\w{3,}(?!\.)|t\.me/|whatsapp|wa\.me", low) and not re.search(
                r"\b(address|interview|pte|ltd|uen)\b", low):
            soft.append({"label": "Only a chat contact, no company or interview", "evidence": "chat contact only"})
        return hits, soft

    def _similar(self, x):
        sims = cosine_similarity(x, self.X).ravel()
        seen = int((sims[self.red_idx] >= 0.5).sum())
        case = None
        if len(self.case_idx):
            j = self.case_idx[int(np.argmax(sims[self.case_idx]))]
            if sims[j] >= 0.12:
                r = self.df.iloc[j]
                case = {"text": r["text"][:300], "source_url": r["source_url"],
                        "scam_type": r["scam_type"], "similarity": round(float(sims[j]), 2)}
        return seen, case

    # ------------------------------------------------------------------
    def check(self, text: str) -> dict:
        low = (text or "").lower()
        x = self.vec.transform([low])
        prob = float(self.clf.predict_proba(x)[0, 1])
        hits, soft = self._rules(low)
        if hits and prob < 0.5 and AWARE.search(low):
            hits = []           # a warning about mules, not a mule request

        # Score: model gives the base; clear rule hits and warning signs push it up
        score = round(prob * 70 + 15 * min(len(hits), 2) + 8 * len(soft))
        score = max(0, min(100, score))
        # Love scam asking for YOUR money (SCHEMA.md: RED with no mule behaviour)
        if re.search(LOVE_WORDS, low) and re.search(
                r"(send|transfer|lend|wire|pay)\w*\b.{0,25}(\$|rs|usd|sgd|usdt|money|\d{3,})", low):
            soft.insert(0, {"label": "Someone you met online is asking you to send money",
                            "evidence": re.search(r"(send|transfer|lend|wire|pay)\w*\b.{0,25}", low).group(0)})
            love_money = True
        else:
            love_money = False
        if not hits and not love_money:
            score = min(score, 69)          # no clear mule action -> at most AMBER from score alone
        if (hits and prob >= 0.35) or love_money or prob >= 0.8 or score >= 70:
            level = "RED"
        elif hits or soft or prob >= 0.5 or score >= 35:
            level = "AMBER"
        else:
            level = "GREEN"
        if level == "RED":
            score = max(score, 70)

        reasons = [{"label": h["label"], "evidence": h["evidence"]} for h in hits] + soft
        if level != "GREEN" and not hits and prob >= 0.5:
            reasons.insert(0, {"label": "Wording is similar to known mule recruitment messages",
                               "evidence": f"model risk {round(prob * 100)}%"})

        seen, case = self._similar(x)
        is_love = bool(re.search(LOVE_WORDS, low))
        return {
            "level": level,
            "score": score,
            "reasons": reasons,
            "questions": QUESTIONS if level == "AMBER" else [],
            "timeline": TIMELINE if level == "RED" else [],
            "safe_reply": "" if level == "GREEN" else (LOVE_SAFE_REPLY if is_love else SAFE_REPLY),
            "seen_count": seen if level != "GREEN" else 0,
            # extra fields (the frontend can ignore them)
            "behaviours": [h["behaviour"] for h in hits],
            "model_probability": round(prob, 3),
            "similar_real_case": case if level != "GREEN" else None,
        }


if __name__ == "__main__":
    import sys
    eng = MuleCheckEngine()
    msg = " ".join(sys.argv[1:]) or "Earn $500/day! Just receive money in your bank account and transfer it to my boss. DM @fastcash"
    print(json.dumps(eng.check(msg), indent=2, ensure_ascii=False))
