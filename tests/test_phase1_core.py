import threading
from pathlib import Path
import sqlite3
import pytest

from core.duplicate_finder import find_duplicates
from core.organizer import organize_files
from core.scanner import scan_folder
from recovery.operation_journal import (
    start_operation,
    update_operation,
    verify_sha256,
)
from utils.safety import is_protected_path, validate_file_operation


@pytest.fixture(autouse=True)
def initialize_test_database():
    from utils.app_paths import initialize_app_directories
    from database.db_manager import initialize_database

    initialize_app_directories()
    initialize_database()


def test_scan_folder_finds_files(tmp_path):
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")
    (tmp_path / "image.jpg").write_bytes(b"image")

    results = scan_folder(str(tmp_path))

    assert {item["name"] for item in results} == {"notes.txt", "image.jpg"}


def test_scan_folder_cancellation_stops_before_new_files(tmp_path):
    for index in range(20):
        (tmp_path / f"file-{index}.txt").write_text("x", encoding="utf-8")

    cancel = threading.Event()
    progress_count = 0

    def on_progress(processed, total, message):
        nonlocal progress_count
        progress_count += 1
        if processed == 1:
            cancel.set()

    results = scan_folder(str(tmp_path), cancel, on_progress)

    assert len(results) <= 1
    assert progress_count <= 1


def test_organize_files_moves_without_overwriting(tmp_path):
    source = tmp_path / "report.txt"
    source.write_text("report", encoding="utf-8")

    organized, failed = organize_files(
        [{"path": str(source)}],
        str(tmp_path),
    )

    destination = tmp_path / "Documents" / "report.txt"
    assert organized == 1
    assert failed == []
    assert destination.exists()
    assert not source.exists()


def test_organize_collision_uses_unique_name(tmp_path):
    source = tmp_path / "report.txt"
    source.write_text("new", encoding="utf-8")
    documents = tmp_path / "Documents"
    documents.mkdir()
    (documents / "report.txt").write_text("old", encoding="utf-8")

    organized, failed = organize_files(
        [{"path": str(source)}],
        str(tmp_path),
    )

    assert organized == 1
    assert failed == []
    assert (documents / "report_1.txt").exists()


def test_duplicate_finder_groups_exact_duplicates(tmp_path):
    first = tmp_path / "first.bin"
    second = tmp_path / "second.bin"
    first.write_bytes(b"identical")
    second.write_bytes(b"identical")

    duplicates = find_duplicates([
        {"path": str(first), "name": "first.bin", "size": first.stat().st_size},
        {"path": str(second), "name": "second.bin", "size": second.stat().st_size},
    ])

    assert len(duplicates) == 1
    assert len(duplicates[0]["files"]) == 2


def test_duplicate_finder_cancellation_returns_partial_result(tmp_path):
    files = []
    for index in range(4):
        path = tmp_path / f"copy-{index}.bin"
        path.write_bytes(b"same")
        files.append({"path": str(path), "name": path.name, "size": path.stat().st_size})

    cancel = threading.Event()

    def on_progress(processed, total, message):
        if processed == 1:
            cancel.set()

    result = find_duplicates(files, cancel, on_progress)
    assert isinstance(result, list)


def test_protected_windows_directory_is_rejected():
    assert is_protected_path("C:\\Windows\\System32")
    assert is_protected_path("C:\\Program Files\\Example")


def test_validate_file_operation_rejects_missing_source(tmp_path):
    try:
        validate_file_operation(tmp_path / "missing.txt")
    except ValueError as error:
        assert "does not exist" in str(error)
    else:
        raise AssertionError("Missing source should be rejected")


def test_integrity_hash_verification(tmp_path):
    source = tmp_path / "data.bin"
    source.write_bytes(b"integrity-data")
    digest = __import__(
        "recovery.operation_journal",
        fromlist=["calculate_sha256"],
    ).calculate_sha256(source)
    assert verify_sha256(source, digest)
    source.write_bytes(b"changed")
    assert not verify_sha256(source, digest)


def _initialize_test_database(monkeypatch, tmp_path):
    from database import db_manager

    database_path = tmp_path / "test.db"
    monkeypatch.setattr(db_manager, "get_database_path", lambda: database_path)
    monkeypatch.setattr(
        "recovery.operation_journal.get_connection",
        db_manager.get_connection,
    )
    monkeypatch.setattr(
        "recovery.quarantine_manager.get_connection",
        db_manager.get_connection,
    )
    monkeypatch.setattr(
        "core.organizer.get_connection",
        db_manager.get_connection,
    )
    db_manager.initialize_database()
    return database_path


