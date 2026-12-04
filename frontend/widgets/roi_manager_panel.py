from PySide6.QtWidgets import QWidget, QVBoxLayout, QSpacerItem, QSizePolicy
from controllers.roi_controller import ROIController
from GUI.py.ROISettingsWidget import ROISettingsWidget

class RoiManagerPanel(QWidget):
    """Encapsulates all UI logic for managing the list of ROIs."""
    def __init__(
        self, 
        layout_target: QVBoxLayout, 
        spacer_target: QSpacerItem, 
        roi_controller: ROIController, 
        parent=None
    ):
        super().__init__(parent)
        self._layout = layout_target
        self._spacer = spacer_target
        self._ctrl = roi_controller
        self._widgets: dict[str, ROISettingsWidget] = {}

        self._connect_signals()

    def _connect_signals(self):
        self._ctrl.roi_added.connect(self._on_roi_added)
        self._ctrl.roi_removed.connect(self._on_roi_removed)
        self._ctrl.roi_renamed.connect(self._on_roi_renamed)
        self._ctrl.selection_changed.connect(self._on_selection_changed)

    def _on_roi_added(self, roi):
        w = ROISettingsWidget()
        w.set_roi(roi)
        # Wire widget signals back to the controller
        w.selected.connect(self._ctrl.select)
        w.geometry_changed.connect(lambda name, kw: self._ctrl.update_geometry(name, **kw))
        w.name_changed.connect(self._ctrl.rename)
        w.validation_changed.connect(lambda name, kw: self._ctrl.update_validation(name, **kw))
        
        # Toggle signals for preview (handled by MainWindow or a Preview Manager)
        # For now, we can re-emit them or let MainWindow connect to this panel's signals
        
        idx = self._layout.indexOf(self._spacer)
        self._layout.insertWidget(idx, w)
        self._widgets[roi.name] = w

    def _on_roi_removed(self, name: str):
        w = self._widgets.pop(name, None)
        if w:
            w.setParent(None)
            w.deleteLater()

    def _on_roi_renamed(self, old: str, new: str):
        w = self._widgets.pop(old, None)
        if w and new in self._ctrl.rois:
            w.set_roi(self._ctrl.rois[new])
            self._widgets[new] = w

    def _on_selection_changed(self, roi):
        for name, w in self._widgets.items():
            w.set_selected(roi is not None and name == roi.name)

    def clear(self):
        for w in self._widgets.values():
            w.setParent(None)
            w.deleteLater()
        self._widgets.clear()
        
    def get_validation_modes(self) -> dict[str, str | None]:
        return {name: w.validation_mode() for name, w in self._widgets.items()}