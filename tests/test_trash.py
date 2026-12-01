"""Papierkorb-Funktion (Entf): nur Temp-Dateien, Trash-Aufruf ist gemockt."""
import os
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QMessageBox

from d6viewer import trash
from d6viewer.settings import Settings
from d6viewer.window import ViewerWindow
from make_samples import make_all

app = QApplication.instance()
if app is None:
    app = QApplication([])
elif not isinstance(app, QApplication):
    # Andere Tests haben schon eine QCoreApplication angelegt -> dieser Test läuft dann
    # separat (siehe TrashSubprocessTest unten).
    app = None


@unittest.skipIf(app is None, "läuft separat im eigenen Prozess")
class TrashTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = self.tmp.name
        self.dir = os.path.join(d, "bilder")
        files = make_all(self.dir)
        self.files = sorted(files.values())
        self.settings = Settings(QSettings(os.path.join(d, "t.ini"), QSettings.IniFormat))
        self.win = ViewerWindow(self.settings)
        self.calls = []

        def fake(path):
            self.calls.append(path)
            os.remove(path)              # simuliert Verschieben
            return True, ""
        self.win._trash_func = fake

    def tearDown(self):
        self.win._confirm_leave = lambda: True
        self.win.close()
        self.tmp.cleanup()

    def _ask(self, button_text, check):
        """Ersetzt box.exec: wählt Button und Kästchen."""
        def fake_exec(box):
            for b in box.buttons():
                if b.text() == button_text:
                    box._chosen = b
            if check:
                box.checkBox().setChecked(True)
            return 0
        return mock.patch.multiple(QMessageBox, exec=fake_exec,
                                   clickedButton=lambda box: box._chosen)

    def test_cancel_remembers_nothing(self):
        self.win.open_path(self.files[0])
        with self._ask("Abbrechen", True):
            self.win.delete_current()
        self.assertEqual(self.calls, [])
        self.assertTrue(self.settings.trash_confirm())

    def test_trash_without_checkbox_asks_again(self):
        self.win.open_path(self.files[0])
        with self._ask("Papierkorb", False):
            self.win.delete_current()
        self.assertEqual(self.calls, [self.files[0]])
        self.assertTrue(self.settings.trash_confirm())

    def test_remember_then_no_dialog_and_jump_next(self):
        n = len(self.files)
        self.win.open_path(self.files[0])
        with self._ask("Papierkorb", True):
            self.win.delete_current()
        self.assertFalse(self.settings.trash_confirm())
        self.assertEqual(self.win.current_path(), self.files[1])
        self.assertEqual(len(self.win.model.paths()), n - 1)
        self.assertTrue(self.win.count_label.text().startswith("1 / "))
        # zweites Mal ohne Dialog
        with mock.patch.object(QMessageBox, "exec", side_effect=AssertionError):
            self.win.delete_current()
        self.assertEqual(len(self.calls), 2)

    def test_last_goes_to_previous_and_all_gone(self):
        self.settings.set_trash_confirm(False)
        self.win.open_path(self.files[-1])
        self.win.delete_current()
        self.assertEqual(self.win.current_path(), self.files[-2])
        while self.win.current_path():
            self.win.delete_current()
        self.assertEqual(self.win.model.paths(), [])
        self.assertEqual(self.win.count_label.text(), "")

    def test_rotation_discarded_without_question(self):
        self.settings.set_trash_confirm(False)
        self.win.open_path(self.files[0])
        self.win._showing_image = True
        self.win.canvas.rotate_by(1)
        with mock.patch.object(QMessageBox, "exec", side_effect=AssertionError):
            self.win.delete_current()
        self.assertEqual(self.win.canvas.rotation(), 0)
        self.assertEqual(self.win.current_path(), self.files[1])

    def test_error_keeps_image_and_state(self):
        self.settings.set_trash_confirm(False)
        self.win.open_path(self.files[0])
        self.win._trash_func = lambda p: (False, "Keine Rechte")
        self.win.delete_current()
        self.assertEqual(self.win.current_path(), self.files[0])
        self.assertTrue(os.path.exists(self.files[0]))

    def test_reset(self):
        self.settings.set_trash_confirm(False)
        self.settings.reset_trash_confirm()
        self.assertTrue(self.settings.trash_confirm())

    def test_symlink_only_link_removed(self):
        target = self.files[0]
        link = os.path.join(self.tmp.name, "link.png")
        os.symlink(target, link)
        with mock.patch("d6viewer.trash.QFile.moveToTrash",
                        side_effect=lambda p: os.unlink(p) or True) as m:
            ok, _ = trash.move_to_trash(link)
        self.assertTrue(ok)
        self.assertTrue(os.path.exists(target))
        self.assertFalse(os.path.lexists(link))

    def test_missing_file(self):
        ok, why = trash.move_to_trash(os.path.join(self.tmp.name, "nix.png"))
        self.assertFalse(ok)


class TrashSubprocessTest(unittest.TestCase):
    """Führt TrashTest im eigenen Prozess aus, falls hier nur QCoreApplication läuft."""

    @unittest.skipIf(app is not None, "TrashTest läuft schon direkt")
    def test_in_subprocess(self):
        import subprocess
        r = subprocess.run([sys.executable, "-m", "unittest", "test_trash.TrashTest"],
                           cwd=os.path.dirname(__file__), capture_output=True, text=True,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
