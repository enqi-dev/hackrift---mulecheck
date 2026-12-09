"""
MuleCheck - collect job ads from public Telegram channels and build a clear Excel report.

Files needed in the same folder:
  config.py     -> your api_id and api_hash
  channels.txt  -> one public channel per line

Output:
  data/raw/01_telegram_real_job_ads_report.xlsx -> easy-to-read report
  data/raw/01_telegram_real_job_ads.csv -> same data for the code/AI steps
"""
import os as _os, sys as _sys
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
_os.chdir(_ROOT)            # always run from the project root
_sys.path.insert(0, _ROOT)  # so config.py in the root can be found

import os
import re
import time
import hashlib
import pandas as pd

CHANNEL_FILE = "channels.txt"
LIMIT = 500           # posts per channel
MAX_CHANNELS = 20     # safety cap

# ---------------------------------------------------------------- patterns
PHONE = re.compile(r"(\+65[\s-]?)?(?<!\d)[689]\d{3}[\s-]?\d{4}(?!\d)")
URL = re.compile(r"https?://[^\s)\]]+|(?<![\w@])t\.me/[\w/]+", re.I)
HANDLE = re.compile(r"(?<![\w.])@\w{4,}")

# Default hours used to turn day/week/month pay into an hourly estimate
DEFAULT_HOURS = {"hour": 1, "day": 8, "week": 20, "month": 80}

UNIT_WORDS = [
    ("hour", r"(?:/|per|an?)\s*(?:hr|hrs|hour|hours|h)\b|\bhourly\b"),
    ("day", r"(?:/|per|a)\s*(?:day|days|shift)\b|\bdaily\b"),
    ("week", r"(?:/|per|a)\s*(?:wk|week|weeks)\b|\bweekly\b"),
    ("month", r"(?:/|per|a)\s*(?:mth|mths|month|months)\b|\bmonthly\b"),
    ("commission", r"commission|per\s*(?:sale|transfer|transaction|referral)"),
]

# Mule / scam warning signs (from the 6 mule behaviours + other signals)
RED_FLAGS = {
    "Uses your bank account": r"(your|own|personal)\s+(bank\s+)?account|receive\s+(and|&)\s+transfer|transfer\s+funds|payment\s+processor",
    "Rent/sell account or card": r"rent\s+(your\s+)?(bank\s+)?account|sell\s+(your\s+)?(bank\s+)?account|atm\s+card|bank\s+card",
    "Asks Singpass/OTP/NRIC": r"singpass|\botp\b|\bnric\b(?!\s+(?:and|&)?\s*(?:not|no)\b)|\bic\s+(photo|copy)",
    "SIM cards": r"sim\s*card|register\s+\d*\s*lines?|phone\s+lines?",
    "Cash or parcel handling": r"collect\s+cash|cash\s+collection|deliver\s+cash|pass\s+(the\s+)?parcel",
    "Open accounts for others": r"open\s+(an?\s+)?(crypto|bank|e-?wallet|wallet)\s+account",
    "Pay to start": r"deposit|registration\s+fee|training\s+fee|top[\s-]?up|admin\s+fee|pay\s+first",
    "Pressure/secrecy": r"limited\s+slots?|reply\s+now|act\s+fast|don'?t\s+tell|keep\s+(it\s+)?secret|urgent(ly)?\s+need",
    "Too easy": r"no\s+exp|easy\s+money|work\s+from\s+(home|phone)|from\s+your\s+phone|simple\s+tasks?|like\s+(and|&)\s+share",
    "DM a private handle": r"\b(dm|pm|whatsapp|contact)\s+(me|us)?\s*@\w{4,}",
}
STRONG_FLAGS = {"Uses your bank account", "Rent/sell account or card",
                "Asks Singpass/OTP/NRIC", "SIM cards", "Cash or parcel handling",
                "Open accounts for others"}

JOB_TYPES = [
    ("Event crew", r"event|concert|crew|usher|booth|roadshow|exhibition|festival"),
    ("Tuition/Education", r"tutor|tuition|teacher|educat|school|enrichment|instructor|coach"),
    ("F&B", r"f&b|cafe|café|restaurant|kitchen|barista|service\s+crew|waiter|cook|hawker"),
    ("Retail", r"retail|sales\s+assistant|cashier|store|shop\b|outlet|merchandis"),
    ("Promoter/Sales", r"promoter|sales(?!\s+assistant)|telemarket|financial\s+advis|insurance|agent"),
    ("Admin/Office", r"admin|data\s+entry|clerk|office|receptionist|assistant"),
    ("Delivery/Logistics", r"deliver|rider|driver|courier|warehouse|packer|logistic|mover"),
    ("Survey/Research", r"survey|interview(er)?|research|mystery\s+shop"),
]

