
from collections import defaultdict


def analyze_storage(file_paths):
    category_sizes = defaultdict(int)

    total_size = 0

    for item in file_paths:
        size = item["size"]
        category = item["category"]

        category_sizes[category] += size
        total_size += size

    return {
        "total_size": total_size,
        "category_sizes": dict(category_sizes),
        "total_files": len(file_paths)
    }


def format_size(size):
    units = ["B", "KB", "MB", "GB", "TB"]

    size = float(size)

    for unit in units:
        if size < 1024 or unit == "TB":
            return f"{size:.2f} {unit}"

        size /= 1024
