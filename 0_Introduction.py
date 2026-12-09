import streamlit as st

VIDEO_URL = "https://www.youtube.com/watch?v=kH8ZaL9qd4U"

st.title("✈️ Welcome Aboard!")
st.markdown("**Your learning journey starts here!**")
st.write(
    "Watch this guided tour to explore our website and learn how to "
    "use the Vocabulary and Reading activities before starting your journey."
)

st.video(VIDEO_URL)
st.markdown(f"[Watch on YouTube]({VIDEO_URL})")

st.divider()
if "student_id" in st.session_state:
    st.page_link("1_Vocabulary.py", label="Start Vocabulary", icon="📚")
else:
    st.info("Visit Home to get your passport before starting the activities.")
    st.page_link("home.py", label="Go to Home", icon="🏠")
