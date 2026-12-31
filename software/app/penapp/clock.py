"""Seconds, as the printer counts them.

Against the real printer this is the plain clock. Against the practice printer
it can run faster, for both ends at once, so a whole page can be watched in a
minute with every wait and every report still in its place.
"""

from __future__ import annotations

import asyncio
import time


class Clock:
    def __init__(self, speed: float = 1.0):
        self._speed = speed
        self._real = time.monotonic()
        self._at = 0.0

    @property
    def speed(self) -> float:
        return self._speed

    @speed.setter
    def speed(self, value: float) -> None:
        self._at, self._real = self.now(), time.monotonic()
        self._speed = value

    def now(self) -> float:
        return self._at + (time.monotonic() - self._real) * self._speed

    async def sleep(self, seconds: float) -> None:
        """Sleep that long on this clock, also when its speed changes meanwhile."""
        end = self.now() + seconds
        while (left := end - self.now()) > 0:
            await asyncio.sleep(min(left / self._speed, 0.1))
