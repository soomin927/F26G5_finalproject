import csv
import io
import json
import hmac
import time
import os
import streamlit as st
from world_tour_storage import init_db, all_progress, all_events, backup_bytes, backend_name

st.set_page_config(page_title='Teacher Dashboard',page_icon='🔒',layout='wide')
st.title('👩‍🏫 Teacher Dashboard')
# Shared teacher account for classroom demonstrations. Credentials are server-side only.
def teacher_setting(key):
    try:
        return str(st.secrets.get(key, os.environ.get(key, '')))
    except Exception:
        return str(os.environ.get(key, ''))

teacher_id = teacher_setting('TEACHER_ID').strip()
password = teacher_setting('TEACHER_PASSWORD')
AUTH_KEY = 'teacher_login_v2'


def clear_teacher_session():
    for key in (AUTH_KEY, 'teacher_authenticated', 'teacher_backup', 'teacher_backup_backend'):
        st.session_state.pop(key, None)


if not teacher_id or len(password) < 12 or password == 'REPLACE_WITH_A_STRONG_PASSWORD':
    clear_teacher_session()
    st.error('관리자 설정에서 TEACHER_ID와 12자 이상의 TEACHER_PASSWORD를 설정해 주세요.')
    st.stop()

# A change to the configured credentials invalidates the old authenticated session.
credential_marker = hmac.digest(password.encode('utf-8'),
                                ('teacher-login-v2:' + teacher_id).encode('utf-8'), 'sha256')
auth_marker = st.session_state.get(AUTH_KEY)
if not isinstance(auth_marker, bytes) or not hmac.compare_digest(auth_marker, credential_marker):
    clear_teacher_session()
    st.subheader('Teacher Login')
    st.caption('교사용 ID와 비밀번호를 입력해 주세요. 학생 여권과는 별도입니다.')
    with st.form('teacher_login_v2_form', clear_on_submit=True):
        entered_id = st.text_input('Teacher ID / 교사용 ID')
        entered_password = st.text_input('Password / 비밀번호', type='password')
        if st.form_submit_button('로그인 / Sign in'):
            if time.time() < st.session_state.get('teacher_retry_at', 0):
                st.warning('잠시 후 다시 시도해 주세요.')
            else:
                id_ok = hmac.compare_digest(entered_id.strip().encode('utf-8'), teacher_id.encode('utf-8'))
                password_ok = hmac.compare_digest(entered_password.encode('utf-8'), password.encode('utf-8'))
                if id_ok and password_ok:
                    st.session_state[AUTH_KEY] = credential_marker
                    st.session_state.pop('teacher_retry_at', None)
                    st.rerun()
                else:
                    st.session_state['teacher_retry_at'] = time.time() + 3
                    st.error('교사용 ID 또는 비밀번호가 올바르지 않습니다.')
    st.stop()

st.caption('교사 계정으로 로그인되었습니다.')
if st.button('교사 로그아웃 / Sign out'):
    clear_teacher_session()
    st.rerun()
init_db()
st.caption('Data storage: '+backend_name())
if st.button('🔄 최신 기록 새로고침'):
    st.rerun()

def score(items,kind):
    if not isinstance(items,list): return '미응시'
    valid=[x for x in items if isinstance(x,dict) and x.get('kind')==kind]
    return f"{valid[-1].get('correct',0)}/{valid[-1].get('total',0)}" if valid else '미응시'

def latest_check(logs,typ):
    valid=[x for x in logs if isinstance(x,dict) and x.get('type')==typ]
    return f"{valid[-1].get('correct',0)}/{valid[-1].get('total',0)}" if valid else '미확인'

def csv_bytes(rows):
    if not rows:return b''
    keys=list(dict.fromkeys(k for r in rows for k in r))
    stream=io.StringIO(); writer=csv.DictWriter(stream,fieldnames=keys);writer.writeheader()
    for row in rows:
        safe={}
        for k,v in row.items():
            val='' if v is None else str(v)
            if val.lstrip().startswith(('=','+','-','@')):val="'"+val
            safe[k]=val
        writer.writerow(safe)
    return stream.getvalue().encode('utf-8-sig')

students={}
for row in all_progress():
    sid=row['student_id']; person=students.setdefault(sid,{'name':row['student_name'],'modules':{},'updated':{}})
    if row['module']:
        person['modules'][row['module']]=json.loads(row['snapshot'])
        person['updated'][row['module']]=row['updated_at']
