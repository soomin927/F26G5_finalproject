import streamlit as st
from world_tour_storage import init_db, create_passport, authenticate_passport, valid_pin, load_progress, get_passport_number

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
    new_tab, return_tab = st.tabs(['✈ New Passport · 처음 학습하기', '🛂 My Passport · 이어서 학습하기'])
    with new_tab:
        with st.form('passport_new', clear_on_submit=True):
            name = st.text_input('NAME / 학습용 별칭', max_chars=40)
            pin = st.text_input('PIN (숫자 6~12자리)', type='password', max_chars=12)
            again = st.text_input('PIN 확인', type='password', max_chars=12)
            st.caption('이름 또는 학습용 별칭과 학습 활동 기록은 수업을 위해 저장됩니다. 학교 안내 및 동의 절차를 확인해 주세요.')
            agreed = st.checkbox('학습 기록 저장 안내를 확인했습니다.')
            if st.form_submit_button('✈ 여권 발급 및 여행 시작', type='primary'):
                if not name.strip() or not agreed:
                    st.warning('별칭을 입력하고 저장 안내를 확인해 주세요.')
                elif not valid_pin(pin) or pin != again:
                    st.warning('숫자 6~12자리 PIN을 입력하고 동일하게 확인해 주세요.')
                else:
                    try:
                        sid, name = create_passport(name, pin)
                    except Exception:
                        st.error('여권 발급에 실패했습니다. 담당 교사에게 문의해 주세요.')
                    else:
                        st.session_state.student_id = sid
                        st.session_state.student_name = name
                        st.rerun()
    with return_tab:
        st.caption('4자리 여권 번호와 PIN을 입력하세요. 이전에 발급받은 긴 여권 번호도 사용할 수 있습니다.')
        with st.form('passport_return', clear_on_submit=True):
            passport = st.text_input('PASSPORT NUMBER / 여권 번호', max_chars=36, placeholder='예: 4827')
            pin = st.text_input('PIN', type='password', max_chars=12)
            if st.form_submit_button('✈ Continue My Journey', type='primary'):
                try:
                    account = authenticate_passport(passport, pin)
                except Exception:
                    st.error('데이터베이스에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.')
                else:
                    if account is None:
                        st.warning('여권 번호 또는 PIN이 일치하지 않거나 잠겨 있습니다. 5회 오류 시 5분간 잠깁니다.')
                    else:
                        st.session_state.student_id, st.session_state.student_name = account
                        st.rerun()
else:
    st.success(f"Welcome, {st.session_state.student_name}! 🛂")
    st.caption('다음에 이어서 학습하려면 아래 여권 번호와 PIN을 꼭 보관하세요. 공유하지 마세요.')
    try:
        number = get_passport_number(st.session_state.student_id)
    except Exception:
        st.warning('4자리 여권 번호를 불러오지 못했습니다. 기존 여권 번호로 로그인할 수 있습니다. 담당 교사에게 문의해 주세요.')
        st.code(st.session_state.student_id, language=None)
    else:
        st.markdown('**Passport Number / 여권 번호**')
        st.code(number, language=None)
    st.caption('학습 기록은 자동 저장됩니다. 종료하기 전 서버 저장 완료 표시를 확인하세요.')
    labels = {'vocabulary':['출발 테스트','단어 학습','플래시카드','단어 시험','오답노트','여행 결과'],
              'reading':['Pre-reading','While-reading','Post-reading']}
    last_module, last_time = None, ''
    for module in ('vocabulary','reading'):
        try:
            snap, saved = load_progress(st.session_state.student_id, module)
        except Exception:
            st.warning(f'{module.title()} 진행 상황을 불러오지 못했습니다.')
            continue
        if snap is not None:
            stage = snap.get('page' if module == 'vocabulary' else 'stage', 0)
            choices = labels[module]
            detail = choices[stage] if isinstance(stage,int) and 0 <= stage < len(choices) else '학습 진행 중'
            if module == 'reading' and stage == 1:
                scene = snap.get('currentScene', 0)
                if isinstance(scene,int) and 0 <= scene < 6:
                    detail += f' · Scene {scene+1}'
            st.write(f'**{module.title()}** · {detail}')
            if saved >= last_time:
                last_module, last_time = module, saved
        else:
            st.caption(f'{module.title()} · 아직 시작하지 않음')
    if last_module:
        path = '1_Vocabulary.py' if last_module == 'vocabulary' else '2_Reading.py'
        st.page_link(path, label='✈ Continue My Journey · 마지막 활동 이어서 학습')
    if st.button('로그아웃 / 다른 여행자'):
        for key in list(st.session_state):
            if key.startswith(('student_', 'lesson_', '_lesson_')):
                del st.session_state[key]
        st.rerun()
st.header('🧭 Navigation')
left,right=st.columns(2)
with left:
    st.subheader('📚 Vocabulary')
    st.write('Learn new words · Listen · Flashcards · Quiz · Review')
    st.page_link('1_Vocabulary.py',label='Vocabulary 시작 / 이어서 학습',icon='📚',disabled='student_id' not in st.session_state)
with right:
    st.subheader('📖 Reading')
    st.write('Pre-reading → While-reading → Post-reading')
    st.page_link('2_Reading.py',label='Reading 시작 / 이어서 학습',icon='📖',disabled='student_id' not in st.session_state)
st.divider()
st.page_link('3_Teacher.py',label='Teacher Dashboard · 교사용',icon='🔒')
