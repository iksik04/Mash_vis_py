from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QLineEdit, QSlider


class LinkedIntField(QObject):
    """link QSlider  + QLineEdit for int param.

    - slider and edit sync in both sides;
    - param clamps in [vmin, vmax];
    """

    value_changed = Signal(int)

    def __init__(self, slider: QSlider | None, edit: QLineEdit,
                 vmin: int, vmax: int, default: int, parent=None):
        super().__init__(parent)
        if vmin > vmax:
            raise ValueError(f"--ERR: LinkedIntField vmin({vmin}) > vmax({vmax})")
        self._slider = slider
        self._edit = edit
        self._vmin = int(vmin)
        self._vmax = int(vmax)
        self._value = self._clamp(default)

        if self._slider is not None:
            self._slider.setMinimum(self._vmin)
            self._slider.setMaximum(self._vmax)
            self._slider.valueChanged.connect(self._on_slider_changed)

        self._edit.editingFinished.connect(self._on_edit_finished)

        self._sync_widgets(emit=False)

    # ------------------------------------------------------------------
    def value(self) -> int:
        return self._value

    def set_value(self, v: int, emit: bool = True) -> None:
        new = self._clamp(v)
        if new == self._value:
            self._sync_widgets(emit=False)
            return
        self._value = new
        self._sync_widgets(emit=False)
        if emit:
            self.value_changed.emit(self._value)

    # ------------------------------------------------------------------
    def _clamp(self, v) -> int:
        try:
            iv = int(v)
        except (TypeError, ValueError):
            return self._value if hasattr(self, "_value") else self._vmin
        return max(self._vmin, min(self._vmax, iv))

    def _sync_widgets(self, emit: bool) -> None:
        # slider
        if self._slider is not None:
            self._slider.blockSignals(True)
            self._slider.setValue(self._value)
            self._slider.blockSignals(False)
        # edit
        self._edit.blockSignals(True)
        self._edit.setText(str(self._value))
        self._edit.blockSignals(False)

    # ------------------------------------------------------------------
    def _on_slider_changed(self, v: int) -> None:
        v = self._clamp(v)
        if v == self._value:
            return
        self._value = v

        self._edit.blockSignals(True)
        self._edit.setText(str(v))
        self._edit.blockSignals(False)
        self.value_changed.emit(self._value)

    def _on_edit_finished(self) -> None:
        txt = self._edit.text().strip()
        try:
            v = int(txt)
        except ValueError:
            self._sync_widgets(emit=False)
            return
        v = self._clamp(v)
        if v == self._value:
            self._sync_widgets(emit=False)
            return
        self._value = v
        self._sync_widgets(emit=False)
        self.value_changed.emit(self._value)


class LinkedIntFieldRegistry(QObject):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._fields: dict[str, LinkedIntField] = {}

    def add(self, name: str, field: LinkedIntField) -> None:
        if name in self._fields:
            raise KeyError(f"--ERR: LinkedIntField '{name}' already registered")
        self._fields[name] = field

    def field(self, name: str) -> LinkedIntField:
        return self._fields[name]

    def value(self, name: str) -> int:
        return self._fields[name].value()

    def set_values(self, **kwargs: int) -> None:
        for name, v in kwargs.items():
            self._fields[name].set_value(v)