#!/usr/bin/env python3
"""
MuleCheck data prep.

Usage:
    python3 scripts/prepare_data.py data/final/mulecheck_data.csv data/ml [--seed 42] [--baseline]
    python3 scripts/prepare_data.py MULECHECK.xlsx OUT_DIR [--baseline]   (older workbook format)

Reads either the schema CSV (see SCHEMA.md) or the 'train' and 'test' sheets of the
older workbook, and writes:

  mulecheck_clean.csv     canonical data: id,text,label,mule_behaviours,source,
                          label_source,channel,source_url,reason,scam_type
  mulecheck_ml_ready.csv  disposable ML file: split, cleaned text, y_mule (0/1),
                          6 behaviour flags. Regenerate it any time.
  splits.json             the random seed, split sizes and the rule used

Split rule (no split column in the canonical data):
  test  = real_case rows and anything with label_source == "human" (real data only)
  val   = ~15% of the remaining TEMPLATE GROUPS, picked at random with --seed
  train = the rest
The same seed always gives the same split. Change --seed to get a different one.
Rows that share a template (same normalised first 80 chars) always land in the
same split, so near-duplicates cannot leak from train into val.

--baseline needs scikit-learn. It trains a style-only model (length, emoji count,
newlines, URL) to show how much of the label is explained by formatting alone.
"""
import sys, re, csv, json, random
from urllib.parse import urlparse
import openpyxl

SEED = 42          # default random seed (override with --seed N)
VAL_PCT = 15
MAXLEN = 600  # truncate cleaned text so length is not a giveaway

BEHAVIOURS = {  # canonical phrase -> ML flag column
    "receive and pass on money": "b_receive_pass_on",
    "hand over bank account or card": "b_hand_over_account",
    "give singpass/otp/nric": "b_singpass_otp_nric",
    "sell or register sim cards": "b_sell_sim",
    "collect or deliver cash or parcels": "b_collect_deliver",
    "open accounts for someone": "b_open_accounts",
}
FLAGS = list(BEHAVIOURS.values())

EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍]")
URL = re.compile(r"https?://\S+|\bt\.me/\S+|\bwww\.\S+", re.I)
PHONE = re.compile(r"(?<!\d)(?:\+?65[\s-]?)?[689]\d{3}[\s-]?\d{4}(?!\d)")
HANDLE = re.compile(r"(?<!\w)@\w{3,}")


def clean(text):
    t = text or ""
    t = re.sub(r"\[?TELEGRAM CHANNEL:?\s*\[?HANDLE\]?\]?", " [HANDLE] ", t, flags=re.I)
    t = URL.sub(" [URL] ", t)
    t = PHONE.sub(" [PHONE] ", t)
    t = HANDLE.sub(" [HANDLE] ", t)
    t = EMOJI.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > MAXLEN:
        t = t[:MAXLEN].rsplit(" ", 1)[0]
    return t


def group_key(text):
    t = re.sub(r"\[[A-Z]+\]", " ", clean(text).lower())
    t = re.sub(r"\d+", "n", t)
    return re.sub(r"\W+", " ", t).strip()[:80]


def parse_behaviours(s):
    out = []
    s = s or ""
    if s.strip().startswith("["):          # schema format: JSON list
        try:
            return [b.strip().lower() for b in json.loads(s) if b.strip().lower() in BEHAVIOURS]
        except ValueError:
            pass
    for b in s.split(";"):
        b = b.strip().lower()
        if b in BEHAVIOURS:
            out.append(b)
    return out


def channel_and_url(row):
    if row.get("channel"):                 # schema format already has these columns
        return row["channel"], row.get("source_url") or ""
    note = str(row.get("note") or "")
    m = re.search(r"https?://\S+", note)
    url = m.group(0) if m else ""
    src = row["source"]
    if src == "telegram_real":
        return (note.split()[0] if note.split() else "telegram"), url
    if src == "real_case":
        return (urlparse(url).netloc or "news"), url
    return {"adaption_invent": "generated", "emscad_kaggle": "emscad"}.get(src, src), url


def load(wb, name):
    rows = list(wb[name].iter_rows(values_only=True))
    hdr = list(rows[0])
    return [dict(zip(hdr, r)) for r in rows[1:] if r and r[hdr.index("id")]]


