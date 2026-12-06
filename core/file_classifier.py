
from pathlib import Path

FILE_CATEGORIES = {
    "Images": {
        ".jpg", ".jpeg", ".png", ".gif", ".bmp",
        ".webp", ".svg", ".tiff", ".ico"
    },
    "Videos": {
        ".mp4", ".mkv", ".avi", ".mov", ".wmv",
        ".flv", ".webm", ".m4v"
    },
    "Documents": {
        ".pdf", ".doc", ".docx", ".txt", ".rtf",
        ".odt", ".xls", ".xlsx", ".ppt", ".pptx",
        ".csv"
    },
    "Audio": {
        ".mp3", ".wav", ".aac", ".flac", ".ogg",
        ".m4a", ".wma"
    },
    "Archives": {
        ".zip", ".rar", ".7z", ".tar", ".gz"
    },
    "Applications": {
        ".exe", ".msi", ".apk", ".bat", ".cmd"
    },
    "Code": {
        ".py", ".js", ".html", ".css", ".java",
        ".cpp", ".c", ".php", ".json", ".sql",
        ".ts", ".jsx", ".tsx"
    }
}


def classify_file(file_path):
    extension = Path(file_path).suffix.lower()

    for category, extensions in FILE_CATEGORIES.items():
        if extension in extensions:
            return category

    return "Others"
