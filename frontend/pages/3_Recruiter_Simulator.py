import streamlit as st

from ui import page_setup

page_setup("Recruiter Simulator")
st.title("🎭 Recruiter Simulator")
st.warning("Training only. This is an AI playing a scam recruiter. Nothing here is a real offer.")

# Scripted scenarios based on the patterns in our data.
# Later: replace next_recruiter_message() with a call to an AI model.
SCENARIOS = {
    "💼 Telegram job recruiter": {
        "script": [
            "Hi! I saw your profile. Want to earn $300 a day, no experience needed?",
            "Easy job. You just lend me your bank account to receive some payments. 😊",
            "Don't worry, it's safe. Send me your Singpass login and OTP so I can set it up.",
            "Slots are limited, I need an answer in 10 minutes. Don't tell your parents, it's confidential.",
        ],
        "signs": [("Promises high pay for no experience", 0), ("Asks to use your bank account", 1),
                  ("Asks for Singpass or OTP", 2), ("Pressure and secrecy", 3)],
    },
    "💔 Online partner (love scam)": {
        "script": [
            "Good morning dear ❤️ I can't stop thinking about you. I'm an engineer working overseas.",
            "My company pays me from abroad but my bank here is blocked. Can I send the money to your account?",
            "Then just transfer it to my agent, and keep some for yourself. I trust only you.",
            "Please don't tell your family yet, they won't understand us. I need it done today.",
        ],
        "signs": [("Never met in person, quick 'love'", 0), ("Wants to use your bank account", 1),
                  ("Asks you to pass the money on", 2), ("Pressure and secrecy", 3)],
    },
}
choice = st.radio("Pick a scenario", list(SCENARIOS), horizontal=True)
if st.session_state.get("sim_choice") != choice:
    for k in ("sim_msgs", "sim_done"):
        st.session_state.pop(k, None)
    st.session_state.sim_choice = choice
SCRIPT = SCENARIOS[choice]["script"]
SIGNS = SCENARIOS[choice]["signs"]


def next_recruiter_message(turn: int) -> str:
    return SCRIPT[min(turn, len(SCRIPT) - 1)]


if "sim_msgs" not in st.session_state:
    st.session_state.sim_msgs = [("recruiter", SCRIPT[0])]
    st.session_state.sim_done = False

for role, msg in st.session_state.sim_msgs:
    with st.chat_message("assistant" if role == "recruiter" else "user"):
        st.write(msg)

if not st.session_state.sim_done:
    reply = st.chat_input("Reply to the recruiter...")
    if reply:
        turn = sum(1 for r, _ in st.session_state.sim_msgs if r == "recruiter")
        st.session_state.sim_msgs.append(("you", reply))
        st.session_state.sim_msgs.append(("recruiter", next_recruiter_message(turn)))
        st.rerun()
    if st.button("End chat and score me"):
        st.session_state.sim_done = True
        st.rerun()

if st.session_state.sim_done:
    st.subheader("Your score")
    shown = sum(1 for r, _ in st.session_state.sim_msgs if r == "recruiter")
    flagged = [s for s, i in SIGNS if i < shown]
    picks = st.multiselect("Which warning signs did you spot?", [s for s, _ in SIGNS])
    if picks:
        got = len(set(picks) & set(flagged))
        st.metric("Spotted", f"{got} / {len(flagged)}")
        for s in flagged:
            st.markdown(("✅ " if s in picks else "❌ ") + s)
    if st.button("Try again"):
        for k in ("sim_msgs", "sim_done"):
            st.session_state.pop(k, None)
        st.rerun()
