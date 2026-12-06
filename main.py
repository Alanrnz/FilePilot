
import sys

from PySide6.QtWidgets import QApplication

from ui.dashboard import Dashboard
from database.db_manager import initialize_database
from utils.app_paths import initialize_app_directories


def main():
    initialize_app_directories()
    initialize_database()

    app = QApplication(sys.argv)
    app.setApplicationName("FilePilot")

    app.setStyle("Fusion")

    window = Dashboard()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
