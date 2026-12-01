import os
import sys
import tempfile
import time
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PySide6.QtCore import QCoreApplication, QTimer
from PySide6.QtNetwork import QLocalServer

app = QCoreApplication.instance() or QCoreApplication([])

from d6viewer import ipc


class IpcTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("XDG_RUNTIME_DIR")
        os.environ["XDG_RUNTIME_DIR"] = self.tmp.name

    def tearDown(self):
        if self._old is None:
            os.environ.pop("XDG_RUNTIME_DIR", None)
        else:
            os.environ["XDG_RUNTIME_DIR"] = self._old
        self.tmp.cleanup()

    def _send_while_pumping(self, *args):
        """Sender läuft als eigener Prozess (wie im echten Betrieb); der Server in diesem
        Prozess verarbeitet währenddessen seine Ereignisse."""
        import json
        import subprocess
        code = ("import sys, json; sys.path.insert(0, %r);"
                "from PySide6.QtCore import QCoreApplication; a = QCoreApplication([]);"
                "from d6viewer import ipc; sys.exit(0 if ipc.try_send(*json.loads(sys.argv[1])) else 1)"
                % os.path.join(os.path.dirname(__file__), ".."))
        proc = subprocess.Popen([sys.executable, "-I", "-c", code, json.dumps(list(args))],
                                env=dict(os.environ))
        end = time.time() + 10
        while proc.poll() is None and time.time() < end:
            app.processEvents()
            time.sleep(0.002)
        app.processEvents()
        return proc.wait(timeout=5) == 0

    def test_roundtrip(self):
        srv = ipc.Server()
        got = []
        srv.message.connect(lambda c, p, t: got.append((c, p, t)))
        self.assertTrue(srv.start())
        ok = self._send_while_pumping("toggle", "/tmp/ä b.png", "tok")
        self.assertTrue(ok)
        self.assertEqual(got, [("toggle", "/tmp/ä b.png", "tok")])
        srv.close()

    def test_stale_socket(self):
        # veraltete Socket-Datei (ohne Server) wird ersetzt
        with open(ipc.socket_path(), "w") as f:
            f.write("alt")
        srv = ipc.Server()
        self.assertTrue(srv.start())
        srv.close()

    def test_no_server(self):
        t0 = time.time()
        self.assertFalse(ipc.try_send("open", "/x", None, timeout_ms=300))
        self.assertLess(time.time() - t0, 1.0)


if __name__ == "__main__":
    unittest.main()
