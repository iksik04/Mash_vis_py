from PySide6.QtCore import QObject, Signal, Slot

from backend.workers.camera_worker import CameraWorker


class CameraController(QObject):
    """Parent of CameraWorker and translate its signals outside.
    """

    frame_ready = Signal(object)   # np.ndarray BGR
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = CameraWorker(parent=self)
        self._worker.frame_ready.connect(self.frame_ready)
        self._worker.error.connect(self.error)

    @property
    def last_frame(self):
        return self._worker.last_frame

    @property
    def is_running(self) -> bool:
        return self._worker.is_running

    @Slot()
    def start(self):
        self._worker.start()

    @Slot()
    def stop(self):
        self._worker.stop()

    def pause(self):
        self._worker.pause()

    def resume(self):
        self._worker.resume()