summary=[]
answers=['Korea','He holds out his hand.','Chloé touches her cheek to his cheek.','Hello','respect','False']
for sid,person in students.items():
    v=person['modules'].get('vocabulary',{}); r=person['modules'].get('reading',{})
    latest=r.get('postAnswers',{}); logs=r.get('logs',[])
    if not isinstance(latest,dict): latest={}
    first={}
    for e in logs:
        if isinstance(e,dict) and e.get('type')=='post_answer':first.setdefault(str(e.get('question')),e.get('correct') is True)
    summary.append({'학생 이름':person['name'],'학습 ID':sid,
        '레벨 테스트':score(v.get('scores',[]),'level'),'단어 학습':f"{len(v.get('studied',[]))}/14",
        '플래시카드 암기':len(v.get('flashKnown',[])),'최근 단어 시험':score(v.get('scores',[]),'main'),
        '복습 대기':sum(bool(x.get('pending')) for x in v.get('wrong',{}).values() if isinstance(x,dict)),
        '읽은 장면':f"{sum(bool(x) for x in r.get('sceneRead',[]))}/6",
        '읽기 A 첫 시도':f"{sum(first.values())}/{len(first)}" if first else '미응시',
        '읽기 A 현재 정답':f"{sum(latest.get(str(i))==a for i,a in enumerate(answers))}/6",
        '읽기 B 사전':latest_check(logs,'pre_match_check'),'읽기 B 사후':latest_check(logs,'post_match_check'),
        '쓰기 답안':r.get('writing',''),'최근 저장(UTC)':max(person['updated'].values(),default='미저장')})
cols=st.columns(3)
cols[0].metric('학습 여권 수',len(students));cols[1].metric('Vocabulary 기록',sum('vocabulary' in p['modules'] for p in students.values()));cols[2].metric('Reading 기록',sum('reading' in p['modules'] for p in students.values()))
if not students:
    st.info('아직 등록한 학생이 없습니다.')
else:
    st.subheader('학생별 학습 결과')
    st.dataframe(summary,use_container_width=True,hide_index=True)
    st.download_button('학생별 결과 CSV',csv_bytes(summary),'student_summary.csv','text/csv')
    st.subheader('학생 상세 보기')
    sid=st.selectbox('학생 선택',list(students),format_func=lambda x:f"{students[x]['name']} ({x[:8]})")
    person=students[sid]; v=person['modules'].get('vocabulary',{});r=person['modules'].get('reading',{})
    a,b=st.tabs(['Vocabulary','Reading'])
    with a:
        st.write('시험 점수 및 유형')
        st.dataframe(v.get('scores',[]),use_container_width=True)
        st.write('문항별 응답 / 힌트 / 정오답')
        st.dataframe([x for x in v.get('logs',[]) if isinstance(x,dict) and x.get('type')=='answer'],use_container_width=True)
    with b:
        st.write('장면별 예측');st.json(r.get('prePredictions',{}))
        st.write('나라와 인사법 연결 (사전 / 사후)');st.json({'pre':r.get('preMatches',{}),'post':r.get('postMatches',{})})
        st.write('학생의 쓰기 답안');st.text(r.get('writing','') or '미작성')
        st.write('문항별 응답');st.dataframe([x for x in r.get('logs',[]) if isinstance(x,dict) and x.get('type')=='post_answer'],use_container_width=True)
    st.subheader('누적 활동 기록')
    events=all_events(sid)
    st.dataframe(events,use_container_width=True,hide_index=True)
    st.download_button('선택 학생 활동 기록 CSV',csv_bytes(events),'student_events.csv','text/csv')
    st.download_button('전체 학생 활동 기록 CSV',csv_bytes(all_events()),'all_events.csv','text/csv')
st.divider()
if backend_name() == 'Supabase (PostgreSQL)':
    st.info('학습 기록은 Supabase의 PostgreSQL에 저장됩니다. 필요할 때 CSV 또는 SQLite 형식으로 백업할 수 있습니다.')
else:
    st.warning('현재 SQLite 모드입니다. Community Cloud 재시작/재배포 시 로컬 기록이 유실될 수 있습니다. 수업 직후 백업하세요.')
st.caption('학습 기록은 클라이언트에서 전달된 결과이므로 공식 성적 인증용으로 적합하지 않습니다.')
if st.button('SQLite 형식 백업 준비'):
    st.session_state.teacher_backup=backup_bytes()
    st.session_state.teacher_backup_backend=backend_name()
if st.session_state.get('teacher_backup') and st.session_state.get('teacher_backup_backend') == backend_name():
    st.download_button('SQLite 데이터베이스 다운로드',st.session_state.teacher_backup,'learning_records.db','application/octet-stream')
