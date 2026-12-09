"""
MuleCheck - build ONE data file that follows MuleCheck_schema.md.

Output (in data/final/):
  mulecheck_data.csv          -> schema file (RED / GREEN rows, ready for prepare_data.py)
  needs_human_label.csv       -> real Telegram ads the rules were unsure about.
                                 Label them by hand (label_source = human), then add them
                                 to mulecheck_data.csv. They become test rows.

Run from anywhere:  python scripts/make_schema_file.py
"""
import os as _os, sys as _sys
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.chdir(_ROOT)
_sys.path.insert(0, _ROOT)

import re
import json
import random
import pandas as pd

RAW, OUT = "data/raw", "data/final"
os = _os
os.makedirs(OUT, exist_ok=True)
random.seed(42)

BEHAVIOURS = ["receive and pass on money", "hand over bank account or card",
              "give Singpass/OTP/NRIC", "sell or register SIM cards",
              "collect or deliver cash or parcels", "open accounts for someone"]
COLUMNS = ["id", "text", "label", "mule_behaviours", "source", "label_source",
           "channel", "source_url", "reason", "scam_type"]
PHONE = re.compile(r"(\+65[\s-]?)?(?<!\d)[689]\d{3}[\s-]?\d{4}(?!\d)")
log = []


def clean_text(t):
    t = PHONE.sub("[PHONE]", str(t))
    t = re.sub(r"\[PHONE\](\s*\[PHONE\])+", "[PHONE]", t)
    return t.strip()


def behaviours_json(value):
    """Turn '; '-separated text into a JSON list of the 6 exact phrases."""
    found = []
    for part in re.split(r"[;,]", str(value or "")):
        p = part.strip().lower()
        if p == "collect or deliver cash":
            p = "collect or deliver cash or parcels"
        for b in BEHAVIOURS:
            if p == b.lower() and b not in found:
                found.append(b)
    return json.dumps(found, ensure_ascii=False)


def domain(url):
    m = re.match(r"https?://([^/]+)", str(url))
    return m.group(1) if m else ""


rows = []

# 1. Real Telegram ads ------------------------------------------------------
tg = pd.read_csv(os.path.join(RAW, "01_telegram_real_job_ads.csv"))
tg = tg[~tg["duplicate"].astype(bool)].dropna(subset=["text"])
tg_green = tg[tg["first_pass_risk"] == "GREEN"]
tg_unsure = tg[tg["first_pass_risk"] != "GREEN"]
for _, r in tg_green.iterrows():
    rows.append({"text": clean_text(r["text"]), "label": "GREEN", "mule_behaviours": "[]",
                 "source": "telegram_real", "label_source": "rules",
                 "channel": r["channel"], "source_url": r.get("post_link", ""), "reason": ""})
log.append(f"Telegram: {len(tg_green)} GREEN (rules). "
           f"{len(tg_unsure)} unsure ads moved to needs_human_label.csv")

# 2. Real mule cases (police / news) --------------------------------------
rc = pd.read_csv(os.path.join(RAW, "02_real_mule_cases_police_news.csv"))
for _, r in rc.iterrows():
    rows.append({"text": clean_text(r["offer_as_described"]), "label": "RED",
                 "mule_behaviours": behaviours_json(r["mule_behaviour"]),
                 "source": "real_case", "label_source": "police/news report",
                 "channel": domain(r["url"]), "source_url": r["url"],
                 "reason": r["what_happened"]})
log.append(f"Real job-ad cases: {len(rc)} RED (police/news report)")

# 2b. Real love scam cases (police / news) ---------------------------------
lv = pd.read_csv(os.path.join(RAW, "05_real_love_scam_cases.csv")).fillna("")
for _, r in lv.iterrows():
    rows.append({"text": clean_text(r["offer_as_described"]), "label": "RED",
                 "mule_behaviours": behaviours_json(r["mule_behaviour"]),
                 "source": "real_case", "label_source": "police/news report",
                 "channel": domain(r["url"]), "source_url": r["url"],
                 "reason": r["what_happened"], "scam_type": "love_scam"})
log.append(f"Real love scam cases: {len(lv)} RED "
           f"({(lv['case_type'] == 'mule').sum()} turned into money mules, "
           f"{(lv['case_type'] == 'victim').sum()} asked to send their own money)")

