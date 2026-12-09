"""Build data/ml/mulecheck_ml_ready_v2.csv: fixes the "format shortcut" in v1.

Problem in v1: real GREEN job ads all use the Telegram layout
(Title / Location / Working hours / Salary / Description) but most RED examples
do not, so a model can score ~100% just by spotting the layout and length.

What this script adds (all job-ad rows; every original row is kept):
  1. rewritten_invent   - each Adaption-Invent RED ad rewritten into the real
                          Telegram layout (original text becomes the Description).
  2. counterfactual_red - a real Telegram GREEN ad with ONE mule request inserted
                          into its description (+ sometimes pressure wording and
                          a higher salary). Same ad, only the behaviour differs.
  3. hard_green         - a real Telegram GREEN ad with a legitimate money / ID /
                          parcel / SIM sentence inserted (cashiering, GIRO pay,
                          NRIC copy for CPF, company parcels...). Label GREEN.

Every synthetic row stores base_key = group key of the real ad it came from, so
train_eval.py keeps a base ad and all its variants on the same side of a split.

    python scripts/make_v2_data.py [--seed 42]
All text is fictional training data for detection, no real companies or people.
"""
import argparse
import csv
import os
import random
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "ml", "mulecheck_ml_ready.csv")
OUT = os.path.join(ROOT, "data", "ml", "mulecheck_ml_ready_v2.csv")

AD = re.compile(r"^Title:\s*(.*?)\s+Location:\s*(.*?)\s+Working hours:\s*(.*?)\s+Salary:\s*(.*?)\s+Description:\s*(.*)$", re.S)
BEH = ["b_receive_pass_on", "b_hand_over_account", "b_singpass_otp_nric", "b_sell_sim", "b_collect_deliver", "b_open_accounts"]

# (behaviour column, snippets). Varied tone: blunt, polite, business-like.
RED = {
    "b_receive_pass_on": [
        "As part of the role, customer payments will come into your personal bank account and you transfer them to our finance officer the same day. You keep 5% of every transfer.",
        "Our company cannot receive local payments yet, so you will let client payments land in your PayNow and forward the balance to our supplier. $50 per transfer.",
        "Funds are credited to your account first, then you pass it on to the account we message you. Commission paid weekly.",
        "We need someone to help move payments between accounts. We send, you re-send, you keep a cut.",
        "Duties: receive e-commerce proceeds in your own account and send them on to our partner on the same day, no questions needed.",
    ],
    "b_hand_over_account": [
        "We also need to rent your bank account for 3 to 5 days for payment testing. $600 flat. Send us your ATM card and internet banking login.",
        "To set up your pay, hand over your debit card and PIN to our HR courier. We will manage everything for you.",
        "Lend us your account and we handle the rest. No work needed, $300 per week just for letting us use it.",
        "Selected applicants will give us access to their bank app so we can run company transactions through it.",
    ],
    "b_singpass_otp_nric": [
        "For fast onboarding, please share your Singpass login and the OTP we send you.",
        "Send us a photo of your NRIC front and back and the OTP that you receive so we can register you in our system.",
        "HR needs your Singpass 2FA code to complete the background check quickly, it is just a formality.",
        "Applicants must provide their NRIC and the verification code sent to their phone so our team can set up accounts on their behalf.",
    ],
    "b_sell_sim": [
        "Bonus of $100 for each SIM card you register under your name. We collect the SIM packs from you after.",
        "Register 5 prepaid SIM cards with your NRIC and pass them to our runner. $80 per SIM, paid by PayNow.",
        "We buy registered SIM cards. Sign up lines in your name and hand the SIMs over to us for a flat fee.",
    ],
    "b_collect_deliver": [
        "Duties include collecting cash from our customers' homes and handing it to our runner at the MRT. $150 per drop, no questions.",
        "You will pick up parcels from addresses we send on Telegram and re-ship them to the address we give you. Do not open the parcels.",
        "Meet our contact to collect an envelope of cash and deliver it to a second contact. Cash paid on the spot.",
    ],
    "b_open_accounts": [
        "We pay $500 for each bank or crypto wallet account you open for our company. Bring your NRIC and phone.",
        "Open a new e-wallet account in your name and give us the login. One account, one payment, paid same day.",
        "You will open accounts with digital banks on our behalf and pass us the access details afterwards.",
    ],
}
PRESSURE = [
    "Limited slots, reply within the hour.",
    "Do not tell your parents or the bank what this is for.",
    "Keep this confidential. If the bank asks, just say it is your savings.",
    "Slots are filling up fast, DM @jobs_sg_88 now.",
    "Serious applicants only. Message @quickhire_sg to confirm today.",
]
HIGH_PAY = ["$25-35/hr", "$40/hr", "$600/week", "$150/day + bonus", "$800/week", "$30-45/hr", "$500 per task"]

