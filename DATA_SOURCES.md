# 📚 Data Sources

> **Golden rule:** generated data is used **only for training**. Every result we report comes from **real data**. `scripts/prepare_data.py` always puts real cases and hand-labelled rows in the test set.

## Source files (`data/raw/`)

| File | Where it comes from | Real? | Rows | Used as |
|---|---|---|---|---|
| `01_telegram_real_job_ads.csv` | Public Telegram job channels `t.me/SgPartTimeAgency` and `t.me/sgparttimers`, collected with `scripts/collect_ads_multi.py` | ✅ Real | 624 unique | GREEN (491) + 133 for hand-labelling |
| `02_real_mule_cases_police_news.csv` | Singapore Police news releases and news reports (2024–2026), found with Exa and written up by hand | ✅ Real | 26 | RED, **test only** |
| `03_adaption_invent_RED_original.csv` | Adaption **Invent**, untouched download (prompt in `docs/invent_prompts.txt`) | ⚠️ Generated | 500 | RED, training only, after cleaning |
| `05_real_love_scam_cases.csv` | Singapore Police news releases and news reports (Yahoo News, The Star/ST, Malay Mail, Mothership), 2016–2026, written up by hand | ✅ Real | 20 | RED love scams, **test only**: 12 people turned into money mules by an online lover + 8 asked to send their own money |
| `06_love_scam_chats.csv` | Our team's love scam file: **generated** chats (`synthetic_love`) + a public [Hugging Face scam SMS dataset](https://huggingface.co/datasets/Shade63/scam-classification-multiclass) (`huggingface_sms`) | ⚠️ Generated / dataset | 1,205 → **605 kept** | Love scams: 350 RED + 255 GREEN (genuine dating chats), training only |
| `04_kaggle_emscad_jobs_clean.csv` | [Kaggle EMSCAD](https://www.kaggle.com/datasets/shivamb/real-or-fake-fake-jobposting-prediction) (US job ads, 2012–2014) | ✅ Real | 1,149 | Only the **300 real ads** are used, as GREEN |

## How the data was cleaned (`scripts/make_schema_file.py`)
- **Telegram ads:** duplicates removed, phone numbers → `[PHONE]`, recruiter handles → `[HANDLE]` (privacy). Ads the rules weren't sure about go to `needs_human_label.csv` instead of being guessed.
- **Real cases:** each written as the **offer the person received** (e.g. *"$3,000 for sharing your Singpass credentials"*), with the mule behaviour, source link and what happened to them. Most are described by police or reporters, because the original ads are screenshots.
- **Generated ads (500 → 426 kept):** broken rows fixed or removed, ads that **gave themselves away** (said "mule", "launder", "fake"…) removed, chat tags like `[User]:` turned into plain text, and over-used fake handles (e.g. `@jobs_sg_88` × 33) replaced with varied ones.
- **Kaggle:** the fake ads were **not used**. On a close check they are general job fraud, **not** money mule recruitment.
- **Love scam cases:** written the same way as the job cases: what the online "partner" asked for, the mule behaviour (or `[]` if they only asked for the person's own money), the link and what happened.
- **Love scam chats (1,205 → 605):** many rows were the **same message with only a name, place or amount changed** (the 458 Hugging Face SMS were only 34 different messages). We kept **at most 2 copies of each**, so the model can't just memorise templates. The type of love scam (e.g. *"asks you to receive money and forward it"*) is kept in `reason`. Note: the Hugging Face messages are Indian SMS (amounts in Rs / lakh / crore), so their style is different from Singapore chats.
- **Not used on purpose:** the generated AMBER ads. `SCHEMA.md` allows AMBER only on hand-labelled test rows.

## Output files

| File | Made by | What it is |
|---|---|---|
| `data/final/mulecheck_data.csv` | `make_schema_file.py` | ⭐ **Main data file**: 1,868 rows (822 RED · 1,046 GREEN; 1,243 job ads + 625 love scams), format in `SCHEMA.md` |
| `data/final/needs_human_label.csv` | `make_schema_file.py` | 133 real Telegram ads for the team to label by hand → they join the test set |
| `data/ml/mulecheck_clean.csv` | `prepare_data.py` | Canonical copy of the data |
| `data/ml/mulecheck_ml_ready.csv` | `prepare_data.py` | Ready for training: cleaned text, `split` (train 1,553 · val 269 · test 46 (random, seed 42)), `y_mule` 0/1, 6 behaviour flags |
| `data/ml/splits.json` | `prepare_data.py` | The random seed and split sizes (same seed → same split) |

## Privacy
Only **public** channels and **public** news/police pages were used. Phone numbers and real recruiter handles are masked. No keys or login files are in this repo.
