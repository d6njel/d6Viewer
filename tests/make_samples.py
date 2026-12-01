"""Erzeugt Testbilder (per Pillow) in einem Zielordner."""
import os
import struct

from PIL import Image


def exif_bytes(orientation: int, big_endian: bool = False) -> bytes:
    """Minimaler EXIF-Block (nur Orientation) für Pillow (`exif=`-Parameter)."""
    e = ">" if big_endian else "<"
    head = (b"MM\x00\x2a" if big_endian else b"II\x2a\x00") + struct.pack(e + "I", 8)
    ifd = struct.pack(e + "H", 1) + struct.pack(e + "HHI", 0x0112, 3, 1) + \
        struct.pack(e + "HH", orientation, 0) + struct.pack(e + "I", 0)
    return b"Exif\x00\x00" + head + ifd


def test_pattern(w: int = 6, h: int = 4) -> Image.Image:
    """Bild mit eindeutigen Pixelfarben (jede Position eine andere Farbe)."""
    im = Image.new("RGB", (w, h))
    for y in range(h):
        for x in range(w):
            im.putpixel((x, y), (x * 40 + 10, y * 60 + 10, (x + y) * 20 + 5))
    return im


def make_all(folder: str) -> dict:
    os.makedirs(folder, exist_ok=True)
    out = {}
    im = test_pattern(32, 16)
    for name in ("a.png", "b.bmp"):
        im.save(os.path.join(folder, name))
        out[name] = os.path.join(folder, name)
    p = os.path.join(folder, "c.jpg")
    im.save(p, quality=95, exif=exif_bytes(6))
    out["c.jpg"] = p
    frames = [Image.new("RGB", (8, 8), c) for c in ("red", "green", "blue")]
    p = os.path.join(folder, "anim.gif")
    frames[0].save(p, save_all=True, append_images=frames[1:], duration=100, loop=0)
    out["anim.gif"] = p
    return out


if __name__ == "__main__":
    import sys
    make_all(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "samples"))
