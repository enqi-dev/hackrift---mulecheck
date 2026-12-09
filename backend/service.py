"""One place that joins the checker and the reports database.

Used by the FastAPI app (backend/main.py) and the Telegram bot (bot/telegram_bot.py),
so both give exactly the same answer and share the same reports.
"""
from sklearn.feature_extraction.text import TfidfVectorizer

from .engine import QUESTIONS, SAFE_REPLY, MuleCheckEngine
from .reports import ReportStore


class MuleCheckService:
    def __init__(self, engine: MuleCheckEngine = None, store: ReportStore = None):
        self.engine = engine or MuleCheckEngine()   # trains once (a few seconds)
        self.store = store or ReportStore()
        # Character-level matcher for "seen before": survives rewording, typos and "acct" vs "account"
        self.match_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True,
                                         min_df=2).fit(self.engine.df["text"].str.lower())

    def check(self, text: str, handle: str = None) -> dict:
        result = self.engine.check(text)
        seen = self.store.lookup(text, self.match_vec, [handle] if handle else [])
        result.update(seen)
        # Someone else already reported this exact recruiter -> never show GREEN
        if seen["handle_reports"] and result["level"] == "GREEN":
            result["level"] = "AMBER"
            result["questions"] = QUESTIONS
            result["safe_reply"] = result["safe_reply"] or SAFE_REPLY
            result["reasons"].insert(0, {"label": "This contact was reported by other users",
                                         "evidence": ", ".join(seen["handle_reports"])})
        return result

    def report(self, text: str, handle: str = None, channel: str = "web") -> dict:
        result = self.engine.check(text)
        rid = self.store.add(text, [handle] if handle else [], result["level"],
                             result.get("behaviours", []), channel)
        return {"id": rid, **self.store.lookup(text, self.match_vec, [handle] if handle else [])}
