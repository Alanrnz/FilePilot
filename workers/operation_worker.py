import threading
from typing import Callable

from PySide6.QtCore import QThread, Signal


class OperationWorker(QThread):
    progress = Signal(int, int, str)
    finished_with_result = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        operation: Callable[
            [Callable[[int, int, str], None], threading.Event],
            object,
        ],
        parent=None,
    ):
        super().__init__(parent)
        self._operation = operation
        self._cancel_event = threading.Event()

    def cancel(self) -> None:
        self._cancel_event.set()

    def is_cancelled(self) -> bool:
        return self._cancel_event.is_set()

    def run(self) -> None:
        try:
            result = self._operation(
                lambda processed, total, message:
                self.progress.emit(processed, total, message),
                self._cancel_event,
            )
            if not self._cancel_event.is_set():
                self.finished_with_result.emit(result)
        except Exception as error:
            self.failed.emit(str(error))
