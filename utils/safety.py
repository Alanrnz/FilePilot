
import shutil
import os
from pathlib import Path

from utils.app_paths import get_quarantine_path


CRITICAL_DIRECTORY_NAMES = {
    "windows",
    "program files",
    "program files (x86)",
    "system volume information",
    "$recycle.bin",
}


def _same_or_child(path: Path, parent: Path) -> bool:
    try:
        path.resolve(strict=False).relative_to(parent.resolve(strict=False))
        return True
    except (ValueError, OSError):
        return False


def is_symbolic_link_or_junction(path: Path) -> bool:
    path = Path(path)
    if path.is_symlink():
        return True
    isjunction = getattr(os.path, "isjunction", None)
    return bool(isjunction and isjunction(str(path)))


def is_protected_path(path) -> bool:
    resolved = Path(path).resolve(strict=False)
    name_parts = {part.lower() for part in resolved.parts}
    if name_parts.intersection(CRITICAL_DIRECTORY_NAMES):
        return True

    for critical_name in (
        "windows",
        "program files",
        "program files (x86)",
    ):
        for drive in ("C:\\", "D:\\"):
            critical = Path(drive + critical_name)
            if _same_or_child(resolved, critical):
                return True

    from utils.app_paths import APP_DATA
    if _same_or_child(resolved, APP_DATA):
        return True

    return False


def validate_file_operation(source, destination=None, allow_appdata=False):
    source = Path(source).resolve(strict=False)
    if is_symbolic_link_or_junction(source):
        raise ValueError("Symbolic links and junctions cannot be moved.")
    if is_protected_path(source) and not allow_appdata:
        raise ValueError("Source is in a protected system or application directory.")
    if not source.is_file():
        raise ValueError("Source file does not exist.")

    if destination is not None:
        destination = Path(destination).resolve(strict=False)
        if is_symbolic_link_or_junction(destination.parent):
            raise ValueError("Destination is inside a symbolic link or junction.")
        if is_protected_path(destination) and not allow_appdata:
            raise ValueError("Destination is in a protected system or application directory.")

    return source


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
