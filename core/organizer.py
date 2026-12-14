
import shutil
import threading
from pathlib import Path
from typing import Callable

from core.file_classifier import classify_file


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

    total = len(file_paths)

    for index, item in enumerate(file_paths, start=1):
        if cancel_event and cancel_event.is_set():
            break

        try:
            source = Path(item["path"]).resolve()

            if not source.is_file() or source.is_symlink():
                continue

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

            shutil.move(str(source), str(destination))
            organized += 1

        except (PermissionError, OSError, ValueError):
            failed.append(item["path"])

        finally:
            if progress_callback:
                progress_callback(
                    index,
                    total,
                    f"Processed {index} of {total} files",
                )

    return organized, failed
