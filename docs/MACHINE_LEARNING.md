# MuleCheck machine learning: status and handoff

Branch: `machine-learning`. This is for teammates wiring the model into the backend, website and Telegram bot.

## What the model is
A supervised text classifier: **TF-IDF (1-2 word grams) + class-balanced logistic regression** that gives a mule probability (0-1).
The live checker (`backend/engine.py`) wraps it with three more layers:

1. **Rules** find the 6 mule behaviours and quote the matching words.
2. **Model** gives the probability. It is trained when the backend starts, from the CSV files, in a few seconds. **There is no saved scikit-learn file.**
3. **Look-alike** finds similar RED examples and the closest real police/news case.

The decision logic (RED / AMBER / GREEN) is in `MuleCheckEngine.check()`. The model itself only knows RED vs GREEN. **AMBER comes from rules and thresholds, not from a trained class.**

## Integration: what your teammates need
| Part | What to do |
|---|---|
| **Backend** | Nothing new. `pip install -r backend/requirements.txt`, then `uvicorn backend.main:app --port 8000`. `POST /check {"text": "..."}` returns the contract in `frontend/api_client.py`. `GET /health` should show `training_rows: 3473` (it trains on `data/final/mulecheck_data.csv` plus the synthetic rows in `data/ml/mulecheck_ml_ready_v3.csv`). |
| **Website** | Set `MULECHECK_API_URL=http://localhost:8000` and run `streamlit run frontend/app.py`. With no URL it loads the engine itself. |
| **Telegram bot** | Lives in PR #3 (`bot/`). It calls the same engine, or the API if `MULECHECK_API_URL` is set. |
| **Check it works** | `python scripts/eval_engine.py` (needs pandas and scikit-learn). It prints RED/AMBER/GREEN counts on held-out sets. Expect benign chat ~0 RED and real cases ~36 of 46 RED. |
| **No-install check** | `python scripts/predict.py "some ad text"` scores text with the saved reference model `results/v3/model.json`. |

Response fields: `level`, `score`, `reasons[{label, evidence}]`, `questions`, `timeline`, `safe_reply`, `seen_count`, plus `behaviours`, `model_probability`, `similar_real_case`.

## Data (3,473 rows in v3)
| File | What |
|---|---|
| `data/final/mulecheck_data.csv` | 1,868 original rows: real Telegram ads, EMSCAD, real police/news cases, Adaption Invent, love-scam chats |
| `data/ml/mulecheck_ml_ready_v2.csv` | + 825 rows: Invent ads rewritten into the real Telegram layout, real GREEN ads with a mule request inserted (RED), and with a legitimate money sentence inserted (GREEN) |
| `data/ml/mulecheck_ml_ready_v3.csv` | v2 + 780 rows: 520 benign chat (GREEN, incl. scam-awareness posts) and 260 short mule requests (RED) |
| `data/eval/probes.csv` | 36 hand-written ads and chats, never trained on |
| `data/eval/benign_chat_test.csv` | 42 benign chat messages, never trained on |

Why v2 and v3: v1 scored 100% because every real GREEN ad uses the `Title/Location/Salary` layout and most RED ads did not, so the model could cheat on layout and length. v2 fixes that. v3 fixes false alarms on ordinary chat that merely mentions a bank, NRIC, SIM or parcel.

## Results
Train/test split is seeded (`--seed 42`), random, stratified by source and label, and grouped so near-duplicate rows never cross the split. A shuffled-label control scores about 50%, so the pipeline is sound.

| | v1 (original) | v2 | **v3 (final)** |
|---|---|---|---|
| Rows | 1,868 | 2,693 | **3,473** |
| Random 80/20 test accuracy | 100% | 99.3% | **99.9%** |
| 5-fold grouped CV accuracy | 100% | 99.7% | **99.6%** |
| **Real data**: 46 real RED cases + 158 real GREEN ads, recall | 95.7% | 93.5% | **84.8%** |
| Real data: false alarm rate | 0% | 0% | **0%** |
| Real data: precision / F1 | 100% / 97.8% | 100% / 96.6% | **100% / 91.8%** |
| Hand-written probes (36), accuracy | 83.3% | 86.1% | **100%** |
| Benign chat (42), false alarms | not measured | not measured | **0** |
| Shuffled-label control | 47% | 52% | 57% |

**The numbers to quote are the real-data row.** The random-split and probe numbers are easy tests on mostly generated data. The probe score is optimistic because the RED chat templates were written after seeing which probes failed.

Real-data detail for v3 (model only, threshold 0.5): 26 of 26 real job-ad mule cases caught, **13 of 20 real love scams caught**, 158 of 158 real GREEN ads kept GREEN. At threshold 0.4 recall is 89.1% with 0% false alarms.

Full engine (rules + model), held-out sets, from `results/v3/engine_eval_standin.txt`:

| Set | RED | AMBER | GREEN |
|---|---|---|---|
| Benign chat, 42 (want GREEN) | 0 | 3 | 39 |
| Probes GREEN, 18 | 0 | 3 | 15 |
| Probes RED, 18 | 17 | 1 | 0 |
| Real cases, 46 (want RED) | 36 | 6 | 4 |
| Real GREEN ads, 791 | 1 | 82 | 708 |

Before this work, 14 of the 42 benign chat messages came out RED.

## Known limits
- **Engine numbers are from a stand-in.** The sandbox had no scikit-learn, so the engine-level table uses a stdlib model of the same kind for the probability. Run `scripts/eval_engine.py` to get the real numbers. The model-level metrics in `results/*/metrics.json` are all from the stdlib model too.
- **Love scams are the weak spot** (13 of 20 real cases). Misses are short descriptions of investment, parcel and "I need money" scams with no clear mule request. Needs more real love-scam data.
- **The real test set is small and all RED** (46 cases), plus real GREEN ads. There is no real AMBER ground truth. The 133 ads in `data/final/needs_human_label.csv` still need hand labels.
- **About 10% of real GREEN job ads come out AMBER** (soft rules such as "chat contact only"). SafeJobs will post those with questions.
- **Synthetic data artifacts.** Top RED features include phrases from the generated snippets (`fast onboarding`, `we send`). Real scammers may word things differently.
- **Adaption is not used yet.** All generated data was built locally from templates and the existing Invent ads. The v1 to v2 to v3 table is the learning-loop story, but it is not an Adaption retrain.
- **The keyword rules are English-only** and were tuned by hand on this data.

## Reproduce
```
python scripts/make_v2_data.py                    # v2 data
python scripts/make_v3_data.py                    # v3 data
python scripts/train_eval.py --data data/ml/mulecheck_ml_ready_v3.csv --out results/v3   # split, CV, metrics, model
python scripts/eval_engine.py                     # real engine, held-out sets (needs scikit-learn)
```
Same seed gives identical output. `results/v1` and `results/v2` are the earlier versions for the comparison chart.

## Suggested next steps
1. Hand-label the 133 real ads, then add them as the test set. This gives the first real AMBER and GREEN numbers.
2. Add real love-scam cases and chats to lift the 13 of 20.
3. Run `scripts/eval_engine.py` with scikit-learn and replace the stand-in table above.
4. Re-tune the RED threshold (0.5 vs 0.4) using the labelled set, since a lower threshold raised real recall with no false alarms.
