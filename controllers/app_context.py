from PySide6.QtCore import QObject, Signal
from backend.models.img_context import RefImgContext
from backend.models.roi import MultiROI

class AppContext(QObject):
    """Active RefContext + MultiROI + path to the RefContext JSON.
    - ref_context      : RefImgContext | None  (active reference)
    - multi_roi        : MultiROI | None       (ROI set bound to ref_context)
    - ref_context_path : str | None            (JSON path of ref_context on disk;
                                                required for save_MultiROI)
    When `ref_context` is cleared, `multi_roi` and `ref_context_path` are
    cleared too: ROIs are meaningless without a reference.
    """
    ref_context_changed = Signal(object)       # RefImgContext | None
    multi_roi_changed = Signal(object)         # MultiROI | None
    ref_context_path_changed = Signal(object)  # str | None
    multi_roi_path_changed = Signal(object)    # str | None  <-- ADDED THIS LINE

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ref_context: RefImgContext | None = None
        self._multi_roi: MultiROI | None = None
        self._ref_context_path: str | None = None
        self._multi_roi_path: str | None = None

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------
    @property
    def ref_context(self) -> RefImgContext | None:
        return self._ref_context

    @property
    def multi_roi(self) -> MultiROI | None:
        return self._multi_roi

    @property
    def ref_context_path(self) -> str | None:
        return self._ref_context_path

    @property
    def multi_roi_path(self) -> str | None:
        return self._multi_roi_path

    # ------------------------------------------------------------------
    # Setters
    # ------------------------------------------------------------------
    def set_ref_context(self, ctx: RefImgContext | None) -> None:
        self._ref_context = ctx
        if ctx is None:
            # No reference -> ROI set and its path are meaningless.
            self.set_multi_roi(None)
            self.set_ref_context_path(None)
        self.ref_context_changed.emit(ctx)

    def set_multi_roi(self, mr: MultiROI | None) -> None:
        self._multi_roi = mr
        if mr is None:
            self.set_multi_roi_path(None)
        self.multi_roi_changed.emit(mr)

    def set_ref_context_path(self, p: str | None) -> None:
        self._ref_context_path = p
        self.ref_context_path_changed.emit(p)

    def set_multi_roi_path(self, p: str | None) -> None:
        self._multi_roi_path = p
        self.multi_roi_path_changed.emit(p)