"""Papierkorb: Datei (oder nur den Link) in den Papierkorb verschieben."""
import os
import shutil
import subprocess

from PySide6.QtCore import QFile


def move_to_trash(path: str) -> tuple[bool, str]:
    """Verschiebt `path` in den Papierkorb. Rückgabe: (ok, Fehlertext).

    Bei Symlinks wird nur der Link selbst entfernt, nie das Ziel.
    """
    if not os.path.lexists(path):
        return False, "Datei nicht gefunden"
    if QFile.moveToTrash(path):
        return True, ""
    gio = shutil.which("gio")
    if gio:
        try:
            r = subprocess.run([gio, "trash", "--", path], capture_output=True,
                               text=True, timeout=30)
            if r.returncode == 0:
                return True, ""
        except (OSError, subprocess.SubprocessError):
            pass
    if not os.access(os.path.dirname(path) or ".", os.W_OK):
        return False, "Keine Rechte im Ordner"
    return False, "Papierkorb nicht möglich"
