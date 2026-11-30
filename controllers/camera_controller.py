from PySide6.QtCore import QObject, Signal, Slot

from backend.workers.camera_worker import CameraWorker


class CameraController(QObject):
    frame_ready = Signal(object)
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = CameraWorker(parent=self)
        self._paused_out = False
        self._worker.frame_ready.connect(self._on_worker_frame)
        self._worker.error.connect(self.error)

    def _on_worker_frame(self, frame):
        # _paused_out проверяется в GUI-потоке: хвостовые кадры,
        # пришедшие из очереди после pause(), отбрасываются.
        if self._paused_out:
            return
        self.frame_ready.emit(frame)

    @property
    def last_frame(self):
        return self._worker.last_frame

    @property
    def is_running(self) -> bool:
        return self._worker.is_running

    @Slot()
    def start(self):
        self._paused_out = False
        self._worker.start()

    @Slot()
    def stop(self):
        self._worker.stop()

    def pause(self):
        self._paused_out = True
        self._worker.pause()

    def resume(self):
        self._paused_out = False
        self._worker.resume()