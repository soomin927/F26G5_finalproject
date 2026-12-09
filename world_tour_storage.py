"""Data storage adapter for the existing Streamlit lessons.
SUPABASE_DB_URL selects Supabase PostgreSQL; unset selects local SQLite.
Never expose the database URL in frontend code or commit it to GitHub.
"""
import os
import json
import hashlib
import sqlite3
import tempfile
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone
import world_tour_sqlite as local


def _url():
    value = os.environ.get('SUPABASE_DB_URL', '').strip()
    if value:
        return value
    try:
        import streamlit as st
        return str(st.secrets.get('SUPABASE_DB_URL', '')).strip()
    except ImportError:
        return ''
    except Exception as exc:
        if isinstance(exc, FileNotFoundError) or type(exc).__name__ == 'StreamlitSecretNotFoundError':
            return ''
        raise


def backend_name():
    return 'Supabase (PostgreSQL)' if _url() else 'SQLite (local)'


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


@contextmanager
def _cloud():
    import psycopg
    from psycopg.rows import dict_row
    # Session pooler URL, port 5432. No fallback on connection failure.
    with psycopg.connect(_url(), sslmode='require', connect_timeout=10,
                         row_factory=dict_row, prepare_threshold=None) as c:
        yield c


def init_db():
    if not _url():
        return local.init_db()
    with _cloud() as c:
        for table in ('students', 'progress', 'events'):
            c.execute(f'SELECT 1 FROM world_tour.{table} LIMIT 0')


def register(student_id, student_name):
    if not _url():
        return local.register(student_id, student_name)
    with _cloud() as c:
        c.execute('INSERT INTO world_tour.students VALUES (%s,%s,%s) ON CONFLICT (student_id) DO NOTHING',
                  (student_id, student_name, now()))


