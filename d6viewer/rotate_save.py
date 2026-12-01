"""Dauerhaftes Speichern einer Drehung (jpegtran / Pillow), atomar und ohne Datenverlust bei Fehlern."""
import os
import shutil
import stat
import subprocess
import tempfile
from dataclasses import dataclass

from PIL import Image, JpegImagePlugin

from . import exif_patch, formats
from .orientation import combined_op, jpegtran_args, pil_transpose

ORIENTATION_TAG = 0x0112
SAVEABLE_FORMATS = {"JPEG", "PNG", "BMP", "TIFF", "WEBP", "GIF"}


class SaveError(Exception):
    """Fehler mit deutscher, nutzerfreundlicher Meldung."""


@dataclass
class SaveResult:
    lossless: bool
    method: str       # "jpegtran", "pillow-reencode", "pillow-lossless", "none"


def _has_jpegtran() -> bool:
    return shutil.which("jpegtran") is not None


def can_save(path: str, animated: bool, scaled_down: bool = False) -> tuple[bool, str]:
    """(ok, deutscher Grund) - ob die Drehung dieser Datei gespeichert werden kann."""
    if animated:
        return False, "Animierte Bilder können nicht gedreht gespeichert werden"
    target = os.path.realpath(path)
    if not os.path.isfile(target):
        return False, "Datei nicht gefunden"
    if not os.access(target, os.W_OK) or not os.access(os.path.dirname(target), os.W_OK):
        return False, "Die Datei ist schreibgeschützt"
    try:
        with Image.open(target) as im:
            fmt = im.format
            frames = getattr(im, "n_frames", 1)
    except Exception:
        return False, "Dieses Format kann nicht gedreht gespeichert werden"
    if fmt not in SAVEABLE_FORMATS:
        return False, "Dieses Format kann nicht gedreht gespeichert werden"
    if frames > 1:
        return False, "Animierte Bilder können nicht gedreht gespeichert werden"
    if scaled_down and not (fmt == "JPEG" and _has_jpegtran()):
        return False, "Das Bild ist zu groß zum Speichern der Drehung"
    return True, ""


def _webp_is_lossless(path: str) -> bool:
    """Prüft die RIFF-Chunks: VP8L = verlustfrei."""
    try:
        with open(path, "rb") as f:
            data = f.read(1 << 16)
        if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
            return False
        pos = 12
        while pos + 8 <= len(data):
            tag = data[pos:pos + 4]
            size = int.from_bytes(data[pos + 4:pos + 8], "little")
            if tag == b"VP8L":
                return True
            if tag == b"VP8 ":
                return False
            pos += 8 + size + (size & 1)
    except OSError:
        pass
    return False


def _exif_with_orientation_1(im: Image.Image):
    ex = im.getexif()
    if ORIENTATION_TAG in ex:
        ex[ORIENTATION_TAG] = 1
    return ex


def _save_pillow(target: str, tmp: str, k: int) -> SaveResult:
    with Image.open(target) as im:
        fmt = im.format
        orient = im.getexif().get(ORIENTATION_TAG, 1)
        op = combined_op(orient if isinstance(orient, int) else 1, k)
        im.load()
        t = pil_transpose(op)
        out = im.transpose(t) if t is not None else im.copy()
        icc = im.info.get("icc_profile")
        kw: dict = {}
        lossless = True
        method = "pillow-lossless"
        if fmt == "JPEG":
            kw["quality"] = 95
            sub = JpegImagePlugin.get_sampling(im)
            if sub is not None and sub >= 0:
                kw["subsampling"] = sub
            ex = _exif_with_orientation_1(im)
            if len(ex):
                kw["exif"] = ex.tobytes()
            if icc:
                kw["icc_profile"] = icc
            lossless, method = False, "pillow-reencode"
        elif fmt == "PNG":
            from PIL.PngImagePlugin import PngInfo
            info = PngInfo()
            for key, val in getattr(im, "text", {}).items():
                info.add_text(key, str(val))
            kw["pnginfo"] = info
            ex = _exif_with_orientation_1(im)
            if len(ex):
                kw["exif"] = ex.tobytes()
            if icc:
                kw["icc_profile"] = icc
        elif fmt == "WEBP":
            if _webp_is_lossless(target):
                kw["lossless"] = True
            else:
                kw["quality"] = 95
                lossless, method = False, "pillow-reencode"
            ex = _exif_with_orientation_1(im)
            if len(ex):
                kw["exif"] = ex.tobytes()
            if icc:
                kw["icc_profile"] = icc
        elif fmt == "TIFF":
            if icc:
                kw["icc_profile"] = icc
            if im.info.get("compression"):
                kw["compression"] = im.info["compression"]
        elif fmt == "GIF":
            for key in ("transparency", "background"):
                if key in im.info:
                    kw[key] = im.info[key]
        out.save(tmp, format=fmt, **kw)
    return SaveResult(lossless, method)


def _save_jpegtran(target: str, tmp: str, k: int) -> SaveResult | None:
    """Verlustfrei per jpegtran; None, wenn nicht möglich (dann Pillow-Weg)."""
    if not _has_jpegtran():
        return None
    with Image.open(target) as im:
        orient = im.getexif().get(ORIENTATION_TAG, 1)
    op = combined_op(orient if isinstance(orient, int) else 1, k)
    cmd = ["jpegtran", "-copy", "all", "-perfect", *jpegtran_args(op), "-outfile", tmp, target]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0 or not os.path.getsize(tmp):
        return None
    if not exif_patch.set_jpeg_orientation(tmp, 1):
        return None
    return SaveResult(True, "jpegtran")


def save_rotation(path: str, quarter_turns_cw: int) -> SaveResult:
    """Speichert die Drehung dauerhaft. Das Original bleibt bei Fehlern unangetastet."""
    k = quarter_turns_cw % 4
    target = os.path.realpath(path)
    ok, reason = can_save(path, animated=False)
    if not ok:
        raise SaveError(reason)
    if k == 0:
        return SaveResult(True, "none")
    directory = os.path.dirname(target)
    mode = stat.S_IMODE(os.stat(target).st_mode)
    fd, tmp = tempfile.mkstemp(prefix=".d6viewer-", dir=directory)
    os.close(fd)
    try:
        res = None
        if formats.is_jpeg(target):
            res = _save_jpegtran(target, tmp, k)
        if res is None:
            if os.path.exists(tmp):
                open(tmp, "wb").close()
            res = _save_pillow(target, tmp, k)
        os.chmod(tmp, mode)
        os.replace(tmp, target)
        return res
    except SaveError:
        raise
    except Exception as exc:
        raise SaveError(f"Speichern fehlgeschlagen: {exc}") from exc
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass
