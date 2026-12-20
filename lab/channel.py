"""Small bounded Unix messages on private per-run sockets."""

import json
import os
import socket
import socketserver
from pathlib import Path

USERS = ("alice", "bob", "casey", "drew", "runner", "admin", "audit")


def call(service, **request):
    path = Path(os.environ["KP_CHANNELS"]) / service / "socket"
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(100)
        sock.connect(str(path))
        sock.sendall(json.dumps(request).encode() + b"\n")
        return json.loads(sock.makefile("rb").readline(1024 * 1024))


def listen(handle, sweep=lambda: None):
    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(5)
            try:
                packet = json.loads(self.rfile.readline(65536))
                if packet["user"] not in USERS:
                    raise ValueError
                result = handle(**packet)
            except Exception:  # noqa: BLE001 - never include private payloads
                result = {"ok": False}
            self.wfile.write(json.dumps(result).encode() + b"\n")

    class Server(socketserver.UnixStreamServer):
        def handle_error(self, *args):
            pass

    os.umask(0o077)
    with Server("/channel/socket", Handler) as server:
        server.timeout = 2
        while True:
            sweep()
            server.handle_request()
