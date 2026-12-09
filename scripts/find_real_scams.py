"""
MuleCheck - find REAL Singapore job scam / money mule examples with Exa.

Setup (once):
  pip install exa_py
  Add to config.py:  EXA_API_KEY = "your-exa-key"

Run (from the project folder):
  python scripts/find_real_scams.py              # money mule job scams (default)
  python scripts/find_real_scams.py --topic love # love / romance scams

Output:
  data/exa_search_results_original.csv -> pages to review. A teammate reads each one and copies
  the actual scam message text into the "scam_message (fill in)" column.
"""
import os as _os, sys as _sys
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.chdir(_ROOT)            # always run from the project root
_sys.path.insert(0, _ROOT)  # so config.py in the root can be found

import os
import pandas as pd
from exa_py import Exa
from config import EXA_API_KEY

exa = Exa(EXA_API_KEY)

JOB_SEARCHES = [
    # official sources
    ("job scam Telegram bank account money mule", ["scamshield.gov.sg", "police.gov.sg"]),
    ("concert crew job scam Telegram Carousell", ["scamshield.gov.sg", "police.gov.sg", "ask.gov.sg"]),
    ("police advisory job scam messaging platforms handing over cash", ["police.gov.sg"]),
    ("sell Singpass SIM card money mule youth arrested", ["police.gov.sg"]),
    # news
    ("Singapore teen money mule job offer Telegram lend bank account", ["mothership.sg", "straitstimes.com", "channelnewsasia.com", "todayonline.com"]),
    ("Singapore part-time job scam message screenshot bank account transfer", ["mothership.sg", "straitstimes.com", "channelnewsasia.com", "stomp.sg"]),
    # people asking "is this legit?"
    ("is this job legit Telegram use my bank account Singapore", ["reddit.com", "forums.hardwarezone.com.sg"]),
    ("part time job asked for my bank account Singpass Singapore scam", ["reddit.com", "forums.hardwarezone.com.sg"]),
]

LOVE_SEARCHES = [
    ("internet love scam victim asked to receive and transfer money bank account", ["police.gov.sg", "scamshield.gov.sg"]),
    ("love scam money mule Singapore charged romance", ["police.gov.sg", "straitstimes.com", "channelnewsasia.com"]),
    ("online romance scam Singapore victim lost dating app", ["straitstimes.com", "channelnewsasia.com", "mothership.sg", "stomp.sg"]),
    ("police advisory internet love scam", ["police.gov.sg"]),
    ("met online boyfriend girlfriend asked me to help receive money Singapore", ["reddit.com", "forums.hardwarezone.com.sg"]),
]

import sys
TOPIC = "love" if "--topic" in sys.argv and sys.argv[-1] == "love" else "job"
SEARCHES = LOVE_SEARCHES if TOPIC == "love" else JOB_SEARCHES
OUTFILE = ("data/exa_love_scam_results_original.csv" if TOPIC == "love"
           else "data/exa_search_results_original.csv")

rows = []
for query, domains in SEARCHES:
    try:
        res = exa.search_and_contents(  # works; Exa may show a harmless DeprecationWarning
            query,
            num_results=10,
            include_domains=domains,
            start_published_date="2024-01-01",
            text={"max_characters": 3000},
        )
    except Exception as e:
        print(f"Search failed: {query} -> {e}")
        continue
    for r in res.results:
        rows.append({
            "query": query,
            "title": r.title,
            "url": r.url,
            "published": getattr(r, "published_date", ""),
            "page_text": (r.text or "")[:3000],
            "scam_message (fill in)": "",
            "label (fill in)": "",
            "notes": "",
        })
    print(f"{len(res.results):>3} results  |  {query}")

df = pd.DataFrame(rows).drop_duplicates("url")
os.makedirs("data", exist_ok=True)
df.to_csv(OUTFILE, index=False, encoding="utf-8-sig")
print(f"\nSaved {len(df)} pages to {OUTFILE}")
