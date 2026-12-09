# 💔 Love Scams: our second focus

## Why love scams?
Money mules are not only recruited through job ads. Scammers also **build an online relationship first**, then ask for "help":

> *"Babe, my company account is frozen. Can you receive this payment for me and send it on?"*

The person thinks they are helping someone they love. In reality they are **moving scam money**, which makes them a money mule, or they are **losing their own savings**.

Our real-case search already found this pattern:
- Singapore Police charging documents list **Internet Love Scam** among the scam types that mules helped launder money for
- A news report described a man who accepted a friend request from "Jannah", texted her daily, and was then asked to make "purchases" by **transferring money to various bank accounts**. He lost his savings and went into debt.

So love scams fit MuleCheck's goal: **spot the moment someone is asked to move money, hand over an account, or share Singpass, whatever the story.**

---

## What MuleCheck will check in a chat
The same **6 mule behaviours** (see `SCHEMA.md`), plus love-scam warning signs:

| Warning sign | Example |
|---|---|
| Met online, never met in person or on a live video call | *"My camera is broken, can't video call"* |
| Moves fast to deep feelings | *"I've never felt this way about anyone"* within days |
| Story about being stuck or overseas | Working on an oil rig, in the army, account frozen |
| Asks you to **receive or send money** for them | *"Just receive it and transfer to my agent"* |
| Asks for **bank login, Singpass or OTP** | *"I need to verify the account"* |
| Pushes investment or "help my business" | *"Buy these items to boost my shop, you'll get commission"* |
| Secrecy | *"Don't tell your family, they won't understand us"* |

---

## Data plan

| Step | How | Tool | Status |
|---|---|---|---|
| 1. Find real love scam cases | Web search + `python scripts/find_real_scams.py --topic love` | Exa | ✅ 20 cases |
| 2. Write down each real case (what was asked, platform, what happened) | `data/raw/05_real_love_scam_cases.csv` | — | ✅ Done |
| 3. Training chats | `data/raw/06_love_scam_chats.csv` (generated + Hugging Face SMS), near-duplicates removed | — | ✅ 605 rows |
| 4. Add to the main data file | `scam_type = love_scam` in `mulecheck_data.csv` | `make_schema_file.py` | ✅ Done |

**Same golden rule:** generated chats are for **training only**. Results are measured on **real** cases only.

---

## Schema
Done: every row now has a **`scam_type`** column: `job_ad` or `love_scam` (see `SCHEMA.md`). Love scams use the same 6 mule behaviours. A love scam that only asks for the person's **own** money is RED with `mule_behaviours = []`.

## Results (real test cases)
- **19 of 20** real Singapore love scam cases caught (up from 14 before the training chats were added)
- Love scam training data also helped job ads: **25 of 26** (up from 21)