# 3. Adaption Invent RED: rebuilt from the ORIGINAL file -------------------
#    (original download, so there are no [HANDLE] placeholders)
inv = pd.read_csv(os.path.join(RAW, "03_adaption_invent_RED_original.csv"))
GIVEAWAY = re.compile(r"money mule|\bmule|launder|fake|fictional", re.I)
LABEL_LEAK = re.compile(r'\[\s*"[A-Z_]+"')          # e.g. ["FUNDS_TRANSFER"]
WORDS_A = ["sg", "lobang", "quick", "easy", "flexi", "fast", "kaki", "hustle", "ez", "steady"]
WORDS_B = ["jobs", "cash", "gigs", "work", "earn", "hire", "deals", "income", "pay", "crew"]


def fake_handle():
    return f"@{random.choice(WORDS_A)}_{random.choice(WORDS_B)}{random.randint(10, 999)}"


def fix_chat(s):
    s = str(s).strip()
    if not s.startswith("[{"):
        return s
    try:
        return "\n".join(f"{'Recruiter' if m.get('role') == 'user' else 'You'}: {m.get('content', '')}"
                         for m in json.loads(s))
    except Exception:
        return None


def parse(s):
    try:
        s = str(s)
        return json.loads(s[s.index("{"): s.rindex("}") + 1])
    except Exception:
        return None


handle_counts = inv["enhanced_prompt"].str.findall(r"@\w+").explode().str.lower().value_counts()
overused = set(handle_counts[handle_counts >= 3].index)
stats = {"kept": 0, "unreadable": 0, "giveaway": 0, "label_leak": 0}
for _, r in inv.iterrows():
    text, info = fix_chat(r["enhanced_prompt"]), parse(r["enhanced_completion"])
    if not text or not info:
        stats["unreadable"] += 1
        continue
    if LABEL_LEAK.search(text):
        stats["label_leak"] += 1
        continue
    if GIVEAWAY.search(text):
        stats["giveaway"] += 1
        continue
    text = re.sub(r"\[(user|recruiter|friend)\]", lambda m: m.group(1).title(), text, flags=re.I)
    text = re.sub(r"\[TELEGRAM CHANNEL:?\s*([^\]]*)\]", r"\1", text, flags=re.I)
    text = re.sub(r"\[(CAROUSELL[^\]]*|INSTAGRAM[^\]]*|WHATSAPP[^\]]*|TELEGRAM[^\]]*)\]\s*", "", text, flags=re.I)
    text = re.sub(r"@\w+", lambda m: fake_handle() if m.group(0).lower() in overused else m.group(0), text)
    rows.append({"text": clean_text(text), "label": "RED",
                 "mule_behaviours": behaviours_json("; ".join(info.get("mule_behaviours", []))),
                 "source": "adaption_invent", "label_source": "generated",
                 "channel": "generated", "source_url": "", "reason": info.get("reason", "")})
    stats["kept"] += 1
log.append(f"Adaption Invent RED: kept {stats['kept']}, removed {stats['unreadable']} unreadable, "
           f"{stats['label_leak']} with leaked label tags, {stats['giveaway']} that give themselves away")
log.append("Adaption Invent AMBER: not included (schema allows AMBER only on hand-labelled test rows)")

# 4. Kaggle EMSCAD: real job ads only --------------------------------------
em = pd.read_csv(os.path.join(RAW, "04_kaggle_emscad_jobs_clean.csv"))
em_real = em[em["label"] == "GREEN"]
for _, r in em_real.iterrows():
    rows.append({"text": clean_text(r["text"]), "label": "GREEN", "mule_behaviours": "[]",
                 "source": "emscad_kaggle", "label_source": "dataset label",
                 "channel": "emscad", "source_url": "", "reason": ""})
log.append(f"Kaggle EMSCAD: {len(em_real)} GREEN. Fake ads not included "
           f"(they are general job fraud, not money mule recruitment)")


# 5. Love scam chats (team file) -> TRAIN / VAL ---------------------------
#    synthetic_love = generated chats (RED love scams + GREEN genuine dating chats)
#    sentinel_hf    = public Hugging Face scam SMS dataset (romance / parcel scams)
LOVE_REASON = {
    "love_mule_forward": "Online partner asks you to receive money and forward it",
    "love_account_access": "Online partner asks for your bank account, card or a new account",
    "love_emergency_money": "Online partner asks for your own money for an 'emergency'",
    "love_parcel_reship": "Online partner asks you to receive and re-send parcels",
    "love_invest_lure": "Online partner pushes a crypto / investment platform",
    "romance_parcel_sextortion": "Romance / parcel scam message (dataset label)",
}
SOURCE_MAP = {"synthetic_love": "synthetic_love", "sentinel_hf": "huggingface_sms"}


