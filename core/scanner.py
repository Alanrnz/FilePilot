
import os
import threading
from pathlib import Path
from typing import Callable

from core.file_classifier import classify_file
from utils.safety import is_protected_path, is_symbolic_link_or_junction


def scan_folder(
    folder_path,
    cancel_event: threading.Event | None = None,
    progress_callback: Callable[[int, int, str], None] | None = None,
):
    folder = Path(folder_path).resolve()

    if not folder.exists() or not folder.is_dir():
        raise ValueError("Please select a valid folder.")
    if is_protected_path(folder):
        raise ValueError("Protected system or application directories cannot be scanned.")

    results = []

    excluded_names = {
        "quarantine",
        "__pycache__",
        "system volume information",
        "$recycle.bin"
    }

    processed = 0

    for root, dirs, files in os.walk(folder):
        if cancel_event and cancel_event.is_set():
            break

        # Skip managed and protected folders.
        dirs[:] = [
            name for name in dirs
            if name.lower() not in excluded_names
            and not name.startswith(".")
            and not is_symbolic_link_or_junction(Path(root) / name)
        ]

        for filename in files:
            if cancel_event and cancel_event.is_set():
                break

            file_path = Path(root) / filename

            try:
                if file_path.is_symlink():
                    continue

                if not file_path.is_file():
                    continue

                stat = file_path.stat()

                results.append({
                    "path": str(file_path),
                    "name": filename,
                    "size": stat.st_size,
                    "category": classify_file(file_path),
                    "modified": stat.st_mtime
                })

            except (PermissionError, OSError):
                continue
            finally:
                processed += 1
                if progress_callback:
                    progress_callback(
                        processed,
                        0,
                        f"Scanned {processed} files",
                    )

    return results
