"""Programmstart: Argumente, Single-Instance, QApplication, Dunkel-Theme."""
import argparse
import os
import sys
import time

from PySide6.QtCore import QUrl
from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import QApplication

from . import APP_ID, VERSION, ipc
from .theme import apply_theme


def normalize_arg(s: str) -> str:
    """file://-URLs dekodieren, sonst absoluten Pfad bilden (kein realpath: Linkname bleibt)."""
    if s.startswith("file:"):
        local = QUrl(s).toLocalFile()
        if local:
            return os.path.abspath(local)
    return os.path.abspath(os.path.expanduser(s))


def parse_args(argv: list[str]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="d6viewer", description="d6Viewer - schneller, dunkler Bildbetrachter")
    ap.add_argument("pfad", nargs="*", help="Bilddatei oder Ordner (nur die erste Angabe zählt)")
    ap.add_argument("--toggle", action="store_true",
                    help="Schnellansicht: gleiches Bild schließt den Betrachter, anderes Bild zeigt dieses")
    ap.add_argument("--new-window", action="store_true",
                    help="Laufende Instanz ignorieren (für Tests)")
    ap.add_argument("--reset-trash-confirm", action="store_true",
                    help="Papierkorb-Rückfrage wieder einschalten (gemerkte Wahl löschen)")
    ap.add_argument("--version", action="version", version=f"d6Viewer {VERSION}")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    args = parse_args(argv)
    if args.reset_trash_confirm:
        from .settings import Settings
        Settings().reset_trash_confirm()
        print("Die Papierkorb-Rückfrage ist wieder eingeschaltet.")
        return 0
    path = normalize_arg(args.pfad[0]) if args.pfad else None

    app = QApplication([sys.argv[0]])
    app.setApplicationName("d6Viewer")
    app.setOrganizationName("d6")
    app.setDesktopFileName(APP_ID)        # wichtig für Icon/Taskleiste unter Wayland
    app.setQuitOnLastWindowClosed(True)   # Fenster zu = Prozess beendet
    QImageReader.setAllocationLimit(1024)

    cmd = "toggle" if args.toggle else "open"
    token = os.environ.get("XDG_ACTIVATION_TOKEN") or os.environ.get("DESKTOP_STARTUP_ID")

    server = None
    if not args.new_window:
        if ipc.try_send(cmd, path, token):
            return 0
        server = ipc.Server()
        if not server.start():
            # Zwei Starts fast gleichzeitig: kurz warten, erneut senden
            time.sleep(0.1)
            if ipc.try_send(cmd, path, token):
                return 0
            server = None                 # ohne Server weiterlaufen

    apply_theme(app)
    from .window import ViewerWindow
    win = ViewerWindow()
    if server is not None:
        server.message.connect(win.handle_ipc)
        app.aboutToQuit.connect(server.close)
    if path:
        win.open_path(path)
    else:
        win.canvas.show_message("Kein Bild geöffnet.\nÖffne ein Bild mit Rechtsklick → Öffnen mit → d6Viewer.")
    win.show()
    win.activate(token if path else None)
    return app.exec()
