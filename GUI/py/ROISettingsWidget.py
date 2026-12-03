from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget

from ..ROI_settings_widget import Ui_ROI_settings_widget


class ROISettingsWidget(QWidget):
    """Editable settings panel for a single SingleROI.

    Signals
    -------
    selected(name)
        Emitted when the user clicks anywhere on the widget.
    geometry_changed(name, dict)
        dict keys: offset (tuple), width, height, rotation_angle.
        Emitted on editingFinished of any geometry field.
    name_changed(old, new)
        Emitted on editingFinished of `roi_name_edit` when text differs.
    ocr_params_toggled(name, on)
        OCR toggle button state changed.
    contour_params_toggled(name, on)
        Contours toggle button state changed.
    validation_changed(name, dict)
        dict keys: allowlist (str), ocr_bt (int | None), cont_bt (int | None).
        Emitted on editingFinished of any validation field.
    """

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

        # Validation fields
        self.ui.ROI_validation_string_edit.editingFinished.connect(self._on_validation_edited)
        self.ui.ROI_OCR_bin_thereshold_edit.editingFinished.connect(self._on_validation_edited)
        self.ui.ROI_contours_bin_thereshold_edit.editingFinished.connect(self._on_validation_edited)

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
            self.ui.ROI_OCR_bin_thereshold_edit.setText(
                "" if roi.ocr_bin_threshold is None else str(roi.ocr_bin_threshold)
            )
            self.ui.ROI_contours_bin_thereshold_edit.setText(
                "" if roi.cont_bin_threshold is None else str(roi.cont_bin_threshold)
            )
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
            # Invalid float: leave the model untouched. Re-sync on next set_roi.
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

    def _on_validation_edited(self) -> None:
        if self._loading or self._name is None:
            return
        self.validation_changed.emit(self._name, {
            "allowlist": self.ui.ROI_validation_string_edit.text(),
            "ocr_bt":  _parse_int_or_none(self.ui.ROI_OCR_bin_thereshold_edit.text()),
            "cont_bt": _parse_int_or_none(self.ui.ROI_contours_bin_thereshold_edit.text()),
        })


def _parse_int_or_none(txt: str) -> int | None:
    txt = (txt or "").strip()
    if not txt:
        return None
    try:
        return int(txt)
    except ValueError:
        return None