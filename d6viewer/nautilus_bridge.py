#!/usr/bin/env python3
"""Optionale Nautilus-Brücke (EXPERIMENTELL, UNGETESTET - Nautilus ist hier nicht installiert).

Gibt sich als Dienst „org.gnome.NautilusPreviewer“ aus (den sonst „Sushi“ liefert).
Drückt man in Nautilus die Leertaste, ruft Nautilus ShowFile() auf; wir leiten das an
d6Viewer weiter. Der Prozess beendet sich nach 60 s ohne Aufruf von selbst.

Die D-Bus-Beschreibung ist aus dem Gedächtnis nachgebaut (Nautilus-Quelltext war nicht
verfügbar) und wird unter beiden Schnittstellennamen (…Previewer und …Previewer2)
angeboten, damit verschiedene Nautilus-Versionen funktionieren.
"""
import json
import os
import socket
import subprocess
import sys
from urllib.parse import unquote, urlparse

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN = os.path.join(HERE, "bin", "d6viewer")
IDLE_SECONDS = 60

XML_TMPL = """
<node>
  <interface name='{iface}'>
    <method name='ShowFile'>
      <arg type='s' name='uri' direction='in'/>
      <arg type='s' name='window_handle' direction='in'/>
      <arg type='b' name='close_if_shown' direction='in'/>
    </method>
    <method name='Close'/>
    <signal name='SelectionEvent'><arg type='u' name='direction'/></signal>
    <property name='Visible' type='b' access='read'/>
  </interface>
</node>
"""


def socket_path() -> str:
    base = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    return os.path.join(base, f"d6viewer-{os.getuid()}.sock")


def send_close() -> None:
    """Befehl „close“ direkt an die laufende Instanz (gleiches JSON-Protokoll wie ipc.py)."""
    try:
        s = socket.socket(socket.AF_UNIX)
        s.settimeout(0.5)
        s.connect(socket_path())
        s.sendall((json.dumps({"cmd": "close", "path": None, "token": None}) + "\n").encode())
        s.recv(64)
        s.close()
    except OSError:
        pass


class Bridge:
    def __init__(self, loop):
        self.loop = loop
        self.idle_id = None
        self.visible = False
        self._reset_idle()

    def _reset_idle(self):
        if self.idle_id:
            GLib.source_remove(self.idle_id)
        self.idle_id = GLib.timeout_add_seconds(IDLE_SECONDS, self.loop.quit)

    def on_method(self, conn, sender, path, iface, method, params, invocation):
        self._reset_idle()
        if method == "ShowFile":
            uri, _handle, close_if_shown = params.unpack()
            local = unquote(urlparse(uri).path) if uri.startswith("file:") else uri
            subprocess.Popen([BIN, "--toggle", local], start_new_session=True)
            self.visible = True
        elif method == "Close":
            send_close()
            self.visible = False
        invocation.return_value(None)

    def on_get(self, conn, sender, path, iface, prop):
        return GLib.Variant("b", self.visible)


def main() -> int:
    loop = GLib.MainLoop()
    bridge = Bridge(loop)

    def on_bus(conn, name):
        for iface in ("org.gnome.NautilusPreviewer", "org.gnome.NautilusPreviewer2"):
            info = Gio.DBusNodeInfo.new_for_xml(XML_TMPL.format(iface=iface))
            conn.register_object("/org/gnome/NautilusPreviewer", info.interfaces[0],
                                 bridge.on_method, bridge.on_get, None)

    Gio.bus_own_name(Gio.BusType.SESSION, "org.gnome.NautilusPreviewer",
                     Gio.BusNameOwnerFlags.NONE, on_bus, None, lambda *a: loop.quit())
    loop.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
