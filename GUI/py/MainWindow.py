from PySide6.QtWidgets import QMainWindow
from PySide6.QtCore import Slot

from ..main_wind import Ui_mainWindow
from backend.sessions.ref_context_session import RefContextSession
from backend import json_process as js
from backend import constants as c

from backend.forms.ref_context_form import RefContextForm, FormError

from controllers.log_controller import LogController
from frontend.widgets.log_panel import LogPanel
from controllers.camera_controller import CameraController
from frontend.widgets.preview_view import PreviewView
from frontend.widgets.linked_int_field import LinkedIntField, LinkedIntFieldRegistry


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = Ui_mainWindow()
        self.ui.setupUi(self)

        self._log_ctrl = LogController(self)
        self._log = LogPanel(self.ui.log_bar_panel)
        self._log_ctrl.log.connect(self._log.append)

        self._preview = PreviewView(self.ui.main_img)
        self._camera = CameraController(self)
        self._camera.frame_ready.connect(self._preview.set_frame)
        self._camera.error.connect(self._on_camera_error)

        self._fields = LinkedIntFieldRegistry(self)

        self._fields.add("bin_threshold", LinkedIntField(
            self.ui.Ref_context_bin_thereshold_slider,
            self.ui.Ref_context_bin_thereshold_edit,
            c.BT_MIN, c.BT_MAX, c.REF_CONTEXT_BIN_THRESHOLD, parent=self,
        ))
        self._fields.add("min_contour_len", LinkedIntField(
            None,
            self.ui.RefContext_min_contour_length_edit,
            c.ML_MIN, c.ML_MAX, c.REF_CONTEXT_MIN_CONTOUR_LEN, parent=self,
        ))
        self._fields.field("bin_threshold").value_changed.connect(self._on_field_changed)
        self._fields.field("min_contour_len").value_changed.connect(self._on_field_changed)

        self._ref_session: RefContextSession | None = None

        self._connect_signals()
        self._setup_initial_state()
        self._camera.start()

    # ------------------------------------------------------------------
    # Setup
    # ------------------------------------------------------------------
    def _connect_signals(self):
        """Connect all signals to slots """
        # --- Validation / Settings ---
        self.ui.settings_validation_page_btns.setId(self.ui.validation_page_btn, 0)
        self.ui.settings_validation_page_btns.setId(self.ui.settings_page_btn, 1)
        self.ui.settings_validation_page_btns.idClicked.connect(
            self._on_page_btn_clicked
        )

        # --- RefContext / ROIs ---
        self.ui.RefContext_ROIs_page_btns.setId(self.ui.RefContext_page_btn, 0)
        self.ui.RefContext_ROIs_page_btns.setId(self.ui.ROIs_page_btn, 1)
        self.ui.RefContext_ROIs_page_btns.idClicked.connect(
            self._on_refcontext_rois_btn_clicked
        )

        # --- RefContext buttons ---
        self.ui.loadRefContext_btn.clicked.connect(self._on_load_refcontext)
        self.ui.saveRefContext_btn.clicked.connect(self._on_save_refcontext)
        self.ui.select_RefContext_params_btn.clicked.connect(
            self._on_select_refcontext_params
        )

        # --- ROI buttons ---
        self.ui.addROI_btn.clicked.connect(self._on_add_roi)
        self.ui.copyROI_btn.clicked.connect(self._on_copy_roi)
        self.ui.delROI_btn.clicked.connect(self._on_delete_roi)
        self.ui.saveROI_btn.clicked.connect(self._on_save_roi)

    def _setup_initial_state(self):
        """Start pages state setting."""
        self.ui.validation_page_btn.setChecked(True)
        self.ui.validation_settings_stacked.setCurrentIndex(0)

        self.ui.RefContext_page_btn.setChecked(True)
        self.ui.RefContext_ROI_stacked.setCurrentIndex(0)

    # ------------------------------------------------------------------
    # Page switching
    # ------------------------------------------------------------------
    @Slot(int)
    def _on_page_btn_clicked(self, page_id: int):
        self.ui.validation_settings_stacked.setCurrentIndex(page_id)

    @Slot(int)
    def _on_refcontext_rois_btn_clicked(self, page_id: int):
        self.ui.RefContext_ROI_stacked.setCurrentIndex(page_id)

    # ------------------------------------------------------------------
    # RefContext handlers
    # ------------------------------------------------------------------
    @Slot()
    def _on_load_refcontext(self):
        """"""
        self._log.mes("load_refcontext_btn")

    @Slot()
    def _on_field_changed(self):
        bt = self._fields.value("bin_threshold")
        ml = self._fields.value("min_contour_len")
        self._on_ref_params_changed(bt=bt, ml=ml)

    @Slot()
    def _on_select_refcontext_params(self):
        """
        Start interactive RefContext tuning:
        1) freeze live feed
        2) seed params from the form (or defaults)
        3) rebuild + preview
        """
        if self._ref_session is not None:
            self._log.mes("RefContext session already active")
            return

        # last frame is what main_img currently shows; store it
        frame = self._camera.last_frame
        if frame is None:
            self._log.err("no frame to freeze (camera not ready)")
            return

        self._freeze_live()

        try:
            session = RefContextSession(frame)
        except Exception as e:
            self._unfreeze_live()
            self._log.err(str(e))
            return

        # seed from form fields if they have values, else keep defaults
        bt = self._fields.value("bin_threshold")
        ml = self._fields.value("min_contour_len")
        try:
            session.set_params(bt, ml)
        except Exception as e:
            self._log.err(str(e))

        self._ref_session = session
        self._render_ref_preview()
        self._log.mes(f"RefContext session started (bin={...}, min_len={...})")
        
    def _on_ref_params_changed(self, bt: int, ml: int):
        """1) reprocess with the new params; render to screen."""
        if self._ref_session is None:
            return

        try:
            changed = self._ref_session.set_params(bt, ml)
        except Exception as e:
            self._log.err(str(e))
            return

        if not changed:
            return
        
        self._render_ref_preview()

    def _render_ref_preview(self):
        if self._ref_session is None:
            return
        canvas = self._ref_session.preview_canvas()   # BGR
        self._preview.set_frame(canvas)
    # ------------------------------------------------------------------
    # ROI handlers
    # ------------------------------------------------------------------
    @Slot()
    def _on_add_roi(self):
        """"""
        self._log.mes("add_roi_btn")

    @Slot()
    def _on_copy_roi(self):
        """"""
        self._log.mes("copy_roi_btn")

    @Slot()
    def _on_delete_roi(self):
        """"""
        self._log.mes("delete_roi_btn")

    @Slot()
    def _on_save_roi(self):
        """"""
        self._log.mes("save_roi_btn")

    @Slot(str)
    def _on_camera_error(self, msg: str):
        self._log.err(msg)

    def closeEvent(self, event):
        self._camera.stop()
        super().closeEvent(event)

    def _freeze_live(self):
        self._camera.pause()

    def _unfreeze_live(self):
        self._camera.resume()

    def _close_ref_session(self, resume_live: bool = True):
        self._ref_session = None
        if resume_live:
            self._unfreeze_live()


    @Slot()
    def _on_save_refcontext(self):
        if self._ref_session is None:
            self._log.err("save_refcontext: no active session (click 'select params' first)")
            return

        try:
            form = RefContextForm.from_strings(
                json_name=self.ui.RefContext_filename_edit.text(),
                ref_img_name=self.ui.ref_img_name_edit.text(),
                ref_bin_img_name=self.ui.ref_bin_img_name_edit.text(),
                bt_txt=self.ui.Ref_context_bin_thereshold_edit.text(),
                ml_txt=self.ui.RefContext_min_contour_length_edit.text(),
                default_bt=self._ref_session.bin_threshold,
                default_ml=self._ref_session.min_contour_len,
            )
        except FormError as e:
            self._log.err(f"save_refcontext: {e.message} ({e.field})")
            return

        try:
            path = js.save_ref_context(
                self._ref_session.context,
                output_dir=c.REF_CONTEXTS_DIR,
                json_name=form.json_name,
                ref_img_name=form.ref_img_name,
                ref_bin_img_name=form.ref_bin_img_name,
            )
        except Exception as e:
            self._log.err(str(e))
            return

        self._log.mes(f"saved RefContext -> {path}")
        self._close_ref_session()