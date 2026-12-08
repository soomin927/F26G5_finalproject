import streamlit as st

st.set_page_config(
    page_title="Say Hello to New World!",
    page_icon="✈️",
    layout="wide",
)

home = st.Page("home.py", title="Home", icon="🏠", default=True)
vocabulary = st.Page("pages/1_Vocabulary.py", title="Vocabulary", icon="📚")
reading = st.Page("pages/2_Reading.py", title="Reading", icon="📖")
teacher = st.Page("pages/3_Teacher.py", title="Teacher Dashboard", icon="🔒")

page = st.navigation([home, vocabulary, reading, teacher])
page.run()
