# MuleCheck data schema (job ads + love scams)

One row per ad. Save as UTF-8 CSV (or one sheet in the workbook) with these columns, in this order.
Then run `python scripts/prepare_data.py FILE OUT_DIR --seed 42 --baseline` to check it.

| Column | Required | Allowed values / format |
|---|---|---|
| `id` | yes | Unique string, e.g. `MC00123`. Never reuse an id. |
| `text` | yes | The ad exactly as posted. Phone numbers replaced with `[PHONE]`. No two rows with identical text. |
| `label` | yes | `RED` (mule recruitment, or a love scam asking you to send or move money) or `GREEN` (normal). `AMBER` only on hand-labelled test rows. |
| `mule_behaviours` | yes | JSON list of zero or more of the six phrases below. Use `[]` for none. GREEN rows must be `[]`. A love scam where the person only sends their **own** money is RED with `[]`. |
| `source` | yes | `telegram_real`, `adaption_invent`, `emscad_kaggle`, `real_case`, `synthetic_love`, `huggingface_sms`, or `other` |
| `label_source` | yes | `human`, `rules`, `generated`, `dataset label`, or `police/news report` |
| `channel` | yes | Telegram channel name; `generated`; `emscad`; or the website domain for news/forum cases |
| `source_url` | no | Link to the original post or article. Leave blank if none. |
| `reason` | no | Short note on why it is RED. For audit only, never a model input. Leave blank, not `nan`. |
| `scam_type` | yes | `job_ad` or `love_scam` |

## The six mule behaviours (use these exact phrases)
- `receive and pass on money`
- `hand over bank account or card`
- `give Singpass/OTP/NRIC`
- `sell or register SIM cards`
- `collect or deliver cash or parcels`
- `open accounts for someone`

## Rules
1. No `split` column. Splitting is done by the script.
2. No `questions_to_ask`, `note` or `to_label` columns. Put the URL in `source_url` and the channel in `channel`.
3. A real test case is `source = real_case`. A row you labelled by hand gets `label_source = human`. Both go to the test set, so do not use them for training.
4. Generated rows must have `source = adaption_invent` (job ads) or `synthetic_love` (love scam chats) and `label_source = generated`, and must not contain placeholders such as `[HANDLE]` or `[TELEGRAM CHANNEL ...]`.
5. Blank cells stay blank. Do not write `nan`, `None` or `N/A`.
6. Every row has a `scam_type`. Rows from job ads (Telegram, Invent, Kaggle, job cases) are `job_ad`.

## Example row
```
id,text,label,mule_behaviours,source,label_source,channel,source_url,reason,scam_type
MC00624,"Give your bank account and get $1,500",RED,"[""hand over bank account or card""]",real_case,police/news report,www.straitstimes.com,https://www.straitstimes.com/...,"Sold 3 accounts; over $100,000 of proceeds",job_ad
```
