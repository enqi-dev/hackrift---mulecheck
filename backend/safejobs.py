"""SafeJobs feed: real SG part-time ads from public Telegram channels, each one checked.

Shared by the website (SafeJobs page) and the Telegram bot (/jobs), so both show the same jobs.
  GREEN -> shown
  AMBER -> shown, with the questions to ask first
  RED   -> blocked
And it's live: if users report a recruiter's handle, that recruiter's ads are blocked too.
"""
import os

import pandas as pd

from .reports import extract_handles

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FINAL = os.path.join(ROOT, "data", "final")


def load_ads() -> pd.DataFrame:
    main = pd.read_csv(os.path.join(FINAL, "mulecheck_data.csv"), keep_default_na=False)
    ads = main[main["source"] == "telegram_real"]
    unsure = os.path.join(FINAL, "needs_human_label.csv")
    if os.path.exists(unsure):
        ads = pd.concat([ads, pd.read_csv(unsure, keep_default_na=False)], ignore_index=True)
    return ads.drop_duplicates("text").reset_index(drop=True)


class SafeJobsFeed:
    def __init__(self, service):
        """service: backend.service.MuleCheckService (checks every ad once, a few seconds)."""
        self.service = service
        rows = []
        for _, a in load_ads().iterrows():
            res = service.engine.check(a["text"])
            rows.append({"text": a["text"], "channel": a.get("channel", ""), "level": res["level"],
                         "score": res["score"], "reasons": res["reasons"], "questions": res["questions"],
                         "handles": extract_handles(a["text"])})
        self.df = pd.DataFrame(rows).sort_values("score", kind="stable").reset_index(drop=True)

    def jobs(self, levels=("GREEN", "AMBER"), search: str = "") -> pd.DataFrame:
        """Ads to show, with a live 'reported' column (recruiter handle reported by users)."""
        reported = self.service.store.reported_handles()
        df = self.df.copy()
        df["reported"] = df["handles"].apply(lambda hs: [h for h in hs if h in reported])
        df.loc[df["reported"].str.len() > 0, "level"] = "RED"   # reported recruiter -> blocked
        df = df[df["level"].isin(levels)]
        if search:
            df = df[df["text"].str.contains(search, case=False, regex=False)]
        return df

    def counts(self) -> dict:
        reported = self.service.store.reported_handles()
        by_report = int(self.df["handles"].apply(lambda hs: any(h in reported for h in hs)).sum())
        live = self.jobs(("GREEN", "AMBER", "RED"))["level"].value_counts()
        return {"GREEN": int(live.get("GREEN", 0)), "AMBER": int(live.get("AMBER", 0)),
                "RED": int(live.get("RED", 0)), "blocked_by_reports": by_report}
