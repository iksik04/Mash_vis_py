# controllers/roi_controller.py
import os

import cv2
import pytesseract
import numpy as np
from PySide6.QtCore import QObject, Signal

from backend import constants as c
from backend import json_process as js
from backend import img_process as ip
from backend import img_preprocess_for as prep
from backend import render
from backend.ocr import getTextFromImg
from backend.geometry import side_midpoints, normalize_angle_deg
from backend.models.roi import SingleROI, MultiROI

from controllers.app_context import AppContext
from controllers.log_controller import LogController


# ---------------------------------------------------------------------------
# Overlay helpers (cv2, image-space)
# ---------------------------------------------------------------------------
def _draw_handles(vis: np.ndarray, roi: SingleROI, ref_center,
                  handle_r: float = 10.0, rot_r: float = 8.0) -> np.ndarray:
    """Draw corner handles, rotation marker and center cross of `roi`
    in image-space on a copy-less `vis` (BGR canvas)."""
    corners, _, _ = roi.corners_at(ref_center, delta_angle=0.0)
    corners = np.asarray(corners, np.float32)
    mids = side_midpoints(corners)

    for pt in corners:
        cv2.circle(vis, (int(round(pt[0])), int(round(pt[1]))),
                   int(round(handle_r)), c.CYAN, c.ROI_LINE_WIDTH)
    cv2.circle(vis, (int(round(mids[0][0])), int(round(mids[0][1]))),
               int(round(rot_r)), c.CYAN, c.ROI_LINE_WIDTH)

    center = corners.mean(axis=0)
    cv2.drawMarker(vis, (int(round(center[0])), int(round(center[1]))),
                   c.CYAN, cv2.MARKER_CROSS, 14, c.ROI_LINE_WIDTH)
    return vis


