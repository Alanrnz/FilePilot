
import sqlite3
from datetime import datetime

from utils.app_paths import get_database_path


def get_connection():
    return sqlite3.connect(get_database_path())


def initialize_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                details TEXT,
                created_at TEXT NOT NULL
            )
        """)


def log_activity(action, details):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO activity
            (action, details, created_at)
            VALUES (?, ?, ?)
            """,
            (
                action,
                details,
                datetime.now().isoformat(timespec="seconds")
            )
        )


def get_recent_activity(limit=10):
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT action, details, created_at
            FROM activity
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        ).fetchall()
