import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from PIL import Image, ImageChops, ImageStat

from d6viewer import rotate_save
from d6viewer.orientation import combined_op, pil_transpose
from make_samples import exif_bytes, test_pattern


def expected(path_orig_im, orient, k):
    op = combined_op(orient, k)
    t = pil_transpose(op)
    return path_orig_im.transpose(t) if t is not None else path_orig_im


def mean_diff(a, b):
    d = ImageChops.difference(a.convert("RGB"), b.convert("RGB"))
    return sum(ImageStat.Stat(d).mean) / 3


class RotateSaveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = self.tmp.name
        self.base = test_pattern(32, 16)

    def tearDown(self):
        self.tmp.cleanup()

    def _jpeg(self, name="o.jpg", orient=6):
        p = os.path.join(self.d, name)
        self.base.save(p, "JPEG", quality=100, subsampling=0, exif=exif_bytes(orient))
        return p

    def _check_jpeg(self, p, orient, k, tol):
        with Image.open(p) as im:
            self.assertEqual(im.getexif().get(0x0112, 1), 1)
            im.load()
            exp = expected(self.base, orient, k)
            self.assertEqual(im.size, exp.size)
            self.assertLess(mean_diff(im, exp), tol)

    def test_jpeg_pillow_fallback(self):
        p = self._jpeg()
        with mock.patch("shutil.which", return_value=None):
            r = rotate_save.save_rotation(p, 1)
        self.assertEqual(r.method, "pillow-reencode")
        self.assertFalse(r.lossless)
        self._check_jpeg(p, 6, 1, 6)
        self.assertEqual([f for f in os.listdir(self.d) if f.startswith(".d6viewer-")], [])

    @unittest.skipUnless(shutil.which("jpegtran"), "jpegtran nicht installiert")
    def test_jpeg_jpegtran(self):
        p = self._jpeg()
        # 32x16 ist ein Vielfaches von 8 -> perfekt (4:4:4)
        r = rotate_save.save_rotation(p, 1)
        self.assertEqual(r.method, "jpegtran")
        self._check_jpeg(p, 6, 1, 6)

    def test_png_lossless(self):
        p = os.path.join(self.d, "a.png")
        self.base.save(p)
        r = rotate_save.save_rotation(p, 1)
        self.assertTrue(r.lossless)
        with Image.open(p) as im:
            im.load()
            exp = self.base.transpose(Image.Transpose.ROTATE_270)
            self.assertIsNone(ImageChops.difference(im.convert("RGB"), exp).getbbox())

    def test_bmp_gif_webp_tiff(self):
        for ext in ("bmp", "gif", "tif", "webp"):
            p = os.path.join(self.d, f"x.{ext}")
            im0 = self.base if ext != "gif" else self.base.convert("P")
            if ext == "webp":
                im0.save(p, lossless=True)
            else:
                im0.save(p)
            rotate_save.save_rotation(p, 3)
            with Image.open(p) as im:
                im.load()
                self.assertEqual(im.size, (16, 32), ext)

    def test_symlink(self):
        sub = os.path.join(self.d, "sub")
        os.mkdir(sub)
        real = os.path.join(sub, "r.png")
        self.base.save(real)
        link = os.path.join(self.d, "l.png")
        os.symlink(real, link)
        rotate_save.save_rotation(link, 1)
        self.assertTrue(os.path.islink(link))
        with Image.open(real) as im:
            self.assertEqual(im.size, (16, 32))

    def test_readonly(self):
        p = os.path.join(self.d, "ro.png")
        self.base.save(p)
        before = open(p, "rb").read()
        os.chmod(p, 0o444)
        with self.assertRaises(rotate_save.SaveError):
            rotate_save.save_rotation(p, 1)
        self.assertEqual(open(p, "rb").read(), before)
        self.assertEqual([f for f in os.listdir(self.d) if f.startswith(".d6viewer-")], [])

    def test_can_save_animated(self):
        ok, why = rotate_save.can_save(self._jpeg(), animated=True)
        self.assertFalse(ok)
        self.assertTrue(why)


if __name__ == "__main__":
    unittest.main()
