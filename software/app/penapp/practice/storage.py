"""The practice printer's card: FTP inside TLS from the first byte.

It insists, as the real one does, that a data connection carries on the
control connection's TLS session, so an upload that would fail there fails
here too.
"""

from __future__ import annotations

import socket
import socketserver
import ssl
import threading


class Storage:
    def __init__(self, user: str, password: str):
        self.files: dict[str, bytes] = {}
        self.answers = True
        self._user, self._password = user, password
        self._server: socketserver.ThreadingTCPServer | None = None
        self.port = 0

    def open(self, context: ssl.SSLContext, port: int = 0) -> None:
        storage = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self) -> None:
                try:
                    storage._serve(context.wrap_socket(self.request, server_side=True), context)
                except (OSError, ssl.SSLError):
                    pass

        class Server(socketserver.ThreadingTCPServer):
            daemon_threads = True
            allow_reuse_address = True

        self._server = Server(("127.0.0.1", port), Handler)
        self.port = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def close(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server.server_close()

    def _serve(self, control: ssl.SSLSocket, context: ssl.SSLContext) -> None:
        lines = control.makefile("r", encoding="utf-8", newline="\r\n")
        say = lambda text: control.sendall((text + "\r\n").encode())
        user, inside, listener = "", False, None
        say("220 ready")
        for line in lines:
            if not self.answers:
                return
            verb, _, rest = line.strip().partition(" ")
            verb = verb.upper()
            if verb == "USER":
                user = rest
                say("331 password")
            elif verb == "PASS":
                inside = (user, rest) == (self._user, self._password)
                say("230 in" if inside else "530 refused")
            elif not inside:
                say("530 not signed in")
            elif verb in ("PBSZ", "PROT", "TYPE", "CWD", "NOOP"):
                say("200 ok")
            elif verb in ("PASV", "EPSV"):
                listener = socket.create_server(("127.0.0.1", 0))
                listener.settimeout(10)
                port = listener.getsockname()[1]
                if verb == "EPSV":
                    say(f"229 open (|||{port}|)")
                else:
                    say(f"227 open (127,0,0,1,{port >> 8},{port & 255})")
            elif verb == "STOR" and listener:
                say("150 send it")
                plain, _ = listener.accept()
                listener.close()
                data = context.wrap_socket(plain, server_side=True, suppress_ragged_eofs=True)
                if not data.session_reused:
                    data.close()
                    say("522 the data connection must carry on this TLS session")
                    continue
                kept = bytearray()
                while block := data.recv(65536):
                    kept += block
                data.close()
                self.files[rest.lstrip("/")] = bytes(kept)
                say("226 stored")
            elif verb == "SIZE":
                name = rest.lstrip("/")
                say(f"213 {len(self.files[name])}" if name in self.files else "550 no such file")
            elif verb == "DELE":
                say("250 gone" if self.files.pop(rest.lstrip("/"), None) is not None else "550 no such file")
            elif verb == "QUIT":
                say("221 bye")
                return
            else:
                say("502 not here")
