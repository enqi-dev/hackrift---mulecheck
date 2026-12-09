import streamlit as st

from api_client import check_ad
from ui import page_setup, render_result

page_setup("Check an ad")
st.title("🔍 Check an ad")
st.caption("Paste a job ad or recruiter message. Remove phone numbers first.")

EXAMPLES = {
    "Concert crew (mule)": "URGENT! Concert crew $500/week, no experience. Just register your bank account "
                           "and receive payments then transfer to our boss. DM @crewhire88 now",
    "Admin job (check terms)": "Part-time admin assistant $18/hour, flexible hours. Contact @jobs_sg to apply.",
    "Cafe crew (normal)": "Cafe crew wanted at Tampines, $14.50/hour, weekends. Interview at 12 Main St, "
                          "Sunny Cafe Pte Ltd. Email hr@sunnycafe.sg",
}

if "ad_text" not in st.session_state:
    st.session_state.ad_text = ""

cols = st.columns(len(EXAMPLES))
for col, (name, text) in zip(cols, EXAMPLES.items()):
    if col.button(name, use_container_width=True):
        st.session_state.ad_text = text

text = st.text_area("Job ad or message", key="ad_text", height=160)

if st.button("Check", type="primary", disabled=not text.strip()):
    try:
        with st.spinner("Checking..."):
            result = check_ad(text)
        render_result(result)
    except Exception as e:  # network or backend error
        st.error(f"Could not reach the checker: {e}")
