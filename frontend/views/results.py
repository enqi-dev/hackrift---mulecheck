"""Results: real numbers from our dataset (fair test: the model never sees the test cases)."""
import json
import os
import sys

import pandas as pd
import streamlit as st

from ui import page_setup

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")

page_setup("Results")
st.title("📈 Results")


@st.cache_data
def load():
    main = pd.read_csv(os.path.join(DATA, "final", "mulecheck_data.csv"), keep_default_na=False)
    ml = pd.read_csv(os.path.join(DATA, "ml", "mulecheck_ml_ready.csv"), keep_default_na=False)
    with open(os.path.join(DATA, "ml", "splits.json")) as f:
        splits = json.load(f)
    return main, ml, splits


@st.cache_data(show_spinner="Training on the train split and testing...")
def evaluate():
    main, ml, _ = load()
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    from backend.engine import MuleCheckEngine
    split = dict(zip(ml["id"], ml["split"]))
    main = main.assign(split=main["id"].map(split))
    eng = MuleCheckEngine(df=main[main["split"] == "train"])   # never sees val/test
    rows = []
    for _, r in main[main["split"].isin(["val", "test"])].iterrows():
        res = eng.check(r["text"])
        rows.append({"split": r["split"], "scam_type": r["scam_type"], "source": r["source"],
                     "truth": r["label"], "pred": res["level"]})
    return pd.DataFrame(rows)


main, ml, splits = load()

# 1. The data ---------------------------------------------------------------
st.header("1. Our data")
c1, c2, c3 = st.columns(3)
c1.metric("Messages", f"{len(main):,}")
c2.metric("🔴 RED (scam / mule)", f"{(main['label'] == 'RED').sum():,}")
c3.metric("🟢 GREEN (normal)", f"{(main['label'] == 'GREEN').sum():,}")
tab = main.pivot_table(index=["scam_type", "source"], columns="label", values="text",
                       aggfunc="count", fill_value=0)
st.dataframe(tab, use_container_width=True)
st.caption("job_ad = Telegram / job-site ads · love_scam = online romance chats. "
           "real_case = real Singapore police and news cases.")

# 2. Real cases -------------------------------------------------------------
st.header("2. Does it catch real scams?")
st.write(f"Split with random seed **{splits['seed']}**: "
         f"train {splits['sizes']['train']:,} · val {splits['sizes']['val']:,} · "
         f"test {splits['sizes']['test']:,} real cases. The checker is trained on **train only**.")
res = evaluate()
test = res[res["split"] == "test"]
by = pd.DataFrame({
    "Real cases": test.groupby("scam_type").size(),
    "Caught (RED)": test[test["pred"] == "RED"].groupby("scam_type").size(),
    "Flagged (RED or AMBER)": test[test["pred"] != "GREEN"].groupby("scam_type").size(),
}).fillna(0).astype(int)
st.dataframe(by, use_container_width=True)
caught = (test["pred"] == "RED").sum()
flagged = (test["pred"] != "GREEN").sum()
c1, c2 = st.columns(2)
c1.metric("Real cases caught as RED", f"{caught} / {len(test)}", f"{caught / len(test):.0%}")
c2.metric("Real cases flagged (RED or AMBER)", f"{flagged} / {len(test)}", f"{flagged / len(test):.0%}")

# 3. False alarms -----------------------------------------------------------
st.header("3. False alarms on normal messages")
val = res[res["split"] == "val"]
green = val[val["truth"] == "GREEN"]
st.metric("Normal messages wrongly blocked (RED)", f"{(green['pred'] == 'RED').sum()} / {len(green)}")
st.bar_chart(green["pred"].value_counts())

st.warning(
    "Honest limits: (1) every real test case is a scam, so false alarms are measured on the "
    "validation set, which is partly generated. (2) Generated messages are easier than real ones. "
    "Next step: our team hand-labels 133 real Telegram ads in data/final/needs_human_label.csv "
    "to measure false alarms on real ads.")
