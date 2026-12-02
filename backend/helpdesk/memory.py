import json
from .database import get_connection

def ensure_session(session_id, employee_id):
    with get_connection() as conn:
        conn.execute('INSERT OR IGNORE INTO sessions (session_id, employee_id) VALUES (?,?)', (session_id, employee_id),)

def save_message(session_id, role, content):
    with get_connection() as conn:
        conn.execute('INSERT INTO messages (session_id, role, content) VALUES (?,?,?)',(session_id,role,content),)

def load_history(session_id, limit=10):
    '''Return the last messages of a session oldest first, as chat dicts.'''
    with get_connection() as conn:
        rows = conn.execute('SELECT role, content FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT ?', (session_id, limit),).fetchall()
    return [{'role': r['role'],'content': r['content']} for r in reversed(rows)]

def set_state(session_id, key, default=None):
    with get_connection() as conn:
        row = conn.execute(
            'SELECT value FROM shared_state WHERE session_id = ? AND key = ?', (session_id, key),
        ).fetchone()
    return json.loads(row['value']) if row else default