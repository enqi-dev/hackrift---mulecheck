# 🛡️ MuleCheck

**Stopping Singapore youth from being recruited as money mules, before they say yes.**

Built for **HackRift 2026** (SIT, 7–11 Dec) · Theme: *How might we harness AI to make the world more safe, inclusive and resilient?*

**🤖 Try it:** message [@MuleCheckBot](https://t.me/MuleCheckBot) on Telegram. Forward or paste a job ad or chat.

---

## 🚨 The problem

Scam syndicates need bank accounts, Singpass logins and SIM cards to move stolen money. They get them by recruiting young people through:
- 💼 **Part-time job ads** on Telegram, Carousell and WhatsApp: *"Concert crew, $500/week, no experience needed"*
- 💔 **Online "relationships"**: *"Babe, can you receive this payment for me and send it on?"*

Many youth don't realise that **lending their bank account or Singpass is a crime** until their account is frozen and the police call.

What we found in **26 real Singapore cases** (police news releases and news reports, 2024–2026):
- Youth as young as **16** were offered **$150 to $9,000** for their bank account, Singpass, OTP or SIM cards
- **Telegram** is the main place they are recruited
- Many were **never paid**, but were still **charged**, jailed or sent for reformative training
- Under newer laws, money mules can face **caning** and **restrictions on their banking and mobile services**

**Why existing tools aren't enough:** tools like ScamShield protect **victims** who might lose money, and answer *"Is this a scam?"* with a yes or no. But a young person being recruited doesn't feel scammed. They're being paid. Their real question is: ***"Is this legal? Will I get in trouble?"***

---

## 💡 Our solution

MuleCheck reads a job ad or chat and tells youth, in simple words:

| Result | Meaning | What MuleCheck shows |
|---|---|---|
| 🔴 **RED** | Money mule / scam | The warning signs, plus **"what happens to you"** (account frozen → investigated → charged) |
| 🟡 **AMBER** | Probably legal, but check the terms | **Questions to ask** (e.g. *"Is there a basic salary, or commission only?"*) |
| 🟢 **GREEN** | Looks normal | Nothing to worry about |

### Main features
1. **📱 Telegram bot.** Forward or paste a message, get the result where recruiting happens. One-tap Report, `/practice` (chat with a fake recruiter) and `/help` (already said yes?). See [bot/README.md](bot/README.md).
2. **✅ SafeJobs.** Real part-time ads from public SG Telegram job channels, each one checked: mule ads blocked, AMBER ads come with questions to ask, and ads from recruiters that users reported are blocked live. In the bot (`/jobs`, or "Show me safe jobs instead" after a RED result), and as a SafeJobs Telegram channel kept up to date by `bot/patrol.py`.
3. **"What happens to you" timeline.** Real consequences from real Singapore cases.
4. **👥 "Seen before".** Every report goes into one shared database. Reworded copies of a reported message, and reported recruiter usernames, are flagged for the next person.
5. **💔 Love scam check** *(early version)*. Spots when an online "partner" asks you to move money or share your account. See [docs/LOVE_SCAM.md](docs/LOVE_SCAM.md).
6. **📡 Live dashboard** (website). One page: what MuleCheck is, live report counts, the **reported sender usernames**, what the scams ask for, the latest reports, and how accurate the checker is on real cases. See [frontend/README.md](frontend/README.md).
7. **👥 Group chats.** Add the bot to a group: it stays quiet and only warns on RED messages.

---

## 🔍 How MuleCheck spots a mule

Scammers change their **story** all the time (concert crew, admin assistant, "my account is frozen, babe"…), but they always ask for the **same few things**. MuleCheck looks for these **6 mule behaviours**:

1. Receive money into your account and pass it on
2. Hand over your bank account, card or login
3. Give away your Singpass, OTP or NRIC
4. Sell or register SIM cards
5. Collect or deliver cash or parcels
6. Open bank, crypto or e-wallet accounts for someone

Plus other warning signs: 💰 pay far above normal · ⏰ pressure or secrecy (*"don't tell your parents"*) · 💸 pay to start · 👤 one contact for many "companies" · ❓ missing company details.

---

## 📊 Our data

The main file is **`data/final/mulecheck_data.csv`**. It follows our standard format in **[SCHEMA.md](SCHEMA.md)**.

| scam_type | Source | What it is | RED | GREEN |
|---|---|---|---|---|
| job_ad | `telegram_real` | Real Singapore part-time job ads from public Telegram channels | – | 491 |
| job_ad | `real_case` | Real mule recruitment cases from Singapore Police and news | 26 | – |
| job_ad | `adaption_invent` | Mule recruitment examples generated with Adaption, then cleaned | 426 | – |
| job_ad | `emscad_kaggle` | Real job ads from the public Kaggle EMSCAD dataset | – | 300 |
| 💔 love_scam | `real_case` | Real Singapore love scam cases from police and news | 20 | – |
| 💔 love_scam | `synthetic_love` | Generated love scam chats + genuine dating chats (near-duplicates removed) | 282 | 255 |
| 💔 love_scam | `huggingface_sms` | Public Hugging Face romance/parcel scam SMS (near-duplicates removed) | 68 | – |
| | **Total** | | **822** | **1,046** |

Plus **133 real Telegram ads** in `data/final/needs_human_label.csv` that our team is labelling by hand. These become part of the **test set**.

👉 Where every file comes from and how we cleaned it: **[DATA_SOURCES.md](DATA_SOURCES.md)**

### ✅ Our golden rule
> **Generated data is only used for training. Every result we report comes from real data.**

`scripts/prepare_data.py` enforces this automatically: `real_case` and hand-labelled rows always go to the **test** set.

### Results (honest check)
The checker is tested on **real messages it never saw while learning**: the 46 real police/news cases (RED) and 158 real job ads (GREEN). Reproduce with `python scripts/train_eval.py --data data/ml/mulecheck_ml_ready_v3.csv --out results/v3`. The dashboard shows a copy of `results/v3/metrics.json` saved as `models/metrics.json`.

| Real test messages | Result (model, final v3 data) |
|---|---|
| Job-ad mule recruitment cases | **26 of 26** caught |
| 💔 Love scam cases | **13 of 20** caught |
| **All real scam cases** | **39 of 46 (85%)** caught |
| Real job ads wrongly flagged | **0 of 158** (no false alarms) |

**What this tells us:**
- ✅ It never called a real job ad a scam, and it caught every real job-ad mule case.
- ⚠️ **Love scams are the weak spot.** The 7 misses are all love scams where the message is mostly "my online partner needs help", with few money-mule words.
- ⚠️ Accuracy on our own **generated** data is ~99.9%, which is too easy. Only the real-data numbers count.
- 📈 The first baseline caught 44 of 46, but it was tested on scam cases only, so it could not see false alarms. Adding real GREEN ads and everyday chat to training (v2, v3) removed false alarms and cost some love-scam recall.

👉 Full details, all three data versions and how to reproduce: **[docs/MACHINE_LEARNING.md](docs/MACHINE_LEARNING.md)**

### Privacy
- Only **public** Telegram channels were read, slowly, and we never posted or messaged anyone
- Phone numbers → `[PHONE]`; real Telegram handles → `[HANDLE]` (in our dataset)
- User reports: the live dashboard never shows phone numbers, in the message or as a sender. The full report stays in the database only, so "seen before" can still recognise repeat scams.
- API keys and Telegram login files are **never** uploaded (see `.gitignore`)

---

## 🛠️ Tools we use

| Tool | What we use it for |
|---|---|
| **Adaption** | Generating training data (Invent) |
| **Exa** | Searching the web for real scam cases and checking if companies are real |
| **Kiro** | AI code editor used to build the project |
| **Telethon** | Reading public Telegram job channels (data collection and SafeJobs Patrol) |
| **Python, pandas, scikit-learn** | Cleaning data and the MuleCheck model (TF-IDF + logistic regression) |
| **python-telegram-bot** | The @MuleCheckBot Telegram bot |
| **FastAPI, Streamlit** | The checker API and the live dashboard |
| **Tesseract (pytesseract)** | Reading text from screenshots (built, switched off for now: future work) |

---

## 📁 What's in this repo

```
hackrift---mulecheck/
├── README.md            ← you are here
├── SCHEMA.md            ← the standard data format (job ads + love scams)
├── DATA_SOURCES.md      ← where every data file comes from
├── requirements.txt     ← libraries for the data scripts
├── config_TEMPLATE.py   ← copy to config.py and add your keys
├── channels.txt         ← Telegram job channels to read
│
├── backend/             ← the checker: rules + model + look-alikes, shared reports DB, OCR, API
├── bot/                 ← @MuleCheckBot, group filter, SafeJobs Patrol, all bot wording (messages.py)
├── frontend/            ← the live dashboard (Streamlit); also starts the bot when deployed online
├── models/metrics.json  ← test results shown on the dashboard
├── results/v1, v2, v3/  ← results of each data version
│
├── docs/
│   ├── MACHINE_LEARNING.md  ← the model, data versions and results
│   ├── LOVE_SCAM.md         ← plan for the love scam feature
│   └── invent_prompts.txt   ← prompts we gave Adaption Invent
│
├── scripts/             ← run from the main folder
│   ├── collect_ads_multi.py   1. read Telegram job channels
│   ├── find_real_scams.py     2. find real scam cases with Exa (--topic love for love scams)
│   ├── make_schema_file.py    3. clean + combine → main data file
│   ├── prepare_data.py        4. train/val/test split + ML file + baseline
│   ├── make_v2_data.py        5. v2: harder synthetic ads
│   ├── make_v3_data.py        6. v3: everyday chat, to stop false alarms
│   ├── train_eval.py          7. train + honest test → results/, models/metrics.json
│   ├── eval_engine.py         check the full checker on held-out sets
│   └── predict.py             score one message, no installs needed
│
└── data/
    ├── raw/             ← 6 source files (see DATA_SOURCES.md)
    ├── final/
    │   ├── mulecheck_data.csv      ⭐ MAIN data file
    │   └── needs_human_label.csv   real ads for the team to label
    ├── ml/              ← ready-to-train files (v1, v2, v3) + splits.json
    ├── eval/            ← hand-written probes + everyday chat, never trained on
    └── reports.db       ← user reports (created when the bot runs, never uploaded)
```

---

## ▶️ How to run it

### A. Run MuleCheck (bot + dashboard)

**1. Install** (once, from the main folder):
```bash
pip install -r backend/requirements.txt -r frontend/requirements.txt
```
Screenshots are switched off for now. To turn them on, set `MULECHECK_SCREENSHOTS=1` and install Tesseract: `brew install tesseract` (Mac) or the [Windows installer](https://github.com/UB-Mannheim/tesseract/wiki).

**2. Add the bot token.** Copy `config_TEMPLATE.py` to `config.py` and paste the token from @BotFather into `TELEGRAM_BOT_TOKEN`. Get it privately from the bot's owner; never post it in a group chat or on GitHub.

**3. Start both** (two terminals, both in the main folder):
```bash
python bot/telegram_bot.py
```
```bash
python -m streamlit run frontend/app.py
```
Only **one** copy of the bot can run at a time. Reports are saved on the laptop running the bot (`data/reports.db`), so run the dashboard on that same laptop.

**Or run it online.** One free Streamlit Community Cloud app runs **both** the dashboard and the bot (`frontend/bot_runner.py`), so judges and users need nothing installed. Steps: [frontend/README.md → Deploy online](frontend/README.md#deploy-online-streamlit-community-cloud).

> **Running it online (demo day)**
> - Only **one** copy of the bot may run. While the Streamlit app is live, don't run `bot/telegram_bot.py` on any laptop.
> - After pushing to `main`, open Streamlit Cloud → **Manage app → Reboot app**, so the bot picks up the new code and doesn't start twice. Avoid pushing during judging.
> - Free apps sleep when nobody visits, and the bot then stops replying. Open the link before the demo and every few hours.

More: [bot/README.md](bot/README.md) (commands, group chats, SafeJobs Patrol) · [backend/README.md](backend/README.md) (API) · [frontend/README.md](frontend/README.md) (dashboard, deploying)

### B. Rebuild the data

**1. Install** (once):
```bash
pip install -r requirements.txt
```

**2. Add your keys.** Copy `config_TEMPLATE.py` to `config.py` and fill in your Telegram, Exa and Adaption keys.
> ⚠️ Never upload `config.py`. It's already blocked by `.gitignore`.

**3. Run** from the main folder:
```bash
python scripts/collect_ads_multi.py      # 1. real job ads from Telegram
python scripts/find_real_scams.py        # 2. real scam cases (add --topic love for love scams)
python scripts/make_schema_file.py       # 3. clean + combine -> data/final/mulecheck_data.csv
python scripts/prepare_data.py data/final/mulecheck_data.csv data/ml --seed 42 --baseline   # 4. random split + ML file
```
**Only want to train a model?** Use `data/ml/mulecheck_ml_ready.csv`, which is already split. No keys needed.

---

## 🗺️ Progress

- [x] Collected 624 real Singapore job ads from Telegram
- [x] Found 26 real money mule cases (police and news)
- [x] Generated and cleaned mule (RED) and grey-zone (AMBER) examples with Adaption Invent
- [x] One standard data file (`SCHEMA.md`) + train/val/test splits + first baseline
- [ ] Team hand-labels the 133 ads in `needs_human_label.csv` (would add real GREEN/AMBER ads to the test set; none labelled yet)
- [x] 20 real love scam cases added (`scam_type = love_scam`)
- [x] Love scam training chats added (605 after removing near-duplicates)
- [x] Train and test the MuleCheck model (TF-IDF + logistic regression, v3 data): 39 of 46 real cases, 0 false alarms on 158 real ads
- [x] Harder training data (v2) and everyday chat (v3) to stop false alarms
- [ ] Improve love scam detection (13 of 20 real cases today)
- [ ] Turn screenshot checking back on (built with Tesseract OCR, switched off until it runs reliably online), for scams on Instagram, WhatsApp and TikTok
- [x] Telegram bot (text, report button, practice mode, `/jobs`, `/help`)
- [x] Bot in group chats (quiet, only warns on RED)
- [x] SafeJobs channel + Patrol (`bot/patrol.py`)
- [x] Shared reports database + "seen before" warnings
- [x] Live dashboard website (reported senders, latest reports, test results)
- [x] Online deployment: one Streamlit Community Cloud app runs the dashboard and the bot together
- [x] Privacy: the public dashboard hides phone numbers in reports
- [ ] Keep it online after the hackathon (free apps sleep when unused)

---

## ⚠️ Disclaimer

MuleCheck is a student hackathon project. It gives guidance, not legal advice. If you think you've been asked to act as a money mule, or you already have, **stop, contact your bank, and call the ScamShield Helpline at 1799** or the Police Hotline at 1800-255-0000.

---

*Made with ❤️ by our team at the Singapore Institute of Technology for HackRift 2026.*
