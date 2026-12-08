import uuid
import streamlit as st
from db import init_db, register

st.set_page_config(page_title='Say Hello to New World!', page_icon='✈️', layout='wide')
init_db()
st.markdown('''<div style="padding:32px;border-radius:24px;background:linear-gradient(125deg,#172c68,#354fbe,#7847cf);color:white;"><div style="color:#ffe784;letter-spacing:.15em;font-weight:bold;">✈ ENGLISH WORLD TOUR · LESSON 3</div><h1 style="color:white;margin:12px 0">Say Hello to New World!</h1><p>Explore the world, learn English, and make new friends!</p>🌏 🇰🇷 ─── ✈ ─── 🇺🇸 ─── 🇫🇷 ─── 🇳🇿 ─── 🇹🇭</div>''',unsafe_allow_html=True)
st.header('🌏 Lesson Introduction')
st.write('Welcome to the International Youth Camp! Meet new friends from around the world and explore different ways to say hello.')
st.subheader('Learning Objectives')
st.markdown('''- Understand and use vocabulary related to greetings.
- Identify greeting customs in different countries.
- Understand the main ideas and details of the reading passage.
- Introduce Korean greeting customs in one or two English sentences.''')
st.header('🛂 My Passport')
if 'student_id' not in st.session_state:
    with st.form('passport'):
        name=st.text_input('NAME / 수업에서 안내한 이름 또는 학습용 별칭',max_chars=40)
        st.caption('학습 응답, 정오답, 활동 기록, 작성 답안은 수업 평가를 위해 서버에 저장되며 담당 교사만 조회할 수 있습니다. 실제 학생 사용 전 학교의 안내 및 동의 절차를 확인해 주세요.')
        agreed=st.checkbox('학습 기록 저장 안내를 확인했습니다.')
        if st.form_submit_button('✈ 여권 발급 및 여행 시작',type='primary'):
            if not name.strip() or not agreed:
                st.warning('이름 또는 학습용 별칭을 입력하고 저장 안내를 확인해 주세요.')
            else:
                student_id=str(uuid.uuid4())
                register(student_id,name.strip())
                st.session_state.student_id=student_id
                st.session_state.student_name=name.strip()
                st.rerun()
else:
    st.success(f"여권 발급 완료: {st.session_state.student_name}님")
    st.caption('학습을 마치면 각 페이지의 학습 기록 저장 버튼을 누르고 저장 완료 표시를 확인하세요.')
    if st.button('새 여행자 / 학생 변경'):
        for key in list(st.session_state):
            if key.startswith(('student_','lesson_')):
                del st.session_state[key]
        st.rerun()
st.header('🧭 Navigation')
left,right=st.columns(2)
with left:
    st.subheader('📚 Vocabulary')
    st.write('Learn new words · Listen · Flashcards · Quiz · Review')
    st.page_link('pages/1_Vocabulary.py',label='Vocabulary 시작',icon='📚',disabled='student_id' not in st.session_state)
with right:
    st.subheader('📖 Reading')
    st.write('Pre-reading → While-reading → Post-reading')
    st.page_link('pages/2_Reading.py',label='Reading 시작',icon='📖',disabled='student_id' not in st.session_state)
st.divider()
st.page_link('pages/3_Teacher.py',label='Teacher Dashboard · 교사용',icon='🔒')
