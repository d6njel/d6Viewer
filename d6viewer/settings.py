"""Kleiner Wrapper um QSettings (Fenstergröße, Dreh-Speichermodus, Papierkorb-Rückfrage)."""
from PySide6.QtCore import QByteArray, QSettings

SAVE_MODES = ("ask", "always", "never")


class Settings:
    def __init__(self, qsettings: QSettings | None = None):
        self._s = qsettings or QSettings("d6", "d6Viewer")

    def save_mode(self) -> str:
        v = self._s.value("rotation/save_mode", "ask")
        return v if v in SAVE_MODES else "ask"

    def set_save_mode(self, mode: str) -> None:
        if mode in SAVE_MODES:
            self._s.setValue("rotation/save_mode", mode)

    def trash_confirm(self) -> bool:
        """True = vor dem Löschen nachfragen (Standard)."""
        v = self._s.value("trash/confirm", True)
        return v not in (False, "false", "0", 0)

    def set_trash_confirm(self, confirm: bool) -> None:
        self._s.setValue("trash/confirm", bool(confirm))

    def reset_trash_confirm(self) -> None:
        self._s.remove("trash/confirm")

    def geometry(self) -> QByteArray | None:
        v = self._s.value("window/geometry")
        return v if isinstance(v, QByteArray) and not v.isEmpty() else None

    def set_geometry(self, data: QByteArray) -> None:
        self._s.setValue("window/geometry", data)