# ---------------------------------------------------------------------------
# ROIController
# ---------------------------------------------------------------------------
class ROIController(QObject):
    """Manage the editable ROI set bound to AppContext.ref_context.

    - `self._rois` is the source of truth until `save()` / after `load()`.
    - `MultiROI` is (re)built only in `save()` and `load()` (task p. 3).
    - Editing SingleROI is allowed without an active MultiROI.
    """

    rois_changed       = Signal()            # geometry/name/set changed -> repaint overlay
    selection_changed  = Signal(object)      # SingleROI | None
    roi_added          = Signal(object)      # SingleROI
    roi_removed        = Signal(str)         # name
    roi_renamed        = Signal(str, str)    # old, new
    roi_params_changed = Signal(object)      # SingleROI (validation fields)
    saved              = Signal(str)         # json path
    loaded             = Signal(str)         # json path

    def __init__(self, log: LogController, app_ctx: AppContext, parent=None):
        super().__init__(parent)
        self._log = log
        self._app_ctx = app_ctx
        self._rois: dict[str, SingleROI] = {}
        self._selected: str | None = None

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------
    @property
    def rois(self) -> dict[str, SingleROI]:
        return self._rois

    @property
    def selected(self) -> SingleROI | None:
        return self._rois.get(self._selected) if self._selected else None

    @property
    def selected_name(self) -> str | None:
        return self._selected

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _require_context(self) -> bool:
        if self._app_ctx.ref_context is None:
            self._log.err("ROI operation: no active RefContext "
                          "(save or load a RefContext first)")
            return False
        return True

    def _free_name(self, base: str) -> str:
        if base not in self._rois:
            return base
        i = 1
        while f"{base}_{i}" in self._rois:
            i += 1
        return f"{base}_{i}"

    def _next_default_name(self) -> str:
        i = 0
        while f"roi_{i}" in self._rois:
            i += 1
        return f"roi_{i}"

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------
    def add_roi(self) -> SingleROI | None:
        if not self._require_context():
            return None
        ctx = self._app_ctx.ref_context
        h, w = ctx.bgr_img.shape[:2]
        roi = SingleROI(
            name=self._next_default_name(),
            offset=(0.0, 0.0),           # relative to ctx.center
            width=w / 4.0,
            height=h / 4.0,
            rotation_angle=0.0,
            OCR_allowlist="",
        )
        self._rois[roi.name] = roi
        self._log.mes(f"ROI added: {roi.name}")
        self.roi_added.emit(roi)
        self.rois_changed.emit()
        self.select(roi.name)
        return roi

    def remove_roi(self, name: str) -> None:
        if name not in self._rois:
            return
        del self._rois[name]
        if self._selected == name:
            self.select(None)
        self._log.mes(f"ROI removed: {name}")
        self.roi_removed.emit(name)
        self.rois_changed.emit()

    def copy_roi(self, name: str) -> SingleROI | None:
        src = self._rois.get(name)
        if src is None:
            self._log.err(f"copy_roi: '{name}' not found")
            return None
        new_name = self._free_name(name)     # <name>_1, _2 ...
        roi = SingleROI(
            name=new_name,
            offset=src.offset,
            width=src.width,
            height=src.height,
            rotation_angle=src.rotation_angle,
            OCR_allowlist=src.OCR_allowlist,
            ocr_bin_threshold=src.ocr_bin_threshold,
            cont_bin_threshold=src.cont_bin_threshold,
            min_ext_cont_len=src.min_ext_cont_len,
            main_contour=None if src.main_contour is None else src.main_contour.copy(),
        )
        self._rois[new_name] = roi
        self._log.mes(f"ROI copied: {name} -> {new_name}")
        self.roi_added.emit(roi)
        self.rois_changed.emit()
        self.select(new_name)
        return roi

    def rename(self, old: str, new: str) -> bool:
        new = (new or "").strip()
        if not new:
            return False
        if new == old:
            return True
        if new in self._rois:
            self._log.err(f"rename: '{new}' already exists")
            return False
        roi = self._rois.pop(old, None)
        if roi is None:
            return False
        roi.name = new
        self._rois[new] = roi
        if self._selected == old:
            self._selected = new
        self._log.mes(f"ROI renamed: {old} -> {new}")
        self.roi_renamed.emit(old, new)
        self.rois_changed.emit()
        return True

    # ------------------------------------------------------------------
    # Geometry
    # ------------------------------------------------------------------
    def update_geometry(self, name: str, *, offset=None, width=None,
                        height=None, rotation_angle=None) -> bool:
        roi = self._rois.get(name)
        if roi is None:
            return False
        if offset is not None:
            roi.offset = (float(offset[0]), float(offset[1]))
        if width is not None:
            roi.width = float(width)
        if height is not None:
            roi.height = float(height)
        if rotation_angle is not None:
            roi.rotation_angle = float(normalize_angle_deg(rotation_angle))
        self.rois_changed.emit()
        return True

    # ------------------------------------------------------------------
    # Validation params (OCR / contours)
    # ------------------------------------------------------------------
    def update_validation(self, name: str, *, ocr_allowlist=None,
                          ocr_bin_threshold=..., cont_bin_threshold=...,
                          min_ext_cont_len=..., main_contour=...) -> bool:
        """Pass `...` to leave a field unchanged. Pass None to clear it."""
        roi = self._rois.get(name)
        if roi is None:
            return False
        if ocr_allowlist is not None:
            roi.OCR_allowlist = str(ocr_allowlist)
        if ocr_bin_threshold is not ...:
            roi.ocr_bin_threshold = None if ocr_bin_threshold is None else int(ocr_bin_threshold)
        if cont_bin_threshold is not ...:
            roi.cont_bin_threshold = None if cont_bin_threshold is None else int(cont_bin_threshold)
        if min_ext_cont_len is not ...:
            roi.min_ext_cont_len = None if min_ext_cont_len is None else float(min_ext_cont_len)
        if main_contour is not ...:
            roi.main_contour = main_contour
        self.roi_params_changed.emit(roi)
        return True

    # ------------------------------------------------------------------
    # Selection
    # ------------------------------------------------------------------
    def select(self, name: str | None) -> None:
        if name is not None and name not in self._rois:
            return
        if name == self._selected:
            return
        self._selected = name
        self.selection_changed.emit(self.selected)
        self.rois_changed.emit()

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------
    def render_overlay(self, canvas: np.ndarray) -> np.ndarray:
        """Draw all ROIs on `canvas`. Selected -> CYAN + handles,
        others -> BLUE. `canvas` is expected to be BGR (not modified in place)."""
        ctx = self._app_ctx.ref_context
        if ctx is None or ctx.center is None or canvas is None:
            return canvas
        vis = canvas
        for name, roi in self._rois.items():
            selected = (name == self._selected)
            color = c.CYAN if selected else c.BLUE
            vis = roi.render(vis, ref_center=ctx.center, delta_angle=0.0,
                             color=color, width=c.ROI_LINE_WIDTH)
            if selected:
                vis = _draw_handles(vis, roi, ctx.center)
        return vis

    # ------------------------------------------------------------------
    # IO
    # ------------------------------------------------------------------
    def save(
        self,
        json_name: str,
        validation_modes: dict[str, str | None] | None = None,
    ) -> str | None:
        if not self._require_context():
            return None
        ref_path = self._app_ctx.ref_context_path
        if not ref_path or not os.path.isfile(ref_path):
            self._log.err("save ROI: save RefContext first "
                          "(no context JSON on disk)")
            return None
        multi = MultiROI(reference=self._app_ctx.ref_context)
        try:
            for r in self._rois.values():
                multi.add(r)
        except KeyError as e:
            self._log.err(str(e))
            return None
        try:
            path = js.save_MultiROI(
                multi,
                reference_context_path=ref_path,
                output_dir=c.REF_ROIS_DIR,
                json_name=json_name or c.MULTIROI_JSON_NAME,
                version=2,
                validation_modes=validation_modes,
            )
        except Exception as e:
            self._log.err(str(e))
            return None
        self._app_ctx.set_multi_roi(multi)
        self._app_ctx.set_multi_roi_path(path)
        self._log.mes(f"MultiROI saved -> {path}")
        self.saved.emit(path)
        return path

    def load(self, path: str) -> None:
        try:
            multi = js.read_MultiROI(path, expected_version=2)
        except Exception as e:
            self._log.err(str(e))
            return
        try:
            data = js._read_json(path)
            rc = data.get("reference_context_file", "")
            base = os.path.dirname(os.path.abspath(path))
            ref_ctx_path = rc if os.path.isabs(rc) \
                else os.path.normpath(os.path.join(base, rc))
        except Exception as e:
            self._log.err(f"load ROI: cannot resolve reference context path: {e}")
            return
        self._app_ctx.set_ref_context(multi.reference)
        self._app_ctx.set_ref_context_path(ref_ctx_path)
        self._app_ctx.set_multi_roi(multi)
        self._app_ctx.set_multi_roi_path(path)
        self._rois = dict(multi.rois)
        self._selected = None
        self._log.mes(f"MultiROI loaded <- {path} ({len(self._rois)} ROI)")
        self.loaded.emit(path)
        for roi in self._rois.values():
            self.roi_added.emit(roi)
        self.rois_changed.emit()

    # ------------------------------------------------------------------
    # Reset (called on RefContext change / cancel)
    # ------------------------------------------------------------------
    def clear(self) -> None:
        """Forget all ROIs and selection (no disk IO)."""
        if not self._rois and self._selected is None:
            return
        self._rois.clear()
        self._selected = None
        self.rois_changed.emit()
        self.selection_changed.emit(None)

    # ==================================================================
    # Preview Generation
    # ==================================================================
    def get_ocr_preview_image(self, name: str) -> np.ndarray | None:
        """Generate the OCR preview image for a given ROI name."""
        roi = self._rois.get(name)
        ctx = self._app_ctx.ref_context
        
        if roi is None or ctx is None:
            self._log.err(f"OCR preview: No ROI '{name}' or RefContext missing")
            return None
            
        patch = roi.extract(ctx.bgr_img, ctx.center, delta_angle=0.0)
        if patch is None or patch.size == 0:
            self._log.err(f"OCR preview: cannot extract patch for '{name}'")
            return None
            
        # Fallback to context defaults if ROI-specific params are not set
        thr = roi.ocr_bin_threshold if roi.ocr_bin_threshold is not None else ctx.ref_low_threshold
        allow = roi.OCR_allowlist or ""
        
        try:
            text, prep = getTextFromImg(
                patch,
                ocr_bin_threshold=thr,
                allowlist=allow,
                debug=True,
            )
        except pytesseract.TesseractNotFoundError:
            # Re-raise so the UI can show a specific "Install Tesseract" dialog
            raise
        except Exception as e:
            self._log.err(f"OCR preview error for '{name}': {e}")
            text = f"<OCR error: {e}>"
            prep = prep.OCR_imgPreprocess(patch, thr)
            
        return render._render_ocr_preview(prep, text)

    def get_contour_preview_image(self, name: str) -> np.ndarray | None:
        """Generate the contour preview image for a given ROI name."""
        roi = self._rois.get(name)
        ctx = self._app_ctx.ref_context
        
        if roi is None or ctx is None:
            self._log.err(f"Contour preview: No ROI '{name}' or RefContext missing")
            return None
            
        patch = roi.extract(ctx.bgr_img, ctx.center, delta_angle=0.0)
        if patch is None or patch.size == 0:
            self._log.err(f"Contour preview: cannot extract patch for '{name}'")
            return None
            
        # Fallback to context defaults
        thr = roi.cont_bin_threshold if roi.cont_bin_threshold is not None else ctx.ref_low_threshold
        min_len = roi.min_ext_cont_len if roi.min_ext_cont_len is not None else c.MIN_EXT_CONTOUR_LENGTH
        
        contours, bin_img = ip.extract_contours_from_bgr(patch, thr, min_len)
        main_cnt = ip.pick_main_contour(contours, patch.shape[1], patch.shape[0])

        # CRITICAL: This was previously hidden in the UI layer. 
        # The controller is the correct place to update the model.
        roi.main_contour = main_cnt

        return render._render_roi_contours(bin_img, contours, main_cnt, name, thr, min_len)