"""Server-side SQLite storage. Never commit the database to GitHub."""
import sqlite3
import json
import hashlib
import os
from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager

DB = Path(os.environ.get('LESSON_DB_PATH', Path(__file__).resolve().parent / 'data' / 'learning_records.db'))

def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

@contextmanager
def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA busy_timeout=15000')
    try:
        with conn:
            yield conn
    finally:
        conn.close()

def init_db():
    with connect() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS students (
          student_id TEXT PRIMARY KEY, student_name TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS progress (
          student_id TEXT NOT NULL REFERENCES students(student_id),
          module TEXT NOT NULL CHECK(module IN ('vocabulary','reading')),
          updated_at TEXT NOT NULL, snapshot TEXT NOT NULL,
          PRIMARY KEY(student_id,module)
        );
        CREATE TABLE IF NOT EXISTS events (
          student_id TEXT NOT NULL REFERENCES students(student_id),
          module TEXT NOT NULL, event_id TEXT NOT NULL, event_time TEXT, event_type TEXT,
          detail TEXT NOT NULL, PRIMARY KEY(student_id,module,event_id)
        );
        ''')

def register(student_id, student_name):
    with connect() as c:
        c.execute('INSERT OR IGNORE INTO students VALUES (?,?,?)',(student_id,student_name,now()))

def save_progress(student_id, module, snapshot):
    if module not in ('vocabulary','reading') or not isinstance(snapshot,dict):
        raise ValueError('잘못된 학습 기록')
    raw=json.dumps(snapshot,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    if len(raw.encode('utf-8'))>2_000_000:
        raise ValueError('기록 용량 한도 초과')
    saved=now()
    logs=snapshot.get('logs',[])
    if not isinstance(logs,list):
        raise ValueError('잘못된 이벤트 형식')
    with connect() as c:
        c.execute('''INSERT INTO progress VALUES (?,?,?,?)
            ON CONFLICT(student_id,module) DO UPDATE SET updated_at=excluded.updated_at,snapshot=excluded.snapshot''',
            (student_id,module,saved,raw))
        for index, event in enumerate(logs):
            if not isinstance(event,dict):
                continue
            detail=json.dumps(event,ensure_ascii=False,sort_keys=True,allow_nan=False)
            eid=hashlib.sha256((str(index)+':'+detail).encode()).hexdigest()
            c.execute('INSERT OR IGNORE INTO events VALUES (?,?,?,?,?,?)',
                (student_id,module,eid,str(event.get('time','')),str(event.get('type','')),detail))
    return saved

def all_progress():
    with connect() as c:
        return [dict(r) for r in c.execute('''SELECT s.student_id,s.student_name,s.created_at,p.module,p.updated_at,p.snapshot
            FROM students s LEFT JOIN progress p USING(student_id) ORDER BY s.created_at DESC''')]

def all_events(student_id=None):
    with connect() as c:
        q='''SELECT e.student_id,s.student_name,e.module,e.event_time,e.event_type,e.detail
            FROM events e JOIN students s USING(student_id)'''
        return [dict(r) for r in c.execute(q+(' WHERE e.student_id=?' if student_id else '')+' ORDER BY e.event_time', (student_id,) if student_id else ())]

def backup_bytes():
    # SQLite's backup API creates a consistent copy, even while students are working.
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'backup.db'
        with connect() as source:
            target=sqlite3.connect(path)
            try: source.backup(target)
            finally: target.close()
        return path.read_bytes()
