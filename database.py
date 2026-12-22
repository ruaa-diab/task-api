"""Everything that touches SQLite lives here. main.py never writes SQL itself."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).parent / "tasks.db"

SEED_TASKS = [
    ("Read the CRUD assignment", True),
    ("Build the read endpoints", False),
    ("Push to GitHub", False),
]


@contextmanager
def connect():
    """Open a connection, commit if all went well, roll back if not, always close."""
    conn = sqlite3.connect(DB_PATH)  # creates the file if it doesn't exist
    conn.row_factory = sqlite3.Row  # lets us read columns by name
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    """Create the table if it's missing, and add the examples if it's empty."""
    with connect() as conn:
        # AUTOINCREMENT means the id of a deleted task is never given to a new one
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id    INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT    NOT NULL,
                done  BOOLEAN NOT NULL DEFAULT 0
            )
        """)
        if conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0:
            insert_examples(conn)


def insert_examples(conn):
    conn.executemany("INSERT INTO tasks (title, done) VALUES (?, ?)", SEED_TASKS)
