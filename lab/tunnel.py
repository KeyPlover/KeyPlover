"""Forward opaque TLS records between two isolated loopbacks."""

import os
import select
import socket
import socketserver
import threading
from contextlib import contextmanager
from pathlib import Path

VAULT = ("127.0.0.1", 8443)


class Relay(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            if isinstance(self.server, socketserver.UnixStreamServer):
                peer = socket.create_connection(VAULT, timeout=10)
            else:
                peer = socket.socket(socket.AF_UNIX)
            with peer:
                if peer.family == socket.AF_UNIX:
                    peer.connect(str(Path(os.environ["KP_CHANNELS"]) / "tunnel/socket"))
                peer.settimeout(30)
                self.request.settimeout(30)
                while ready := select.select([self.request, peer], [], [], 120)[0]:
                    for src in ready:
                        data = src.recv(65536)
                        if not data:
                            return
                        (peer if src is self.request else self.request).sendall(data)
        except OSError:
            return


@contextmanager
def bridge():
    with socketserver.ThreadingTCPServer(VAULT, Relay) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    os.umask(0o077)
    with socketserver.ThreadingUnixStreamServer("/channel/socket", Relay) as server:
        server.daemon_threads = True
        server.serve_forever()
