# GUI/py/MainWindow.py
import os

import pytesseract
from PySide6.QtCore import QEvent, Slot
from PySide6.QtWidgets import QMainWindow, QFileDialog

from ..main_wind import Ui_mainWindow
from backend import constants as c
from backend import render
from backend.ref_context_form import RefContextForm

from core.app_facade import AppFacade

from controllers.ref_context_controller import RefContextController

from frontend.widgets.log_panel import LogPanel
from frontend.widgets.preview_view import PreviewView
from frontend.widgets.linked_int_field import LinkedIntField, LinkedIntFieldRegistry
from frontend.widgets.roi_editor import RoiEditor
from frontend.widgets.roi_manager_panel import RoiManagerPanel

_ACTIVE_BTN_STYLE = "background-color: #4CAF50; color: white;"

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = Ui_mainWindow()
        self.ui.setupUi(self)

        # 1. Initialize the brain
        self.app = AppFacade(self)

        # 2. Initialize UI components
        self._init_ui_components()

        # 3. Wire everything together
        self._wire_signals()

        # 4. Final setup
        self._setup_initial_state()
        self.ui.main_img.installEventFilter(self)
        self.ui.cancelRefContext_btn.setEnabled(False)
        self.app.camera.start()
        self._sync_ui_to_state()

    # ==================================================================
    # Setup
    # ==================================================================
    def _init_ui_components(self):
        # Logging & Preview
        self._log = LogPanel(self.ui.log_bar_panel)
        self._preview = PreviewView(self.ui.main_img)
        
        # RefContext parameter fields
        self._fields = LinkedIntFieldRegistry(self)
        self._fields.add("bin_threshold", LinkedIntField(
            self.ui.Ref_context_bin_thereshold_slider, self.ui.Ref_context_bin_thereshold_edit,
            c.BT_MIN, c.BT_MAX, c.REF_CONTEXT_BIN_THRESHOLD, parent=self,
        ))
        self._fields.add("min_contour_len", LinkedIntField(
            None, self.ui.RefContext_min_contour_length_edit,
            c.ML_MIN, c.ML_MAX, c.REF_CONTEXT_MIN_CONTOUR_LEN, parent=self,
        ))

        # ROI Editor & Manager Panel
        self._roi_editor = RoiEditor(self.ui.main_img, self._preview, parent=self)
        self._roi_editor.set_controller(self.app.roi)

        self._roi_panel = RoiManagerPanel(
            layout_target=self.ui.verticalLayout_8,
            spacer_target=self.ui.verticalSpacer,
            roi_controller=self.app.roi,
            log=self.app.log,
            parent=self,
        )

        # Preview state
        self._active_preview: str | None = None
        self._active_preview_name: str | None = None
        self._last_base_canvas = None

    def _wire_signals(self):
        # Logging
        self.app.log.log.connect(self._log.append)
        
        # Camera
        self.app.camera.frame_ready.connect(self._on_camera_frame)
        self.app.camera.error.connect(self._on_camera_error)

        # RefContext fields
        self._fields.field("bin_threshold").value_changed.connect(self._on_field_changed)
        self._fields.field("min_contour_len").value_changed.connect(self._on_field_changed)

        # Facade: RefContext
        self.app.ref_context.preview_ready.connect(self._show_canvas)
        self.app.ref_context.params_applied.connect(self._on_params_applied)
        self.app.ref_context.set_seed_provider(self._read_params_from_form)
        self.app.ref_context.set_form_provider(self._build_ref_context_form)
        self.app.ref_context.loaded.connect(self._on_ref_loaded)
        self.app.ref_context.state_changed.connect(self._on_ref_state_changed)

        # Facade: ROI
        self.app.roi.rois_changed.connect(self._on_rois_changed)
        self.app.roi.loaded.connect(self._on_rois_loaded)
        self.app.roi.saved.connect(self._on_rois_saved)
        self.app.roi.roi_params_changed.connect(self._on_roi_params_changed)

        # ROI Editor
        self._roi_editor.geometry_dragged.connect(self._on_geometry_dragged)
        self._roi_editor.roi_clicked.connect(self.app.roi.select)

        # ROI Manager Panel
        self._roi_panel.ocr_params_toggled.connect(self._on_ocr_toggled)
        self._roi_panel.contour_params_toggled.connect(self._on_contour_toggled)
        self._roi_panel.previewed_roi_removed.connect(self._on_previewed_roi_removed)
        self._roi_panel.previewed_roi_renamed.connect(self._on_previewed_roi_renamed)

        # AppContext state -> UI sync
        self.app.app_ctx.ref_context_changed.connect(lambda _: self._sync_ui_to_state())
        self.app.app_ctx.multi_roi_changed.connect(lambda _: self._sync_ui_to_state())
        self.app.app_ctx.ref_context_path_changed.connect(lambda _: self._sync_ui_to_state())
        self.app.app_ctx.multi_roi_path_changed.connect(lambda _: self._sync_ui_to_state())

        # Validation/Settings pages
        self.ui.settings_validation_page_btns.setId(self.ui.validation_page_btn, 0)
        self.ui.settings_validation_page_btns.setId(self.ui.settings_page_btn, 1)
        self.ui.settings_validation_page_btns.idClicked.connect(self._on_page_btn_clicked)

        # RefContext/ROIs pages
        self.ui.RefContext_ROIs_page_btns.setId(self.ui.RefContext_page_btn, 0)
        self.ui.RefContext_ROIs_page_btns.setId(self.ui.ROIs_page_btn, 1)
        self.ui.RefContext_ROIs_page_btns.idClicked.connect(self._on_refcontext_rois_btn_clicked)

        # RefContext buttons
        self.ui.select_RefContext_params_btn.clicked.connect(self.app.ref_context.start_tuning)
        self.ui.cancelRefContext_btn.clicked.connect(self.app.ref_context.cancel)
        self.ui.saveRefContext_btn.clicked.connect(self.app.ref_context.save)
        self.ui.loadRefContext_btn.clicked.connect(self._on_load_refcontext)

        # ROI buttons
        self.ui.addROI_btn.clicked.connect(self._on_add_roi)
        self.ui.copyROI_btn.clicked.connect(self._on_copy_roi)
        self.ui.delROI_btn.clicked.connect(self._on_delete_roi)
        self.ui.saveROI_btn.clicked.connect(self._on_save_roi)
        self.ui.loadROIs_btn.clicked.connect(self._on_load_rois)
        self.ui.cancelROI_btn.clicked.connect(self._on_cancel_roi)

        # Validation btns
        self.ui.start_btn.clicked.connect(self._on_start_validation)
        self.ui.stop_btn.clicked.connect(self._on_stop_validation)

    def _setup_initial_state(self):
        self.ui.validation_page_btn.setChecked(True)
        self.ui.validation_settings_stacked.setCurrentIndex(0)
        self.ui.RefContext_page_btn.setChecked(True)
        self.ui.RefContext_ROI_stacked.setCurrentIndex(0)

    # ==================================================================
    # eventFilter on main_img (resize -> refresh scale/offset)
    # ==================================================================
    def eventFilter(self, obj, ev):
        if obj is self.ui.main_img and ev.type() == QEvent.Type.Resize:
            self._preview.refresh_on_resize()
        return super().eventFilter(obj, ev)

    # ==================================================================
    # Page switching
    # ==================================================================
    @Slot(int)
    def _on_page_btn_clicked(self, page_id: int):
        self.ui.validation_settings_stacked.setCurrentIndex(page_id)

    @Slot(int)
    def _on_refcontext_rois_btn_clicked(self, page_id: int):
        self.ui.RefContext_ROI_stacked.setCurrentIndex(page_id)

    # ==================================================================
    # Canvas rendering
    # ==================================================================
    def _base_canvas(self):
        """BGR + contour from current RefContext, or None."""
        ctx = self.app.app_ctx.ref_context
        if ctx is None:
            return None
        return render.render_img(image=ctx.bgr_img, contours=[ctx.ext_contour], center=True)

    def _show_canvas(self, canvas):
        """Render `canvas` with the current ROI overlay (if any) into PreviewView."""
        if canvas is None:
            return
        # Remember the base canvas (without overlay) so _on_rois_changed can repaint
        if canvas is not self._last_base_canvas:
            self._last_base_canvas = canvas
        out = self.app.roi.render_overlay(canvas) if self.app.roi.rois else canvas
        self._preview.set_frame(out)

    def _refresh_from_base(self):
        """Re-render overlay on the stored base canvas."""
        if self._last_base_canvas is not None:
            self._show_canvas(self._last_base_canvas)

    # ==================================================================
    # Camera
    # ==================================================================
    @Slot(object)
    def _on_camera_frame(self, frame):
        if self.app.app_ctx.ref_context is not None:
            return  # in LOADED/TUNING we show the static RefContext canvas
        if self._active_preview is not None:
            return  # preview mode takes over main_img
        self._preview.set_frame(frame)
        self._last_base_canvas = None

    @Slot(str)
    def _on_camera_error(self, msg: str):
        self._log.err(msg)

    # ==================================================================
    # State synchronization
    # ==================================================================
    def _sync_ui_to_state(self) -> None:
        """Synchronize buttons, page fields, and cancel-enable state
        to the current (ref_context, multi_roi) pair."""
        ctx = self.app.app_ctx.ref_context
        mr = self.app.app_ctx.multi_roi
        rc_path = self.app.app_ctx.ref_context_path
        mr_path = self.app.app_ctx.multi_roi_path

        rc_active = ctx is not None
        mr_active = mr is not None

        # --- Button coloring ---
        self.ui.RefContext_page_btn.setStyleSheet(
            _ACTIVE_BTN_STYLE if rc_active else ""
        )
        self.ui.ROIs_page_btn.setStyleSheet(
            _ACTIVE_BTN_STYLE if mr_active else ""
        )

        # --- Cancel button enable ---
        self.ui.cancelRefContext_btn.setEnabled(rc_active)

        # --- RefContext page fields ---
        if rc_active:
            self.ui.RefContext_filename_edit.setText(
                os.path.basename(rc_path) if rc_path else ""
            )
            self.ui.ref_img_name_edit.setText(ctx.ref_img_name or "")
            self.ui.ref_bin_img_name_edit.setText(ctx.ref_bin_img_name or "")
            self._fields.field("bin_threshold").set_value(
                int(ctx.ref_low_threshold), emit=False
            )
            self._fields.field("min_contour_len").set_value(
                int(ctx.min_ext_contour_length), emit=False
            )
        else:
            self.ui.RefContext_filename_edit.clear()
            self.ui.ref_img_name_edit.clear()
            self.ui.ref_bin_img_name_edit.clear()
            self._fields.field("bin_threshold").set_value(
                c.REF_CONTEXT_BIN_THRESHOLD, emit=False
            )
            self._fields.field("min_contour_len").set_value(
                c.REF_CONTEXT_MIN_CONTOUR_LEN, emit=False
            )

        # --- MultiROI page fields ---
        if mr_active:
            self.ui.ROIs_filename_edit.setText(
                os.path.basename(mr_path) if mr_path else ""
            )
        else:
            self.ui.ROIs_filename_edit.clear()

    # ==================================================================
    # RefContext handlers
    # ==================================================================
    @Slot(str)
    def _on_ref_loaded(self, path: str):
        self.ui.RefContext_filename_edit.setText(os.path.basename(path))

    @Slot(str)
    def _on_ref_state_changed(self, state: str):
        if state == RefContextController.IDLE:
            self.app.roi.clear()
            self._roi_panel.clear()
            self._last_base_canvas = None

    @Slot()
    def _on_load_refcontext(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load RefContext", c.REF_CONTEXTS_DIR,
            "RefContext JSON (*.json);;All files (*)",
        )
        if not path:
            return
        self.app.ref_context.load(path)

    @Slot()
    def _on_field_changed(self):
        self.app.ref_context.update_params(
            bt=self._fields.value("bin_threshold"),
            ml=self._fields.value("min_contour_len"),
        )

    def _read_params_from_form(self) -> tuple[int, int]:
        return (self._fields.value("bin_threshold"),
                self._fields.value("min_contour_len"))

    def _build_ref_context_form(self, default_bt: int, default_ml: int) -> RefContextForm:
        return RefContextForm.from_strings(
            json_name=self.ui.RefContext_filename_edit.text(),
            ref_img_name=self.ui.ref_img_name_edit.text(),
            ref_bin_img_name=self.ui.ref_bin_img_name_edit.text(),
            bt_txt=self.ui.Ref_context_bin_thereshold_edit.text(),
            ml_txt=self.ui.RefContext_min_contour_length_edit.text(),
            default_bt=default_bt, default_ml=default_ml,
        )

    @Slot(int, int)
    def _on_params_applied(self, bt: int, ml: int):
        self._fields.field("bin_threshold").set_value(bt, emit=False)
        self._fields.field("min_contour_len").set_value(ml, emit=False)

    # ==================================================================
    # ROI handlers
    # ==================================================================
    @Slot()
    def _on_add_roi(self):
        self.app.roi.add_roi()

    @Slot()
    def _on_copy_roi(self):
        name = self.app.roi.selected_name
        if not name:
            self._log.err("copy ROI: nothing selected")
            return
        self.app.roi.copy_roi(name)

    @Slot()
    def _on_delete_roi(self):
        name = self.app.roi.selected_name
        if not name:
            self._log.err("delete ROI: nothing selected")
            return
        self.app.roi.remove_roi(name)

    @Slot()
    def _on_cancel_roi(self):
        self.app.roi.select(None)

    @Slot()
    def _on_save_roi(self):
        json_name = self.ui.ROIs_filename_edit.text().strip() or c.MULTIROI_JSON_NAME
        modes = self._roi_panel.get_validation_modes()
        self.app.roi.save(json_name, validation_modes=modes)

    @Slot()
    def _on_load_rois(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load MultiROI", c.REF_ROIS_DIR,
            "MultiROI JSON (*.json);;All files (*)",
        )
        if not path:
            return
        self.app.roi.load(path)

    @Slot(str)
    def _on_previewed_roi_removed(self, name: str) -> None:
        if self._active_preview_name == name:
            self._deactivate_preview()

    @Slot(str, str)
    def _on_previewed_roi_renamed(self, old: str, new: str) -> None:
        if self._active_preview_name == old:
            self._active_preview_name = new

    # ==================================================================
    # ROI controller signals
    # ==================================================================

    @Slot()
    def _on_rois_changed(self):
        # Repaint with the latest overlay (handles selection color/handles)
        self._refresh_from_base()

    @Slot(str)
    def _on_rois_saved(self, path: str):
        self.ui.ROIs_filename_edit.setText(os.path.basename(path))

    @Slot(str)
    def _on_rois_loaded(self, path: str):
        self._roi_panel.clear()

        self._roi_editor.reset_zoom()
        canvas = self._base_canvas()
        if canvas is not None:
            self._show_canvas(canvas)

    @Slot(object)
    def _on_roi_params_changed(self, roi):
        if self._active_preview == "ocr" and self._active_preview_name == roi.name:
            self._show_ocr_preview(roi.name)
        elif self._active_preview == "contour" and self._active_preview_name == roi.name:
            self._show_contour_preview(roi.name)

    # ==================================================================
    # Widget <-> controller bridge
    # ==================================================================

    @Slot(str, dict)
    def _on_geometry_dragged(self, name: str, kw: dict):
        # Model first, then sync the widget fields (no emit)
        self.app.roi.update_geometry(name, **kw)
        w = self._roi_panel.get_widget(name)
        if w is not None:
            w.apply_geometry(**kw)

    # ==================================================================
    # Parameter previews (OCR / contours)
    # ==================================================================
    @Slot(str, bool)
    def _on_ocr_toggled(self, name: str, on: bool):
        w = self._roi_panel.get_widget(name)
        if on:
            # Uncheck contour button if it's checked
            if w is not None and w.ui.select_contour_params_btn.isChecked():
                w.ui.select_contour_params_btn.setChecked(False)
            self._active_preview = "ocr"
            self._active_preview_name = name
            self._show_ocr_preview(name)
        else:
            if self._active_preview == "ocr" and self._active_preview_name == name:
                self._fallback_or_deactivate_preview()

    @Slot(str, bool)
    def _on_contour_toggled(self, name: str, on: bool):
        w = self._roi_panel.get_widget(name)
        if on:
            # Uncheck OCR button if it's checked
            if w is not None and w.ui.select_OCR_params_btn.isChecked():
                w.ui.select_OCR_params_btn.setChecked(False)
            self._active_preview = "contour"
            self._active_preview_name = name
            self._show_contour_preview(name)
        else:
            if self._active_preview == "contour" and self._active_preview_name == name:
                self._fallback_or_deactivate_preview()

    def _fallback_or_deactivate_preview(self):
        """Switch to another ROI with an open panel, or deactivate preview."""
        for other_name, w in self._roi_panel.get_all_widgets().items():
            mode = w.validation_mode()
            if mode == "ocr":
                self._active_preview = "ocr"
                self._active_preview_name = other_name
                self._show_ocr_preview(other_name)
                return
            if mode == "contour":
                self._active_preview = "contour"
                self._active_preview_name = other_name
                self._show_contour_preview(other_name)
                return
        self._deactivate_preview()

    def _deactivate_preview(self):
        self._active_preview = None
        self._active_preview_name = None
        canvas = self._base_canvas()
        if canvas is not None:
            self._show_canvas(canvas)
            
    # ==================================================================
    # Parameter previews (OCR / contours)
    # ==================================================================
    def _show_ocr_preview(self, name: str):
        """Delegate OCR preview generation to the controller."""
        try:
            img = self.app.roi.get_ocr_preview_image(name)
            if img is not None:
                self._preview.set_frame(img)
        except pytesseract.TesseractNotFoundError:
            self._log.err("Tesseract OCR is not installed or the path is incorrect.")
            # Optional: You could trigger a QMessageBox here to guide the user

    def _show_contour_preview(self, name: str):
        """Delegate contour preview generation to the controller."""
        img = self.app.roi.get_contour_preview_image(name)
        if img is not None:
            self._preview.set_frame(img)

    # ==================================================================
    # Close
    # ==================================================================
    def closeEvent(self, event):
        self.app.camera.stop()
        super().closeEvent(event)

    # ==================================================================
    # Validation
    # ==================================================================

    def _on_start_validation(self):
        self._log.mes("Validation started")

    def _on_stop_validation(self):
        self._log.mes("Validation stopped")