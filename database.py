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


class Unavailable(Exception):
    """The database can't answer right now."""


class InvalidValue(Exception):
    """The database can't store this value."""


@contextmanager
def connect():
    """Open a connection, commit if all went well, roll back if not, always close."""
    conn = sqlite3.connect(DB_PATH)  # creates the file if it doesn't exist
    conn.row_factory = sqlite3.Row  # lets us read columns by name
    try:
        with conn:
            yield conn
    except sqlite3.OperationalError as exc:
        if "locked" in str(exc):  # another program is writing to the file
            raise Unavailable from exc
        raise
    except UnicodeEncodeError as exc:  # broken characters, like half an emoji
        raise InvalidValue from exc
    finally:
        conn.close()


def init_db():
    """Create the table if it's missing, and add the examples if it's empty."""
    with connect() as conn:
        # AUTOINCREMENT means the id of a deleted task is never given to a new one
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                title      TEXT    NOT NULL,
                done       BOOLEAN NOT NULL DEFAULT 0,
                created_at TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        if conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0:
            insert_examples(conn)


def insert_examples(conn):
    conn.executemany("INSERT INTO tasks (title, done) VALUES (?, ?)", SEED_TASKS)


# SQLite has no real boolean type. It stores 0 and 1, so turn those back into
# True and False here and the JSON looks the same as before.
def to_task(row):
    return {"id": row["id"], "title": row["title"], "done": bool(row["done"])}


# The biggest whole number SQLite can store
MAX_INT = 2**63 - 1


def get_task(task_id):
    if abs(task_id) > MAX_INT:
        return None  # sqlite3 would crash on it, and no task can have this id anyway
    with connect() as conn:
        row = conn.execute(
            "SELECT id, title, done FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
    return to_task(row) if row else None


def list_tasks(done=None, search=None, limit=None, offset=0, sort="id"):
    # Only fixed text is ever added to the query. Values from the client go in
    # through ? so they can't be run as SQL.
    sql = "SELECT id, title, done FROM tasks"
    where, values = [], []
    if done is not None:
        where.append("done = ?")
        values.append(done)
    if search:
        where.append("title LIKE ? ESCAPE '\\'")
        values.append(f"%{escape_like(search)}%")
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY title COLLATE NOCASE, id" if sort == "title" else " ORDER BY id"
    sql += " LIMIT ? OFFSET ?"
    values += [-1 if limit is None else min(limit, MAX_INT), min(offset, MAX_INT)]  # -1 = no limit
    with connect() as conn:
        return [to_task(row) for row in conn.execute(sql, values)]


def escape_like(text):
    """% and _ are wildcards in LIKE. Escape them so ?search=% looks for a real %."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def stats():
    with connect() as conn:
        total, finished = conn.execute(
            "SELECT COUNT(*), COUNT(CASE WHEN done = 1 THEN 1 END) FROM tasks"
        ).fetchone()
    return {"total": total, "done": finished, "open": total - finished}


def create_task(title):
    with connect() as conn:
        cursor = conn.execute("INSERT INTO tasks (title, done) VALUES (?, ?)", (title, False))
        return {"id": cursor.lastrowid, "title": title, "done": False}


def update_task(task_id, title=None, done=None):
    """Change only the fields that were sent. Returns None if there's no such task."""
    with connect() as conn:
        # COALESCE(?, title) means "the new value, or the old one if none was sent"
        conn.execute(
            "UPDATE tasks SET title = COALESCE(?, title), done = COALESCE(?, done), "
            "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (title, done, task_id),
        )
    return get_task(task_id)


def delete_task(task_id):
    """Returns True if a task was deleted, False if there was nothing to delete."""
    if abs(task_id) > MAX_INT:
        return False
    with connect() as conn:
        return conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,)).rowcount > 0


def reset():
    with connect() as conn:
        conn.execute("DELETE FROM tasks")
        conn.execute("DELETE FROM sqlite_sequence WHERE name = 'tasks'")  # ids start at 1 again
        insert_examples(conn)
    return list_tasks()
