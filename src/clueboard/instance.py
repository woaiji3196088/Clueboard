"""Single-process guard for the JSON store's one-writer model."""
from __future__ import annotations

from PySide6.QtNetwork import QLocalServer, QLocalSocket


class SingleInstance:
    def __init__(self, name: str = "Clueboard.Desktop.Singleton"):
        self.name = name
        self.server = QLocalServer()
        self.primary = False
        socket = QLocalSocket()
        socket.connectToServer(name)
        if socket.waitForConnected(250):
            socket.write(b"activate")
            socket.flush()
            socket.disconnectFromServer()
            return
        QLocalServer.removeServer(name)
        self.primary = self.server.listen(name)

    def close(self):
        if self.primary:
            self.server.close()
            QLocalServer.removeServer(self.name)
