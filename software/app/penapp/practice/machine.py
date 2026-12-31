"""The practice printer's machine: runs a file line by line, on the clock.

Its idea of how long a move takes is its own, a little slower than the
planner's, because the real one's will be too. It also keeps what a person
standing beside it would see: whether a pen is in the holder, whether the pen
is on the paper, and everything that got broken.
"""

from __future__ import annotations

import asyncio
import math
import re
from dataclasses import dataclass

from ..clock import Clock

_WORD = re.compile(r"([A-Z])(-?\d*\.?\d+)")
CANCELED, BY_HAND, BY_FILE = 0x0300_400C, 0x0300_8001, 0x0300_8013
HOMING_SECONDS = {"": 22.0, "X": 8.0, "Z": 9.0}


@dataclass
class Position:
    x: float = -48.0
    y: float = 180.0
    z: float = 40.0


class Machine:
    def __init__(self, clock: Clock):
        self.clock = clock
        self.at = Position()
        self.homed = False
        self.state, self.stage, self.error = "IDLE", 255, 0
        self.job = self.file = ""
        self.percent = self.layer = self.line = self.minutes = 0
        self.nozzle, self.nozzle_target = 24.0, 0.0
        self.stuck_heater = False
        self._warmed = clock.now()
        # What a person beside it sees.
        self.pen_in = False
        self.touch_z = 10.0  # nozzle height at which the pen meets the paper
        self.gives = 4.0  # how far the holder's spring lets the pen up
        self.wiper_clear = True  # the holder fits past the wiper, where a pause parks the head
        self.damage: list[str] = []
        self.inked = 0.0  # mm drawn on the paper
        self.homings = 0
        self.drawn: list[tuple[float, float, float, float]] = []  # the same, line by line: where the nozzle was, on this sheet
        # How it differs from the plan, and what may go wrong.
        self.slower = 1.06
        self.ignores_waits = False
        self.lines: list[str] = []
        self._feed, self._accel = 6000.0, 3000.0
        self._way = (0.0, 0.0, 0.0)  # which way the last move went
        self._relative = False
        self._run: asyncio.Task | None = None
        self._go = asyncio.Event()
        self._hold = ""  # "hand" while a pause is asked for
        self._extra: list[str] = []
        self._ahead = 0.0  # the moment this line ends, on the clock

    @property
    def pen_on_paper(self) -> bool:
        return self.pen_in and self.at.z <= self.touch_z + 0.05

    @property
    def busy(self) -> bool:
        return self.state in ("PREPARE", "RUNNING", "PAUSE")

    def warmth(self) -> float:
        """The nozzle follows its target, up at 3 °C a second and down at 1."""
        now = self.clock.now()
        gone, self._warmed = now - self._warmed, now
        goal = 200.0 if self.stuck_heater else max(self.nozzle_target, 24.0)
        step = max(-1.0 * gone, min(3.0 * gone, goal - self.nozzle))
        self.nozzle += step
        return self.nozzle

    # -- commands ---------------------------------------------------------

    def start(self, lines: list[str], job: str, file: str) -> str:
        """Begin a file; why not, if not."""
        if self.busy:
            return "busy"
        self.lines, self.job, self.file = lines, job, file
        self.state, self.stage, self.error, self._hold = "PREPARE", 0, 0, ""  # and goes on telling the last job's progress
        self._go.set()
        self._run = asyncio.create_task(self._work())
        return ""

    def pause(self) -> None:
        if self.state == "RUNNING":
            self._hold = "hand"

    def resume(self) -> None:
        if self.state == "PAUSE":
            self.error = 0
            self._go.set()

    def stop(self) -> None:
        if not self.busy:
            return
        if self._run:
            self._run.cancel()
        if self.pen_on_paper:
            self.damage.append("stopped with the pen on the paper")
        self.state, self.stage, self.error = "FAILED", 255, CANCELED

    def off(self) -> None:
        if self._run:
            self._run.cancel()
        self.state, self.stage, self.error, self.job, self.file, self.homed = "IDLE", 255, 0, "", "", False
        self.percent = self.layer = self.line = self.minutes = 0

    def fault(self, code: int = 0x0300_8000) -> None:
        self._hold = f"fault:{code}"

    def gcode(self, text: str) -> None:
        """Lines sent by hand: between two lines of a job, or at once when it is idle."""
        lines = [line for line in text.splitlines() if line.strip()]
        if not self.homed and any(line.startswith("G1") for line in lines):
            self.damage.append("moved by hand before it was homed")
        if self.state in ("PREPARE", "RUNNING"):
            self._extra += lines
        else:
            for line in lines:
                self._do(line)

    # -- running ----------------------------------------------------------

    async def _work(self) -> None:
        await self.clock.sleep(3)
        self.state = "RUNNING"
        self.percent = self.layer = self.line = self.minutes = 0
        self._ahead = self.clock.now()
        for number, line in enumerate(self.lines, 1):
            while self._extra:
                await self._spend(self._do(self._extra.pop(0)))
            if self._hold:
                await self._stand(self._hold)
            self.line = number
            code = line.split(";")[0].strip()
            if code == "M400 U1":
                if not self.ignores_waits:
                    await self._stand("file")
                continue
            await self._spend(self._do(code))
        await self._catch_up()
        self.state, self.stage, self.percent = "FINISH", 255, 100

    async def _spend(self, seconds: float) -> None:
        self._ahead += seconds
        if self._ahead - self.clock.now() > 0.03:
            await self._catch_up()

    async def _catch_up(self) -> None:
        await self.clock.sleep(self._ahead - self.clock.now())

    async def _stand(self, why: str) -> None:
        """Paused, until told to go on: the head lifts, goes aside, and the nozzle is warmed."""
        await self._catch_up()
        self._go.clear()
        self._hold = ""
        self.state = "PAUSE"
        was = Position(**vars(self.at))
        if why == "file":
            self.stage, self.error = 5, BY_FILE
        else:
            self.stage, self.error = (16, BY_HAND) if why == "hand" else (0, int(why.partition(":")[2]))
        self.at.z += 10
        self.at.x = -48.0
        self.nozzle_target = 90.0
        if self.pen_in and not self.wiper_clear:
            self._press("drove the holder into the wiper")
        await self._go.wait()
        self.at = was
        self.warmth()
        self.state, self.stage, self.error = "RUNNING", 0, 0
        self._ahead = self.clock.now()

    def _do(self, code: str) -> float:
        """One line: what it changes, and the seconds it takes."""
        code = code.split(";")[0].strip()
        if not code:
            return 0.0
        head, _, rest = code.partition(" ")
        words = {k: float(v) for k, v in _WORD.findall(rest)}
        if head in ("G0", "G1"):
            return self._move(words)
        if head == "G28":
            return self._home("Z" if re.search(r"\bZ", rest) else "X" if re.search(r"\bX", rest) else "")
        if head in ("G29", "G380"):
            self._press("touched the bed with the pen in")
            return 15.0 if head == "G29" else 1.0
        if head == "G4":
            return words.get("S", 0.0) + words.get("P", 0.0) / 1000
        if head == "G90":
            self._relative = False
        elif head == "G91":
            self._relative = True
        elif head == "M73":
            self.percent = int(words.get("P", self.percent))
            self.minutes = int(words.get("R", self.minutes))
            self.layer = int(words.get("L", self.layer))
        elif head == "M204":
            self._accel = max(words.get("S", self._accel), 100.0)
        elif head in ("M104", "M109"):
            self.warmth()
            self.nozzle_target = words.get("S", 0.0)
        return 0.0

    def _move(self, words: dict[str, float]) -> float:
        self._feed = words.get("F", self._feed)
        before = Position(**vars(self.at))
        drawing = self.pen_on_paper
        for axis in "xyz":
            value = words.get(axis.upper())
            if value is not None:
                setattr(self.at, axis, value + (getattr(before, axis) if self._relative else 0.0))
        if not self.homed and (before.x, before.y) != (self.at.x, self.at.y):
            self.damage.append("moved before it was homed")
        flat = math.hypot(self.at.x - before.x, self.at.y - before.y)
        length = math.hypot(flat, self.at.z - before.z)
        if self.pen_in and self.at.z < self.touch_z - self.gives:
            self._press("pushed the pen into the bed")
        if drawing and self.pen_on_paper:
            self.inked += flat
            self.drawn.append((before.x, before.y, self.at.x, self.at.y))
        return self._takes(before, length) * self.slower

    def _takes(self, before: Position, length: float) -> float:
        """Seconds for a move: it slows at a sharp corner and runs through a gentle one."""
        if length < 1e-6:
            return 0.0
        way = ((self.at.x - before.x) / length, (self.at.y - before.y) / length, (self.at.z - before.z) / length)
        sharp = sum(a * b for a, b in zip(way, self._way)) < 0.7
        self._way = way
        speed = max(self._feed / 60, 0.1)
        if not sharp:
            return length / speed
        slowed = min(speed / self._accel, 2 * math.sqrt(length / self._accel))
        return length / speed + slowed

    def _home(self, axis: str) -> float:
        self.stage = 13
        self.homings += 1
        if axis != "X":
            self._press("homed with the pen in")
            self.at.z = 5.0
        self.at.x, self.at.y = 128.0, 128.0
        self.homed = True
        return HOMING_SECONDS[axis]

    def _press(self, what: str) -> None:
        if self.pen_in and what not in self.damage:
            self.damage.append(what)
