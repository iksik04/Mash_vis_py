# core/app_facade.py
from PySide6.QtCore import QObject

from controllers.app_context import AppContext
from controllers.log_controller import LogController
from controllers.camera_controller import CameraController
from controllers.ref_context_controller import RefContextController
from controllers.roi_controller import ROIController


class AppFacade(QObject):
    """Single entry point for all business logic and shared state.

    Encapsulates the application's "brain": the shared context, services,
    and controllers. MainWindow instantiates this once and wires UI signals
    to it, rather than juggling five separate objects.

    Attributes
    ----------
    app_ctx : AppContext
        Shared state (active RefContext, MultiROI, paths).
    log : LogController
        Application-wide logging service.
    camera : CameraController
        Live camera feed.
    ref_context : RefContextController
        RefContext lifecycle (tune / load / save / cancel).
    roi : ROIController
        ROI set management (CRUD, overlay, persistence).
    """

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)

        # --- shared state ---------------------------------------------------
        self.app_ctx = AppContext(self)

        # --- shared services ------------------------------------------------
        self.log = LogController(self)
        self.camera = CameraController(self)

        # --- controllers ----------------------------------------------------
        # RefContextController depends on log + app_ctx + camera
        self.ref_context = RefContextController(
            log=self.log,
            app_ctx=self.app_ctx,
            camera=self.camera,
            parent=self,
        )

        # ROIController depends on log + app_ctx
        self.roi = ROIController(
            log=self.log,
            app_ctx=self.app_ctx,
            parent=self,
        )