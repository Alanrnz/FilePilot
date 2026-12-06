
import os
from pathlib import Path

from core.file_classifier import classify_file


def scan_folder(folder_path):
    folder = Path(folder_path).resolve()

    if not folder.exists() or not folder.is_dir():
        raise ValueError("Please select a valid folder.")

    results = []

    excluded_names = {
        "quarantine",
        "__pycache__",
        "system volume information",
        "$recycle.bin"
    }

    for root, dirs, files in os.walk(folder):
        # Skip managed and protected folders.
        dirs[:] = [
            name for name in dirs
            if name.lower() not in excluded_names
            and not name.startswith(".")
        ]

        for filename in files:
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

    return results
