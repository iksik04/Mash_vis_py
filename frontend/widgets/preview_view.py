import numpy as np
from PySide6.QtWidgets import QLabel

from frontend.qt_image import cv2qt_img, scale_pixmap


class PreviewView:
    """QLabel overlay: get BGR/GRAY ndarray and show.
    """

    def __init__(self, label: QLabel):
        self._label = label

    def set_frame(self, frame: np.ndarray) -> None:
        if frame is None:
            return
        pixmap = cv2qt_img(frame)
        self._label.setPixmap(scale_pixmap(pixmap, self._label.size()))