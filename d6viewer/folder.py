"""Ordnerliste: Bilder finden, natürlich sortieren, Ordner überwachen."""
import os
import re

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

from . import formats


def natural_key(name: str) -> tuple:
    """Natürlicher Sortierschlüssel: bild2 < bild10, Groß-/Kleinschreibung egal."""
    parts = re.split(r"(\d+)", name.casefold())
    key = []
    for i, p in enumerate(parts):
        if i % 2 == 1:
            key.append((0, int(p), ""))
        elif p:
            key.append((1, 0, p))
    return tuple(key)


def list_images(directory: str, include_hidden: bool = False,
                extra: str | None = None) -> list[str]:
    """Alle Bilddateien eines Ordners, natürlich sortiert.

    `extra`: Pfad, der auch bei unbekannter Endung aufgenommen wird (Startdatei).
    Kaputte Symlinks werden mitgenommen (zeigen später eine Fehlermeldung).
    """
    result = []
    extra_name = os.path.basename(extra) if extra else None
    try:
        with os.scandir(directory) as it:
            for e in it:
                name = e.name
                if name.startswith(".") and not include_hidden and name != extra_name:
                    continue
                if not (formats.is_image_name(name) or name == extra_name):
                    continue
                try:
                    is_file = e.is_file()      # folgt Symlinks
                except OSError:
                    is_file = False
                if is_file or e.is_symlink():
                    result.append(os.path.join(directory, name))
    except (PermissionError, FileNotFoundError, NotADirectoryError, OSError):
        return []
    result.sort(key=lambda p: natural_key(os.path.basename(p)))
    return result


class FolderModel(QObject):
    """Hält die Bilderliste des Ordners der Startdatei aktuell."""
    changed = Signal()

    def __init__(self, start_path: str, parent=None):
        super().__init__(parent)
        self._start = start_path
        self._dir = os.path.dirname(os.path.abspath(start_path))
        self._hidden = os.path.basename(start_path).startswith(".")
        self._paths: list[str] = []
        self._watcher = QFileSystemWatcher(self)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)
        self._timer.timeout.connect(self.refresh)
        self._watcher.directoryChanged.connect(lambda _p: self._timer.start())
        self.set_start(start_path)

    def set_start(self, start_path: str) -> None:
        """Neuen Startpfad (evtl. anderer Ordner) übernehmen."""
        self._start = start_path
        new_dir = os.path.dirname(os.path.abspath(start_path))
        if self._watcher.directories():
            self._watcher.removePaths(self._watcher.directories())
        self._dir = new_dir
        self._hidden = os.path.basename(start_path).startswith(".")
        if os.path.isdir(self._dir):
            self._watcher.addPath(self._dir)
        self._reload()

    def directory(self) -> str:
        return self._dir

    def _reload(self) -> bool:
        new = list_images(self._dir, self._hidden, self._start)
        if new != self._paths:
            self._paths = new
            return True
        return False

    def paths(self) -> list[str]:
        return list(self._paths)

    def index_of(self, path: str) -> int:
        try:
            return self._paths.index(path)
        except ValueError:
            return -1

    def refresh(self) -> None:
        if self._reload():
            self.changed.emit()
