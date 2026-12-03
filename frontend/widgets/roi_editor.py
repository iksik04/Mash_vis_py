"""Qt-based interactive ROI editor via eventFilter on the main image label.

Ported from `backend/roi/roi_selector.py` (OpenCV window). Differences:
  - coordinates: image-space via `PreviewView.widget_to_image` + inverse zoom/pan;
  - drag: on each mouseMove emits `geometry_dragged(name, kwargs)`; the model
    is updated by ROIController (via MainWindow); repaint is triggered by
    `ROIController.rois_changed`;
  - overlay drawing is NOT done here: MainWindow calls ROIController.render_overlay
    and pushes the result into PreviewView.
  - controls (same as the source):
      LMB on corner        - resize
      LMB on top midpoint  - rotate
      LMB inside / on side - move
      wheel                - zoom towards cursor
"""
import numpy as np
from PySide6.QtCore import QObject, QEvent, Qt, Signal

from backend.geometry import (
    rot_matrix,
    rect_corners,
    side_midpoints,
    corner_to_center,
    center_to_corner,
    normalize_angle_deg,
)

# --- tunables (match roi_selector.py) --------------------------------------
_HANDLE_RADIUS = 10         # corner grab radius (px, image space)
_ROT_HANDLE_RADIUS = 8      # rotation marker radius (px)
_MIN_SIZE = 10.0            # absolute minimum ROI side (px)
_ZOOM_MIN = 1.0
_ZOOM_MAX = 10.0
_ZOOM_STEP = 1.1


def _dist(p, q) -> float:
    return float(np.hypot(p[0] - q[0], p[1] - q[1]))


def _effective_handle_radius(w: float, h: float) -> float:
    return float(min(_HANDLE_RADIUS, max(2.0, min(w, h) * 0.25)))


def _hit_test(mouse, corners, mids, handle_radius):
    """Return (kind, idx):
        'corner' - idx 0..3
        'rotate' - idx None
        'move'   - idx None
        None     - miss
    """
    m = np.array(mouse, dtype=np.float32)
    for i, c in enumerate(corners):
        if _dist(m, c) <= handle_radius:
            return "corner", i
    rot_r = min(_ROT_HANDLE_RADIUS, handle_radius)
    if _dist(m, mids[0]) <= rot_r:
        return "rotate", None
    # inside or on a side
    import cv2
    poly = corners.reshape(-1, 1, 2)
    if cv2.pointPolygonTest(poly, (float(m[0]), float(m[1])), False) >= 0:
        return "move", None
    return None, None


