import streamlit as st

from api_client import check_ad, read_screenshot, report_ad
from ui import TELEGRAM_URL, page_setup, render_result

page_setup("Check a message")
st.title("🛡️ MuleCheck")
st.markdown("#### Is this job offer or message a money mule trap?\n"
            "Lending your bank account, Singpass, OTP or SIM is a **crime in Singapore**, even if you didn't know. "
            "Check before you say yes.")
st.info(f"📱 Recruiters message you on Telegram, so MuleCheck is there too. "
        f"**[Open MuleCheck on Telegram]({TELEGRAM_URL})** and forward any message to check it.")
st.caption("Or paste a job ad, recruiter message, or a message from someone you met online below.")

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

shot = st.file_uploader("...or upload a screenshot of the chat or ad", type=["png", "jpg", "jpeg", "webp"])
if shot is not None and st.session_state.get("shot_id") != shot.file_id:
    st.session_state.shot_id = shot.file_id
    try:
        with st.spinner("Reading the screenshot..."):
            st.session_state.ad_text = read_screenshot(shot.getvalue())
        st.session_state.checked = st.session_state.ad_text
    except Exception as e:
        st.error(str(e))
if shot is not None:
    with st.expander("🖼️ Your screenshot"):
        st.image(shot, width=320)

text = st.text_area("Message", key="ad_text", height=160)

if st.button("Check", type="primary", disabled=not text.strip()):
    st.session_state.checked = text

checked = st.session_state.get("checked", "")
if checked and checked == text:
    try:
        with st.spinner("Checking..."):
            result = check_ad(text)
        render_result(result, text)
        if st.button("📣 Report this message", help="Adds it to the shared database, so the next person "
                                                     "who gets it (on web or Telegram) is warned."):
            r = report_ad(text)
            st.success(f"Reported. This message has now been reported {r['reports_total']} time(s).")
    except Exception as e:  # network or backend error
        st.error(f"Could not reach the checker: {e}")
