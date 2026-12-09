"""Build data/ml/mulecheck_ml_ready_v3.csv = v2 + short chat messages (fixes false alarms on benign chat).

Problem: v2 has almost no ordinary chat, so messages that merely MENTION banks, NRIC, OTP, SIM
cards or parcels ("my sim card got lost", "how do I reset my internet banking pin") look like mule
messages. This adds:
  benign_chat (GREEN) - everyday messages that use the same words about your OWN affairs,
                        plus scam-awareness posts and legitimate job-seeker / HR messages
  red_chat    (RED)   - short mule requests in the same chat style, so the model cannot just learn
                        "short chat = safe"
Both are template-generated and fictional. Held-out evaluation lives in data/eval/benign_chat_test.csv
and data/eval/probes.csv, which are never used here.

    python scripts/make_v3_data.py [--seed 42] [--n-green 520] [--n-red 260]
"""
import argparse
import csv
import os
import random
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "ml", "mulecheck_ml_ready_v2.csv")
OUT = os.path.join(ROOT, "data", "ml", "mulecheck_ml_ready_v3.csv")
BEH = ["b_receive_pass_on", "b_hand_over_account", "b_singpass_otp_nric", "b_sell_sim", "b_collect_deliver", "b_open_accounts"]

BANK = ["dbs", "posb", "ocbc", "uob", "maybank", "citibank", "standard chartered", "hsbc"]
CARD = ["debit card", "atm card", "credit card"]
JOB = ["barista", "cashier", "retail assistant", "event crew", "waiter", "kitchen helper", "tuition assistant",
       "warehouse packer", "promoter", "library assistant", "receptionist", "delivery rider"]
WHEN = ["tomorrow", "on friday", "after payday", "next week", "this weekend", "on monday"]
DAY = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday"]
AMT = ["8", "12", "15", "20", "35", "40", "60", "85", "120", "250"]
THING = ["lunch", "the grab", "concert tickets", "the group gift", "drinks", "the movie", "bubble tea", "the cab"]
REL = ["sister", "brother", "aunt", "cousin", "grandma"]
SHOP = ["shopee", "lazada", "amazon", "taobao", "qoo10", "carousell"]
PLACE = ["locker", "guardhouse", "post office", "condo mailroom", "pickup point"]
TELCO = ["singtel", "starhub", "m1", "giga"]


def pick(rng, xs):
    return rng.choice(xs)