class RoiEditor(QObject):
    """Mouse editor for SingleROI on top of `main_img` (a QLabel).

    Signals
    -------
    geometry_dragged(name, dict)
        dict keys: offset (tuple[float, float]), width, height, rotation_angle.
        Emitted on each mouse move while dragging.
    roi_clicked(name)
        Emitted when LMB pressed inside a ROI (selects it).
    """

    geometry_dragged = Signal(str, dict)
    roi_clicked      = Signal(str)

    def __init__(self, main_img, preview, parent=None):
        super().__init__(parent)
        self._img = main_img
        self._preview = preview
        self._ctrl = None          # ROIController, set via set_controller

        # drag state (image-space)
        self._drag_kind: str | None = None
        self._drag_name: str | None = None
        self._drag_start = (0.0, 0.0)
        self._drag_center = (0.0, 0.0)
        self._drag_size = (0.0, 0.0)
        self._drag_angle = 0.0           # radians
        self._corner_sign = (0, 0)

        # zoom / pan (view-space). screen = image * zoom + pan
        self._zoom = _ZOOM_MIN
        self._pan = [0.0, 0.0]
        self._mouse_view = (0.0, 0.0)    # last known cursor pos in view space

        main_img.installEventFilter(self)

    # ------------------------------------------------------------------
    def set_controller(self, ctrl) -> None:
        self._ctrl = ctrl

    def reset_zoom(self) -> None:
        self._zoom = _ZOOM_MIN
        self._pan[0] = self._pan[1] = 0.0

    # ------------------------------------------------------------------
    # Coordinate transforms: view (QLabel) <-> image (ndarray)
    # ------------------------------------------------------------------
    def _view_to_image(self, vx: float, vy: float) -> tuple[float, float]:
        ix, iy = self._preview.widget_to_image((vx, vy))
        z = self._zoom
        return (ix - self._pan[0]) / z, (iy - self._pan[1]) / z

    def _image_to_view(self, ix: float, iy: float) -> tuple[float, float]:
        z = self._zoom
        vx = ix * z + self._pan[0]
        vy = iy * z + self._pan[1]
        return vx, vy

    # ------------------------------------------------------------------
    # Event filter
    # ------------------------------------------------------------------
    def eventFilter(self, obj, ev) -> bool:
        if obj is not self._img or self._ctrl is None:
            return False

        et = ev.type()
        if et == QEvent.Type.MouseButtonPress and ev.button() == Qt.MouseButton.LeftButton:
            return self._on_press(ev)
        if et == QEvent.Type.MouseMove and (ev.buttons() & Qt.MouseButton.LeftButton):
            return self._on_move(ev)
        if et == QEvent.Type.MouseMove:
            p = ev.position()
            self._mouse_view = (p.x(), p.y())
            return False
        if et == QEvent.Type.MouseButtonRelease and ev.button() == Qt.MouseButton.LeftButton:
            return self._on_release(ev)
        if et == QEvent.Type.Wheel:
            return self._on_wheel(ev)
        return False

    # ------------------------------------------------------------------
    # Mouse handlers
    # ------------------------------------------------------------------
    def _on_press(self, ev) -> bool:
        p = ev.position()
        self._mouse_view = (p.x(), p.y())
        wx, wy = self._view_to_image(p.x(), p.y())

        # hit-test in reverse insertion order (top-most ROI wins)
        for name in reversed(list(self._ctrl.rois.keys())):
            roi = self._ctrl.rois[name]
            corners, _, _ = roi.corners_at(self._ref_center(), delta_angle=0.0)
            corners = np.asarray(corners, np.float32)
            mids = side_midpoints(corners)
            handle_r = _effective_handle_radius(roi.width, roi.height)
            kind, idx = _hit_test((wx, wy), corners, mids, handle_r)
            if kind is None:
                continue

            # select (emits only if changed)
            self.roi_clicked.emit(name)

            # begin drag snapshot
            self._drag_kind = kind
            self._drag_name = name
            self._drag_start = (wx, wy)
            cx, cy = roi.roi_center_at(self._ref_center(), delta_angle=0.0)
            self._drag_center = (float(cx), float(cy))
            self._drag_size = (float(roi.width), float(roi.height))
            self._drag_angle = float(np.radians(roi.rotation_angle))
            if kind == "corner":
                signs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
                self._corner_sign = signs[idx]
            else:
                self._corner_sign = (0, 0)

            return True

        # click on empty space: no selection change (cancel is via button)
        return True

    def _on_move(self, ev) -> bool:
        if self._drag_kind is None or self._drag_name is None:
            return False
        p = ev.position()
        self._mouse_view = (p.x(), p.y())
        wx, wy = self._view_to_image(p.x(), p.y())

        dx = wx - self._drag_start[0]
        dy = wy - self._drag_start[1]
        dcx, dcy = self._drag_center
        da = self._drag_angle
        R = rot_matrix(da)

        new_cx, new_cy = dcx, dcy
        new_w, new_h = self._drag_size
        new_angle = da

        if self._drag_kind == "move":
            new_cx = dcx + dx
            new_cy = dcy + dy

        elif self._drag_kind == "rotate":
            new_angle = float(np.arctan2(wy - dcy, wx - dcx)) + np.pi / 2.0

        elif self._drag_kind == "corner":
            sx, sy = self._corner_sign
            dw, dh = self._drag_size
            opp_local_old = np.array([-sx * dw / 2.0, -sy * dh / 2.0], dtype=np.float32)
            opp_world = np.array([dcx, dcy], dtype=np.float32) + R @ opp_local_old
            target = np.array([wx, wy], dtype=np.float32)
            new_center = (opp_world + target) / 2.0
            diag_local = R.T @ (target - opp_world)
            new_cx = float(new_center[0])
            new_cy = float(new_center[1])
            new_w = max(abs(float(diag_local[0])), _MIN_SIZE)
            new_h = max(abs(float(diag_local[1])), _MIN_SIZE)

        # emit in SingleROI terms: offset relative to ref_center, angle in degrees
        ref_cx, ref_cy = self._ref_center()
        offset = (float(new_cx - ref_cx), float(new_cy - ref_cy))
        angle_deg = float(normalize_angle_deg(np.degrees(new_angle)))

        self.geometry_dragged.emit(self._drag_name, {
            "offset": offset,
            "width": new_w,
            "height": new_h,
            "rotation_angle": angle_deg,
        })
        return True

    def _on_release(self, ev) -> bool:
        self._drag_kind = None
        self._drag_name = None
        return True

    def _on_wheel(self, ev) -> bool:
        if self._ctrl is None:
            return False
        delta = ev.angleDelta().y()
        if delta == 0:
            return False
        factor = _ZOOM_STEP if delta > 0 else 1.0 / _ZOOM_STEP
        new_z = max(_ZOOM_MIN, min(_ZOOM_MAX, self._zoom * factor))
        if new_z == self._zoom and self._pan[0] == 0.0 and self._pan[1] == 0.0:
            return True

        # zoom towards cursor in view space
        vx, vy = self._mouse_view
        ix, iy = self._preview.widget_to_image((vx, vy))
        # world point under cursor before zoom (with old zoom/pan)
        wx = (ix - self._pan[0]) / self._zoom
        wy = (iy - self._pan[1]) / self._zoom
        # after: ix = wx * new_z + pan_x
        self._zoom = new_z
        self._pan[0] = ix - wx * new_z
        self._pan[1] = iy - wy * new_z
        if new_z == _ZOOM_MIN:
            self._pan[0] = self._pan[1] = 0.0
        return True

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _ref_center(self) -> tuple[float, float]:
        ctx = self._ctrl._app_ctx.ref_context if self._ctrl else None
        if ctx is None or ctx.center is None:
            return (0.0, 0.0)
        return (float(ctx.center[0]), float(ctx.center[1]))