def load_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f) if r.get("id") and r.get("label") in ("RED", "GREEN", "AMBER")]


def is_test(row):
    return row["source"] == "real_case" or row["label_source"] == "human"


def random_val_groups(rows, seed):
    """Shuffle the template groups with the seed and take ~VAL_PCT% of them for val."""
    groups = sorted({group_key(r["text"]) for r in rows if not is_test(r)})
    random.Random(seed).shuffle(groups)
    return set(groups[: round(len(groups) * VAL_PCT / 100)])


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    xlsx, out = sys.argv[1], sys.argv[2].rstrip("/")
    import os
    os.makedirs(out, exist_ok=True)
    if xlsx.lower().endswith(".csv"):
        rows = load_csv(xlsx)
    else:
        wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
        rows = load(wb, "train") + load(wb, "test")

    seed = int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else SEED
    val_groups = random_val_groups(rows, seed)
    canon, ml, splits = [], [], {"train": [], "val": [], "test": []}
    for r in rows:
        beh = parse_behaviours(r.get("mule_behaviours"))
        ch, url = channel_and_url(r)
        reason = str(r.get("reason") or "")
        reason = "" if reason.lower() == "nan" else reason
        canon.append({
            "id": r["id"], "text": r["text"], "label": r["label"],
            "mule_behaviours": json.dumps(beh), "source": r["source"],
            "label_source": r["label_source"], "channel": ch,
            "source_url": url, "reason": reason,
            "scam_type": r.get("scam_type") or "job_ad",
        })
        sp = "test" if is_test(r) else ("val" if group_key(r["text"]) in val_groups else "train")
        splits[sp].append(r["id"])
        flags = {BEHAVIOURS[b]: 1 for b in beh}
        ml.append({
            "id": r["id"], "split": sp, "text_clean": clean(r["text"]),
            "y_mule": 1 if r["label"] == "RED" else 0,
            **{f: flags.get(f, 0) for f in FLAGS},
            "source": r["source"], "label_source": r["label_source"],
            "scam_type": r.get("scam_type") or "job_ad",
        })

    with open(f"{out}/mulecheck_clean.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(canon[0])); w.writeheader(); w.writerows(canon)
    with open(f"{out}/mulecheck_ml_ready.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(ml[0])); w.writeheader(); w.writerows(ml)
    with open(f"{out}/splits.json", "w") as f:
        json.dump({"seed": seed, "val_pct": VAL_PCT,
                   "sizes": {k: len(v) for k, v in splits.items()},
                   "rule": __doc__.split("Split rule")[1].split("--baseline")[0].strip()}, f, indent=1)

    print({k: len(v) for k, v in splits.items()})
    if "--baseline" in sys.argv:
        baseline(ml, {r["id"]: r["text"] for r in rows})


def baseline(ml, orig):
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.feature_extraction.text import TfidfVectorizer

    def style(i):
        t = orig[i] or ""
        return [np.log1p(len(t)), len(EMOJI.findall(t)), t.count("\n"), int(bool(URL.search(t)))]

    sp = {s: [r for r in ml if r["split"] == s] for s in ("train", "val", "test")}
    y = {s: np.array([r["y_mule"] for r in v]) for s, v in sp.items()}
    X = {s: np.array([style(r["id"]) for r in v]) for s, v in sp.items()}
    m = LogisticRegression(max_iter=1000).fit(X["train"], y["train"])
    print("STYLE-ONLY  val accuracy: %.3f | recall on real test RED: %.3f"
          % (m.score(X["val"], y["val"]), m.score(X["test"], y["test"])))
    vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
    T = {s: [r["text_clean"] for r in v] for s, v in sp.items()}
    Xt = vec.fit_transform(T["train"])
    m2 = LogisticRegression(max_iter=2000, class_weight="balanced").fit(Xt, y["train"])
    print("TF-IDF TEXT val accuracy: %.3f | recall on real test RED: %.3f"
          % (m2.score(vec.transform(T["val"]), y["val"]), m2.score(vec.transform(T["test"]), y["test"])))


if __name__ == "__main__":
    main()
