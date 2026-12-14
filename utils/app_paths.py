
import os
from pathlib import Path

APP_NAME = "FilePilot"

local_app_data = os.environ.get("LOCALAPPDATA")
if not local_app_data:
    local_app_data = str(
        Path.home() / "AppData" / "Local"
    )

APP_DATA = Path(local_app_data) / APP_NAME

DATABASE_DIR = APP_DATA / "database"
QUARANTINE_DIR = APP_DATA / "quarantine"
LOG_DIR = APP_DATA / "logs"
CACHE_DIR = APP_DATA / "cache"
AI_MODELS_DIR = APP_DATA / "ai_models"
BACKUP_DIR = APP_DATA / "backups"


def initialize_app_directories():
    for directory in (
        DATABASE_DIR,
        QUARANTINE_DIR,
        LOG_DIR,
        CACHE_DIR,
        AI_MODELS_DIR,
        BACKUP_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def get_database_path():
    return DATABASE_DIR / "filepilot.db"


def get_quarantine_path():
    return QUARANTINE_DIR
