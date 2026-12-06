
import os
from pathlib import Path

APP_NAME = "FilePilot"

APP_DATA = Path(
    os.environ["LOCALAPPDATA"]
) / APP_NAME

DATABASE_DIR = APP_DATA / "database"
QUARANTINE_DIR = APP_DATA / "quarantine"
LOG_DIR = APP_DATA / "logs"


def initialize_app_directories():
    for directory in (
        DATABASE_DIR,
        QUARANTINE_DIR,
        LOG_DIR
    ):
        directory.mkdir(parents=True, exist_ok=True)


def get_database_path():
    return DATABASE_DIR / "filepilot.db"


def get_quarantine_path():
    return QUARANTINE_DIR
