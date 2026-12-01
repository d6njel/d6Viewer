"""EXIF-Orientation in JPEG-Dateien direkt (in-place) setzen - ohne Abhängigkeiten."""
import struct


def _find_orientation_offset(data: bytes) -> tuple[int, str] | None:
    """(Offset, Byte-Reihenfolge) des Orientation-Wertes oder None (kein Tag).
    Wirft ValueError bei kaputter Struktur."""
    if data[:2] != b"\xff\xd8":
        raise ValueError("kein JPEG")
    pos = 2
    n = len(data)
    while pos + 4 <= n:
        if data[pos] != 0xFF:
            raise ValueError("Marker erwartet")
        marker = data[pos + 1]
        if marker == 0xFF:           # Füllbyte
            pos += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        if marker in (0xDA, 0xD9):   # Bilddaten bzw. Ende: kein EXIF mehr
            return None
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if length < 2 or pos + 2 + length > n:
            raise ValueError("Segmentlänge ungültig")
        if marker == 0xE1 and data[pos + 4:pos + 10] == b"Exif\x00\x00":
            return _orientation_in_tiff(data, pos + 10, pos + 2 + length)
        pos += 2 + length
    return None


def _orientation_in_tiff(data: bytes, base: int, end: int) -> tuple[int, str] | None:
    if base + 8 > end:
        raise ValueError("TIFF-Header zu kurz")
    order = data[base:base + 2]
    if order == b"II":
        e = "<"
    elif order == b"MM":
        e = ">"
    else:
        raise ValueError("Byte-Reihenfolge unbekannt")
    if struct.unpack(e + "H", data[base + 2:base + 4])[0] != 42:
        raise ValueError("TIFF-Kennung falsch")
    ifd = base + struct.unpack(e + "I", data[base + 4:base + 8])[0]
    if ifd + 2 > end:
        raise ValueError("IFD0 außerhalb")
    count = struct.unpack(e + "H", data[ifd:ifd + 2])[0]
    for i in range(count):
        ent = ifd + 2 + i * 12
        if ent + 12 > end:
            raise ValueError("IFD-Eintrag außerhalb")
        tag, typ, cnt = struct.unpack(e + "HHI", data[ent:ent + 8])
        if tag == 0x0112:
            if typ != 3 or cnt != 1:
                raise ValueError("Orientation-Typ unerwartet")
            return ent + 8, e
    return None


def set_jpeg_orientation(path: str, value: int = 1) -> bool:
    """Setzt das EXIF-Tag Orientation. True = erledigt oder nichts zu tun,
    False = Struktur fehlerhaft (Datei bleibt unverändert)."""
    try:
        with open(path, "rb") as f:
            # EXIF steht immer in den ersten Segmenten; 1 MB reicht großzügig
            data = f.read(1 << 20)
        found = _find_orientation_offset(data)
        if found is None:
            return True
        off, e = found
        with open(path, "r+b") as f:
            f.seek(off)
            f.write(struct.pack(e + "H", value))
        return True
    except (ValueError, struct.error, OSError):
        return False
