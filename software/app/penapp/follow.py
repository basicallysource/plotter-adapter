"""Where the machine is in its program, from the little it says.

Between two marks the clock runs, at the pace the machine has shown so far.
Each mark that arrives pulls the estimate onto it. While the link is up the
estimate never runs far past a mark that has not come, and it never runs past
a wait it is not known to be over, link or no link.
"""

from __future__ import annotations

from .printer.report import Status
from .timeline import Timeline, Wait

# A mark is told up to a report late, so the estimate may run this far past the
# next one before it holds.
SLACK = 2.5
PULL = 0.5  # how much of a small error one mark takes away
JUMP = 4.0  # an error this big is taken at once


class Follower:
    def __init__(self, timeline: Timeline):
        self.timeline = timeline
        self.pace = 1.0  # program seconds in a second of the clock
        self.known = 0.0  # the furthest place the printer has announced
        self.linked = True
        self.passed = 0  # waits it is over, in order
        self._at = 0.0
        self._since: float | None = None  # the clock at _at; None while it stands still
        self._last: tuple[float, float] | None = None  # clock and place of the last mark
        self._heard = (0, 0, 0)

    # -- reading ------------------------------------------------------------

    @property
    def running(self) -> bool:
        return self._since is not None

    @property
    def wait(self) -> Wait | None:
        """The next wait."""
        waits = self.timeline.waits
        return waits[self.passed] if self.passed < len(waits) else None

    @property
    def limit(self) -> float:
        limit = self.wait.seconds if self.wait else self.timeline.total
        if self.linked:
            limit = min(limit, self.timeline.mark_after(self.known) + SLACK)
        return max(limit, self.known)

    def at(self, now: float) -> float:
        if self._since is None:
            return self._at
        return max(self._at, min(self._at + (now - self._since) * self.pace, self.limit))

    @property
    def at_wait(self) -> bool:
        """The printer announced that it is at the next wait, or after it."""
        line, layer, _ = self._heard
        return bool(self.wait) and (layer >= self.wait.layer or line >= self.wait.line)

    def came_to(self, kind: str) -> bool:
        """The printer announced the first wait of this kind, or something after it."""
        line, layer, _ = self._heard
        first = next((w for w in self.timeline.waits if w.kind == kind), None)
        return bool(first) and (layer >= first.layer or line >= first.line)

    @property
    def past_wait(self) -> bool:
        """The printer announced something that comes after the next wait."""
        line, layer, _ = self._heard
        # The percent alone says it too, later: a printer that told no layers
        # must not be believed to stand at a wait for ever.
        return bool(self.wait) and (layer > self.wait.layer or line > self.wait.line + 1 or self.known > self.wait.seconds + 0.5)

    # -- being told ---------------------------------------------------------

    def go(self, now: float) -> None:
        if self._since is None:
            self._since, self._last = now, None

    def stand(self, now: float, at: float | None = None) -> None:
        self._at = self.at(now) if at is None else at
        self._since = self._last = None

    def pass_wait(self, now: float) -> None:
        """It is over the next wait and on its way again."""
        if self.wait:
            self.stand(now, self.wait.seconds)
            self.known = max(self.known, self.wait.seconds)
            self.passed += 1
            self.go(now)

    def link(self, up: bool, now: float) -> None:
        if up != self.linked:
            self._set(self.at(now), now)
            self.linked = up

    def hear(self, status: Status, now: float) -> None:
        """Take a report: anything new in it is a place in the program."""
        heard = (status.line, status.layer, status.percent)
        if heard == self._heard:
            return
        line, layer, percent = self._heard
        self._heard = heard
        places = []
        if status.line != line:
            places.append(self.timeline.at_line(status.line))
        if status.layer != layer:
            places.append(self.timeline.at_layer(status.layer))
        if status.percent != percent:
            places.append(self.timeline.at_percent(status.percent))
        place = max((p for p in places if p is not None), default=None)
        if place is not None and place > self.known:
            self._arrive(place, now)

    def _arrive(self, place: float, now: float) -> None:
        guess = self.at(now)
        self.known = place
        if self._last and self.running:
            clock, before = self._last
            if now - clock > 4:
                pace = min(max((place - before) / (now - clock), 0.4), 2.5)
                self.pace += 0.25 * (pace - self.pace)
        self._last = (now, place)
        off = place - guess
        self._set(place if abs(off) > JUMP else guess + PULL * off, now)

    def _set(self, at: float, now: float) -> None:
        self._at = at
        if self._since is not None:
            self._since = now
