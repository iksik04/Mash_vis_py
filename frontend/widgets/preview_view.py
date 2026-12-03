# frontend/widgets/preview_view.py
import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPixmap, QPainter
from PySide6.QtWidgets import QLabel

from frontend.qt_image import cv2qt_img, scale_pixmap


class PreviewView:
    """QLabel-based renderer for BGR/GRAY ndarray.

    Keeps the last frame (base canvas, without overlays), the source pixmap,
    and the letterbox transform (scale/offset) used to fit the pixmap into
    the label. Provides coordinate conversion between widget (label) space
    and image (ndarray) space.

    NOTE: `last_frame` is the *base* canvas (e.g. BGR + contour). Overlays
    (ROIs, handles) must be applied by the caller via `set_frame`.
    """

    def __init__(self, label: QLabel):
        self._label = label
        self._frame: np.ndarray | None = None
        self._pixmap: QPixmap | None = None
        self._scale: float = 1.0
        self._offset: tuple[float, float] = (0.0, 0.0)
        self._zoom: float = 1.0
        self._pan: tuple[float, float] = (0.0, 0.0)

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------
    @property
    def last_frame(self) -> np.ndarray | None:
        return self._frame

    @property
    def scale(self) -> float:
        return self._scale

    @property
    def offset(self) -> tuple[float, float]:
        return self._offset

    @property
    def pixmap(self) -> QPixmap | None:
        return self._pixmap

    # ------------------------------------------------------------------
    # Frame control
    # ------------------------------------------------------------------
    def set_frame(self, frame: np.ndarray) -> None:
        if frame is None:
            return
        self._frame = frame.copy()
        self._pixmap = cv2qt_img(self._frame)
        self._render()

    def clear(self) -> None:
        self._frame = None
        self._pixmap = None
        self._scale = 1.0
        self._offset = (0.0, 0.0)
        self._zoom = 1.0
        self._pan = (0.0, 0.0)
        self._label.clear()

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------
    def _render(self) -> None:
        if self._pixmap is None:
            return
        lbl_size = self._label.size()
        if lbl_size.width() <= 0 or lbl_size.height() <= 0:
            # Label not laid out yet; keep last known transform.
            return

        scaled = scale_pixmap(self._pixmap, lbl_size)
        iw, ih = self._pixmap.width(), self._pixmap.height()
        sw, sh = scaled.width(), scaled.height()
        self._scale = (sw / iw) if iw else 1.0
        self._offset = (
            (lbl_size.width() - sw) / 2.0,
            (lbl_size.height() - sh) / 2.0,
        )
        if self._zoom == 1.0 and self._pan == (0.0, 0.0):
            self._label.setPixmap(scaled)
            return

        canvas = QPixmap(lbl_size)
        canvas.fill(Qt.GlobalColor.transparent)

        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        painter.translate(self._offset[0], self._offset[1])
        painter.scale(self._scale, self._scale)
        painter.translate(self._pan[0], self._pan[1])
        painter.scale(self._zoom, self._zoom)

        painter.drawPixmap(0, 0, self._pixmap)
        painter.end()

        self._label.setPixmap(canvas)

    def refresh_on_resize(self) -> None:
        """Recompute scale/offset and re-apply pixmap after the label resized."""
        self._render()

    # ------------------------------------------------------------------
    # Coordinate transforms
    # ------------------------------------------------------------------
    def widget_to_image(self, pos) -> tuple[float, float]:
        """Map a widget-space point (QPoint/QPointF/(x, y)) to image-space."""
        x = pos.x() if hasattr(pos, "x") else pos[0]
        y = pos.y() if hasattr(pos, "y") else pos[1]
        if self._scale <= 0:
            return float(x), float(y)
        bx = (x - self._offset[0]) / self._scale
        by = (y - self._offset[1]) / self._scale
        ix = (bx - self._pan[0]) / self._zoom
        iy = (by - self._pan[1]) / self._zoom
        return float(ix), float(iy)

    def image_to_widget(self, pt) -> QPointF:
        """Map an image-space point (tuple) to widget-space QPointF."""
        x = pt[0] * self._scale + self._offset[0]
        y = pt[1] * self._scale + self._offset[1]
        return QPointF(float(x), float(y))

    def set_zoom_pan(self, zoom: float, pan: tuple[float, float]) -> None:
        self._zoom = zoom
        self._pan = pan
        self._render()

    def reset_zoom(self) -> None:
        self.set_zoom_pan(1.0, (0.0, 0.0))