from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import streamlit as st
from streamlit.components.v1 import declare_component
from db import init_db, save_progress

# Only public HTML assets are served by the custom component.
_root = Path(__file__).resolve().parent
_assets = TemporaryDirectory(prefix='world-tour-frontend-')
for filename in ('index.html', 'vocabulary.html', 'reading.html'):
    copyfile(_root / filename, Path(_assets.name) / filename)
_component = declare_component('world_tour_activity', path=_assets.name)


def _save_result(sid, module, key):
    """Handle new component values before the page is redrawn."""
    if st.session_state.get('student_id') != sid:
        return
    result = st.session_state.get(key)
    if not isinstance(result, dict):
        return
    rev = result.get('revision')
    if (not isinstance(rev, str) or not rev or len(rev) >= 150
            or rev == st.session_state.get(key + '_handled')):
        return
    st.session_state[key + '_handled'] = rev
    try:
        saved = save_progress(sid, module, result.get('snapshot'))
        st.session_state[key + '_ack'] = rev
        st.session_state[key + '_saved'] = saved
        st.session_state[key + '_error'] = ''
    except Exception:
        st.session_state[key + '_error'] = '서버 저장에 실패했습니다'


def show_lesson(module):
    if 'student_id' not in st.session_state:
        st.info('메인 화면에서 먼저 여권을 발급해 주세요.')
        st.page_link('home.py', label='홈으로 돌아가기', icon='🏠')
        st.stop()
    sid = st.session_state.student_id
    key = 'lesson_' + module + '_' + sid
    # Avoid opening a fresh validation connection on every automatic save.
    if not st.session_state.get('_lesson_db_checked'):
        init_db()
        st.session_state['_lesson_db_checked'] = True
    # On a rerun, any pending value is available in Session State. This also
    # covers a value restored without a callback. Revision checking deduplicates.
    _save_result(sid, module, key)
    # Streamlit 1.55 dims stale elements during a rerun. Keep the lesson
    # iframe readable without changing reruns or the database save protocol.
    st.html("""
    <style>
      .stElementContainer:has(iframe) {
        transition: none !important;
      }
      .stElementContainer[data-stale="true"]:has(iframe) {
        opacity: 1 !important;
      }
    </style>
    """)
    st.caption('학습 기록이 자동 저장됩니다. 페이지를 떠나기 전 저장 완료 표시를 확인해 주세요.')
    _component(
        module=module,
        student_id=sid,
        student_name=st.session_state.student_name,
        ack=st.session_state.get(key + '_ack', ''),
        saved_at=st.session_state.get(key + '_saved', ''),
        error=st.session_state.get(key + '_error', ''),
        key=key,
        default=None,
        on_change=lambda: _save_result(sid, module, key),
    )
    st.page_link('home.py', label='홈 / 다른 활동으로 이동', icon='🏠')
