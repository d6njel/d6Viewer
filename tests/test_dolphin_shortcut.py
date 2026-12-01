import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
TOOL = os.path.join(ROOT, "tools", "dolphin_shortcut.py")
REAL = os.path.expanduser("~/.local/share/kxmlgui5/dolphin/dolphinui.rc")
SAMPLE = '''<!DOCTYPE gui>
<gui name="dolphin" version="49">
 <ActionProperties scheme="Default">
  <Action name="go_back" priority="0"/>
  <Action name="other" shortcut="Shift+Space"/>
 </ActionProperties>
</gui>
'''


def run(rc, *a):
    return subprocess.run([sys.executable, TOOL, *a, "--rc", rc, "--ignore-running"],
                          capture_output=True, text=True)


class DolphinShortcutTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.rc = os.path.join(self.tmp.name, "dolphinui.rc")
        open(self.rc, "w").write(SAMPLE)

    def tearDown(self):
        self.tmp.cleanup()

    def test_set_remove(self):
        self.assertEqual(run(self.rc, "set", "Space").returncode, 0)
        txt = open(self.rc).read()
        self.assertIn('<!DOCTYPE gui>', txt)
        self.assertIn('name="servicemenu_d6viewerQuickview" shortcut="Space"', txt)
        self.assertTrue(os.path.exists(self.rc + ".d6viewer-backup"))
        self.assertEqual(run(self.rc, "remove").returncode, 0)
        self.assertNotIn("servicemenu_", open(self.rc).read())
        self.assertEqual(open(self.rc).read(), SAMPLE)

    def test_conflict(self):
        r = run(self.rc, "set", "Shift+Space")
        self.assertEqual(r.returncode, 4)
        self.assertEqual(open(self.rc).read(), SAMPLE)

    def test_missing_file(self):
        self.assertEqual(run(os.path.join(self.tmp.name, "nix.rc"), "show").returncode, 3)

    @unittest.skipUnless(os.path.exists(REAL), "keine echte dolphinui.rc")
    def test_real_file_roundtrip_copy(self):
        # Kopie der echten Datei: set + remove darf nichts anderes verändern
        copy = os.path.join(self.tmp.name, "real.rc")
        shutil.copy(REAL, copy)
        orig = open(copy).read()
        self.assertEqual(run(copy, "set", "Space").returncode, 0)
        self.assertEqual(run(copy, "remove").returncode, 0)
        self.assertEqual(open(copy).read(), orig)


if __name__ == "__main__":
    unittest.main()
