from PySide6.QtCore import QObject, Signal


class LogController(QObject):
    """App logging

    Levels: "MES" (info), "WARN", "ERR".
    Pfefix formatting (--MES: / --WARN: / --ERR:)
    """

    log = Signal(str, str)  # (level, message)

    def mes(self, msg: str) -> None:
        self.log.emit("MES", msg)

    def warn(self, msg: str) -> None:
        self.log.emit("WARN", msg)

    def err(self, msg: str) -> None:
        self.log.emit("ERR", msg)