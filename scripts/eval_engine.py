"""Score the REAL engine (model + rules + thresholds) on held-out sets and print RED/AMBER/GREEN counts.

    python scripts/eval_engine.py

The engine is trained WITHOUT the 46 real police/news cases, so they are a fair test. Sets:
  benign chat      data/eval/benign_chat_test.csv   all GREEN; every RED here is a public false alarm
  probes RED/GREEN data/eval/probes.csv             hand-written ads and chats
  real cases       the 46 police/news cases         all RED
  real GREEN ads   telegram_real + emscad_kaggle    in-sample for the model, so this mainly tests the rules
Needs pandas and scikit-learn (backend/requirements.txt).
"""
import csv
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def read(name):
    return list(csv.DictReader(open(os.path.join(ROOT, "data", "eval", name), encoding="utf-8")))


def evaluate(engine, rows, show=True):
    """engine needs .check(text); rows come from backend.engine.read_training_rows()."""
    level = lambda texts: Counter(engine.check(t)["level"] for t in texts)
    probes = read("probes.csv")
    sets = {
        "benign chat (all GREEN)": level(r["text"] for r in read("benign_chat_test.csv")),
        "probes RED": level(r["text"] for r in probes if r["y_mule"] == "1"),
        "probes GREEN": level(r["text"] for r in probes if r["y_mule"] == "0"),
        "real cases (all RED)": level(r["text"] for r in rows if r["source"] == "real_case"),
        "real GREEN ads": level(r["text"] for r in rows if r["source"] in ("telegram_real", "emscad_kaggle")),
    }
    if show:
        print(f"{'set':26}{'n':>5}{'RED':>6}{'AMBER':>7}{'GREEN':>7}")
        for name, c in sets.items():
            print(f"{name:26}{sum(c.values()):5}{c['RED']:6}{c['AMBER']:7}{c['GREEN']:7}")
    return sets


def main():
    import pandas as pd
    from backend.engine import MuleCheckEngine, read_training_rows
    rows = read_training_rows()
    train = pd.DataFrame([r for r in rows if r["source"] != "real_case"])
    evaluate(MuleCheckEngine(df=train), rows)


if __name__ == "__main__":
    main()
