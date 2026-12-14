
import shutil
from pathlib import Path

from utils.app_paths import get_quarantine_path


def quarantine_file(file_path, root_folder):
    source = Path(file_path).resolve()
    root = Path(root_folder).resolve()
    quarantine = get_quarantine_path()

    if not source.is_file():
        raise ValueError("File does not exist.")

    if source.is_symlink():
        raise ValueError("Symbolic links cannot be quarantined.")

    if not source.is_relative_to(root):
        raise ValueError("File is outside the selected folder.")

    if source == quarantine or quarantine in source.parents:
        raise ValueError("File is already in quarantine.")

    quarantine.mkdir(parents=True, exist_ok=True)

    # Preserve the original folder structure.
    relative_path = source.relative_to(root)
    destination = quarantine / relative_path

    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # Never overwrite a quarantined file.
    if destination.exists():
        stem = destination.stem
        suffix = destination.suffix
        counter = 1

        while destination.exists():
            destination = destination.with_name(
                f"{stem}_{counter}{suffix}"
            )
            counter += 1

    shutil.move(str(source), str(destination))

    return str(destination)
