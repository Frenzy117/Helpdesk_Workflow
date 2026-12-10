import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / 'data'
DATABASE_DIR = DATA_DIR / 'databases'
DB_PATH = Path(os.environ['HELPDESK_DB'])
if not DB_PATH.is_absolute():
    DB_PATH = BASE_DIR.parent / DB_PATH
DB_PATH = str(DB_PATH)


@contextmanager
def get_connection():
    '''Open a connection with foreign keys on. Commit on success, roll back on error.'''
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute('PRAGMA foreign_keys = ON;')
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    schema = (DATA_DIR / 'schema.sql').read_text(encoding='utf-8')
    with get_connection() as conn:
        conn.executescript(schema)


if __name__ == '__main__':
    init_db()
    print('Database ready at', DB_PATH)