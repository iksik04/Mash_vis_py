from PySide6.QtWidgets import QPlainTextEdit


_PREFIX = {
    "MES": "--MES: ",
    "WARN": "--WARN: ",
    "ERR": "--ERR: ",
}


class LogPanel:
    """QPlainTextEdit layout: format level and construct str.
    """

    def __init__(self, edit: QPlainTextEdit):
        self._edit = edit

    def append(self, level: str, msg: str) -> None:
        prefix = _PREFIX.get(level, f"--{level}: ")
        self._edit.appendPlainText(f"{prefix}{msg}")

    def mes(self, msg: str) -> None:
        self.append("MES", msg)

    def warn(self, msg: str) -> None:
        self.append("WARN", msg)

    def err(self, msg: str) -> None:
        self.append("ERR", msg)