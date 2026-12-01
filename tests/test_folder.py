import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from d6viewer.folder import list_images, natural_key


class FolderTest(unittest.TestCase):
    def test_natural_sort(self):
        names = ["b10.png", "B2.png", "b1.png", "a.png"]
        self.assertEqual(sorted(names, key=natural_key), ["a.png", "b1.png", "B2.png", "b10.png"])

    def test_unicode_sort(self):
        names = ["äpfel.png", "😀.png", "z.png", "1ü2.png", "ß.png"]
        sorted(names, key=natural_key)  # darf nicht werfen

    def test_list_images(self):
        with tempfile.TemporaryDirectory() as d:
            for n in ("x.JPG", "y.png", "t.txt", ".hid.png"):
                open(os.path.join(d, n), "wb").close()
            os.symlink(os.path.join(d, "y.png"), os.path.join(d, "link.png"))
            os.symlink(os.path.join(d, "nix"), os.path.join(d, "kaputt.png"))
            names = [os.path.basename(p) for p in list_images(d)]
            self.assertEqual(names, ["kaputt.png", "link.png", "x.JPG", "y.png"])
            names = [os.path.basename(p) for p in list_images(d, include_hidden=True)]
            self.assertIn(".hid.png", names)

    def test_empty_and_unreadable(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(list_images(d), [])
            sub = os.path.join(d, "zu")
            os.mkdir(sub)
            open(os.path.join(sub, "a.png"), "wb").close()
            os.chmod(sub, 0)
            try:
                self.assertEqual(list_images(sub), [])
            finally:
                os.chmod(sub, 0o755)

    def test_extra_unknown_extension(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bild.xyz")
            open(p, "wb").close()
            self.assertEqual(list_images(d, extra=p), [p])


if __name__ == "__main__":
    unittest.main()
