import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from PIL import Image

from d6viewer.exif_patch import set_jpeg_orientation
from make_samples import exif_bytes, test_pattern


class ExifPatchTest(unittest.TestCase):
    def _make(self, d, name, exif):
        p = os.path.join(d, name)
        if exif is None:
            test_pattern().save(p, "JPEG")
        else:
            test_pattern().save(p, "JPEG", exif=exif)
        return p

    def test_endianness(self):
        with tempfile.TemporaryDirectory() as d:
            for be in (False, True):
                p = self._make(d, f"e{be}.jpg", exif_bytes(6, be))
                self.assertEqual(Image.open(p).getexif().get(0x0112), 6)
                self.assertTrue(set_jpeg_orientation(p, 1))
                self.assertEqual(Image.open(p).getexif().get(0x0112), 1)

    def test_no_exif(self):
        with tempfile.TemporaryDirectory() as d:
            p = self._make(d, "n.jpg", None)
            before = open(p, "rb").read()
            self.assertTrue(set_jpeg_orientation(p, 1))
            self.assertEqual(open(p, "rb").read(), before)

    def test_broken_app1(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "k.jpg")
            data = b"\xff\xd8\xff\xe1\x00\x20Exif\x00\x00II*\x00\xff\xff\xff\xff" + b"\x00" * 10
            open(p, "wb").write(data)
            self.assertFalse(set_jpeg_orientation(p, 1))
            self.assertEqual(open(p, "rb").read(), data)

    def test_not_jpeg(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.jpg")
            open(p, "wb").write(b"hallo")
            self.assertFalse(set_jpeg_orientation(p, 1))


if __name__ == "__main__":
    unittest.main()
