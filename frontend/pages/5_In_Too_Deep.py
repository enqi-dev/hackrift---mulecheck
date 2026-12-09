import streamlit as st

from ui import page_setup

page_setup("In too deep?")
st.title("🆘 In too deep?")
st.write("If you already gave your bank account, Singpass, OTP or SIM to someone, you can still act. "
         "Acting early matters more than being embarrassed.")

# Draft content. Person 4 to review wording and verify contacts before the demo.
st.subheader("Do these now")
st.markdown(
    "1. **Stop** all transfers and stop replying to the recruiter.\n"
    "2. **Do not delete** chats. Screenshot them as evidence.\n"
    "3. **Call your bank** and tell them your account may be misused.\n"
    "4. **Change** your Singpass and banking passwords.\n"
    "5. **Report** to the police (police.gov.sg or 999 if urgent) and call the Anti-Scam Helpline **1799**.\n"
    "6. Tell a trusted adult. You are not the first person this has happened to."
)
st.caption("Draft content. Verify contacts and steps with official sources before publishing.")