def green_templates(r):
    p = lambda xs: pick(r, xs)
    return [
        # banking, own account
        lambda: f"my {p(BANK)} {p(CARD)} {p(['got swallowed by the atm', 'is not working', 'expired', 'got blocked'])}, which branch should I go to?",
        lambda: f"how do I {p(['reset my internet banking password', 'activate my new card', 'set up paynow', 'change my daily transfer limit', 'check my balance in the app'])} for {p(BANK)}? I'm new to this",
        lambda: f"anyone else got an otp from {p(BANK)} they didn't ask for? is that normal?",
        lambda: f"I want to open a {p(['savings', 'student', 'junior', 'fixed deposit'])} account at {p(BANK)}, do I need my parents with me?",
        lambda: f"got my {p(['allowance', 'internship pay', 'angpao money', 'refund', 'salary'])} today, ${p(AMT)} is in my bank account already",
        lambda: f"is it safe to keep my {p(BANK)} app logged in on my phone? my friend said to log out every time",
        # money between friends and family
        lambda: f"{p(['paynow', 'transfer', 'send', 'pay'])} me ${p(AMT)} for {p(THING)} ok",
        lambda: f"I'll {p(['paynow', 'transfer', 'send', 'pay back'])} you the ${p(AMT)} for {p(THING)} later, remind me",
        lambda: f"can lend me ${p(AMT)}? I'll return it {p(WHEN)}",
        lambda: f"mum asked me to transfer ${p(AMT)} to my {p(REL)} for {p(['the tuition fees', 'groceries', 'the school trip', 'the phone bill'])}",
        lambda: f"dad gave me ${p(AMT)} cash for {p(['the school trip', 'the textbook', 'transport', 'my haircut'])}, I'll bring it to school {p(WHEN)}",
        lambda: f"grandma wants me to withdraw cash for her at the atm, I'm going with her after {p(['lunch', 'class', 'dinner'])}",
        lambda: f"I'll give the money to mum when I get home, she already knows",
        # job seekers and legitimate employers
        lambda: f"hi, I'm interested in the {p(JOB)} job. what are the hours and is the pay weekly?",
        lambda: f"when is the interview for the {p(JOB)} role and where should I go?",
        lambda: f"just checking if the {p(JOB)} position is still open, I can start {p(WHEN)}",
        lambda: f"do I need to bring my nric and resume to the interview for the {p(JOB)} job?",
        lambda: f"Hiring {p(JOB)}, ${p(['12', '13', '14', '15', '18'])}/hr, {p(['weekends', 'evenings', 'weekdays 9 to 3', 'flexible shifts'])}. Walk in with your resume. Interview at our outlet.",
        lambda: f"Please bring your nric and bank account number on day one so payroll can pay you into your own account.",
        lambda: f"Your {p(['october', 'november', 'december', 'january'])} salary of ${p(['480', '620', '750', '900'])} has been credited to your account on the 7th.",
        lambda: f"Interview on {p(DAY)} at {p(['10am', '2pm', '3.30pm', '11am'])}, please bring a copy of your nric and resume. We never ask for banking details over chat.",
        # parcels, SIM, Singpass: your own
        lambda: f"my {p(SHOP)} parcel {p(['is at the post office', 'is stuck in customs', 'arrived at the locker', 'has not arrived'])}, do I need my nric to collect it?",
        lambda: f"I'll collect my package from the {p(PLACE)} after {p(['class', 'work', 'dinner', 'training'])}",
        lambda: f"can someone pick up my parcel from the {p(PLACE)}? I'm stuck at {p(['work', 'school', 'the clinic', 'a meeting'])} till 6",
        lambda: f"my sim card {p(['got lost', 'stopped working', 'is damaged'])}, can I get a replacement at the {p(TELCO)} shop with my nric?",
        lambda: f"where can I top up my prepaid sim credit near {p(['the mrt', 'my school', 'the mall', 'my house'])}?",
        lambda: f"registering my new sim card at the shop later, they said I need my nric",
        lambda: f"my singpass app {p(['keeps logging me out', 'wants me to update', 'cannot scan my face', 'is stuck on loading'])}, anyone else?",
        lambda: f"how do I {p(['file my tax', 'apply for a bto', 'check my cpf', 'renew my passport'])} using singpass?",
        lambda: f"got the otp for my {p(['cpf login', 'bank login', 'tax filing'])} just now, it worked thanks",
        # scam-awareness posts (mention mule words, but warn against them)
        lambda: f"Reminder: scammers are {p(['recruiting', 'targeting', 'messaging'])} students to {p(['lend their bank accounts', 'sell their sim cards', 'share their singpass', 'collect cash for strangers', 'receive and pass on money'])}. Don't do it, you can be charged. Call 1799 if unsure.",
        lambda: f"ScamShield alert: never share your {p(['otp', 'singpass', 'bank card', 'nric', 'internet banking login'])} with anyone, even if they offer ${p(['100', '300', '500', '1000'])}.",
        lambda: f"News: a {p(['18', '19', '20', '22'])} year old was {p(['charged', 'jailed', 'fined'])} for {p(['letting strangers use his bank account', 'selling his sim cards', 'receiving money for a stranger', 'handing over his singpass'])}. Be careful with job offers like this.",
        lambda: f"Police advisory: if a stranger asks you to {p(['lend your bank account', 'register sim cards for them', 'receive money and pass it on', 'give your singpass otp'])}, it is a scam. Report it at 1799.",
        # study and everyday
        lambda: f"does anyone have notes for the {p(['finance', 'law', 'economics', 'accounting'])} module? exam is on {p(DAY)}",
        lambda: f"our project is about how banks detect fraud and mule accounts, can we meet {p(DAY)}?",
        lambda: f"I earned ${p(['40', '60', '90', '150'])} from {p(['tutoring', 'my part time job', 'selling old clothes', 'helping at the roadshow'])} this weekend, finally can buy the {p(['headphones', 'shoes', 'textbook', 'bag'])}",
        lambda: f"anyone selling a used {p(['laptop', 'phone', 'bike', 'camera'])} for around ${p(['100', '250', '400'])}? receipt and warranty if possible",
    ]


