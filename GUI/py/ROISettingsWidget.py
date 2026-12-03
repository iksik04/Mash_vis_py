from PySide6.QtCore import Signal, Slot
from PySide6.QtWidgets import QWidget

from ..ROI_settings_widget import Ui_ROI_settings_widget
from frontend.widgets.linked_int_field import LinkedIntField, LinkedIntFieldRegistry
from backend import constants as c


class ROISettingsWidget(QWidget):
    """Editable settings panel for a single SingleROI."""

    selected                = Signal(str)
    geometry_changed        = Signal(str, dict)
    name_changed            = Signal(str, str)
    ocr_params_toggled      = Signal(str, bool)
    contour_params_toggled  = Signal(str, bool)
    validation_changed      = Signal(str, dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ui = Ui_ROI_settings_widget()
        self.ui.setupUi(self)

        self._name: str | None = None
        self._loading = False

        # Hide optional panels (visible=false was not set in .ui)
        self.ui.ocr_params_panel.setVisible(False)
        self.ui.contour_params_panel.setVisible(False)

        # Widget background for selection highlight
        self.setAutoFillBackground(True)

        # Geometry: editingFinished (Enter / focus lost)
        for w in (self.ui.ROI_offset_x_edit, self.ui.ROI_offset_y_edit,
                  self.ui.ROI_width_edit, self.ui.ROI_heigth_edit,
                  self.ui.ROI_angle_edit):
            w.editingFinished.connect(self._on_geometry_edited)

        self.ui.roi_name_edit.editingFinished.connect(self._on_name_edited)

        # Toggle buttons
        self.ui.select_OCR_params_btn.toggled.connect(self._on_ocr_toggled)
        self.ui.select_contour_params_btn.toggled.connect(self._on_contour_toggled)

        # Validation fields (slider + edit synced & clamped in)
        self._fields = LinkedIntFieldRegistry(self)
        self._fields.add("OCR_bin_threshold", LinkedIntField(
            self.ui.ROI_OCR_bin_thereshold_slider,
            self.ui.ROI_OCR_bin_thereshold_edit,
            c.BT_MIN, c.BT_MAX, c.ROI_OCR_BIN_THRESHOLD, parent=self,
        ))
        self._fields.add("contours_bin_threshold", LinkedIntField(
            self.ui.ROI_contours_bin_thereshold_slider,
            self.ui.ROI_contours_bin_thereshold_edit,
            c.BT_MIN, c.BT_MAX, c.ROI_CONTOURS_BIN_THRESHOLD, parent=self,
        ))

        self._fields.field("OCR_bin_threshold").value_changed.connect(self._on_validation_edited)
        self._fields.field("contours_bin_threshold").value_changed.connect(self._on_validation_edited)
        self.ui.ROI_validation_string_edit.editingFinished.connect(self._on_validation_edited)

    # ------------------------------------------------------------------
    # Selection
    # ------------------------------------------------------------------
    def mousePressEvent(self, e):
        if self._name is not None:
            self.selected.emit(self._name)
        super().mousePressEvent(e)

    def set_selected(self, on: bool) -> None:
        self.setStyleSheet(
            "ROISettingsWidget { background-color: #1565C0; }" if on else ""
        )

    # ------------------------------------------------------------------
    # Model -> widget
    # ------------------------------------------------------------------
    def set_roi(self, roi) -> None:
        """Fill all fields from SingleROI without emitting."""
        self._loading = True
        try:
            self._name = roi.name
            self.ui.roi_name_edit.setText(roi.name)
            self.ui.ROI_offset_x_edit.setText(f"{roi.offset[0]:.1f}")
            self.ui.ROI_offset_y_edit.setText(f"{roi.offset[1]:.1f}")
            self.ui.ROI_width_edit.setText(f"{roi.width:.1f}")
            self.ui.ROI_heigth_edit.setText(f"{roi.height:.1f}")
            self.ui.ROI_angle_edit.setText(f"{roi.rotation_angle:.1f}")
            self.ui.ROI_validation_string_edit.setText(roi.OCR_allowlist or "")

            ocr_bt = (
                roi.ocr_bin_threshold
                if roi.ocr_bin_threshold is not None
                else c.ROI_OCR_BIN_THRESHOLD
            )
            cont_bt = (
                roi.cont_bin_threshold
                if roi.cont_bin_threshold is not None
                else c.ROI_CONTOURS_BIN_THRESHOLD
            )
            self._fields.field("OCR_bin_threshold").set_value(ocr_bt, emit=False)
            self._fields.field("contours_bin_threshold").set_value(cont_bt, emit=False)
        finally:
            self._loading = False

    def apply_geometry(self, *, offset=None, width=None, height=None,
                       rotation_angle=None) -> None:
        """Update geometry fields from overlay drag (no emit, no model touch)."""
        self._loading = True
        try:
            if offset is not None:
                self.ui.ROI_offset_x_edit.setText(f"{offset[0]:.1f}")
                self.ui.ROI_offset_y_edit.setText(f"{offset[1]:.1f}")
            if width is not None:
                self.ui.ROI_width_edit.setText(f"{width:.1f}")
            if height is not None:
                self.ui.ROI_heigth_edit.setText(f"{height:.1f}")
            if rotation_angle is not None:
                self.ui.ROI_angle_edit.setText(f"{rotation_angle:.1f}")
        finally:
            self._loading = False

    def name(self) -> str | None:
        return self._name

    # ------------------------------------------------------------------
    # Handlers
    # ------------------------------------------------------------------
    def _on_geometry_edited(self) -> None:
        if self._loading or self._name is None:
            return
        try:
            ox = float(self.ui.ROI_offset_x_edit.text())
            oy = float(self.ui.ROI_offset_y_edit.text())
            w  = float(self.ui.ROI_width_edit.text())
            h  = float(self.ui.ROI_heigth_edit.text())
            a  = float(self.ui.ROI_angle_edit.text())
        except ValueError:
            return
        self.geometry_changed.emit(self._name, {
            "offset": (ox, oy),
            "width": w,
            "height": h,
            "rotation_angle": a,
        })

    def _on_name_edited(self) -> None:
        if self._loading or self._name is None:
            return
        new = self.ui.roi_name_edit.text().strip()
        if not new or new == self._name:
            return
        self.name_changed.emit(self._name, new)

    def _on_ocr_toggled(self, on: bool) -> None:
        self.ui.ocr_params_panel.setVisible(on)
        if self._name is not None:
            self.ocr_params_toggled.emit(self._name, on)

    def _on_contour_toggled(self, on: bool) -> None:
        self.ui.contour_params_panel.setVisible(on)
        if self._name is not None:
            self.contour_params_toggled.emit(self._name, on)

    @Slot()
    def _on_validation_edited(self) -> None:
        if self._loading or self._name is None:
            return
        self.validation_changed.emit(self._name, {
            "allowlist": self.ui.ROI_validation_string_edit.text(),
            "ocr_bt": self._fields.value("OCR_bin_threshold"),
            "cont_bt": self._fields.value("contours_bin_threshold"),
        })

    def validation_mode(self) -> str | None:
        """Возвращает 'ocr', 'contour' или None в зависимости от активной панели."""
        if (
            self.ui.select_OCR_params_btn.isChecked()
            and self.ui.ocr_params_panel.isVisible()
        ):
            return "ocr"
        if self.ui.select_contour_params_btn.isChecked():
            return "contour"
        return None