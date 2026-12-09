import streamlit as st

from api_client import check_ad
from ui import page_setup, render_result

page_setup("Check a message")
st.title("🔍 Check a job ad or chat")
st.caption("Paste a job ad, recruiter message, or a message from someone you met online. "
           "Remove phone numbers first.")

EXAMPLES = {
    "💼 Concert crew": "URGENT! Concert crew $500/week, no experience. Just register your bank account "
                      "and receive payments then transfer to our boss. DM @crewhire88 now",
    "💼 Admin job": "Part-time admin assistant $45/hour, flexible hours, no experience needed. "
                   "Contact @jobs_sg to apply.",
    "💼 Cafe crew": "Cafe crew wanted at Tampines, $14.50/hour, weekends. Interview at 12 Main St, "
                   "Sunny Cafe Pte Ltd. Email hr@sunnycafe.sg",
    "💔 Online partner": "Hello dear, my late husband left money overseas. I need someone I trust to receive "
                        "it in your bank account and send it on to my lawyer. I will give you 15%.",
    "💔 Date chat": "Had such a fun time at dinner! I'll PayNow you my half later. Movie on Friday?",
}

if "ad_text" not in st.session_state:
    st.session_state.ad_text = ""

st.write("Try an example:")
cols = st.columns(len(EXAMPLES))
for col, (name, text) in zip(cols, EXAMPLES.items()):
    if col.button(name, use_container_width=True):
        st.session_state.ad_text = text

text = st.text_area("Message", key="ad_text", height=160)

if st.button("Check", type="primary", disabled=not text.strip()):
    try:
        with st.spinner("Checking..."):
            result = check_ad(text)
        render_result(result, text)
    except Exception as e:  # network or backend error
        st.error(f"Could not reach the checker: {e}")