def template_key(x):
    """Same message with only names, places or amounts changed -> same key."""
    x = re.sub(r"(?<=[a-z,] )[A-Z][a-z]+", "X", str(x))
    x = re.sub(r"^(Hi|Hello|Hey|Dear)\s+\w+", "GREET", x)
    x = re.sub(r"(Rs\.?|\$|USD|SGD|S\$)\s?[\d,\.]+\s?(lakh|crores?|k)?", "AMT", x)
    x = re.sub(r"\d[\d,\.]*", "n", x.lower())
    return re.sub(r"\W+", " ", x)[:70]


lc = pd.read_csv(os.path.join(RAW, "06_love_scam_chats.csv"), keep_default_na=False)
before_lc = len(lc)
lc = lc.assign(_k=lc["text"].map(template_key)).groupby("_k", group_keys=False).head(2)
for _, r in lc.iterrows():
    rows.append({"text": clean_text(r["text"]), "label": r["label"],
                 "mule_behaviours": behaviours_json("; ".join(json.loads(r["mule_behaviours"] or "[]"))),
                 "source": SOURCE_MAP.get(r["source"], "other"),
                 "label_source": "generated" if r["source"] == "synthetic_love" else "dataset label",
                 "channel": r["channel"], "source_url": r["source_url"],
                 "reason": LOVE_REASON.get(r["source_label"], "") if r["label"] == "RED" else "",
                 "scam_type": "love_scam"})
log.append(f"Love scam chats: {before_lc} rows -> kept {len(lc)} "
           f"(max 2 copies of the same template; {before_lc - len(lc)} near-duplicates removed)")

# Save schema file ----------------------------------------------------------
df = pd.DataFrame(rows).fillna("")
df["scam_type"] = df["scam_type"].replace("", "job_ad")
before = len(df)
df = df[df["text"].str.len() > 0].drop_duplicates("text").reset_index(drop=True)
log.append(f"Removed {before - len(df)} rows with identical text")
df.insert(0, "id", [f"MC{i:05d}" for i in range(len(df))])
df = df[COLUMNS]
for c in COLUMNS:
    df[c] = df[c].astype(str).replace({"nan": "", "None": "", "N/A": ""})

df.to_csv(os.path.join(OUT, "mulecheck_data.csv"), index=False, encoding="utf-8")

# Rows that still need a human label ---------------------------------------
start = len(df)
nh = pd.DataFrame({
    "id": [f"MC{start + i:05d}" for i in range(len(tg_unsure))],
    "text": tg_unsure["text"].map(clean_text).values,
    "label": "", "mule_behaviours": "[]", "source": "telegram_real", "label_source": "human",
    "channel": tg_unsure["channel"].values, "source_url": tg_unsure["post_link"].fillna("").values,
    "reason": "",
    "scam_type": "job_ad",
    "rules_guess (delete before merging)": tg_unsure["first_pass_risk"].values,
})
nh.to_csv(os.path.join(OUT, "needs_human_label.csv"), index=False, encoding="utf-8")

# Check the schema rules -----------------------------------------------------
problems = []
if df["id"].duplicated().any(): problems.append("duplicate ids")
if df["text"].duplicated().any(): problems.append("duplicate text")
if not df["source"].isin(["telegram_real", "adaption_invent", "emscad_kaggle", "real_case",
                          "synthetic_love", "huggingface_sms", "other"]).all(): problems.append("bad source")
if not df["label_source"].isin(["human", "rules", "generated", "dataset label",
                                "police/news report"]).all(): problems.append("bad label_source")
if not df["label"].isin(["RED", "GREEN"]).all(): problems.append("label not RED/GREEN")
for v in df["mule_behaviours"]:
    lst = json.loads(v)
    if not isinstance(lst, list) or any(b not in BEHAVIOURS for b in lst): problems.append("bad mule_behaviours"); break
if (df.loc[df["label"] == "GREEN", "mule_behaviours"] != "[]").any(): problems.append("GREEN with behaviours")
gen = df[df["source"].isin(["adaption_invent", "synthetic_love"])]
if gen["text"].str.contains(r"\[(?:HANDLE|TELEGRAM CHANNEL|USER|RECRUITER|FRIEND)", case=False).any():
    problems.append("placeholder in generated text")
if df.isin(["nan", "None", "N/A"]).any().any(): problems.append("nan/None/N/A found")
if not df["scam_type"].isin(["job_ad", "love_scam"]).all(): problems.append("bad scam_type")

print("\n".join(log))
print("\nRows by source and label:\n", pd.crosstab([df["scam_type"], df["source"]], df["label"]).to_string())
print("\nSchema check:", "PASSED" if not problems else "PROBLEMS: " + ", ".join(problems))
print(f"\nSaved: {OUT}/mulecheck_data.csv and {OUT}/needs_human_label.csv ({len(nh)} rows)")
