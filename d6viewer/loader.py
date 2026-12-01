"""Hintergrund-Dekodierung von Bildern (QThreadPool) mit LRU-Cache.

Im Thread wird ausschließlich mit QImage gearbeitet (thread-sicher), nie mit QPixmap.
"""
import os
import queue
import sys
from collections import OrderedDict
from dataclasses import dataclass

from PySide6.QtCore import QObject, QRunnable, QSize, QThreadPool, QTimer, Signal
from PySide6.QtGui import QImage, QImageReader

MAX_PIXELS = 120_000_000
MAX_EDGE = 20000
TARGET_EDGE = 8192
CACHE_ENTRIES = 5
CACHE_BYTES = 600 * 1024 * 1024


@dataclass
class LoadResult:
    image: QImage | None = None
    animated: bool = False
    scaled_down: bool = False
    error: str | None = None
    original_size: QSize | None = None


def _file_key(path: str):
    """Cache-Schlüssel: (Pfad, mtime_ns, Größe); None, wenn Datei fehlt."""
    try:
        st = os.stat(path)
        return (path, st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def decode(path: str) -> LoadResult:
    """Dekodiert ein Bild (auch im Hauptthread nutzbar, z. B. für Tests)."""
    if not os.path.exists(path):
        return LoadResult(error="Datei wurde gelöscht oder verschoben")
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    reader.setDecideFormatFromContent(True)
    size = reader.size()
    animated = reader.supportsAnimation() and reader.imageCount() != 1
    scaled = False
    if size.isValid() and not animated and (
            size.width() * size.height() > MAX_PIXELS
            or max(size.width(), size.height()) > MAX_EDGE):
        longest = max(size.width(), size.height())
        f = TARGET_EDGE / longest
        reader.setScaledSize(QSize(max(1, round(size.width() * f)),
                                   max(1, round(size.height() * f))))
        scaled = True
    img = reader.read()
    if img.isNull() and not animated:
        # Qt schafft manche Riesenbilder nicht -> Pillow als Notlösung (verkleinert)
        fb = _pillow_fallback(path)
        if fb is not None:
            return fb
    if img.isNull():
        print(f"d6viewer: Laden von {path!r} fehlgeschlagen: {reader.errorString()}",
              file=sys.stderr)
        return LoadResult(error="Bild kann nicht geöffnet werden "
                                "(beschädigt oder unbekanntes Format)")
    if animated:
        return LoadResult(image=img, animated=True, original_size=img.size())
    return LoadResult(image=img, scaled_down=scaled, original_size=size if size.isValid() else img.size())


def _pillow_fallback(path: str) -> "LoadResult | None":
    """Lädt sehr große Bilder über Pillow und verkleinert sie auf 8192 px.
    Nur, wenn der Speicherbedarf vertretbar ist (< ca. 1,5 GB); sonst None."""
    try:
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        with Image.open(path) as im:
            w, h = im.size
            if w * h * max(1, len(im.getbands())) > 1_500_000_000:
                return None
            if im.format == "JPEG":
                im.draft(None, (TARGET_EDGE, TARGET_EDGE))
            im.load()
            scaled = max(w, h) > TARGET_EDGE
            if scaled:
                f = TARGET_EDGE / max(w, h)
                im = im.resize((max(1, round(w * f)), max(1, round(h * f))), Image.BILINEAR
                               if im.mode in ("L", "RGB", "RGBA") else Image.NEAREST)
            rgba = im.convert("RGBA")
            data = rgba.tobytes("raw", "RGBA")
            q = QImage(data, rgba.width, rgba.height, rgba.width * 4,
                       QImage.Format_RGBA8888).copy()
        return LoadResult(image=q, scaled_down=scaled, original_size=QSize(w, h))
    except Exception as exc:
        print(f"d6viewer: Pillow-Notlösung fehlgeschlagen: {exc}", file=sys.stderr)
        return None


class _Task(QRunnable):
    """Dekodiert in einem Pool-Thread und legt das Ergebnis in eine thread-sichere Queue
    (kein Signal aus dem Fremdthread: das war mit PySide instabil)."""

    def __init__(self, gen: int, path: str, key, results: "queue.SimpleQueue"):
        super().__init__()
        self.gen, self.path, self.key, self.results = gen, path, key, results

    def run(self):
        try:
            res = decode(self.path)
        except Exception as exc:  # Sicherheitsnetz: Thread darf nie lautlos sterben
            print(f"d6viewer: Fehler beim Laden: {exc}", file=sys.stderr)
            res = LoadResult(error="Bild kann nicht geöffnet werden "
                                   "(beschädigt oder unbekanntes Format)")
        self.results.put((self.gen, self.path, self.key, res))


class ImageLoader(QObject):
    loaded = Signal(str, object)    # Pfad, LoadResult

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)
        self._results: "queue.SimpleQueue" = queue.SimpleQueue()
        self._outstanding = 0
        self._poll = QTimer(self)
        self._poll.setInterval(8)
        self._poll.timeout.connect(self._drain)
        self._cache: OrderedDict = OrderedDict()
        self._gen = 0
        self._current_gen = 0
        self._pending: set = set()

    # --- Cache ---
    def _cache_get(self, key):
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        return None

    def _cache_put(self, key, res: LoadResult):
        if key is None or res.error:
            return
        self._cache[key] = res
        self._cache.move_to_end(key)
        def total():
            return sum(r.image.sizeInBytes() for r in self._cache.values() if r.image)
        while len(self._cache) > CACHE_ENTRIES or (len(self._cache) > 1 and total() > CACHE_BYTES):
            self._cache.popitem(last=False)

    # --- API ---
    def request(self, path: str) -> None:
        """Bild mit hoher Priorität laden; nur das Ergebnis des letzten request wird gemeldet."""
        self._gen += 1
        self._current_gen = self._gen
        key = _file_key(path)
        hit = self._cache_get(key) if key else None
        if hit is not None:
            QTimer.singleShot(0, lambda p=path, r=hit, g=self._gen: self._emit_if_current(g, p, r))
            return
        self._submit(path, key, self._gen, 1)

    def prefetch(self, paths: list[str]) -> None:
        for p in paths:
            key = _file_key(p)
            if key is None or key in self._cache or (key, 0) in self._pending:
                continue
            self._submit(p, key, 0, 0)

    def invalidate(self, path: str | None = None) -> None:
        if path is None:
            self._cache.clear()
        else:
            for k in [k for k in self._cache if k[0] == path]:
                del self._cache[k]

    # --- intern ---
    def _submit(self, path, key, gen, prio):
        if gen == 0:
            self._pending.add((key, 0))
        self._outstanding += 1
        self._pool.start(_Task(gen, path, key, self._results), prio)
        if not self._poll.isActive():
            self._poll.start()

    def _drain(self):
        """Fertige Ergebnisse im GUI-Thread abholen."""
        while True:
            try:
                item = self._results.get_nowait()
            except queue.Empty:
                break
            self._outstanding -= 1
            self._on_done(*item)
        if self._outstanding <= 0:
            self._poll.stop()

    def _emit_if_current(self, gen, path, res):
        if gen == self._current_gen:
            self.loaded.emit(path, res)

    def _on_done(self, gen, path, key, res):
        self._pending.discard((key, 0))
        self._cache_put(key, res)
        self._emit_if_current(gen, path, res)
