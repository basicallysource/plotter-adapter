"""The practice printer's camera: sends a picture of the machine every few seconds, as the real one does.

It rides on the beam, so the bed jumps about in its pictures while the pen
writes, and the lamps of the room lay bands across them.
"""

from __future__ import annotations

import asyncio
import io
import ssl
import struct

import numpy as np
from PIL import Image, ImageDraw

from ..clock import Clock
from .machine import Machine

EVERY = 2.5  # seconds
WIDE, HIGH = 480, 336
BANDS = 17


class PracticeCamera:
    def __init__(self, clock: Clock, machine: Machine, password: str):
        self.clock, self.machine, self._password = clock, machine, password
        self.answers = True
        self.port = 0
        self.sent = 0
        self._server: asyncio.Server | None = None
        self._open: set[asyncio.StreamWriter] = set()
        self._ink, self._inked = Image.new("L", (256, 320), 0), 0

    async def open(self, context: ssl.SSLContext) -> None:
        self._server = await asyncio.start_server(self._serve, "127.0.0.1", 0, ssl=context)
        self.port = self._server.sockets[0].getsockname()[1]

    async def close(self) -> None:
        self.cut()
        self._server.close()

    def cut(self) -> None:
        for writer in self._open:
            writer.close()

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._open.add(writer)
        try:
            hello = await reader.readexactly(80)
            if not self.answers or hello[16:48].rstrip(b"\0") != b"bblp" or hello[48:].rstrip(b"\0").decode() != self._password:
                return
            while not writer.is_closing():
                picture = self.picture()
                writer.write(struct.pack("<IIII", len(picture), 0, 1, 0) + picture)
                await writer.drain()
                self.sent += 1
                await self.clock.sleep(EVERY)
        except (OSError, EOFError):
            pass
        finally:
            self._open.discard(writer)
            writer.close()

    def picture(self) -> bytes:
        at, drawn = self.machine.at, self.machine.drawn
        if len(drawn) < self._inked:  # a new sheet
            self._ink, self._inked = Image.new("L", self._ink.size, 0), 0
        pen = ImageDraw.Draw(self._ink)
        for x0, y0, x1, y1 in drawn[self._inked :]:
            pen.line((x0, 290 - y0, x1, 290 - y1), 255)
        self._inked = len(drawn)
        room = Image.new("RGB", (WIDE, HIGH), (172, 160, 142))
        draw = ImageDraw.Draw(room)
        for i in range(6):  # a shelf behind it
            draw.rectangle((20 + 80 * i, 12, 72 + 80 * i, 50), (60 + 25 * i, 90, 150 - 20 * i))
        near = 1.25 - at.z / 200  # the higher the beam, the smaller the bed
        size = round(self._ink.width * near), round(self._ink.height * near / 2)
        left, top = round(WIDE / 2 - size[0] / 2), round(70 + (250 - at.y) * near / 2 + at.z)
        room.paste((246, 246, 244), (left, top, left + size[0], top + size[1]))
        room.paste((194, 24, 127), (left, top), self._ink.resize(size, Image.BILINEAR))
        head = round(left + at.x * near)
        draw.rectangle((head - 26, 40, head + 26, 96), (52, 54, 60))
        bands = 1 + 0.1 * np.sin(2 * np.pi * BANDS * np.arange(HIGH) / HIGH + self.sent)[:, None, None]
        out = io.BytesIO()
        Image.fromarray(np.clip(np.asarray(room) * bands, 0, 255).astype(np.uint8)).save(out, "JPEG", quality=85)
        return out.getvalue()