FIELD_LABELS = {
    "title": r"(?:job\s+)?title|position|role",
    "company": r"company(?:\s+name)?|employer|agency",
    "salary": r"salary|pay|rate|wage",
    "location": r"location|venue|working\s+location|woking\s+location",
    "hours": r"work(?:ing)?\s+hours?(?:\s*/\s*duration)?|duration|date|shift|timing|schedule",
}


# ---------------------------------------------------------------- parsing
def clean_name(line):
    line = line.strip()
    line = re.sub(r"^(https?://)?(www\.)?t\.me/", "", line)
    return line.lstrip("@").split("/")[0]


def strip_symbols(s):
    """Remove emojis and decoration but keep normal text."""
    s = re.sub(r"[^\w\s$&/:+.,()\-–~|'%@!?]", " ", s)
    return re.sub(r"[ \t]+", " ", s).strip()


def get_field(text, label_pattern):
    """Find 'Label: value' (value on same line or next line)."""
    lines = [strip_symbols(l) for l in text.splitlines()]
    for i, line in enumerate(lines):
        m = re.match(rf"^\s*(?:{label_pattern})\s*[:\-]?\s*(.*)$", line, re.I)
        if m and len(line) < 120:
            value = m.group(1).strip(" :-")
            if not value and i + 1 < len(lines):
                value = lines[i + 1].strip()
            if value:
                return value[:150]
    return ""


UNIT_MAP = {"hr": "hour", "hrs": "hour", "hour": "hour", "hours": "hour", "h": "hour",
            "day": "day", "days": "day", "shift": "day",
            "wk": "week", "week": "week", "weeks": "week",
            "mth": "month", "mths": "month", "month": "month", "months": "month"}
PAY_PHRASE = re.compile(
    r"\$?\s*(\d+(?:\.\d+)?)\s*(?:(?:-|–|~|to)\s*\$?\s*(\d+(?:\.\d+)?))?\s*"
    r"(?:/|per|an?)\s*(hrs?|hours?|h|days?|shift|wks?|weeks?|mths?|months?)\b", re.I)


def parse_pay(salary_text, full_text):
    """Returns (pay_min, pay_max, unit). Looks at the salary line first."""
    for src in (salary_text, full_text):
        if not src:
            continue
        s = src.replace(",", "")
        if re.search(UNIT_WORDS[-1][1], s, re.I) and not PAY_PHRASE.search(s):
            nums = [float(n) for n in re.findall(r"\$\s*(\d+(?:\.\d+)?)", s)]
            return (min(nums) if nums else None, max(nums) if nums else None, "commission")
        m = PAY_PHRASE.search(s)
        if m:
            lo = float(m.group(1))
            hi = float(m.group(2)) if m.group(2) else lo
            if 3 <= hi <= 20000:
                return min(lo, hi), max(lo, hi), UNIT_MAP[m.group(3).lower()]
        if src is salary_text:
            nums = [float(n) for n in re.findall(r"(\d+(?:\.\d+)?)", s)]
            nums = [n for n in nums if 3 <= n <= 20000][:2]
            if nums:
                for name, pat in UNIT_WORDS[:4]:
                    if re.search(pat, s, re.I):
                        return min(nums), max(nums), name
                guess = "hour" if max(nums) < 60 else ("day" if max(nums) < 300 else "month")
                return min(nums), max(nums), guess + "?"
    return None, None, None


def to_hourly(pay_max, unit):
    if pay_max is None or not unit:
        return None
    base = unit.rstrip("?")
    if base not in DEFAULT_HOURS:
        return None
    return round(pay_max / DEFAULT_HOURS[base], 2)


def job_type(title, text):
    hay = f"{title} {text[:400]}".lower()
    for name, pat in JOB_TYPES:
        if re.search(pat, hay):
            return name
    return "Other"


def find_flags(text):
    t = text.lower()
    return [name for name, pat in RED_FLAGS.items() if re.search(pat, t)]


def first_line_title(text):
    """First meaningful line that is not a label or a label's value."""
    any_label = "|".join(FIELD_LABELS.values())
    prev_was_bare_label = False
    for line in text.splitlines():
        line = strip_symbols(line)
        m = re.match(rf"^\s*(?:{any_label}|job\s+description|description)\s*[:\-]?\s*(.*)$", line, re.I)
        if m and len(line) < 60:
            prev_was_bare_label = not m.group(1).strip(" :-")
            continue
        if prev_was_bare_label:
            prev_was_bare_label = False
            continue
        if len(line) >= 8:
            return line[:120]
    return ""


def parse_ad(text):
    title = get_field(text, FIELD_LABELS["title"]) or first_line_title(text)
    salary = get_field(text, FIELD_LABELS["salary"])
    pay_min, pay_max, unit = parse_pay(salary, text)
    flags = find_flags(text)
    return {
        "title": title,
        "company": get_field(text, FIELD_LABELS["company"]),
        "job_type": job_type(title, text),
        "salary_text": salary,
        "pay_min": pay_min,
        "pay_max": pay_max,
        "pay_unit": unit,
        "hourly_est": to_hourly(pay_max, unit),
        "location": get_field(text, FIELD_LABELS["location"]),
        "work_hours": get_field(text, FIELD_LABELS["hours"]),
        "red_flags": "; ".join(flags),
        "red_flag_count": len(flags),
        "strong_flag": any(f in STRONG_FLAGS for f in flags),
        "contacts": ", ".join(sorted({h.lower() for h in HANDLE.findall(text)})),
        "text_length": len(text),
    }


# ---------------------------------------------------------------- telegram
def message_links(msg):
    """URLs from the text, hidden links, and buttons (e.g. 'Apply Now')."""
    links = set(URL.findall(msg.raw_text or ""))
    for ent in (msg.entities or []):
        if getattr(ent, "url", None):
            links.add(ent.url)
    markup = getattr(msg, "reply_markup", None)
    for row in getattr(markup, "rows", []) or []:
        for b in row.buttons:
            if getattr(b, "url", None):
                links.add(b.url)
    return sorted(links)


def collect():
    from telethon.sync import TelegramClient
    from config import api_id, api_hash

    with open(CHANNEL_FILE, encoding="utf-8") as f:
        channels = [clean_name(l) for l in f if l.strip() and not l.strip().startswith("#")]
    channels = list(dict.fromkeys(channels))[:MAX_CHANNELS]

    rows, skipped = [], []
    with TelegramClient("session", api_id, api_hash) as client:
        for name in channels:
            try:
                ch = client.get_entity(name)
            except Exception:
                skipped.append((name, "not found"))
                continue
            if not getattr(ch, "broadcast", False) or not getattr(ch, "username", None):
                skipped.append((name, "not a public channel"))
                continue

            count = 0
            for msg in client.iter_messages(ch, limit=LIMIT):
                raw = msg.raw_text or ""
                if len(raw) < 50:
                    continue
                links = message_links(msg)
                rows.append({
                    "channel": name,
                    "msg_id": msg.id,
                    "post_link": f"https://t.me/{ch.username}/{msg.id}",
                    "date": msg.date.replace(tzinfo=None),
                    "views": getattr(msg, "views", None),
                    "links": " ".join(links),
                    "link_domains": ", ".join(sorted({re.sub(r"^https?://(www\.)?", "", l).split("/")[0] for l in links})),
                    "text": PHONE.sub("[PHONE]", raw),
                    "had_phone": bool(PHONE.search(raw)),
                })
                count += 1
                time.sleep(0.05)
            print(f"{name}: {count} ads")
            time.sleep(3)

    for name, why in skipped:
        print(f"Skipped {name}: {why}")
    return rows


# ---------------------------------------------------------------- report
def build_table(rows):
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    parsed = df["text"].apply(parse_ad).apply(pd.Series)
    df = pd.concat([df, parsed], axis=1)

    # Same ad posted in more than one channel -> mark duplicates
    df["text_hash"] = df["text"].str.lower().str.replace(r"\W+", "", regex=True).apply(
        lambda s: hashlib.md5(s.encode()).hexdigest()[:10])
    df["duplicate"] = df.duplicated("text_hash", keep="first")

    # How unusual is the pay for this job type? (pay vs market)
    base = df[~df["duplicate"] & df["hourly_est"].notna()]
    med = base.groupby("job_type")["hourly_est"].median()
    cnt = base.groupby("job_type")["hourly_est"].count()
    df["normal_hourly_for_type"] = df["job_type"].map(med).round(2)
    df["times_normal_pay"] = (df["hourly_est"] / df["normal_hourly_for_type"]).round(2)
    enough = df["job_type"].map(cnt).fillna(0) >= 10
    df.loc[~enough, "times_normal_pay"] = None

    # Simple first-pass risk level (the AI will refine this later)
    def risk(r):
        if r["strong_flag"]:
            return "RED"
        score = r["red_flag_count"]
        if pd.notna(r["times_normal_pay"]) and r["times_normal_pay"] >= 2.5:
            score += 2
        if r["pay_unit"] == "commission":
            score += 1
        if not r["company"]:
            score += 0.5
        return "RED" if score >= 3 else ("AMBER" if score >= 1 else "GREEN")
    df["first_pass_risk"] = df.apply(risk, axis=1)
    df["label (fill in)"] = ""   # for the team to label RED/AMBER/GREEN by hand

    cols = ["first_pass_risk", "label (fill in)", "channel", "date", "title", "company",
            "job_type", "salary_text", "pay_min", "pay_max", "pay_unit", "hourly_est",
            "normal_hourly_for_type", "times_normal_pay", "location", "work_hours",
            "red_flags", "red_flag_count", "contacts", "link_domains", "views",
            "duplicate", "post_link", "links", "had_phone", "text_length", "msg_id",
            "text_hash", "text"]
    return df[cols].sort_values(["channel", "date"], ascending=[True, False])


