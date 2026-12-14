
import sqlite3
from datetime import datetime
from pathlib import Path

from utils.app_paths import get_database_path


def get_connection():
    connection = sqlite3.connect(get_database_path(), timeout=30)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


SCHEMA_VERSION = 2


def _table_exists(connection, table_name):
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    ).fetchone() is not None


def _ensure_activity_migration(connection):
    if not _table_exists(connection, "activity"):
        connection.execute("""
            CREATE TABLE activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                details TEXT,
                created_at TEXT NOT NULL
            )
        """)


def initialize_database():
    Path(get_database_path()).parent.mkdir(parents=True, exist_ok=True)
    with get_connection() as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("""
            CREATE TABLE IF NOT EXISTS schema_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        _ensure_activity_migration(connection)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                details TEXT,
                created_at TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS operation_journal (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                operation_id TEXT NOT NULL UNIQUE,
                operation_type TEXT NOT NULL,
                original_path TEXT NOT NULL,
                destination_path TEXT,
                timestamp TEXT NOT NULL,
                status TEXT NOT NULL,
                file_size INTEGER,
                sha256 TEXT,
                error_details TEXT
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS quarantine_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                quarantine_id TEXT NOT NULL UNIQUE,
                original_path TEXT NOT NULL,
                quarantine_path TEXT NOT NULL,
                quarantined_at TEXT NOT NULL,
                status TEXT NOT NULL,
                sha256 TEXT,
                file_size INTEGER,
                operation_id TEXT,
                FOREIGN KEY(operation_id)
                    REFERENCES operation_journal(operation_id)
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS scan_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                root_folder TEXT NOT NULL,
                file_count INTEGER NOT NULL,
                total_size INTEGER NOT NULL,
                scanned_at TEXT NOT NULL
            )
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_journal_status
            ON operation_journal(status)
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_quarantine_status
            ON quarantine_records(status)
        """)
        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_activity_created
            ON activity(created_at)
        """)
        connection.execute(
            "INSERT OR REPLACE INTO schema_meta(key, value) VALUES (?, ?)",
            ("schema_version", str(SCHEMA_VERSION)),
        )
        connection.execute(
            """
            UPDATE operation_journal
            SET status='interrupted',
                error_details='Operation interrupted before completion',
                timestamp=?
            WHERE status='pending'
            """,
            (datetime.now().isoformat(timespec="seconds"),),
        )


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
