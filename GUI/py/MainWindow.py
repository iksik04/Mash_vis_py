from PySide6.QtWidgets import QMainWindow, QFileDialog
from PySide6.QtCore import Slot
import os

from ..main_wind import Ui_mainWindow
from backend import constants as c

from backend.forms.ref_context_form import RefContextForm

from controllers.log_controller import LogController
from controllers.app_context import AppContext
from controllers.ref_context_controller import RefContextController
from controllers.camera_controller import CameraController

from frontend.widgets.log_panel import LogPanel
from frontend.widgets.preview_view import PreviewView
from frontend.widgets.linked_int_field import LinkedIntField, LinkedIntFieldRegistry
from GUI.py.roi_settings_widget import ROISettingsWidget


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

        self._app_ctx = AppContext(self)
        self._ref_ctrl = RefContextController(
            log=self._log_ctrl,
            app_ctx=self._app_ctx,
            camera=self._camera,
            parent=self,
        )
        self._ref_ctrl.preview_ready.connect(self._preview.set_frame)
        self._ref_ctrl.params_applied.connect(self._on_params_applied)

        self._ref_ctrl.set_seed_provider(self._read_params_from_form)
        self._ref_ctrl.set_form_provider(self._build_ref_context_form)

        self._ref_ctrl.loaded.connect(self._on_ref_loaded)
        self._ref_ctrl.state_changed.connect(self._on_ref_state_changed)
        self.ui.cancelRefContext_btn.setEnabled(False)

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
        self.ui.select_RefContext_params_btn.clicked.connect(self._ref_ctrl.start_tuning)
        self.ui.cancelRefContext_btn.clicked.connect(self._ref_ctrl.cancel)
        self.ui.saveRefContext_btn.clicked.connect(self._ref_ctrl.save) 
        self.ui.loadRefContext_btn.clicked.connect(self._on_load_refcontext)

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

    @Slot(str)
    def _on_ref_loaded(self, path: str):
        self.ui.RefContext_filename_edit.setText(os.path.basename(path))

    @Slot(str)
    def _on_ref_state_changed(self, state: str):
        self.ui.cancelRefContext_btn.setEnabled(
            state in (RefContextController.TUNING, RefContextController.LOADED)
        )
    # ------------------------------------------------------------------
    # RefContext handlers
    # ------------------------------------------------------------------
    @Slot()
    def _on_load_refcontext(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Load RefContext",
            c.REF_CONTEXTS_DIR,
            "RefContext JSON (*.json);;All files (*)",
        )
        if not path:
            return
        self._ref_ctrl.load(path)

    @Slot()
    def _on_field_changed(self):
        self._ref_ctrl.update_params(
            bt=self._fields.value("bin_threshold"),
            ml=self._fields.value("min_contour_len"),
        )

    def _read_params_from_form(self) -> tuple[int, int]:
        return (
            self._fields.value("bin_threshold"),
            self._fields.value("min_contour_len"),
        )

    def _build_ref_context_form(self, default_bt: int, default_ml: int) -> RefContextForm:
        return RefContextForm.from_strings(
            json_name=self.ui.RefContext_filename_edit.text(),
            ref_img_name=self.ui.ref_img_name_edit.text(),
            ref_bin_img_name=self.ui.ref_bin_img_name_edit.text(),
            bt_txt=self.ui.Ref_context_bin_thereshold_edit.text(),
            ml_txt=self.ui.RefContext_min_contour_length_edit.text(),
            default_bt=default_bt,
            default_ml=default_ml,
        )

    @Slot(int, int)
    def _on_params_applied(self, bt: int, ml: int):
        self._fields.field("bin_threshold").set_value(bt, emit=False)
        self._fields.field("min_contour_len").set_value(ml, emit=False)

    # ------------------------------------------------------------------
    # ROI handlers
    # ------------------------------------------------------------------
    def _require_ref_context(self) -> bool:
        if self._app_ctx.ref_context is None:
            self._log.err(
                "ROI operation: no active RefContext (save or load one first)"
            )
            return False
        return True

    @Slot()
    def _on_add_roi(self):
        if not self._require_ref_context():
            return
        roi_widget = ROISettingsWidget(self.ui.scrollAreaWidgetContents_2)

        # вставляем перед вертикальным спейсером (он последний в layout)
        layout = self.ui.verticalLayout_8
        spacer_index = layout.indexOf(self.ui.verticalSpacer)
        layout.insertWidget(spacer_index, roi_widget)

        self._log.mes("ROI settings widget added")

    @Slot()
    def _on_copy_roi(self):
        if not self._require_ref_context():
            return
        self._log.mes("copy_roi_btn (todo)")

    @Slot()
    def _on_delete_roi(self):
        if not self._require_ref_context():
            return
        self._log.mes("delete_roi_btn (todo)")

    @Slot()
    def _on_save_roi(self):
        if not self._require_ref_context():
            return
        self._log.mes("save_roi_btn (todo)")

    @Slot(str)
    def _on_camera_error(self, msg: str):
        self._log.err(msg)

    def closeEvent(self, event):
        self._camera.stop()
        super().closeEvent(event)