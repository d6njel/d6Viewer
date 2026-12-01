import os
import sys
import tempfile
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QImageReader
from PIL import Image

from d6viewer.loader import ImageLoader, decode
from make_samples import make_all

app = QCoreApplication.instance() or QCoreApplication([])
QImageReader.setAllocationLimit(1024)


def wait_for(loader, path, timeout=20):
    got = []
    loader.loaded.connect(lambda p, r: got.append((p, r)))
    loader.request(path)
    end = time.time() + timeout
    while not got and time.time() < end:
        app.processEvents()
        time.sleep(0.005)
    return got[0][1] if got else None


class LoaderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.files = make_all(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_valid(self):
        r = decode(self.files["a.png"])
        self.assertIsNone(r.error)
        self.assertEqual((r.image.width(), r.image.height()), (32, 16))

    def test_exif_autorotate(self):
        r = decode(self.files["c.jpg"])      # Orientation 6 -> 90 Grad gedreht
        self.assertEqual((r.image.width(), r.image.height()), (16, 32))

    def test_broken(self):
        d = self.tmp.name
        with open(self.files["c.jpg"], "rb") as f:
            data = f.read()
        p1 = os.path.join(d, "abgeschnitten.jpg")
        with open(p1, "wb") as f:
            f.write(data[:len(data) // 3])
        p2 = os.path.join(d, "zufall.png")
        with open(p2, "wb") as f:
            f.write(os.urandom(500))
        p3 = os.path.join(d, "leer.png")
        open(p3, "wb").close()
        for p in (p2, p3):
            self.assertIsNotNone(decode(p).error, p)
        r = decode(p1)   # abgeschnitten: Fehler oder Teilbild, aber kein Absturz
        self.assertTrue(r.error is not None or r.image is not None)

    def test_missing(self):
        self.assertIsNotNone(decode("/nicht/da.png").error)

    def test_animated(self):
        r = decode(self.files["anim.gif"])
        self.assertTrue(r.animated)

    def test_huge(self):
        p = os.path.join(self.tmp.name, "riesig.png")
        Image.new("L", (30000, 30000), 128).save(p, optimize=False, compress_level=9)
        r = decode(p)
        self.assertIsNone(r.error, r.error)
        self.assertTrue(r.scaled_down)
        self.assertLessEqual(max(r.image.width(), r.image.height()), 8192)

    def test_cache_and_invalidate(self):
        loader = ImageLoader()
        p = self.files["a.png"]
        r1 = wait_for(loader, p)
        self.assertIsNone(r1.error)
        r2 = wait_for(loader, p)
        self.assertIs(r1, r2)                 # Cache-Treffer: dasselbe Objekt
        time.sleep(0.01)
        os.utime(p, (time.time() + 5, time.time() + 5))   # mtime ändern
        r3 = wait_for(loader, p)
        self.assertIsNot(r1, r3)
        loader.invalidate(p)
        r4 = wait_for(loader, p)
        self.assertIsNot(r3, r4)


if __name__ == "__main__":
    unittest.main()
