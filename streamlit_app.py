import streamlit as st

st.set_page_config(
    page_title="Say Hello to New World!",
    page_icon="✈️",
    layout="wide",
)

home = st.Page("home.py", title="Home", icon="🏠", default=True)
intro = st.Page("0_Introduction.py", title="Welcome Aboard!", icon="🎬")
vocabulary = st.Page("1_Vocabulary.py", title="Vocabulary", icon="📚")
reading = st.Page("2_Reading.py", title="Reading", icon="📖")
teacher = st.Page("3_Teacher.py", title="Teacher Dashboard", icon="🔒")

page = st.navigation([home, intro, vocabulary, reading, teacher])
page.run()
