"""The time-lapse of a page, from the printer's own camera.

The camera rides on the beam and the bed runs under it: while the pen writes,
every picture is taken from somewhere else. So the program stands still now and
then at the place where every page ends (`photos` in the engine's plan). The
marks that the printer announces tell which pictures may be from there, and
`film.py` finds the ones that are.

Nothing here can hold up a page or stop it. Without the camera there is no film.
"""

from __future__ import annotations

import asyncio
import logging
import shutil
from pathlib import Path
from typing import Callable

from .clock import Clock
from .film import film
from .printer import Camera

log = logging.getLogger("penapp.lapse")

LATE = 1.5  # s: a mark is told up to this long after the printer has passed it
LAST_WITHIN = 8.0  # s after the page, for a last picture if there is none yet
TRIES = 2  # so often in a row without a first picture, and the camera is taken to be off


class Lapse:
    def __init__(self, camera: Camera, clock: Clock, program, folder: Path, out: Path, on_change: Callable[[], None]):
        """`folder` holds the pictures until the film, `out`, is made. What is in it already belongs to this page."""
        self.clock, self.folder, self.out, self.on_change = clock, folder, out, on_change
        self.shots = {shot.layer: n for n, shot in enumerate(program.shots)}
        self.state = "taking"  # then "making", and "ready" or "none"
        self.words = ""
        self._shot: int | None = None  # the stop it stands at
        self._latest: tuple[float, bytes] | None = None
        self._kept = 0
        folder.mkdir(parents=True, exist_ok=True)
        self._ending: asyncio.Task | None = None
        self.look_at(camera)

    # -- while the page is written -------------------------------------------------

    def look_at(self, camera: Camera) -> None:
        self._looking = asyncio.create_task(camera.look(self._take, self.on_change))
        self.camera = camera

    @property
    def absent(self) -> bool:
        """The camera was asked and never sent a picture, and nobody has drawn the consequence yet."""
        return self._latest is None and self.camera.failed >= TRIES and not self._ending

    def hear(self, layer: int) -> None:
        """The printer announced this mark."""
        shot = self.shots.get(layer)
        if shot == self._shot:
            return
        self._shot = shot
        if shot is not None and self._latest and self.clock.now() - self._latest[0] < LATE:
            self._keep(self._latest[1])

    def _take(self, picture: bytes) -> None:
        self._latest = (self.clock.now(), picture)
        if self._shot is not None:
            self._keep(picture)

    def _keep(self, picture: bytes) -> None:
        self._kept += 1
        try:
            (self.folder / f"{self._shot:03d}-{self.clock.now():.2f}-{self._kept}.jpg").write_bytes(picture)
        except OSError as error:  # a full disk is no reason to disturb the page
            log.warning("could not keep a picture: %s", error)

    # -- and when it is over ---------------------------------------------------------

    def end(self, done: bool) -> None:
        """The page is written, or was stopped: make the film of what there is."""
        if self.state == "taking" and not self._ending:
            self._ending = asyncio.create_task(self._end(done))

    async def _end(self, done: bool) -> None:
        if done:  # it goes on standing at its last stop
            self._shot, end = len(self.shots) - 1, self.clock.now() + LAST_WITHIN
            while self._latest and not self._pictures()[-1] and self.clock.now() < end:
                await asyncio.sleep(0.05)
        self._looking.cancel()
        self.state = "making"
        self.on_change()
        try:
            count = await asyncio.to_thread(_make, self._pictures(), self.folder, self.out)
        except Exception as error:  # whatever is wrong with the pictures, the page is written
            log.warning("no time-lapse: %s", error)
            self._none("The time-lapse couldn’t be made" if done else "")
        else:
            if count:
                self.state, stops = "ready", len(self.shots)
                self.words = f"{count} of {stops} pictures: the camera was away for a while" if done and count < 0.7 * stops else ""
            else:
                self._none("" if not done else "No time-lapse: the camera was lost on the way" if self._latest else "No time-lapse: the printer’s camera didn’t answer")
        self.on_change()

    def _none(self, words: str) -> None:
        self.state, self.words = "none", words

    def _pictures(self) -> list[list[Path]]:
        """Those of each stop, in the order they came."""
        stops = [[] for _ in self.shots]
        for path in sorted(self.folder.glob("*.jpg")):
            stops[int(path.name[:3])].append(path)
        return stops

    def drop(self) -> None:
        """The page was called off before it was sent."""
        self.close()
        shutil.rmtree(self.folder, ignore_errors=True)

    def close(self) -> None:
        """Look no more. The pictures stay: the app may be closed and opened again while the page is written."""
        self._looking.cancel()

    def snapshot(self) -> dict:
        return {"state": self.state, "words": self.words, "film": self.out.name if self.state == "ready" else ""}


def _make(stops: list[list[Path]], folder: Path, out: Path) -> int:
    """The film, and the single pictures gone. All of it in one thread, which ends its work even if the app is closed."""
    out.parent.mkdir(parents=True, exist_ok=True)
    count = film(stops, out)
    shutil.rmtree(folder, ignore_errors=True)
    return count
