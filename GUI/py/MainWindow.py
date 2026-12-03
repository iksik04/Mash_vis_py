# GUI/py/MainWindow.py
import os

import pytesseract
from PySide6.QtCore import Qt, QEvent, Slot
from PySide6.QtWidgets import QMainWindow, QFileDialog

from ..main_wind import Ui_mainWindow
from backend import constants as c
from backend import img_process as ip
from backend.forms.ref_context_form import RefContextForm

from backend.ocr import getTextFromImg

from controllers.log_controller import LogController
from controllers.app_context import AppContext
from controllers.ref_context_controller import RefContextController
from controllers.camera_controller import CameraController
from controllers.roi_controller import ROIController

from frontend.widgets.log_panel import LogPanel
from frontend.widgets.preview_view import PreviewView
from frontend.widgets.linked_int_field import LinkedIntField, LinkedIntFieldRegistry
from frontend.widgets.roi_editor import RoiEditor
from GUI.py.ROISettingsWidget import ROISettingsWidget


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = Ui_mainWindow()
        self.ui.setupUi(self)

        # --- logging ---
        self._log_ctrl = LogController(self)
        self._log = LogPanel(self.ui.log_bar_panel)
        self._log_ctrl.log.connect(self._log.append)

        # --- preview / camera ---
        self._preview = PreviewView(self.ui.main_img)
        self._camera = CameraController(self)
        self._camera.frame_ready.connect(self._on_camera_frame)
        self._camera.error.connect(self._on_camera_error)

        # --- RefContext fields ---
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

        # --- app context / controllers ---
        self._app_ctx = AppContext(self)
        self._ref_ctrl = RefContextController(
            log=self._log_ctrl,
            app_ctx=self._app_ctx,
            camera=self._camera,
            parent=self,
        )
        self._ref_ctrl.preview_ready.connect(self._show_canvas)
        self._ref_ctrl.params_applied.connect(self._on_params_applied)
        self._ref_ctrl.set_seed_provider(self._read_params_from_form)
        self._ref_ctrl.set_form_provider(self._build_ref_context_form)
        self._ref_ctrl.loaded.connect(self._on_ref_loaded)
        self._ref_ctrl.state_changed.connect(self._on_ref_state_changed)

        self._roi_ctrl = ROIController(self._log_ctrl, self._app_ctx, parent=self)
        self._roi_ctrl.roi_added.connect(self._on_roi_added)
        self._roi_ctrl.roi_removed.connect(self._on_roi_removed)
        self._roi_ctrl.roi_renamed.connect(self._on_roi_renamed)
        self._roi_ctrl.rois_changed.connect(self._on_rois_changed)
        self._roi_ctrl.selection_changed.connect(self._on_selection_changed)
        self._roi_ctrl.loaded.connect(self._on_rois_loaded)
        self._roi_ctrl.saved.connect(self._on_rois_saved)
        self._roi_ctrl.roi_params_changed.connect(self._on_roi_params_changed)

        self._widgets: dict[str, ROISettingsWidget] = {}

        self._roi_editor = RoiEditor(self.ui.main_img, self._preview, parent=self)
        self._roi_editor.set_controller(self._roi_ctrl)
        self._roi_editor.geometry_dragged.connect(self._on_geometry_dragged)
        self._roi_editor.roi_clicked.connect(self._roi_ctrl.select)

        self._active_preview: str | None = None          # "ocr" | "contour" | None
        self._active_preview_name: str | None = None
        self._last_base_canvas = None                     # ndarray | None

        # --- signals / pages ---
        self._connect_signals()
        self._setup_initial_state()
        self.ui.main_img.installEventFilter(self)

        self.ui.cancelRefContext_btn.setEnabled(False)
        self._camera.start()

    # ==================================================================
    # Setup
    # ==================================================================
    def _connect_signals(self):
        # Validation/Settings pages
        self.ui.settings_validation_page_btns.setId(self.ui.validation_page_btn, 0)
        self.ui.settings_validation_page_btns.setId(self.ui.settings_page_btn, 1)
        self.ui.settings_validation_page_btns.idClicked.connect(self._on_page_btn_clicked)

        # RefContext/ROIs pages
        self.ui.RefContext_ROIs_page_btns.setId(self.ui.RefContext_page_btn, 0)
        self.ui.RefContext_ROIs_page_btns.setId(self.ui.ROIs_page_btn, 1)
        self.ui.RefContext_ROIs_page_btns.idClicked.connect(self._on_refcontext_rois_btn_clicked)

        # RefContext buttons
        self.ui.select_RefContext_params_btn.clicked.connect(self._ref_ctrl.start_tuning)
        self.ui.cancelRefContext_btn.clicked.connect(self._ref_ctrl.cancel)
        self.ui.saveRefContext_btn.clicked.connect(self._ref_ctrl.save)
        self.ui.loadRefContext_btn.clicked.connect(self._on_load_refcontext)

        # ROI buttons
        self.ui.addROI_btn.clicked.connect(self._on_add_roi)
        self.ui.copyROI_btn.clicked.connect(self._on_copy_roi)
        self.ui.delROI_btn.clicked.connect(self._on_delete_roi)
        self.ui.saveROI_btn.clicked.connect(self._on_save_roi)
        self.ui.loadROIs_btn.clicked.connect(self._on_load_rois)
        self.ui.cancelROI_btn.clicked.connect(self._on_cancel_roi)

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
        ctx = self._app_ctx.ref_context
        if ctx is None:
            return None
        return ip.render_img(image=ctx.bgr_img, contours=[ctx.ext_contour], center=True)

    def _show_canvas(self, canvas):
        """Render `canvas` with the current ROI overlay (if any) into PreviewView."""
        if canvas is None:
            return
        # Remember the base canvas (without overlay) so _on_rois_changed can repaint
        if canvas is not self._last_base_canvas:
            self._last_base_canvas = canvas
        out = self._roi_ctrl.render_overlay(canvas) if self._roi_ctrl.rois else canvas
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
        if self._app_ctx.ref_context is not None:
            return  # in LOADED/TUNING we show the static RefContext canvas
        if self._active_preview is not None:
            return  # preview mode takes over main_img
        self._preview.set_frame(frame)
        self._last_base_canvas = None

    @Slot(str)
    def _on_camera_error(self, msg: str):
        self._log.err(msg)

    # ==================================================================
    # RefContext handlers
    # ==================================================================
    @Slot(str)
    def _on_ref_loaded(self, path: str):
        self.ui.RefContext_filename_edit.setText(os.path.basename(path))

    @Slot(str)
    def _on_ref_state_changed(self, state: str):
        self.ui.cancelRefContext_btn.setEnabled(
            state in (RefContextController.TUNING, RefContextController.LOADED)
        )
        # On LOADED->IDLE (cancel), drop ROI state too
        if state == RefContextController.IDLE:
            self._roi_ctrl.clear()
            self._clear_roi_widgets()
            self._last_base_canvas = None

    @Slot()
    def _on_load_refcontext(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load RefContext", c.REF_CONTEXTS_DIR,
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
        self._roi_ctrl.add_roi()

    @Slot()
    def _on_copy_roi(self):
        name = self._roi_ctrl.selected_name
        if not name:
            self._log.err("copy ROI: nothing selected")
            return
        self._roi_ctrl.copy_roi(name)

    @Slot()
    def _on_delete_roi(self):
        name = self._roi_ctrl.selected_name
        if not name:
            self._log.err("delete ROI: nothing selected")
            return
        self._roi_ctrl.remove_roi(name)

    @Slot()
    def _on_cancel_roi(self):
        self._roi_ctrl.select(None)

    @Slot()
    def _on_save_roi(self):
        json_name = self.ui.ROIs_filename_edit.text().strip() or c.MULTIROI_JSON_NAME
        modes = {
            name: w.validation_mode()
            for name, w in self._widgets.items()
        }
        self._roi_ctrl.save(json_name, validation_modes=modes)

    @Slot()
    def _on_load_rois(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Load MultiROI", c.REF_ROIS_DIR,
            "MultiROI JSON (*.json);;All files (*)",
        )
        if not path:
            return
        self._roi_ctrl.load(path)

    # ==================================================================
    # ROI controller signals
    # ==================================================================
    @Slot(object)
    def _on_roi_added(self, roi):
        w = ROISettingsWidget(self.ui.scrollAreaWidgetContents_2)
        w.set_roi(roi)
        w.selected.connect(self._roi_ctrl.select)
        w.geometry_changed.connect(self._on_widget_geometry_changed)
        w.name_changed.connect(self._on_widget_name_changed)
        w.ocr_params_toggled.connect(self._on_ocr_toggled)
        w.contour_params_toggled.connect(self._on_contour_toggled)
        w.validation_changed.connect(self._on_validation_changed)
        layout = self.ui.verticalLayout_8
        idx = layout.indexOf(self.ui.verticalSpacer)
        layout.insertWidget(idx, w)
        self._widgets[roi.name] = w
        self._log.mes(f"ROI widget added: {roi.name}")

    @Slot(str)
    def _on_roi_removed(self, name: str):
        w = self._widgets.pop(name, None)
        if w is not None:
            w.setParent(None)
            w.deleteLater()
        if self._active_preview_name == name:
            self._deactivate_preview()

    @Slot(str, str)
    def _on_roi_renamed(self, old: str, new: str):
        w = self._widgets.pop(old, None)
        if w is not None:
            w.set_roi(self._roi_ctrl.rois[new])
            self._widgets[new] = w
        if self._active_preview_name == old:
            self._active_preview_name = new

    @Slot()
    def _on_rois_changed(self):
        # Repaint with the latest overlay (handles selection color/handles)
        self._refresh_from_base()

    @Slot(object)
    def _on_selection_changed(self, roi):
        for name, w in self._widgets.items():
            w.set_selected(roi is not None and name == roi.name)

    @Slot(str)
    def _on_rois_saved(self, path: str):
        self.ui.ROIs_filename_edit.setText(os.path.basename(path))

    @Slot(str)
    def _on_rois_loaded(self, path: str):
        self._clear_roi_widgets()
        self._widgets.clear()
        for roi in self._roi_ctrl.rois.values():
            self._on_roi_added(roi)
        self.ui.ROIs_filename_edit.setText(os.path.basename(path))
        self._roi_editor.reset_zoom()
        # Force repaint of the BGR canvas from loaded context
        canvas = self._base_canvas()
        if canvas is not None:
            self._show_canvas(canvas)

    @Slot(object)
    def _on_roi_params_changed(self, roi):
        if self._active_preview == "ocr" and self._active_preview_name == roi.name:
            self._show_ocr_preview(roi.name)
        elif self._active_preview == "contour" and self._active_preview_name == roi.name:
            self._show_contour_preview(roi.name)

    def _clear_roi_widgets(self):
        for w in self._widgets.values():
            w.setParent(None)
            w.deleteLater()
        self._widgets.clear()

    # ==================================================================
    # Widget <-> controller bridge
    # ==================================================================
    @Slot(str, dict)
    def _on_widget_geometry_changed(self, name: str, kw: dict):
        self._roi_ctrl.update_geometry(name, **kw)

    @Slot(str, str)
    def _on_widget_name_changed(self, old: str, new: str):
        if not self._roi_ctrl.rename(old, new):
            # revert field text
            w = self._widgets.get(old)
            roi = self._roi_ctrl.rois.get(old)
            if w is not None and roi is not None:
                w.set_roi(roi)

    @Slot(str, dict)
    def _on_geometry_dragged(self, name: str, kw: dict):
        # Model first, then sync the widget fields (no emit)
        self._roi_ctrl.update_geometry(name, **kw)
        w = self._widgets.get(name)
        if w is not None:
            w.apply_geometry(**kw)

    @Slot(str, dict)
    def _on_validation_changed(self, name: str, kw: dict):
        self._roi_ctrl.update_validation(
            name,
            ocr_allowlist=kw.get("allowlist"),
            ocr_bin_threshold=kw.get("ocr_bt", ...),
            cont_bin_threshold=kw.get("cont_bt", ...),
        )

    # ==================================================================
    # Parameter previews (OCR / contours)
    # ==================================================================
    @Slot(str, bool)
    def _on_ocr_toggled(self, name: str, on: bool):
        w = self._widgets.get(name)
        if on:
            # Сбрасываем контур только внутри ЭТОГО же ROI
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
        w = self._widgets.get(name)
        if on:
            # Сбрасываем OCR только внутри ЭТОГО же ROI
            if w is not None and w.ui.select_OCR_params_btn.isChecked():
                w.ui.select_OCR_params_btn.setChecked(False)
            self._active_preview = "contour"
            self._active_preview_name = name
            self._show_contour_preview(name)
        else:
            if self._active_preview == "contour" and self._active_preview_name == name:
                self._fallback_or_deactivate_preview()

    def _fallback_or_deactivate_preview(self):
        """Если закрыли активное превью, переключаемся на другой ROI с открытой панелью или выключаем превью."""
        for other_name, w in self._widgets.items():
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
            
    def _show_ocr_preview(self, name: str):
        roi = self._roi_ctrl.rois.get(name)
        ctx = self._app_ctx.ref_context
        if roi is None or ctx is None:
            return
        patch = roi.extract(ctx.bgr_img, ctx.center, delta_angle=0.0)
        if patch is None or patch.size == 0:
            self._log.err(f"OCR preview: cannot extract '{name}'")
            return
        thr = (
            roi.ocr_bin_threshold
            if roi.ocr_bin_threshold is not None
            else ctx.ref_low_threshold
        )
        allow = roi.OCR_allowlist or ""
        try:
            text, prep = getTextFromImg(
                patch,
                ocr_bin_threshold=thr,
                allowlist=allow,
                debug=True,
            )
        except pytesseract.TesseractNotFoundError:
            raise
        except Exception as e:
            text = f"<OCR error: {e}>"
            prep = ip.OCR_imgPreprocess(patch, thr)
        vis = ip._render_ocr_preview(prep, text)
        self._preview.set_frame(vis)

    def _show_contour_preview(self, name: str):
        roi = self._roi_ctrl.rois.get(name)
        ctx = self._app_ctx.ref_context
        if roi is None or ctx is None:
            return
        patch = roi.extract(ctx.bgr_img, ctx.center, delta_angle=0.0)
        if patch is None or patch.size == 0:
            self._log.err(f"Contour preview: cannot extract '{name}'")
            return
        thr = roi.cont_bin_threshold if roi.cont_bin_threshold is not None \
            else ctx.ref_low_threshold
        min_len = roi.min_ext_cont_len if roi.min_ext_cont_len is not None \
            else c.MIN_EXT_CONTOUR_LENGTH
        contours, bin_img = ip.extract_contours_from_bgr(patch, thr, min_len)
        main_cnt = ip.pick_main_contour(contours, patch.shape[1], patch.shape[0])

        # Сохраняем найденный главный контур в модель SingleROI
        roi.main_contour = main_cnt

        vis = ip._render_roi_contours(bin_img, contours, main_cnt, name, thr, min_len)
        self._preview.set_frame(vis)

    # ==================================================================
    # Close
    # ==================================================================
    def closeEvent(self, event):
        self._camera.stop()
        super().closeEvent(event)