def test_quarantine_restore_round_trip(tmp_path, monkeypatch):
    database_path = _initialize_test_database(monkeypatch, tmp_path)
    quarantine_root = tmp_path / "quarantine"
    monkeypatch.setattr(
        "recovery.quarantine_manager.get_quarantine_path",
        lambda: quarantine_root,
    )

    from recovery.quarantine_manager import (
        quarantine_file_recovery,
        restore_file,
        get_quarantine_records,
    )

    source = tmp_path / "restore-me.txt"
    source.write_text("recover me", encoding="utf-8")
    result = quarantine_file_recovery(str(source))

    assert not source.exists()
    assert Path(result["quarantine_path"]).is_file()
    assert len(get_quarantine_records()) == 1

    restored = restore_file(result["quarantine_id"])
    assert Path(restored).is_file()
    assert Path(restored).read_text(encoding="utf-8") == "recover me"
    assert get_quarantine_records() == []


def test_restore_collision_keeps_both_files(tmp_path, monkeypatch):
    _initialize_test_database(monkeypatch, tmp_path)
    quarantine_root = tmp_path / "quarantine"
    monkeypatch.setattr(
        "recovery.quarantine_manager.get_quarantine_path",
        lambda: quarantine_root,
    )

    from recovery.quarantine_manager import quarantine_file_recovery, restore_file

    source = tmp_path / "collision.txt"
    source.write_text("quarantined", encoding="utf-8")
    result = quarantine_file_recovery(str(source))

    source.write_text("replacement", encoding="utf-8")
    restored = restore_file(result["quarantine_id"])

    assert Path(restored).name == "collision_1.txt"
    assert source.read_text(encoding="utf-8") == "replacement"
    assert Path(restored).read_text(encoding="utf-8") == "quarantined"


def test_database_migration_preserves_activity(tmp_path, monkeypatch):
    database_path = tmp_path / "migration.db"
    monkeypatch.setattr(
        "database.db_manager.get_database_path",
        lambda: database_path,
    )

    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            CREATE TABLE activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                details TEXT,
                created_at TEXT NOT NULL
            )
        """)
        connection.execute(
            "INSERT INTO activity(action, details, created_at) VALUES (?, ?, ?)",
            ("Legacy", "preserve", "2026-01-01T00:00:00"),
        )

    from database.db_manager import initialize_database, get_connection
    initialize_database()

    with get_connection() as connection:
        records = connection.execute(
            "SELECT action, details FROM activity"
        ).fetchall()
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    assert records == [("Legacy", "preserve")]
    assert "operation_journal" in tables
    assert "quarantine_records" in tables


def test_failed_transaction_rolls_back(tmp_path, monkeypatch):
    database_path = _initialize_test_database(monkeypatch, tmp_path)
    from database.db_manager import get_connection

    try:
        with get_connection() as connection:
            connection.execute(
                "INSERT INTO settings(key, value, updated_at) VALUES (?, ?, ?)",
                ("test", "first", "2026-01-01"),
            )
            raise RuntimeError("simulated failure")
    except RuntimeError:
        pass

    with get_connection() as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM settings"
        ).fetchone()[0] == 0


def test_undo_organization_restores_file(tmp_path, monkeypatch):
    _initialize_test_database(monkeypatch, tmp_path)
    source = tmp_path / "undo.txt"
    source.write_text("undo me", encoding="utf-8")

    organized, failed = organize_files(
        [{"path": str(source)}],
        str(tmp_path),
    )
    assert organized == 1
    assert failed == []

    from core.organizer import undo_organization
    result = undo_organization()
    assert result["restored"] == 1
    assert source.read_text(encoding="utf-8") == "undo me"


def test_interrupted_pending_operation_is_marked(tmp_path, monkeypatch):
    database_path = _initialize_test_database(monkeypatch, tmp_path)
    from database.db_manager import get_connection, initialize_database

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO operation_journal
            (operation_id, operation_type, original_path, timestamp,
             status, file_size)
            VALUES (?, 'organize', ?, '2026-01-01T00:00:00',
                    'pending', 10)
            """,
            ("pending-test", str(tmp_path / "file.txt")),
        )

    initialize_database()

    with get_connection() as connection:
        status = connection.execute(
            "SELECT status FROM operation_journal WHERE operation_id=?",
            ("pending-test",),
        ).fetchone()[0]
    assert status == "interrupted"
