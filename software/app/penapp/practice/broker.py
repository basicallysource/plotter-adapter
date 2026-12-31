"""The practice printer's side of MQTT 3.1.1: just what a printer's own broker does."""

from __future__ import annotations

import asyncio
import ssl
from typing import Callable

CONNECT, CONNACK, PUBLISH, PUBACK = 1, 2, 3, 4
SUBSCRIBE, SUBACK, PINGREQ, PINGRESP, DISCONNECT = 8, 9, 12, 13, 14


class Broker:
    def __init__(self, user: str, password: str, on_message: Callable[[str, bytes], None]):
        self._user, self._password = user, password
        self._on_message = on_message
        self._clients: dict[asyncio.StreamWriter, set[str]] = {}
        self._server: asyncio.Server | None = None
        self.answers = True  # False: the link is cut
        self.port = 0

    async def open(self, context: ssl.SSLContext, port: int = 0) -> None:
        self._server = await asyncio.start_server(self._serve, "127.0.0.1", port, ssl=context)
        self.port = self._server.sockets[0].getsockname()[1]

    async def close(self) -> None:
        if self._server:
            self._server.close()
        self.cut()

    def cut(self) -> None:
        """Drop everyone, as a lost network does."""
        for writer in list(self._clients):
            writer.transport.abort()
        self._clients.clear()

    def publish(self, topic: str, payload: bytes) -> None:
        name = topic.encode()
        packet = _packet(PUBLISH, 0, len(name).to_bytes(2, "big") + name + payload)
        for writer, topics in list(self._clients.items()):
            if topic in topics:
                writer.write(packet)

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while True:
                kind, flags, body = await _read(reader)
                if not self.answers:
                    writer.transport.abort()
                    return
                if kind == CONNECT:
                    ok = self._welcome(body)
                    writer.write(_packet(CONNACK, 0, bytes([0, 0 if ok else 5])))
                    if not ok:
                        await writer.drain()
                        writer.close()
                        return
                    self._clients[writer] = set()
                elif writer not in self._clients:
                    return
                elif kind == SUBSCRIBE:
                    topic, _ = _text(body, 2)
                    self._clients[writer].add(topic)
                    writer.write(_packet(SUBACK, 0, body[:2] + b"\x00"))
                elif kind == PUBLISH:
                    topic, at = _text(body, 0)
                    if (flags >> 1) & 3:
                        writer.write(_packet(PUBACK, 0, body[at : at + 2]))
                        at += 2
                    self._on_message(topic, body[at:])
                elif kind == PINGREQ:
                    writer.write(_packet(PINGRESP, 0, b""))
                elif kind == DISCONNECT:
                    return
        except (asyncio.IncompleteReadError, ConnectionError, ssl.SSLError):
            pass
        finally:
            self._clients.pop(writer, None)
            writer.close()

    def _welcome(self, body: bytes) -> bool:
        _, at = _text(body, 0)  # the protocol's name
        flags = body[at + 1]
        _, at = _text(body, at + 4)  # the client's id
        user, at = _text(body, at) if flags & 0x80 else ("", at)
        password, at = _text(body, at) if flags & 0x40 else ("", at)
        return (user, password) == (self._user, self._password)


async def _read(reader: asyncio.StreamReader) -> tuple[int, int, bytes]:
    first = (await reader.readexactly(1))[0]
    length = shift = 0
    while True:
        byte = (await reader.readexactly(1))[0]
        length |= (byte & 0x7F) << shift
        if not byte & 0x80:
            break
        shift += 7
    return first >> 4, first & 15, await reader.readexactly(length)


def _packet(kind: int, flags: int, body: bytes) -> bytes:
    head, length = bytearray([kind << 4 | flags]), len(body)
    while True:
        byte, length = length & 0x7F, length >> 7
        head.append(byte | (0x80 if length else 0))
        if not length:
            return bytes(head) + body


def _text(body: bytes, at: int) -> tuple[str, int]:
    size = int.from_bytes(body[at : at + 2], "big")
    return body[at + 2 : at + 2 + size].decode(), at + 2 + size
