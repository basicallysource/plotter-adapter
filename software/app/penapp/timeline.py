"""What a program promises: when each mark, wait and stroke comes, in seconds.

The printer says little about where it is: the layer and the percent the file
announces, and on some firmware the line. This says what second of the program
each of those stands for.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

_MARK = re.compile(r"\b([PL])(\d+)")


@dataclass(frozen=True)
class Wait:
    """A place where the file stands still for a person."""

    kind: str  # "empty holder", "load pen", "check dot", "swap pen"
    pen: int | None
    line: int
    layer: int  # what the printer shows while it waits; anything higher comes after
    seconds: float  # when it comes; the waiting itself takes no program time
    lasts: float  # how long it waits by itself; 0: until someone presses Resume


class Timeline:
    def __init__(self, program):
        seconds = np.asarray(program.seconds_at, float)
        self.seconds = seconds
        self.total = float(seconds[-1]) if len(seconds) else 0.0
        self.waits = [Wait(s.kind, s.pen, s.line, s.layer, float(seconds[s.line - 1]), float(s.seconds)) for s in program.steps if s.waits]
        self._layers: dict[int, float] = {}
        self._percents: dict[int, float] = {}
        for i, line in enumerate(program.lines):
            if line.startswith("M73"):
                for letter, value in _MARK.findall(line):
                    marks = self._layers if letter == "L" else self._percents
                    marks.setdefault(int(value), float(seconds[i]))
        self._times = np.array(sorted({*self._layers.values(), *self._percents.values()}))

    def at_layer(self, layer: int) -> float | None:
        return self._layers.get(layer)

    def at_percent(self, percent: int) -> float | None:
        return self._percents.get(percent)

    def at_line(self, line: int) -> float | None:
        return float(self.seconds[line - 1]) if 1 <= line <= len(self.seconds) else None

    def mark_after(self, seconds: float) -> float:
        """The next moment the printer will announce, after this one."""
        i = int(np.searchsorted(self._times, seconds + 1e-6, side="right"))
        return float(self._times[i]) if i < len(self._times) else self.total
