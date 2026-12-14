import shutil
import uuid
from datetime import datetime
from pathlib import Path

from database.db_manager import get_connection
from recovery.operation_journal import (
    calculate_sha256,
    start_operation,
    update_operation,
    verify_sha256,
)
from utils.app_paths import get_quarantine_path
from utils.safety import is_protected_path, validate_file_operation


def _now():
    return datetime.now().isoformat(timespec="seconds")


def unique_destination(destination):
    if not destination.exists():
        return destination
    counter = 1
    while True:
        candidate = destination.with_name(
            f"{destination.stem}_{counter}{destination.suffix}"
        )
        if not candidate.exists():
            return candidate
        counter += 1


def quarantine_file_recovery(file_path, root_folder=None):
    source = validate_file_operation(file_path)
    original = str(source)
    size = source.stat().st_size
    digest = calculate_sha256(source)
    operation_id = start_operation(
        "quarantine", original, None, size, digest
    )

    quarantine_root = get_quarantine_path()
    quarantine_root.mkdir(parents=True, exist_ok=True)
    quarantine_id = str(uuid.uuid4())

    destination = quarantine_root / quarantine_id / source.name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination = unique_destination(destination)

    try:
        shutil.move(str(source), str(destination))
        if not verify_sha256(destination, digest):
            raise OSError("Quarantined file failed integrity verification.")
        update_operation(operation_id, "success", destination_path=destination)

        with get_connection() as connection:
            connection.execute(
                """
                INSERT INTO quarantine_records
                (quarantine_id, original_path, quarantine_path, quarantined_at,
                 status, sha256, file_size, operation_id)
                VALUES (?, ?, ?, ?, 'quarantined', ?, ?, ?)
                """,
                (
                    quarantine_id,
                    original,
                    str(destination),
                    _now(),
                    digest,
                    size,
                    operation_id,
                ),
            )
        return {
            "quarantine_id": quarantine_id,
            "original_path": original,
            "quarantine_path": str(destination),
            "operation_id": operation_id,
            "sha256": digest,
        }
    except Exception as error:
        update_operation(operation_id, "failed", str(error), destination)
        raise


def get_quarantine_records():
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT quarantine_id, original_path, quarantine_path,
                   quarantined_at, status, sha256, file_size
            FROM quarantine_records
            WHERE status='quarantined'
            ORDER BY id DESC
            """,
        ).fetchall()


def restore_file(quarantine_id):
    with get_connection() as connection:
        record = connection.execute(
            """
            SELECT original_path, quarantine_path, sha256
            FROM quarantine_records
            WHERE quarantine_id=? AND status='quarantined'
            """,
            (quarantine_id,),
        ).fetchone()

    if not record:
        raise ValueError("Quarantine record was not found.")

    original_path, quarantine_path, digest = record
    source = validate_file_operation(
        quarantine_path,
        allow_appdata=True,
    )
    destination = Path(original_path)
    if is_protected_path(destination):
        raise ValueError("Original location is now protected.")

    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        destination = unique_destination(destination)
    validate_file_operation(source, destination, allow_appdata=True)

    operation_id = start_operation(
        "restore",
        str(source),
        str(destination),
        source.stat().st_size,
        digest,
    )
    try:
        shutil.move(str(source), str(destination))
        if not verify_sha256(destination, digest):
            raise OSError("Restored file failed integrity verification.")
        update_operation(operation_id, "success", destination_path=destination)
        with get_connection() as connection:
            connection.execute(
                """
                UPDATE quarantine_records
                SET status='restored'
                WHERE quarantine_id=? AND status='quarantined'
                """,
                (quarantine_id,),
            )
        return str(destination)
    except Exception as error:
        update_operation(operation_id, "failed", str(error), destination)
        raise