# Legit sentences that mention money / ID / parcels / SIMs. Label stays GREEN.
HARD_GREEN = [
    "You will handle cashiering and POS transactions at the counter using the store till.",
    "Salary is paid on the 7th of each month by GIRO into your own bank account.",
    "Please bring a photocopy of your NRIC for your contract and CPF on your first day at our office.",
    "Deliver company parcels using our van and the route sheet provided. Every item is scanned and logged by the company.",
    "Process customer deposits and withdrawals at the branch counter. Interviews are held at our office.",
    "Issue receipts and reconcile the daily cash float with your supervisor at closing.",
    "We will never ask for your Singpass password, OTP or bank PIN. Report anyone who does.",
    "Collect and sort mail from the front desk and deliver it to each department.",
    "Sell mobile plans to walk-in customers and activate SIM cards for them in store using the company system.",
    "Payment is made by bank transfer to your own account after each completed shift.",
    "Handle customer payments at the till and balance the cash drawer with the manager before you leave.",
    "Assist customers with opening accounts at our bank branch, with full training provided.",
]

TITLE_KEYS = [
    ("concert|event|crew", "Event Crew"), ("sim card|sim pack", "Telecom Promo Helper"),
    ("admin|assistant", "Admin Assistant"), ("courier|parcel|deliver", "Delivery Helper"),
    ("e-?commerce|boost|order", "E-commerce Support"), ("crypto|wallet|usdt", "Digital Payments Helper"),
    ("survey", "Survey Participant"), ("account", "Payment Processing Assistant"),
    ("gaming|top-?up", "Top-up Agent"), ("cash", "Cash Handler"),
]
GENERIC_TITLES = ["Part-time Helper", "Flexible Job - Immediate Start", "Remote Assistant", "Weekend Crew Needed"]


def read(path):
    return list(csv.DictReader(open(path, encoding="utf-8")))


def norm_key(text):
    return re.sub(r"\W+", " ", text.lower())[:80].strip()


def chunks(desc):
    parts = re.split(r"(?<=[.!?])\s+|\s•\s|\s-\s(?=[A-Z])", desc)
    return [p for p in parts if p.strip()]


def insert(desc, sentence, rng):
    parts = chunks(desc)
    if len(parts) < 3:
        return desc.rstrip() + " " + sentence
    pos = rng.randint(len(parts) // 2, len(parts))
    return " ".join(parts[:pos] + [sentence] + parts[pos:])


def build(rows, rng):
    real = []
    for r in rows:
        if r["source"] == "telegram_real" and r["y_mule"] == "0":
            m = AD.match(r["text_clean"])
            if m:
                real.append((r, m.groups()))
    locs = [g[1] for _, g in real]
    hours = [g[2] for _, g in real]
    new, seen = [], {r["text_clean"] for r in rows}
    n = [0]

    def add(text, y, src, base_key, flags=None, scam_type="job_ad"):
        text = re.sub(r"\s+", " ", text).strip()
        if text in seen:
            return
        seen.add(text)
        n[0] += 1
        row = {"id": f"MC2_{n[0]:05d}", "split": "train", "text_clean": text, "y_mule": str(y)}
        row.update({b: "0" for b in BEH})
        for b in (flags or []):
            row[b] = "1"
        row.update({"source": src, "label_source": "generated", "scam_type": scam_type, "base_key": base_key})
        new.append(row)

    # 1. rewrite Invent RED job ads into the real Telegram layout
    for r in rows:
        if r["source"] != "adaption_invent" or r["y_mule"] != "1":
            continue
        t = r["text_clean"]
        low = t.lower()
        title = next((v for k, v in TITLE_KEYS if re.search(k, low)), rng.choice(GENERIC_TITLES))
        sal = re.search(r"\$\s?[\d,]+(?:\s?[-–]\s?\$?[\d,]+)?\s*(?:/|per|a)\s*(?:hr|hour|day|week|task|transfer)", t, re.I)
        salary = sal.group(0) if sal else rng.choice(HIGH_PAY)
        text = f"Title: {title} Location: {rng.choice(locs)} Working hours: {rng.choice(hours)} Salary: {salary} Description: {t}"
        add(text, 1, "rewritten_invent", norm_key(t), [b for b in BEH if r[b] == "1"])

    # 2/3. counterfactuals on real GREEN Telegram ads
    order = list(range(len(real)))
    rng.shuffle(order)
    n_red = int(len(order) * 0.65)
    for j, i in enumerate(order):
        r, (title, loc, hrs, sal, desc) = real[i]
        base = norm_key(r["text_clean"])
        if j < n_red:
            col = rng.choice(list(RED))
            sent = rng.choice(RED[col])
            desc2 = insert(desc, sent, rng)
            if rng.random() < 0.5:
                desc2 += " " + rng.choice(PRESSURE)
            sal2 = rng.choice(HIGH_PAY) if rng.random() < 0.5 else sal
            add(f"Title: {title} Location: {loc} Working hours: {hrs} Salary: {sal2} Description: {desc2}",
                1, "counterfactual_red", base, [col])
        else:
            add(f"Title: {title} Location: {loc} Working hours: {hrs} Salary: {sal} Description: "
                f"{insert(desc, rng.choice(HARD_GREEN), rng)}", 0, "hard_green", base)
    return new


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    rows = read(SRC)
    new = build(rows, rng)
    cols = list(rows[0].keys()) + ["base_key"]
    for r in rows:
        r["base_key"] = ""
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows + new)
    from collections import Counter
    print(f"kept {len(rows)} original rows, added {len(new)} -> {OUT}")
    print(Counter((r["source"], r["y_mule"]) for r in new))


if __name__ == "__main__":
    main()
