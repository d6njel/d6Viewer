"""Ende-zu-Ende: zwei Prozesse, Single-Instance und --toggle (offscreen)."""
import os
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.dirname(__file__))
from make_samples import make_all


class AppTest(unittest.TestCase):
    def test_toggle_closes_running_instance(self):
        with tempfile.TemporaryDirectory() as d:
            files = make_all(os.path.join(d, "bilder"))
            rt = os.path.join(d, "run")
            os.mkdir(rt)
            env = dict(os.environ, QT_QPA_PLATFORM="offscreen", XDG_RUNTIME_DIR=rt,
                       XDG_CONFIG_HOME=os.path.join(d, "cfg"))
            cmd = [os.path.join(ROOT, "bin", "d6viewer")]
            p1 = subprocess.Popen(cmd + [files["a.png"]], env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                for _ in range(100):               # warten, bis der Socket da ist
                    if any(n.endswith(".sock") for n in os.listdir(rt)):
                        break
                    time.sleep(0.1)
                time.sleep(0.5)
                # anderes Bild -> bleibt offen
                r = subprocess.run(cmd + ["--toggle", files["b.bmp"]], env=env, timeout=20)
                self.assertEqual(r.returncode, 0)
                time.sleep(0.5)
                self.assertIsNone(p1.poll())
                # gleiches Bild -> schließt
                r = subprocess.run(cmd + ["--toggle", files["b.bmp"]], env=env, timeout=20)
                self.assertEqual(r.returncode, 0)
                p1.wait(timeout=10)
                self.assertEqual(p1.returncode, 0)
            finally:
                if p1.poll() is None:
                    p1.kill()

    def test_missing_file_no_crash(self):
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, QT_QPA_PLATFORM="offscreen", XDG_RUNTIME_DIR=d,
                       XDG_CONFIG_HOME=os.path.join(d, "cfg"))
            p = subprocess.Popen([os.path.join(ROOT, "bin", "d6viewer"), "--new-window",
                                  "/gibt/es/nicht.png"], env=env, stderr=subprocess.PIPE)
            time.sleep(2)
            alive = p.poll() is None
            p.kill()
            self.assertTrue(alive)


if __name__ == "__main__":
    unittest.main()
