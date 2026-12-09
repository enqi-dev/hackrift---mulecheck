"""SafeJobs: real Telegram part-time ads, with mule ads filtered out."""
import os

import pandas as pd
import streamlit as st

from api_client import check_ad
from ui import COLORS, EMOJI, page_setup

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FINAL = os.path.join(ROOT, "data", "final")

page_setup("SafeJobs")
st.title("✅ SafeJobs")
st.caption("Real part-time ads collected from public SG Telegram job channels. "
           "Every ad is checked first. Mule ads are hidden.")


@st.cache_data(show_spinner="Checking ads...")
def load_feed(n: int = 80) -> pd.DataFrame:
    main = pd.read_csv(os.path.join(FINAL, "mulecheck_data.csv"), keep_default_na=False)
    ads = main[main["source"] == "telegram_real"]
    unsure = os.path.join(FINAL, "needs_human_label.csv")
    if os.path.exists(unsure):
        ads = pd.concat([ads, pd.read_csv(unsure, keep_default_na=False)], ignore_index=True)
    ads = ads.sample(min(n, len(ads)), random_state=7)
    rows = []
    for _, a in ads.iterrows():
        res = check_ad(a["text"])
        rows.append({"text": a["text"], "channel": a.get("channel", ""), "level": res["level"],
                     "score": res["score"], "reasons": res["reasons"], "questions": res["questions"]})
    return pd.DataFrame(rows)


feed = load_feed()
counts = feed["level"].value_counts()
c1, c2, c3 = st.columns(3)
c1.metric("🟢 Looks normal", int(counts.get("GREEN", 0)))
c2.metric("🟠 Check first", int(counts.get("AMBER", 0)))
c3.metric("🔴 Blocked", int(counts.get("RED", 0)))

show = st.multiselect("Show", ["GREEN", "AMBER", "RED"], default=["GREEN", "AMBER"])
search = st.text_input("Search jobs", placeholder="e.g. event, retail, tuition")

view = feed[feed["level"].isin(show)]
if search:
    view = view[view["text"].str.contains(search, case=False, regex=False)]
view = view.sort_values("score")

st.write(f"{len(view)} ads")
for _, ad in view.iterrows():
    with st.container(border=True):
        st.markdown(
            f"<span style='color:{COLORS[ad['level']]};font-weight:700'>{EMOJI[ad['level']]} {ad['level']}</span>"
            f" &nbsp; <small>{ad['channel']}</small>", unsafe_allow_html=True)
        st.write(ad["text"][:600] + ("..." if len(ad["text"]) > 600 else ""))
        if ad["level"] == "AMBER":
            with st.expander("Why check first, and what to ask"):
                for r in ad["reasons"]:
                    st.markdown(f"- {r['label']} (`{r['evidence']}`)")
                for q in ad["questions"]:
                    st.markdown(f"- ❓ {q}")
        if ad["level"] == "RED":
            st.error("Blocked: " + "; ".join(r["label"] for r in ad["reasons"][:2]))

st.caption("Phone numbers in the ads were replaced with [PHONE] for privacy.")
