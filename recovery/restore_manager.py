from pathlib import Path

from recovery.quarantine_manager import restore_file


def restore_quarantined_file(quarantine_id):
    return restore_file(quarantine_id)
