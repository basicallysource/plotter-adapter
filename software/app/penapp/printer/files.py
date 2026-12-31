"""Putting a file on the printer's card, and taking it off again.

The printer's storage is FTP inside TLS from the first byte (port 990), and it
insists that the data connection carries on the control connection's TLS
session. Python's ftplib does neither by itself.
"""

from __future__ import annotations

import ftplib
import io
import socket
import ssl

TIMEOUT = 30


class _Storage(ftplib.FTP_TLS):
    """ftplib's client, with TLS from the start and one session for both ways."""

    def connect(self, host="", port=0, timeout=TIMEOUT, source_address=None):
        self.host, self.port, self.timeout = host, port, timeout
        plain = socket.create_connection((host, port), timeout)
        self.af = plain.family
        self.sock = self.context.wrap_socket(plain, server_hostname=host)
        self.file = self.sock.makefile("r", encoding=self.encoding)
        self.welcome = self.getresp()
        return self.welcome

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            conn = self.context.wrap_socket(conn, server_hostname=self.host, session=self.sock.session)
        return conn, size


def _open(host: str, port: int, code: str) -> _Storage:
    # The printer signs its own certificate; its access code is what proves
    # who is who, on the local network only.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    ftp = _Storage(context=context, timeout=TIMEOUT)
    ftp.connect(host, port)
    ftp.login("bblp", code)
    ftp.prot_p()
    return ftp


def upload(host: str, port: int, code: str, name: str, data: bytes) -> None:
    """Store data as a file in the card's root, and see that all of it is there."""
    if "/" in name or "\\" in name:
        raise ValueError(f"{name!r} is not a plain file name")
    ftp = _open(host, port, code)
    try:
        ftp.voidcmd("TYPE I")
        conn = ftp.transfercmd(f"STOR /{name}")
        source = io.BytesIO(data)
        while block := source.read(64 * 1024):
            conn.sendall(block)
        # Closed without a TLS goodbye: some firmware never answers one.
        conn.close()
        ftp.voidresp()
        size = ftp.size(f"/{name}")
        if size is not None and size != len(data):
            raise OSError(f"the printer kept {size} of {len(data)} bytes")
    finally:
        ftp.close()


def remove(host: str, port: int, code: str, name: str) -> None:
    ftp = _open(host, port, code)
    try:
        ftp.delete(f"/{name}")
    except ftplib.Error as error:
        raise OSError(str(error)) from error
    finally:
        ftp.close()
