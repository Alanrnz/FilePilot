
import shutil
import threading
from pathlib import Path
from typing import Callable
import os

from core.file_classifier import classify_file
from recovery.operation_journal import (
    calculate_sha256,
    start_operation,
    update_operation,
)
from utils.safety import validate_file_operation
from database.db_manager import get_connection


def unique_destination(destination):
    """Avoid overwriting files with identical names."""

    if not destination.exists():
        return destination

    parent = destination.parent
    stem = destination.stem
    suffix = destination.suffix

    counter = 1

    while True:
        candidate = parent / f"{stem}_{counter}{suffix}"

        if not candidate.exists():
            return candidate

        counter += 1


def organize_files(
    file_paths,
    root_folder,
    cancel_event: threading.Event | None = None,
    progress_callback: Callable[[int, int, str], None] | None = None,
):
    root = Path(root_folder).resolve()

    organized = 0
    failed = []
    operation_id = None

    total = len(file_paths)

    for index, item in enumerate(file_paths, start=1):
        if cancel_event and cancel_event.is_set():
            break

        operation_id = None
        try:
            source = Path(item["path"]).resolve()
            source = validate_file_operation(source)

            # Only organize files inside the selected folder.
            if not source.is_relative_to(root):
                failed.append(str(source))
                continue

            category = classify_file(source)

            # Don't move files already in their category folder.
            if source.parent.name == category:
                continue

            destination_folder = root / category

            if source.parent == destination_folder:
                continue

            destination_folder.mkdir(
                parents=True,
                exist_ok=True
            )

            destination = unique_destination(
                destination_folder / source.name
            )
            validate_file_operation(source, destination)
            size = source.stat().st_size
            digest = calculate_sha256(source)
            operation_id = start_operation(
                "organize",
                source,
                destination,
                size,
                digest,
            )
            shutil.move(str(source), str(destination))
            organized += 1
            update_operation(operation_id, "success", destination_path=destination)

        except (PermissionError, OSError, ValueError) as error:
            if operation_id:
                update_operation(operation_id, "failed", str(error))
            failed.append(item["path"])

        finally:
            if progress_callback:
                progress_callback(
                    index,
                    total,
                    f"Processed {index} of {total} files",
                )

    return organized, failed


def undo_organization(limit=100):
    """Restore successful organization moves that still exist."""
    undo_results = {"restored": 0, "failed": []}

    with get_connection() as connection:
        operations = connection.execute(
            """
            SELECT operation_id, original_path, destination_path
            FROM operation_journal
            WHERE operation_type='organize'
              AND status='success'
              AND operation_id NOT IN (
                  SELECT operation_id
                  FROM operation_journal
                  WHERE operation_type='undo_organization'
                    AND status='success'
              )
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    for _, original_path, destination_path in operations:
        original = Path(original_path)
        destination = Path(destination_path)

        if not destination.is_file():
            undo_results["failed"].append(
                f"Destination missing: {destination}"
            )
            continue

        try:
            validate_file_operation(destination, original)
        except (OSError, ValueError) as error:
            undo_results["failed"].append(str(error))
            continue

        if original.exists():
            undo_results["failed"].append(
                f"Original location already exists: {original}"
            )
            continue

        operation_id = start_operation(
            "undo_organization",
            destination,
            original,
            destination.stat().st_size,
            calculate_sha256(destination),
        )
        try:
            original.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(destination), str(original))
            update_operation(
                operation_id,
                "success",
                destination_path=original,
            )
            undo_results["restored"] += 1
        except (OSError, PermissionError, ValueError) as error:
            update_operation(operation_id, "failed", str(error))
            undo_results["failed"].append(str(error))

    return undo_results
