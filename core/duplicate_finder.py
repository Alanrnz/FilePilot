
import hashlib
from collections import defaultdict
from pathlib import Path


def calculate_hash(file_path, chunk_size=1024 * 1024):
    """Calculate SHA-256 without loading the entire file."""

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:
        while True:
            chunk = file.read(chunk_size)

            if not chunk:
                break

            sha256.update(chunk)

    return sha256.hexdigest()


def find_duplicates(file_paths):
    # First group files by size to reduce hashing work.
    size_groups = defaultdict(list)

    for item in file_paths:
        try:
            path = Path(item["path"])

            if path.is_symlink() or not path.is_file():
                continue

            size_groups[path.stat().st_size].append(item)

        except (OSError, PermissionError):
            continue

    duplicates = []

    # Files with different sizes cannot be identical.
    for size, items in size_groups.items():

        if len(items) < 2:
            continue

        hash_groups = defaultdict(list)

        for item in items:
            try:
                file_hash = calculate_hash(item["path"])
                hash_groups[file_hash].append(item)

            except (OSError, PermissionError):
                continue

        for file_hash, matching_files in hash_groups.items():

            if len(matching_files) > 1:
                duplicates.append({
                    "hash": file_hash,
                    "size": size,
                    "files": matching_files
                })

    return duplicates
