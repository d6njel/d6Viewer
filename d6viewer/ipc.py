"""Single-Instance über einen lokalen Unix-Socket (QLocalServer/QLocalSocket).

Protokoll: eine JSON-Zeile (UTF-8)
    {"cmd": "open"|"toggle"|"close", "path": str|null, "token": str|null}\\n
Antwort: {"ok": true}\\n
"""
import json
import os
import tempfile

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket


def socket_path() -> str:
    base = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
    return os.path.join(base, f"d6viewer-{os.getuid()}.sock")


def try_send(cmd: str, path: str | None, token: str | None, timeout_ms: int = 300) -> bool:
    """Schickt einen Befehl an eine laufende Instanz. False = keine Instanz erreichbar."""
    sock = QLocalSocket()
    sock.connectToServer(socket_path())
    if not sock.waitForConnected(timeout_ms):
        return False
    line = json.dumps({"cmd": cmd, "path": path, "token": token}, ensure_ascii=False) + "\n"
    sock.write(line.encode("utf-8"))
    if not sock.waitForBytesWritten(timeout_ms):
        return False
    # Auf die Bestätigung warten, damit die Nachricht sicher angekommen ist
    if sock.waitForReadyRead(timeout_ms * 3):
        sock.readAll()
    sock.disconnectFromServer()
    return True


class Server(QObject):
    message = Signal(str, object, object)    # cmd, path, token

    def __init__(self, parent=None):
        super().__init__(parent)
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.UserAccessOption)
        self._server.newConnection.connect(self._on_connection)
        self._buffers: dict = {}

    def start(self) -> bool:
        path = socket_path()
        if self._server.listen(path):
            return True
        # Veraltete Socket-Datei (Absturz) entfernen und noch einmal versuchen
        QLocalServer.removeServer(path)
        return self._server.listen(path)

    def close(self) -> None:
        self._server.close()

    def _on_connection(self) -> None:
        while self._server.hasPendingConnections():
            sock = self._server.nextPendingConnection()
            self._buffers[sock] = b""
            sock.readyRead.connect(lambda s=sock: self._on_ready(s))
            sock.disconnected.connect(lambda s=sock: self._cleanup(s))
            if sock.bytesAvailable():
                self._on_ready(sock)

    def _cleanup(self, sock) -> None:
        self._buffers.pop(sock, None)
        sock.deleteLater()

    def _on_ready(self, sock) -> None:
        if sock not in self._buffers:
            return
        buf = self._buffers[sock] + bytes(sock.readAll())
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            try:
                msg = json.loads(line.decode("utf-8"))
                cmd = str(msg.get("cmd", "open"))
                path = msg.get("path")
                token = msg.get("token")
            except (ValueError, UnicodeDecodeError, AttributeError):
                sock.write(b'{"ok": false}\n')
                continue
            sock.write(b'{"ok": true}\n')
            sock.flush()
            self.message.emit(cmd, path, token)
        if sock in self._buffers:
            self._buffers[sock] = buf
