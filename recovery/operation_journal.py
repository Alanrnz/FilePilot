import hashlib
import uuid
from datetime import datetime
from pathlib import Path

from database.db_manager import get_connection


def _now():
    return datetime.now().isoformat(timespec="seconds")


def calculate_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sha256(path, expected_hash):
    if not expected_hash:
        return True
    return Path(path).is_file() and calculate_sha256(path) == expected_hash


def start_operation(operation_type, original_path, destination_path=None,
                    file_size=None, sha256=None):
    operation_id = str(uuid.uuid4())
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO operation_journal
            (operation_id, operation_type, original_path, destination_path,
             timestamp, status, file_size, sha256, error_details)
            VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, NULL)
            """,
            (
                operation_id,
                operation_type,
                str(original_path),
                str(destination_path) if destination_path else None,
                _now(),
                file_size,
                sha256,
            ),
        )
    return operation_id


def update_operation(operation_id, status, error_details=None,
                     destination_path=None):
    with get_connection() as connection:
        if destination_path is None:
            connection.execute(
                """
                UPDATE operation_journal
                SET status=?, error_details=?, timestamp=?
                WHERE operation_id=?
                """,
                (status, error_details, _now(), operation_id),
            )
        else:
            connection.execute(
                """
                UPDATE operation_journal
                SET status=?, error_details=?, destination_path=?, timestamp=?
                WHERE operation_id=?
                """,
                (status, error_details, str(destination_path), _now(), operation_id),
            )


def get_operation(operation_id):
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT operation_id, operation_type, original_path, destination_path,
                   timestamp, status, file_size, sha256, error_details
            FROM operation_journal
            WHERE operation_id=?
            """,
            (operation_id,),
        ).fetchone()


def get_recent_operations(limit=100):
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT operation_id, operation_type, original_path, destination_path,
                   timestamp, status, file_size, sha256, error_details
            FROM operation_journal
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
