from pathlib import Path
import streamlit as st
from streamlit.components.v1 import declare_component
from db import init_db, save_progress

_component=declare_component('world_tour_activity',path=str(Path(__file__).resolve().parent/'frontend'))

def show_lesson(module):
    init_db()
    if 'student_id' not in st.session_state:
        st.info('메인 화면에서 먼저 여권을 발급해 주세요.')
        st.page_link('streamlit_app.py',label='홈으로 돌아가기',icon='🏠')
        st.stop()
    sid=st.session_state.student_id
    key='lesson_'+module+'_'+sid
    st.caption('학습 기록이 자동 저장됩니다. 페이지를 떠나기 전 저장 완료 표시를 확인해 주세요.')
    result=_component(module=module,student_id=sid,student_name=st.session_state.student_name,
        ack=st.session_state.get(key+'_ack',''),saved_at=st.session_state.get(key+'_saved',''),
        error=st.session_state.get(key+'_error',''),key=key,default=None)
    if isinstance(result,dict):
        rev=result.get('revision')
        if isinstance(rev,str) and rev and len(rev)<150 and rev!=st.session_state.get(key+'_handled'):
            st.session_state[key+'_handled']=rev
            try:
                saved=save_progress(sid,module,result.get('snapshot'))
                st.session_state[key+'_ack']=rev
                st.session_state[key+'_saved']=saved
                st.session_state[key+'_error']=''
            except Exception:
                st.session_state[key+'_error']='서버 저장에 실패했습니다'
            st.rerun()
    st.page_link('streamlit_app.py',label='홈 / 다른 활동으로 이동',icon='🏠')
