import numpy as np

from . import constants as c
from . import img_process as ip
from .models.img_context import RefImgContext


class RefContextSession:
    """
    Holds a frozen frame and rebuilds a RefImgContext whenever params change.

    Parameters
    ----------
    frame : np.ndarray
        BGR frame captured at the moment the session started (frozen).
    """

    def __init__(self, frame: np.ndarray):
        if frame is None or frame.size == 0:
            raise ValueError("--ERR: RefContextSession frame is empty")
        self._frame = frame.copy()
        self.bin_threshold: int = c.REF_CONTEXT_BIN_THRESHOLD
        self.min_contour_len: int = c.REF_CONTEXT_MIN_CONTOUR_LEN
        self._context: RefImgContext | None = None
        self.rebuild()

    # ------------------------------------------------------------------
    @property
    def frame(self) -> np.ndarray:
        return self._frame

    @property
    def context(self) -> RefImgContext:
        return self._context

    # ------------------------------------------------------------------
    def set_params(self, bin_threshold: int, min_contour_len: int) -> bool:
        """
        Update params and rebuild. Returns True if the params actually changed.

        If rebuild fails (e.g. no contours pass the min-length filter),
        params and the previous context are restored and the exception is
        re-raised, so the session never stays in an inconsistent state.
        """
        bt = int(bin_threshold)
        ml = int(min_contour_len)
        if bt == self.bin_threshold and ml == self.min_contour_len:
            return False

        old_bt, old_ml, old_ctx = (
            self.bin_threshold, self.min_contour_len, self._context
        )
        self.bin_threshold = bt
        self.min_contour_len = ml
        try:
            self.rebuild()
        except Exception:
            self.bin_threshold = old_bt
            self.min_contour_len = old_ml
            self._context = old_ctx
            raise
        return True

    def rebuild(self) -> RefImgContext:
        """Rebuild RefImgContext from the frozen frame and current params."""
        ctx = RefImgContext(
            bgr_img=self._frame,
            ref_low_threshold=self.bin_threshold,
            min_ext_contour_length=self.min_contour_len,
        )
        ctx.build_ref_context()
        self._context = ctx
        return ctx

    # ------------------------------------------------------------------
    def preview_bin_img(self) -> np.ndarray:
        """Binarized frame for live preview."""
        return self._context.bin_img

    def preview_canvas(self) -> np.ndarray:
        """Binarized frame with the main contour rendered (BGR)."""
        cnt = self._context.ext_contour
        return ip.render_img(
            image=self._context.bin_img,
            contours=[cnt] if cnt is not None else None,
            center=cnt is not None,
        )