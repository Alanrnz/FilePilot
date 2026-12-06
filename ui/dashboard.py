
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit,
    QFileDialog, QTableWidget, QTableWidgetItem,
    QMessageBox, QTabWidget, QHeaderView,
    QAbstractItemView
)

from PySide6.QtCore import Qt

from core.scanner import scan_folder
from core.organizer import organize_files
from core.duplicate_finder import find_duplicates
from core.storage_analyzer import analyze_storage, format_size
from database.db_manager import log_activity, get_recent_activity
from utils.safety import quarantine_file


class Dashboard(QWidget):

    def __init__(self):
        super().__init__()

        self.root_folder = ""
        self.files = []
        self.duplicates = []

        self.setWindowTitle("FilePilot - File Organizer")
        self.resize(1050, 700)

        self.build_ui()

    def build_ui(self):

        main_layout = QVBoxLayout(self)

        title = QLabel("FilePilot")
        title.setStyleSheet(
            "font-size: 28px; font-weight: bold;"
        )

        subtitle = QLabel(
            "Local file organization and duplicate cleaner"
        )

        main_layout.addWidget(title)
        main_layout.addWidget(subtitle)

        # Folder selection
        folder_layout = QHBoxLayout()

        self.folder_input = QLineEdit()
        self.folder_input.setPlaceholderText(
            "Select a folder to scan..."
        )

        browse_button = QPushButton("Browse")
        browse_button.clicked.connect(self.select_folder)

        scan_button = QPushButton("Scan Folder")
        scan_button.clicked.connect(self.scan_files)

        folder_layout.addWidget(self.folder_input)
        folder_layout.addWidget(browse_button)
        folder_layout.addWidget(scan_button)

        main_layout.addLayout(folder_layout)

        # Summary
        summary_layout = QHBoxLayout()

        self.file_count = QLabel("Files: 0")
        self.storage_label = QLabel("Storage: 0 B")
        self.duplicate_count = QLabel("Duplicate groups: 0")

        for label in (
            self.file_count,
            self.storage_label,
            self.duplicate_count
        ):
            label.setStyleSheet(
                "padding: 12px; font-size: 15px;"
                "background: #eeeeee; border-radius: 5px;"
            )
            summary_layout.addWidget(label)

        main_layout.addLayout(summary_layout)

        # Tabs
        self.tabs = QTabWidget()

        self.files_table = QTableWidget(0, 4)
        self.files_table.setHorizontalHeaderLabels([
            "Name", "Category", "Size", "Location"
        ])

        self.files_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.files_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.files_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.tabs.addTab(self.files_table, "Files")

        # Duplicate tab
        duplicate_page = QWidget()
        duplicate_layout = QVBoxLayout(duplicate_page)

        self.duplicate_table = QTableWidget(0, 4)

        self.duplicate_table.setHorizontalHeaderLabels([
            "Select", "File Name", "Size", "Location"
        ])

        self.duplicate_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        self.duplicate_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.duplicate_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.duplicate_table.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection
        )

        duplicate_layout.addWidget(self.duplicate_table)

        self.find_button = QPushButton("Find Duplicates")
        self.find_button.clicked.connect(self.scan_duplicates)

        self.quarantine_button = QPushButton(
            "Quarantine Selected Duplicates"
        )

        self.quarantine_button.clicked.connect(
            self.quarantine_selected
        )

        duplicate_buttons = QHBoxLayout()
        duplicate_buttons.addWidget(self.find_button)
        duplicate_buttons.addWidget(self.quarantine_button)

        duplicate_layout.addLayout(duplicate_buttons)

        self.tabs.addTab(duplicate_page, "Duplicates")

        # Storage tab
        storage_page = QWidget()
        storage_layout = QVBoxLayout(storage_page)

        self.storage_table = QTableWidget(0, 3)
        self.storage_table.setHorizontalHeaderLabels([
            "Category", "Files", "Storage Used"
        ])

        self.storage_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        storage_layout.addWidget(self.storage_table)

        self.tabs.addTab(storage_page, "Storage")

        # Activity tab
        activity_page = QWidget()
        activity_layout = QVBoxLayout(activity_page)

        self.activity_table = QTableWidget(0, 3)
        self.activity_table.setHorizontalHeaderLabels([
            "Action", "Details", "Date"
        ])

        self.activity_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        activity_layout.addWidget(self.activity_table)

        refresh_activity = QPushButton("Refresh History")
        refresh_activity.clicked.connect(self.refresh_activity)

        activity_layout.addWidget(refresh_activity)

        self.tabs.addTab(activity_page, "Activity")

        main_layout.addWidget(self.tabs)

        # Organization controls
        organize_button = QPushButton(
            "Organize Files into Categories"
        )

        organize_button.clicked.connect(
            self.organize_scanned_files
        )

        main_layout.addWidget(organize_button)

        self.status_label = QLabel("Ready.")
        main_layout.addWidget(self.status_label)

        self.refresh_activity()

    def select_folder(self):

        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Folder"
        )

        if folder:
            self.root_folder = folder
            self.folder_input.setText(folder)

            self.files = []
            self.duplicates = []

            self.files_table.setRowCount(0)
            self.duplicate_table.setRowCount(0)

            self.file_count.setText("Files: 0")
            self.storage_label.setText("Storage: 0 B")
            self.duplicate_count.setText(
                "Duplicate groups: 0"
            )

    def scan_files(self):

        folder = self.folder_input.text().strip()

        if not folder:
            QMessageBox.warning(
                self, "Missing Folder",
                "Please select a folder first."
            )
            return

        try:
            self.root_folder = str(Path(folder).resolve())

            self.status_label.setText("Scanning files...")
            self.files = scan_folder(self.root_folder)

            self.populate_files_table()
            self.update_storage()
            self.duplicates = []
            self.duplicate_table.setRowCount(0)
            self.duplicate_count.setText(
                "Duplicate groups: 0"
            )

            log_activity(
                "Folder Scan",
                f"Scanned {self.root_folder}: "
                f"{len(self.files)} files"
            )

            self.refresh_activity()

            self.status_label.setText(
                f"Scan completed: {len(self.files)} files found."
            )

        except (ValueError, OSError) as error:
            QMessageBox.critical(
                self, "Scan Error", str(error)
            )

    def populate_files_table(self):

        self.files_table.setRowCount(0)

        for item in self.files:

            row = self.files_table.rowCount()
            self.files_table.insertRow(row)

            values = [
                item["name"],
                item["category"],
                format_size(item["size"]),
                item["path"]
            ]

            for column, value in enumerate(values):
                self.files_table.setItem(
                    row, column, QTableWidgetItem(str(value))
                )

        self.file_count.setText(
            f"Files: {len(self.files)}"
        )

    def update_storage(self):

        report = analyze_storage(self.files)

        self.storage_label.setText(
            f"Storage: {format_size(report['total_size'])}"
        )

        self.storage_table.setRowCount(0)

        for category, size in sorted(
            report["category_sizes"].items()
        ):

            row = self.storage_table.rowCount()
            self.storage_table.insertRow(row)

            count = sum(
                1 for item in self.files
                if item["category"] == category
            )

            values = [
                category,
                str(count),
                format_size(size)
            ]

            for column, value in enumerate(values):
                self.storage_table.setItem(
                    row, column, QTableWidgetItem(value)
                )

    def organize_scanned_files(self):

        if not self.files or not self.root_folder:
            QMessageBox.warning(
                self, "No Files",
                "Scan a folder before organizing."
            )
            return

        answer = QMessageBox.question(
            self,
            "Confirm Organization",
            "This will move scanned files into category folders.\n\n"
            "Existing files will not be overwritten.\n\n"
            "Do you want to continue?",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            self.status_label.setText("Organizing files...")

            count, failed = organize_files(
                self.files,
                self.root_folder
            )

            log_activity(
                "Organization",
                f"Moved {count} files. Failed: {len(failed)}"
            )

            self.scan_files()

            QMessageBox.information(
                self,
                "Organization Complete",
                f"Successfully organized: {count}\n"
                f"Failed: {len(failed)}"
            )

        except (ValueError, OSError) as error:
            QMessageBox.critical(
                self, "Organization Error", str(error)
            )

    def scan_duplicates(self):

        if not self.files:
            QMessageBox.warning(
                self, "No Files",
                "Scan a folder first."
            )
            return

        self.status_label.setText(
            "Checking file contents..."
        )

        try:
            self.duplicates = find_duplicates(self.files)

            self.populate_duplicates()

            self.duplicate_count.setText(
                f"Duplicate groups: {len(self.duplicates)}"
            )

            self.status_label.setText(
                f"Found {len(self.duplicates)} duplicate groups."
            )

            log_activity(
                "Duplicate Scan",
                f"Found {len(self.duplicates)} duplicate groups."
            )

            self.refresh_activity()

        except (OSError, ValueError) as error:
            QMessageBox.critical(
                self, "Duplicate Scan Error", str(error)
            )

    def populate_duplicates(self):

        self.duplicate_table.setRowCount(0)

        for group_index, group in enumerate(self.duplicates):

            for file_index, item in enumerate(group["files"]):

                row = self.duplicate_table.rowCount()
                self.duplicate_table.insertRow(row)

                checkbox = QTableWidgetItem()

                checkbox.setFlags(
                    Qt.ItemFlag.ItemIsEnabled
                    | Qt.ItemFlag.ItemIsUserCheckable
                )

                # First copy is the keeper and cannot be selected.
                if file_index == 0:
                    checkbox.setCheckState(
                        Qt.CheckState.Unchecked
                    )
                    checkbox.setFlags(
                        Qt.ItemFlag.NoItemFlags
                    )
                else:
                    checkbox.setCheckState(
                        Qt.CheckState.Unchecked
                    )

                checkbox.setData(
                    Qt.ItemDataRole.UserRole,
                    (group_index, file_index)
                )

                self.duplicate_table.setItem(
                    row, 0, checkbox
                )

                values = [
                    item["name"],
                    format_size(item["size"]),
                    item["path"]
                ]

                for column, value in enumerate(values, start=1):
                    self.duplicate_table.setItem(
                        row, column,
                        QTableWidgetItem(str(value))
                    )

    def quarantine_selected(self):

        if not self.duplicates:
            QMessageBox.warning(
                self, "No Duplicates",
                "Find duplicates first."
            )
            return

        selected = []

        for row in range(self.duplicate_table.rowCount()):

            checkbox = self.duplicate_table.item(row, 0)

            if (
                checkbox
                and checkbox.checkState()
                == Qt.CheckState.Checked
            ):

                group_index, file_index = checkbox.data(
                    Qt.ItemDataRole.UserRole
                )

                selected.append(
                    self.duplicates[group_index]["files"][file_index]
                )

        if not selected:
            QMessageBox.information(
                self, "Nothing Selected",
                "Select the duplicate files you want to quarantine."
            )
            return

        answer = QMessageBox.question(
            self,
            "Confirm Quarantine",
            f"Move {len(selected)} selected files into quarantine?\n\n"
            "The first copy in each duplicate group will be kept.",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        moved = 0
        failed = 0

        for item in selected:
            try:
                quarantine_file(
                    item["path"],
                    self.root_folder
                )
                moved += 1

            except (OSError, ValueError) as error:
                print(f"Quarantine error: {error}")
                failed += 1

        log_activity(
            "Quarantine",
            f"Moved {moved} files. Failed: {failed}"
        )

        self.scan_files()

        QMessageBox.information(
            self,
            "Quarantine Complete",
            f"Moved: {moved}\nFailed: {failed}"
        )

    def refresh_activity(self):

        records = get_recent_activity()

        self.activity_table.setRowCount(0)

        for record in records:

            row = self.activity_table.rowCount()
            self.activity_table.insertRow(row)

            for column, value in enumerate(record):
                self.activity_table.setItem(
                    row, column,
                    QTableWidgetItem(str(value))
                )
