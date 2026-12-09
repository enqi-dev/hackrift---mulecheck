import pandas as pd
import streamlit as st

from ui import page_setup

page_setup("Results")
st.title("📈 Results")
st.error("PLACEHOLDER NUMBERS. Replace with real test-set results before showing anyone.")

# Replace with values from the hand-labelled test set.
df = pd.DataFrame(
    {
        "Plain LLM": [0.0, 0.0, 0.0],
        "MuleCheck v1": [0.0, 0.0, 0.0],
        "MuleCheck v2": [0.0, 0.0, 0.0],
    },
    index=["Detection rate (RED)", "AMBER accuracy", "False alarm rate"],
)
st.bar_chart(df.T)
st.dataframe(df)

st.subheader("User evidence")
c1, c2 = st.columns(2)
c1.metric("Students who spot a mule ad (before)", "TBD")
c2.metric("Simulator score (before → after)", "TBD")
