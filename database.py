"""Everything that touches Postgres lives here. main.py never writes SQL itself.

The functions have the same names, arguments and results as the SQLite version,
which is why the endpoints didn't have to change.
"""
import os
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()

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
    try:
        with psycopg.connect(
            os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=5
        ) as conn:
            yield conn
    except psycopg.OperationalError as exc:  # stopped, unreachable, too many connections
        raise Unavailable from exc
    except (psycopg.DataError, UnicodeEncodeError) as exc:  # e.g. a zero byte in a title
        raise InvalidValue from exc


def init_db():
    """Create the table if it's missing, and add the examples if it's empty."""
    with connect() as conn:
        conn.execute(SCHEMA)
        if conn.execute("SELECT 1 FROM tasks LIMIT 1").fetchone() is None:
            insert_examples(conn)


def insert_examples(conn):
    with conn.cursor() as cursor:
        cursor.executemany("INSERT INTO tasks (title, done) VALUES (%s, %s)", SEED_TASKS)


# The biggest number LIMIT and OFFSET accept
MAX_INT = 2**63 - 1


def get_task(task_id):
    with connect() as conn:
        return conn.execute(
            "SELECT id, title, done FROM tasks WHERE id = %s", (task_id,)
        ).fetchone()


def list_tasks(done=None, search=None, limit=None, offset=0, sort="id"):
    # Only fixed text is ever added to the query. Values from the client go in
    # through %s so they can't be run as SQL.
    sql = "SELECT id, title, done FROM tasks"
    where, values = [], []
    if done is not None:
        where.append("done = %s")
        values.append(done)
    if search:
        where.append("title ILIKE %s")  # ILIKE = LIKE that ignores upper/lower case
        values.append(f"%{escape_like(search)}%")
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY lower(title), id" if sort == "title" else " ORDER BY id"
    sql += " LIMIT %s OFFSET %s"
    values += [None if limit is None else min(limit, MAX_INT), min(offset, MAX_INT)]  # None = no limit
    with connect() as conn:
        return conn.execute(sql, values).fetchall()


def escape_like(text):
    """% and _ are wildcards in LIKE. Escape them so ?search=% looks for a real %."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def stats():
    with connect() as conn:
        return conn.execute(
            "SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE done) AS done, "
            "COUNT(*) FILTER (WHERE NOT done) AS open FROM tasks"
        ).fetchone()


def create_task(title):
    with connect() as conn:
        return conn.execute(
            "INSERT INTO tasks (title) VALUES (%s) RETURNING id, title, done", (title,)
        ).fetchone()


def update_task(task_id, title=None, done=None):
    """Change only the fields that were sent. Returns None if there's no such task."""
    with connect() as conn:
        # COALESCE(%s, title) means "the new value, or the old one if none was sent"
        return conn.execute(
            "UPDATE tasks SET title = COALESCE(%s, title), done = COALESCE(%s, done), "
            "updated_at = now() WHERE id = %s RETURNING id, title, done",
            (title, done, task_id),
        ).fetchone()


def delete_task(task_id):
    """Returns True if a task was deleted, False if there was nothing to delete."""
    with connect() as conn:
        return conn.execute("DELETE FROM tasks WHERE id = %s", (task_id,)).rowcount > 0


def reset():
    with connect() as conn:
        conn.execute("TRUNCATE tasks RESTART IDENTITY")  # ids start at 1 again
        insert_examples(conn)
    return list_tasks()


def ping():
    try:
        with connect() as conn:
            conn.execute("SELECT 1")
        return True
    except Unavailable:
        return False
