from PySide6.QtCore import QObject, Signal

from backend.img_process import RefImgContext


class AppContext(QObject):
    """Active RefContext.
    """

    ref_context_changed = Signal(object)  # RefImgContext | None

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ref_context: RefImgContext | None = None

    @property
    def ref_context(self) -> RefImgContext | None:
        return self._ref_context

    def set_ref_context(self, ctx: RefImgContext | None) -> None:
        self._ref_context = ctx
        self.ref_context_changed.emit(ctx)