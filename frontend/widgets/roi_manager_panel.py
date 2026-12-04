# frontend/widgets/roi_manager_panel.py
from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtWidgets import QWidget, QVBoxLayout, QSpacerItem

from GUI.py.ROISettingsWidget import ROISettingsWidget
from controllers.roi_controller import ROIController
from controllers.log_controller import LogController


class RoiManagerPanel(QObject):
    """Manages the dynamic list of ROISettingsWidget instances.

    Responsibilities:
      - Create / destroy widgets in response to ROIController signals.
      - Forward widget signals (geometry, name, validation) to the controller.
      - Re-emit toggle signals so the parent can drive previews.
      - Notify the parent when the currently-previewed ROI is removed/renamed.
    """

    # Re-emitted from ROISettingsWidget — MainWindow uses these for previews
    ocr_params_toggled      = Signal(str, bool)
    contour_params_toggled  = Signal(str, bool)

    # Emitted when the ROI currently being previewed is removed or renamed.
    # Payload is the *old* name, so MainWindow can compare against its
    # `_active_preview_name` and deactivate the preview if needed.
    previewed_roi_removed   = Signal(str)
    previewed_roi_renamed   = Signal(str, str)  # old, new

    def __init__(
        self,
        layout_target: QVBoxLayout,
        spacer_target: QSpacerItem,
        roi_controller: ROIController,
        log: LogController,
        parent: QObject | None = None,
    ):
        super().__init__(parent)
        self._layout = layout_target
        self._spacer = spacer_target
        self._ctrl = roi_controller
        self._log = log
        self._widgets: dict[str, ROISettingsWidget] = {}

        self._connect_controller_signals()

    # ------------------------------------------------------------------
    # Controller -> Panel
    # ------------------------------------------------------------------
    def _connect_controller_signals(self):
        self._ctrl.roi_added.connect(self._on_roi_added)
        self._ctrl.roi_removed.connect(self._on_roi_removed)
        self._ctrl.roi_renamed.connect(self._on_roi_renamed)
        self._ctrl.selection_changed.connect(self._on_selection_changed)

    @Slot(object)
    def _on_roi_added(self, roi) -> None:
        w = ROISettingsWidget()
        w.set_roi(roi)

        # Widget -> Controller
        w.selected.connect(self._ctrl.select)
        w.geometry_changed.connect(self._on_widget_geometry_changed)
        w.name_changed.connect(self._on_widget_name_changed)
        w.validation_changed.connect(self._on_widget_validation_changed)

        # Widget -> Panel -> MainWindow (for previews)
        w.ocr_params_toggled.connect(self.ocr_params_toggled)
        w.contour_params_toggled.connect(self.contour_params_toggled)

        # Insert before the trailing spacer
        idx = self._layout.indexOf(self._spacer)
        self._layout.insertWidget(idx, w)
        self._widgets[roi.name] = w
        self._log.mes(f"ROI widget added: {roi.name}")

    @Slot(str)
    def _on_roi_removed(self, name: str) -> None:
        w = self._widgets.pop(name, None)
        if w is not None:
            w.setParent(None)
            w.deleteLater()
        # MainWindow listens to previewed_roi_removed to decide whether to
        # tear down the active preview.
        self.previewed_roi_removed.emit(name)

    @Slot(str, str)
    def _on_roi_renamed(self, old: str, new: str) -> None:
        w = self._widgets.pop(old, None)
        if w is not None and new in self._ctrl.rois:
            w.set_roi(self._ctrl.rois[new])
            self._widgets[new] = w
        self.previewed_roi_renamed.emit(old, new)

    @Slot(object)
    def _on_selection_changed(self, roi) -> None:
        for name, w in self._widgets.items():
            w.set_selected(roi is not None and name == roi.name)

    # ------------------------------------------------------------------
    # Widget -> Controller bridges
    # ------------------------------------------------------------------
    @Slot(str, dict)
    def _on_widget_geometry_changed(self, name: str, kw: dict) -> None:
        self._ctrl.update_geometry(name, **kw)

    @Slot(str, str)
    def _on_widget_name_changed(self, old: str, new: str) -> None:
        if not self._ctrl.rename(old, new):
            # Revert the field text on failure
            w = self._widgets.get(old)
            roi = self._ctrl.rois.get(old)
            if w is not None and roi is not None:
                w.set_roi(roi)

    @Slot(str, dict)
    def _on_widget_validation_changed(self, name: str, kw: dict) -> None:
        self._ctrl.update_validation(
            name,
            ocr_allowlist=kw.get("allowlist"),
            ocr_bin_threshold=kw.get("ocr_bt", ...),
            cont_bin_threshold=kw.get("cont_bt", ...),
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def clear(self) -> None:
        """Remove all widgets. Called when a new MultiROI is loaded or
        RefContext is cancelled."""
        for w in self._widgets.values():
            w.setParent(None)
            w.deleteLater()
        self._widgets.clear()

    def get_validation_modes(self) -> dict[str, str | None]:
        """Snapshot of each widget's active validation mode, used during
        MultiROI save."""
        return {name: w.validation_mode() for name, w in self._widgets.items()}

    def get_widget(self, name: str) -> ROISettingsWidget | None:
        """Get the ROISettingsWidget for a given ROI name, or None."""
        return self._widgets.get(name)

    def get_all_widgets(self) -> dict[str, ROISettingsWidget]:
        """Get all ROI widgets. Used by MainWindow for preview fallback logic."""
        return self._widgets.copy()