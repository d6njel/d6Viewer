"""D4-Mathematik: EXIF-Orientierung + Benutzerdrehung -> genau eine von 8 Operationen.

Koordinaten: x nach rechts, y nach unten. Jede Operation ist eine 2x2-Matrix,
die auf (x, y) wirkt. "Operation" meint die Korrektur, die man auf die
gespeicherten Pixel anwendet (wie bei EXIF-Orientation 1..8).
"""

# Matrix pro Orientierungswert (Zeilen: ((a, b), (c, d)))
_MATS = {
    1: ((1, 0), (0, 1)),
    2: ((-1, 0), (0, 1)),     # horizontal spiegeln
    3: ((-1, 0), (0, -1)),    # 180 Grad
    4: ((1, 0), (0, -1)),     # vertikal spiegeln
    5: ((0, 1), (1, 0)),      # transponieren
    6: ((0, -1), (1, 0)),     # 90 Grad im Uhrzeigersinn
    7: ((0, -1), (-1, 0)),    # transversal
    8: ((0, 1), (-1, 0)),     # 90 Grad gegen den Uhrzeigersinn
}
_BY_MAT = {m: k for k, m in _MATS.items()}
_CW90 = _MATS[6]


def _mul(a, b):
    """Matrixprodukt a*b (erst b, dann a anwenden)."""
    return (
        (a[0][0] * b[0][0] + a[0][1] * b[1][0], a[0][0] * b[0][1] + a[0][1] * b[1][1]),
        (a[1][0] * b[0][0] + a[1][1] * b[1][0], a[1][0] * b[0][1] + a[1][1] * b[1][1]),
    )


def combined_op(exif_orientation: int, quarter_turns_cw: int) -> int:
    """Gesamtoperation (1..8) aus EXIF-Wert und Viertelumdrehungen im Uhrzeigersinn."""
    if exif_orientation not in _MATS:
        exif_orientation = 1
    m = _MATS[exif_orientation]
    for _ in range(quarter_turns_cw % 4):
        m = _mul(_CW90, m)
    return _BY_MAT[m]


_JPEGTRAN = {
    1: [],
    2: ["-flip", "horizontal"],
    3: ["-rotate", "180"],
    4: ["-flip", "vertical"],
    5: ["-transpose"],
    6: ["-rotate", "90"],
    7: ["-transverse"],
    8: ["-rotate", "270"],
}


def jpegtran_args(op: int) -> list[str]:
    return list(_JPEGTRAN.get(op, []))


def pil_transpose(op: int):
    """Passendes PIL-Transpose (None bei op 1). PIL dreht ROTATE_* gegen den Uhrzeigersinn."""
    from PIL import Image
    T = Image.Transpose
    return {
        1: None,
        2: T.FLIP_LEFT_RIGHT,
        3: T.ROTATE_180,
        4: T.FLIP_TOP_BOTTOM,
        5: T.TRANSPOSE,
        6: T.ROTATE_270,
        7: T.TRANSVERSE,
        8: T.ROTATE_90,
    }.get(op)