def save_progress(student_id, module, snapshot):
    if not _url():
        return local.save_progress(student_id, module, snapshot)
    if module not in ('vocabulary', 'reading') or not isinstance(snapshot, dict):
        raise ValueError('잘못된 학습 기록')
    raw = json.dumps(snapshot, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    if len(raw.encode('utf-8')) > 2_000_000:
        raise ValueError('기록 용량 한도 초과')
    logs = snapshot.get('logs', [])
    if not isinstance(logs, list):
        raise ValueError('잘못된 이벤트 형식')
    saved = now()
    rows = []
    for index, event in enumerate(logs):
        if not isinstance(event, dict):
            continue
        detail = json.dumps(event, ensure_ascii=False, sort_keys=True, allow_nan=False)
        eid = hashlib.sha256((str(index) + ':' + detail).encode()).hexdigest()
        rows.append((student_id, module, eid, str(event.get('time', '')),
                     str(event.get('type', '')), detail))
    with _cloud() as c:
        c.execute('''INSERT INTO world_tour.progress VALUES (%s,%s,%s,%s)
            ON CONFLICT (student_id,module) DO UPDATE SET
            updated_at=EXCLUDED.updated_at,snapshot=EXCLUDED.snapshot''',
                  (student_id, module, saved, raw))
        if rows:
            with c.cursor() as cur:
                cur.executemany('''INSERT INTO world_tour.events VALUES (%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (student_id,module,event_id) DO NOTHING''', rows)
    return saved


def all_progress():
    if not _url():
        return local.all_progress()
    with _cloud() as c:
        return c.execute('''SELECT s.student_id,s.student_name,s.created_at,p.module,p.updated_at,p.snapshot
            FROM world_tour.students s LEFT JOIN world_tour.progress p USING(student_id)
            ORDER BY s.created_at DESC''').fetchall()


def all_events(student_id=None):
    if not _url():
        return local.all_events(student_id)
    q = '''SELECT e.student_id,s.student_name,e.module,e.event_time,e.event_type,e.detail
           FROM world_tour.events e JOIN world_tour.students s USING(student_id)'''
    with _cloud() as c:
        if student_id:
            return c.execute(q+' WHERE e.student_id=%s ORDER BY e.event_time', (student_id,)).fetchall()
        return c.execute(q+' ORDER BY e.event_time').fetchall()


def backup_bytes():
    if not _url():
        return local.backup_bytes()
    # Export a consistent cloud snapshot in the same SQLite format as before.
    tables = {
        'students': ('student_id','student_name','created_at'),
        'progress': ('student_id','module','updated_at','snapshot'),
        'events': ('student_id','module','event_id','event_time','event_type','detail'),
    }
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'backup.db'
        target = sqlite3.connect(path)
        try:
            target.executescript('''
                PRAGMA foreign_keys=ON;
                CREATE TABLE students(student_id TEXT PRIMARY KEY, student_name TEXT NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE progress(student_id TEXT NOT NULL REFERENCES students(student_id), module TEXT NOT NULL CHECK(module IN ('vocabulary','reading')), updated_at TEXT NOT NULL, snapshot TEXT NOT NULL, PRIMARY KEY(student_id,module));
                CREATE TABLE events(student_id TEXT NOT NULL REFERENCES students(student_id), module TEXT NOT NULL, event_id TEXT NOT NULL, event_time TEXT, event_type TEXT, detail TEXT NOT NULL, PRIMARY KEY(student_id,module,event_id));
            ''')
            with _cloud() as c, target:
                c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
                for table, cols in tables.items():
                    rows = c.execute(f'SELECT {",".join(cols)} FROM world_tour.{table}')
                    target.executemany(f'INSERT INTO {table} VALUES ({",".join("?" for _ in cols)})',
                                       (tuple(row[k] for k in cols) for row in rows))
        finally:
            target.close()
        return path.read_bytes()

# Resume Learning: random passport identifier + salted PIN hash. Credentials
# are never included in a learning snapshot, dashboard or normal data export.
import hmac
import secrets
import time
import uuid
import re

_PIN_ITERATIONS = 600_000


def _pin_digest(pin, salt):
    return hashlib.pbkdf2_hmac('sha256', pin.encode('ascii'), bytes.fromhex(salt), _PIN_ITERATIONS).hex()


def valid_pin(pin):
    return isinstance(pin, str) and re.fullmatch(r'[0-9]{6,12}', pin) is not None


def _local_passport_table(c):
    c.execute('''CREATE TABLE IF NOT EXISTS passport_credentials (
        student_id TEXT PRIMARY KEY REFERENCES students(student_id), salt TEXT NOT NULL,
        pin_hash TEXT NOT NULL, failed_attempts INTEGER NOT NULL DEFAULT 0,
        locked_until INTEGER NOT NULL DEFAULT 0)''')


    if 'passport_number' not in {r['name'] for r in c.execute('PRAGMA table_info(passport_credentials)')}:
        c.execute('ALTER TABLE passport_credentials ADD COLUMN passport_number TEXT')
    c.execute('CREATE UNIQUE INDEX IF NOT EXISTS passport_credentials_number_unique ON passport_credentials(passport_number)')


def _ensure_passport_number(c, sid, cloud):
    # Serialize number allocation, including migration of older accounts.
    if cloud:
        c.execute('SELECT pg_advisory_xact_lock(735240913)')
    schema = 'world_tour.' if cloud else ''
    p = '%s' if cloud else '?'
    row = c.execute(f'SELECT passport_number FROM {schema}passport_credentials WHERE student_id={p}', (sid,)).fetchone()
    if row is None:
        raise ValueError('Passport credentials not found')
    if row['passport_number']:
        return row['passport_number']
    used = {r['passport_number'] for r in c.execute(f'SELECT passport_number FROM {schema}passport_credentials WHERE passport_number IS NOT NULL')}
    available = [str(n) for n in range(1000, 10000) if str(n) not in used]
    if not available:
        raise ValueError('Passport number capacity reached')
    number = secrets.choice(available)
    c.execute(f'UPDATE {schema}passport_credentials SET passport_number={p} WHERE student_id={p}', (number, sid))
    return number


def get_passport_number(student_id):
    if _url():
        with _cloud() as c:
            return _ensure_passport_number(c, student_id, True)
    local.init_db()
    with local.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        _local_passport_table(c)
        return _ensure_passport_number(c, student_id, False)


def create_passport(student_name, pin):
    name = student_name.strip()
    if not name or len(name) > 40 or not valid_pin(pin):
        raise ValueError('Invalid passport details')
    sid = str(uuid.uuid4())
    salt = secrets.token_hex(16)
    digest = _pin_digest(pin, salt)
    if _url():
        with _cloud() as c:
            c.execute('INSERT INTO world_tour.students VALUES (%s,%s,%s)', (sid, name, now()))
            c.execute('''INSERT INTO world_tour.passport_credentials (student_id,salt,pin_hash)
                         VALUES (%s,%s,%s)''', (sid,salt,digest))
            _ensure_passport_number(c, sid, True)
    else:
        local.init_db()
        with local.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            _local_passport_table(c)
            c.execute('INSERT INTO students VALUES (?,?,?)', (sid,name,now()))
            c.execute('INSERT INTO passport_credentials (student_id,salt,pin_hash) VALUES (?,?,?)', (sid,salt,digest))
            _ensure_passport_number(c, sid, False)
    return sid, name


def _verify_passport(c, sid, pin, cloud):
    p = '%s' if cloud else '?'
    schema = 'world_tour.' if cloud else ''
    row = c.execute(f'''SELECT a.salt,a.pin_hash,a.failed_attempts,a.locked_until,s.student_name
                        FROM {schema}passport_credentials a JOIN {schema}students s USING(student_id)
                        WHERE a.student_id={p}''' + (' FOR UPDATE OF a' if cloud else ''), (sid,)).fetchone()
    if row is None:
        return None
    t = int(time.time())
    if row['locked_until'] > t:
        return None
    ok = hmac.compare_digest(_pin_digest(pin,row['salt']),row['pin_hash'])
    attempts = 0 if ok else (0 if row['locked_until'] else row['failed_attempts']) + 1
    locked = t + 300 if attempts >= 5 else 0
    c.execute(f'''UPDATE {schema}passport_credentials SET failed_attempts={p},locked_until={p}
                  WHERE student_id={p}''', (attempts,locked,sid))
    return (sid,row['student_name']) if ok else None


def _resolve_passport(c, passport, cloud):
    if re.fullmatch(r'[1-9][0-9]{3}', passport):
        schema = 'world_tour.' if cloud else ''
        p = '%s' if cloud else '?'
        row = c.execute(f'SELECT student_id FROM {schema}passport_credentials WHERE passport_number={p}', (passport,)).fetchone()
        return row['student_id'] if row is not None else None
    try:
        return str(uuid.UUID(passport))
    except (ValueError, AttributeError):
        return None


def authenticate_passport(passport, pin):
    if not valid_pin(pin) or not isinstance(passport, str):
        return None
    passport = passport.strip()
    if _url():
        with _cloud() as c:
            sid = _resolve_passport(c, passport, True)
            return _verify_passport(c, sid, pin, True) if sid else None
    local.init_db()
    with local.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        _local_passport_table(c)
        sid = _resolve_passport(c, passport, False)
        return _verify_passport(c, sid, pin, False) if sid else None


def load_progress(student_id, module):
    if module not in ('vocabulary','reading'):
        raise ValueError('Unknown lesson')
    if _url():
        with _cloud() as c:
            row = c.execute('SELECT snapshot,updated_at FROM world_tour.progress WHERE student_id=%s AND module=%s', (student_id,module)).fetchone()
    else:
        with local.connect() as c:
            row = c.execute('SELECT snapshot,updated_at FROM progress WHERE student_id=? AND module=?', (student_id,module)).fetchone()
    if row is None:
        return None, ''
    snapshot = json.loads(row['snapshot'])
    if not isinstance(snapshot,dict):
        raise ValueError('Invalid saved learning state')
    return snapshot, row['updated_at']
