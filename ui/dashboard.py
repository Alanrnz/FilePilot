
from pathlib import Path

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit,
    QFileDialog, QTableWidget, QTableWidgetItem,
    QMessageBox, QTabWidget, QHeaderView,
    QAbstractItemView, QProgressBar
)

from PySide6.QtCore import Qt, QTimer

from core.scanner import scan_folder
from core.organizer import organize_files
from core.duplicate_finder import find_duplicates
from core.storage_analyzer import analyze_storage, format_size
from database.db_manager import log_activity, get_recent_activity
from utils.safety import quarantine_file
from workers.operation_worker import OperationWorker


class Dashboard(QWidget):

    def __init__(self):
        super().__init__()

        self.root_folder = ""
        self.files = []
        self.duplicates = []
        self.active_worker = None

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

        progress_layout = QHBoxLayout()
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_active_operation)
        progress_layout.addWidget(self.progress_bar)
        progress_layout.addWidget(self.cancel_button)
        main_layout.addLayout(progress_layout)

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

        if not self.start_worker_guard("scan"):
            return

        self.root_folder = str(Path(folder).resolve())
        self.status_label.setText("Scanning files...")
        self.progress_bar.setRange(0, 0)

        worker = OperationWorker(
            lambda progress, cancel:
            scan_folder(self.root_folder, cancel, progress)
        )
        worker.progress.connect(self.update_progress)
        worker.finished_with_result.connect(self.on_scan_finished)
        worker.failed.connect(self.on_worker_failed)
        worker.finished.connect(self.clear_active_worker)

        self.active_worker = worker
        self.cancel_button.setEnabled(True)
        worker.start()

    def start_worker_guard(self, operation_name):
        if self.active_worker is not None and self.active_worker.isRunning():
            QMessageBox.warning(
                self,
                "Operation In Progress",
                f"A {operation_name} operation is ready to start, but another "
                "operation is still running. Please cancel it or wait.",
            )
            return False
        return True

    def update_progress(self, processed, total, message):
        if total > 0:
            self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(processed)
        else:
            self.progress_bar.setRange(0, 0)
        self.status_label.setText(message)

    def cancel_active_operation(self):
        if self.active_worker is not None:
            self.active_worker.cancel()
            self.status_label.setText("Cancellation requested. Finishing safely...")
            self.cancel_button.setEnabled(False)

    def clear_active_worker(self):
        self.active_worker = None
        self.cancel_button.setEnabled(False)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)

    def on_worker_failed(self, message):
        QMessageBox.critical(self, "Operation Error", message)
        self.status_label.setText(f"Error: {message}")

    def on_scan_finished(self, files):
        self.files = files
        self.populate_files_table()
        self.update_storage()
        self.duplicates = []
        self.duplicate_table.setRowCount(0)
        self.duplicate_count.setText("Duplicate groups: 0")

        log_activity(
            "Folder Scan",
            f"Scanned {self.root_folder}: {len(self.files)} files",
        )
        self.refresh_activity()
        self.status_label.setText(
            f"Scan completed: {len(self.files)} files found."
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

        if not self.start_worker_guard("organization"):
            return

        self.status_label.setText("Organizing files...")
        worker = OperationWorker(
            lambda progress, cancel:
            organize_files(
                self.files,
                self.root_folder,
                cancel,
                progress,
            )
        )
        worker.progress.connect(self.update_progress)
        worker.finished_with_result.connect(self.on_organization_finished)
        worker.failed.connect(self.on_worker_failed)
        worker.finished.connect(self.clear_active_worker)

        self.active_worker = worker
        self.cancel_button.setEnabled(True)
        worker.start()

    def on_organization_finished(self, result):
        count, failed = result
        log_activity(
            "Organization",
            f"Moved {count} files. Failed: {len(failed)}",
        )
        self.status_label.setText(
            f"Organization complete: {count} moved, {len(failed)} failed."
        )
        QMessageBox.information(
            self,
            "Organization Complete",
            f"Successfully organized: {count}\nFailed: {len(failed)}",
        )
        QTimer.singleShot(100, self.scan_files)

    def scan_duplicates(self):

        if not self.files:
            QMessageBox.warning(
                self, "No Files",
                "Scan a folder first."
            )
            return

        if not self.start_worker_guard("duplicate"):
            return

        self.status_label.setText("Checking file contents...")
        worker = OperationWorker(
            lambda progress, cancel:
            find_duplicates(self.files, cancel, progress)
        )
        worker.progress.connect(self.update_progress)
        worker.finished_with_result.connect(self.on_duplicate_finished)
        worker.failed.connect(self.on_worker_failed)
        worker.finished.connect(self.clear_active_worker)

        self.active_worker = worker
        self.cancel_button.setEnabled(True)
        worker.start()

    def on_duplicate_finished(self, duplicates):
        self.duplicates = duplicates
        self.populate_duplicates()
        self.duplicate_count.setText(
            f"Duplicate groups: {len(self.duplicates)}"
        )
        self.status_label.setText(
            f"Found {len(self.duplicates)} duplicate groups."
        )
        log_activity(
            "Duplicate Scan",
            f"Found {len(self.duplicates)} duplicate groups.",
        )
        self.refresh_activity()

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
