"""Bildformate: Endungen, MIME-Typen, Hilfsfunktionen."""
import os

# Pflichtformate (Qt liest sie immer)
BASE_EXTS = (".png", ".jpg", ".jpeg", ".jpe", ".jfif", ".webp", ".bmp", ".gif")
# Zusatzformate: nur, wenn ein Qt-Plugin vorhanden ist
EXTRA_EXTS = (".tif", ".tiff", ".avif", ".heic", ".heif", ".jxl", ".ico", ".tga", ".qoi")

MIME_TYPES = ("image/png;image/jpeg;image/webp;image/bmp;image/gif;image/tiff;"
              "image/avif;image/heif;image/jxl;image/x-tga;image/vnd.microsoft.icon;")

_cache: frozenset | None = None


def supported_exts() -> frozenset:
    """Alle Endungen, die der Ordnerfilter akzeptiert (zur Laufzeit ermittelt)."""
    global _cache
    if _cache is None:
        exts = set(BASE_EXTS)
        try:
            from PySide6.QtGui import QImageReader
            plugins = {bytes(b).decode().lower() for b in QImageReader.supportedImageFormats()}
            alias = {"tif": "tiff", "heic": "heif"}
            for e in EXTRA_EXTS:
                name = e[1:]
                if name in plugins or alias.get(name) in plugins:
                    exts.add(e)
        except Exception:
            exts.update((".tif", ".tiff"))
        _cache = frozenset(exts)
    return _cache


def is_image_name(name: str) -> bool:
    return os.path.splitext(name)[1].lower() in supported_exts()


def is_jpeg(path: str) -> bool:
    """Erkennt JPEG an den Magic Bytes FF D8 FF."""
    try:
        with open(path, "rb") as f:
            return f.read(3) == b"\xff\xd8\xff"
    except OSError:
        return False