def build_sheets(df):
    uniq = df[~df["duplicate"]]
    summary = uniq.groupby("channel").agg(
        ads=("text", "size"),
        first_date=("date", "min"),
        last_date=("date", "max"),
        with_company=("company", lambda s: (s != "").mean()),
        with_pay=("pay_max", lambda s: s.notna().mean()),
        with_location=("location", lambda s: (s != "").mean()),
        median_hourly=("hourly_est", "median"),
        red=("first_pass_risk", lambda s: (s == "RED").sum()),
        amber=("first_pass_risk", lambda s: (s == "AMBER").sum()),
        green=("first_pass_risk", lambda s: (s == "GREEN").sum()),
    ).reset_index()
    total = pd.DataFrame([{
        "channel": "ALL CHANNELS", "ads": len(uniq),
        "first_date": uniq["date"].min(), "last_date": uniq["date"].max(),
        "with_company": (uniq["company"] != "").mean(),
        "with_pay": uniq["pay_max"].notna().mean(),
        "with_location": (uniq["location"] != "").mean(),
        "median_hourly": uniq["hourly_est"].median(),
        "red": (uniq["first_pass_risk"] == "RED").sum(),
        "amber": (uniq["first_pass_risk"] == "AMBER").sum(),
        "green": (uniq["first_pass_risk"] == "GREEN").sum(),
    }])
    summary = pd.concat([summary, total], ignore_index=True)

    hp = uniq.dropna(subset=["hourly_est"])
    pay = hp.groupby("job_type")["hourly_est"].agg(
        ads="count", lowest="min",
        typical_low=lambda s: s.quantile(0.25),
        median="median",
        typical_high=lambda s: s.quantile(0.75),
        top_10_percent_from=lambda s: s.quantile(0.9),
        highest="max").round(2).reset_index()
    pay["enough_data"] = pay["ads"].apply(lambda n: "Yes" if n >= 10 else "No (need 10+)")
    pay = pay.sort_values("ads", ascending=False)

    flags = df[df["first_pass_risk"] != "GREEN"][
        ["first_pass_risk", "red_flags", "times_normal_pay", "title", "company",
         "salary_text", "contacts", "link_domains", "channel", "post_link", "text"]
    ].sort_values("first_pass_risk", key=lambda s: s.map({"RED": 0, "AMBER": 1}))

    counts = {}
    for f in uniq["red_flags"]:
        for name in filter(None, f.split("; ")):
            counts[name] = counts.get(name, 0) + 1
    flag_counts = pd.DataFrame(sorted(counts.items(), key=lambda x: -x[1]),
                               columns=["warning_sign", "ads_with_it"])

    contact = uniq[uniq["contacts"] != ""].assign(
        contact=uniq["contacts"].str.split(", ")).explode("contact")
    contacts = contact.groupby("contact").agg(
        ads=("text", "size"),
        different_companies=("company", lambda s: s[s != ""].nunique()),
        channels=("channel", lambda s: ", ".join(sorted(set(s)))),
    ).reset_index().sort_values(["different_companies", "ads"], ascending=False)

    fields = ["title", "company", "salary_text", "location", "work_hours"]
    quality = pd.DataFrame([{
        "field": f,
        "found_in_%_of_ads": round((uniq[f] != "").mean() * 100, 1),
        "missing_ads": int((uniq[f] == "").sum()),
    } for f in fields] + [{
        "field": "pay number parsed",
        "found_in_%_of_ads": round(uniq["pay_max"].notna().mean() * 100, 1),
        "missing_ads": int(uniq["pay_max"].isna().sum()),
    }, {
        "field": "duplicates removed",
        "found_in_%_of_ads": round(df["duplicate"].mean() * 100, 1),
        "missing_ads": int(df["duplicate"].sum()),
    }])

    return {
        "Summary": summary,
        "All Ads": df,
        "Pay by Job Type": pay,
        "Needs Review": flags,
        "Warning Signs": flag_counts,
        "Contacts": contacts,
        "Data Quality": quality,
    }


