"""The printer's own camera: a picture every two or three seconds, for as long as someone looks.

Inside TLS on port 6000. After 80 bytes of signing in it sends one JPEG after
the other, each behind 16 bytes that begin with its length.
"""

from __future__ import annotations

import asyncio
import logging
import ssl
import struct
from typing import Callable

from ..clock import Clock

log = logging.getLogger("penapp.printer")

SILENT_AFTER = 8.0  # real seconds without a picture are as good as no camera
AGAIN_AFTER = 2.0
BIGGEST = 8 * 1024 * 1024


class Camera:
    def __init__(self, host: str, code: str, clock: Clock, *, port: int = 6000):
        self.host, self._code, self.clock, self.port = host, code, clock, port
        self.failed = 0  # times in a row that no picture came

    async def look(self, take: Callable[[bytes], None], lost: Callable[[], None]) -> None:
        """Hand over every picture, until this is cancelled. A line that breaks is opened again."""
        while True:
            try:
                await self._pictures(take)
            except (OSError, EOFError, asyncio.TimeoutError) as error:
                self.failed += 1
                log.info("no camera: %s", type(error).__name__)
                lost()
            await self.clock.sleep(AGAIN_AFTER)

    async def _pictures(self, take: Callable[[bytes], None]) -> None:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)  # the printer signs its own certificate
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        async with asyncio.timeout(SILENT_AFTER):
            reader, writer = await asyncio.open_connection(self.host, self.port, ssl=context)
        try:
            writer.write(struct.pack("<IIII", 0x40, 0x3000, 0, 0) + b"bblp".ljust(32, b"\0") + self._code.encode().ljust(32, b"\0"))
            while True:
                async with asyncio.timeout(SILENT_AFTER):
                    size = struct.unpack("<I", (await reader.readexactly(16))[:4])[0]
                    if size > BIGGEST:
                        raise OSError("not a picture")
                    picture = await reader.readexactly(size)
                if picture[:2] == b"\xff\xd8":
                    self.failed = 0
                    take(picture)
        finally:
            writer.close()
