"""Shared reports database: the "seen before" network effect.

Every time someone taps "Report" (in Telegram or on the web), the message and any
recruiter handles go into one SQLite file. When a new message comes in we check:
  - how many reported messages look like it (TF-IDF similarity, so rewording still matches)
  - how many times each recruiter handle in it was reported

The Telegram bot, the API and the Streamlit dashboard all read the same file.
"""
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from sklearn.metrics.pairwise import cosine_similarity

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.getenv("MULECHECK_DB", os.path.join(ROOT, "data", "reports.db"))

SIMILAR = 0.45   # char n-grams: reworded copies score ~0.48-1.0, different scams < 0.3

HANDLE_RE = re.compile(r"(?<![\w.])@([a-z]\w{3,31})|t(?:elegram)?\.me/([a-z]\w{3,31})", re.I)
PHONE_RE = re.compile(r"(?:\+?65[\s-]?)?\b([689]\d{3})[\s-]?(\d{4})\b")


def extract_handles(text: str) -> list[str]:
    """Recruiter contacts written inside the message: @handles, t.me links, SG phone numbers."""
    found = []
    for m in HANDLE_RE.finditer(text or ""):
        found.append("@" + (m.group(1) or m.group(2)).lower())
    for m in PHONE_RE.finditer(text or ""):
        found.append("+65" + m.group(1) + m.group(2))
    return list(dict.fromkeys(h for h in found if h not in ("@mulecheckbot",)))


def _now():
    return datetime.now(timezone.utc)


class ReportStore:
    def __init__(self, path: str = DB_PATH):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                level TEXT,
                behaviours TEXT,
                channel TEXT,            -- 'telegram' or 'web'
                created_at TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS report_handles (
                report_id INTEGER NOT NULL,
                handle TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_handle ON report_handles(handle)")

    def _db(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    # ------------------------------------------------------------------
    def add(self, text: str, handles=(), level: str = "", behaviours=(), channel: str = "web") -> int:
        handles = list(dict.fromkeys([h.lower() for h in handles if h] + extract_handles(text)))
        with self._db() as db:
            cur = db.execute(
                "INSERT INTO reports(text, level, behaviours, channel, created_at) VALUES (?,?,?,?,?)",
                (text, level, ",".join(behaviours), channel, _now().isoformat()))
            rid = cur.lastrowid
            db.executemany("INSERT INTO report_handles(report_id, handle) VALUES (?,?)",
                           [(rid, h) for h in handles])
        return rid

    def lookup(self, text: str, vectorizer, handles=()) -> dict:
        """How often this message (or a reworded copy) and its handles were reported."""
        handles = list(dict.fromkeys([h.lower() for h in handles if h] + extract_handles(text)))
        week_ago = (_now() - timedelta(days=7)).isoformat()
        with self._db() as db:
            rows = db.execute("SELECT text, created_at FROM reports").fetchall()
            handle_counts = {}
            for h in handles:
                n = db.execute("SELECT COUNT(*) FROM report_handles WHERE handle = ?", (h,)).fetchone()[0]
                if n:
                    handle_counts[h] = n
        total = week = 0
        best = 0.0
        if rows:
            sims = cosine_similarity(vectorizer.transform([(text or "").lower()]),
                                     vectorizer.transform([r["text"].lower() for r in rows])).ravel()
            for r, s in zip(rows, sims):
                if s >= SIMILAR:
                    total += 1
                    week += r["created_at"] >= week_ago
            best = float(sims.max())
        return {"reports_total": total, "reports_7d": week, "best_match": round(best, 2),
                "handles": handles, "handle_reports": handle_counts}

    def reported_handles(self) -> set:
        with self._db() as db:
            return {r[0] for r in db.execute("SELECT DISTINCT handle FROM report_handles")}

    # ------------------------------------------------------------------
    def stats(self) -> dict:
        """Numbers for the live dashboard."""
        with self._db() as db:
            total = db.execute("SELECT COUNT(*) FROM reports").fetchone()[0]
            today = db.execute("SELECT COUNT(*) FROM reports WHERE created_at >= ?",
                               ((_now() - timedelta(days=1)).isoformat(),)).fetchone()[0]
            top = db.execute("""SELECT h.handle, COUNT(*) AS n, MAX(r.created_at) AS last_seen
                                FROM report_handles h JOIN reports r ON r.id = h.report_id
                                GROUP BY h.handle ORDER BY n DESC, last_seen DESC
                                LIMIT 10""").fetchall()
            recent = db.execute("""SELECT r.id, r.text, r.level, r.behaviours, r.channel, r.created_at,
                                   GROUP_CONCAT(h.handle, ' ') AS handles
                                   FROM reports r LEFT JOIN report_handles h ON h.report_id = r.id
                                   GROUP BY r.id ORDER BY r.id DESC LIMIT 20""").fetchall()
            beh = db.execute("SELECT behaviours FROM reports WHERE behaviours != ''").fetchall()
            senders = db.execute("SELECT COUNT(DISTINCT handle) FROM report_handles").fetchone()[0]
        counts = {}
        for (b,) in beh:
            for x in b.split(","):
                counts[x] = counts.get(x, 0) + 1
        return {"total": total, "last_24h": today,
                "senders_total": senders,
                "top_handles": [dict(r) for r in top],
                "recent": [dict(r) for r in recent],
                "behaviours": dict(sorted(counts.items(), key=lambda kv: -kv[1]))}