def red_templates(r):
    p = lambda xs: pick(r, xs)
    acct = lambda: p(["bank account", "bank card", "atm card and pin", "internet banking login", "dbs account", "paynow account"])
    amt = lambda: p(["100", "200", "300", "400", "500", "800"])
    return [
        lambda: f"I need to borrow your {acct()} for {p(['2', '3', '5'])} days, I'll give you ${amt()}",
        lambda: f"lend me your {acct()}, ${amt()} for you, nothing to do",
        lambda: f"can u let me use ur {acct()}? ${amt()} easy money",
        lambda: f"rent your {acct()} to us, ${amt()} per week, very safe",
        lambda: f"send me your singpass login and the otp, ${amt()} for you",
        lambda: f"need your nric and the otp you get on your phone, paying ${amt()}",
        lambda: f"${amt()} if you let me use your singpass for a few hours",
        lambda: f"register {p(['2', '3', '5', '10'])} sim cards in your name, ${p(['30', '50', '80', '100'])} each, I collect after",
        lambda: f"sell me your sim card, ${p(['50', '80', '100'])}, no questions asked",
        lambda: f"buy prepaid sim with your ic and give them to me, ${p(['40', '60', '90'])} per card",
        lambda: f"collect cash from a client and hand it to my friend, ${p(['100', '150', '200'])} per trip",
        lambda: f"pick up the parcel from the {p(PLACE)} and send it to the address I give you, don't open it, ${p(['80', '100', '150'])}",
        lambda: f"I'll send ${p(['2000', '3000', '5000'])} to your account, withdraw it and hand to my runner, you keep ${amt()}",
        lambda: f"receive some payments for my company and pass them on, you keep {p(['3', '5', '10'])}%",
        lambda: f"open a {p(['crypto', 'bank', 'e-wallet', 'digital bank'])} account for me and give me the login, ${amt()} each",
    ]


OPEN = ["", "", "", "hey ", "hi! ", "bro ", "hello, ", "quick one: ", "psst "]
CLOSE = ["", "", "", " dm me if keen", " reply fast, limited slots", " don't tell your parents", " very safe one", " whatsapp me", " can start today"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--n-green", type=int, default=520)
    ap.add_argument("--n-red", type=int, default=260)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    rows = list(csv.DictReader(open(SRC, encoding="utf-8")))
    seen = {" ".join(r["text_clean"].lower().split()) for r in rows}
    new = []

    def add(text, y, src):
        text = re.sub(r"\s+", " ", text).strip()
        if not text or text.lower() in seen:
            return False
        seen.add(text.lower())
        row = {c: "" for c in rows[0].keys()}
        row.update({"id": f"MC3_{len(new) + 1:05d}", "split": "train", "text_clean": text, "y_mule": str(y),
                    "source": src, "label_source": "generated", "scam_type": "job_ad", "base_key": ""})
        for b in BEH:
            row[b] = "0"
        new.append(row)
        return True

    def fill(templates, y, src, n, decorate):
        got, tries = 0, 0
        while got < n and tries < n * 30:
            tries += 1
            t = rng.choice(templates)()
            if decorate:
                t = rng.choice(OPEN) + t + rng.choice(CLOSE)
            got += add(t, y, src)

    fill(green_templates(rng), 0, "benign_chat", a.n_green, decorate=False)
    fill(red_templates(rng), 1, "red_chat", a.n_red, decorate=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows + new)
    from collections import Counter
    print(f"kept {len(rows)} v2 rows, added {len(new)} -> {OUT}")
    print(Counter((r["source"], r["y_mule"]) for r in new))


if __name__ == "__main__":
    main()
