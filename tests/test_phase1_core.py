import threading
from pathlib import Path

from core.duplicate_finder import find_duplicates
from core.organizer import organize_files
from core.scanner import scan_folder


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