def write_excel(sheets, path="data/raw/01_telegram_real_job_ads_report.xlsx"):
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.formatting.rule import CellIsRule, FormulaRule
    from openpyxl.utils import get_column_letter

    head_fill = PatternFill("solid", fgColor="1F3864")
    red = PatternFill("solid", fgColor="F8CBAD")
    amber = PatternFill("solid", fgColor="FFE699")
    green = PatternFill("solid", fgColor="C6EFCE")
    wide = {"text": 70, "title": 40, "red_flags": 40, "salary_text": 28,
            "location": 28, "work_hours": 30, "post_link": 34, "links": 40,
            "company": 26, "warning_sign": 30, "channels": 30, "contact": 24}
    pct_cols = {"with_company", "with_pay", "with_location"}

    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        notes = pd.DataFrame({"How to read this file": [
            "Summary: how many ads per channel and how complete the data is.",
            "All Ads: every ad, one per row, with pay, job type and warning signs pulled out.",
            "  - first_pass_risk is a simple rule check (RED/AMBER/GREEN). The AI will refine it.",
            "  - times_normal_pay: 3.0 means 3x the usual hourly pay for that job type.",
            "  - label (fill in): the team labels ads by hand to build the test set.",
            "Pay by Job Type: what each kind of job normally pays (hourly estimate).",
            "Needs Review: only RED and AMBER ads, worst first.",
            "Warning Signs: how often each warning sign appears.",
            "Contacts: the same @handle used for many different companies is suspicious.",
            "Data Quality: which details are often missing.",
            "Hourly estimates assume 8 h/day, 20 h/week, 80 h/month when hours are not stated.",
            "Phone numbers are replaced with [PHONE].",
        ]})
        notes.to_excel(xw, sheet_name="Read Me", index=False)
        for name, d in sheets.items():
            d.to_excel(xw, sheet_name=name, index=False)

        for ws in xw.book.worksheets:
            ws.freeze_panes = "A2"
            if ws.max_row > 1:
                ws.auto_filter.ref = ws.dimensions
            headers = [c.value for c in ws[1]]
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF")
                c.fill = head_fill
                c.alignment = Alignment(wrap_text=True, vertical="center")
            for i, h in enumerate(headers, start=1):
                letter = get_column_letter(i)
                ws.column_dimensions[letter].width = 90 if ws.title == "Read Me" else wide.get(h, 15)
                if h in ("text", "title", "red_flags", "work_hours", "location"):
                    for cell in ws[letter][1:]:
                        cell.alignment = Alignment(wrap_text=True, vertical="top")
                if h in pct_cols:
                    for cell in ws[letter][1:]:
                        cell.number_format = "0%"
                if h in ("date", "first_date", "last_date"):
                    for cell in ws[letter][1:]:
                        cell.number_format = "yyyy-mm-dd hh:mm"
            if "first_pass_risk" in headers and ws.max_row > 1:
                col = get_column_letter(headers.index("first_pass_risk") + 1)
                rng = f"A2:{get_column_letter(len(headers))}{ws.max_row}"
                ws.conditional_formatting.add(rng, FormulaRule(formula=[f'${col}2="RED"'], fill=red))
                ws.conditional_formatting.add(rng, FormulaRule(formula=[f'${col}2="AMBER"'], fill=amber))
                ws.conditional_formatting.add(f"{col}2:{col}{ws.max_row}",
                                              FormulaRule(formula=[f'${col}2="GREEN"'], fill=green))
            if "times_normal_pay" in headers and ws.max_row > 1:
                col = get_column_letter(headers.index("times_normal_pay") + 1)
                ws.conditional_formatting.add(f"{col}2:{col}{ws.max_row}",
                                              CellIsRule(operator="greaterThanOrEqual",
                                                         formula=["2.5"], font=Font(bold=True, color="C00000")))
            if "text" in headers:
                for r in range(2, ws.max_row + 1):
                    ws.row_dimensions[r].height = 60
    print(f"Excel report saved: {path}")


def main():
    rows = collect()
    if not rows:
        print("No ads collected. Check channels.txt.")
        return
    df = build_table(rows)
    os.makedirs("data/raw", exist_ok=True)
    df.to_csv("data/raw/01_telegram_real_job_ads.csv", index=False, encoding="utf-8-sig")
    write_excel(build_sheets(df))
    print(f"Saved {len(df)} ads ({int(df['duplicate'].sum())} duplicates marked).")


if __name__ == "__main__":
    main()
