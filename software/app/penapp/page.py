"""The page being set up: what is on it, where, with which pens, how fast.

Every change plans it anew in the background: its G-code, the time it takes,
and whether the safety check lets it through.
"""

from __future__ import annotations

import asyncio
import logging
import math
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable

import numpy as np

from .engine import a1pen, work
from .pens import RealPen, nearest

log = logging.getLogger("penapp.page")

ABOVE = 20.0  # mm over the paper in a rehearsal


class Unreadable(Exception):
    """The file is nothing this can draw; the words say why."""

    def __init__(self, words: str = "Can’t read this file"):
        super().__init__(words)


@dataclass(frozen=True)
class Source:
    """What is on the page: a file, and how to read it."""

    path: Path
    name: str
    kind: str  # "text", "pdf", "svg", "test"
    options: dict = field(default_factory=dict)
    sheets: int = 1  # pages in a PDF


@dataclass(frozen=True)
class Layout:
    """Where the drawing lies: moved, scaled and turned about its own middle."""

    dx: float = 0.0
    dy: float = 0.0
    scale: float = 1.0
    turn: float = 0.0  # degrees, clockwise

    def apply(self, points: np.ndarray, middle: np.ndarray) -> np.ndarray:
        a = math.radians(self.turn)
        spin = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
        return (points - middle) @ spin * self.scale + middle + (self.dx, self.dy)


class Page:
    def __init__(self, params, choice: list[RealPen], on_change: Callable[[], None]):
        self.params, self.choice, self.on_change = params, choice, on_change
        self.source: Source | None = None
        self.drawn = None  # the engine's Job, as the file has it
        self.version = 0  # of the drawing itself; the browser fetches it again
        self.program = None
        self.plan = 0  # goes up with every program
        self.problem = ""  # why it cannot be written as it lies
        self.planning = False
        self.film = False  # stand still now and then for the printer's camera
        self.notes: list[dict] = []  # what these pens will not do well on this page
        self._noted = None  # what that was said of
        self._change = 0  # goes up with every change; a plan for an older one is dropped
        self._clean()

    def _clean(self) -> None:
        self.layout, self.speed, self.pens = Layout(), "normal", []
        self.rehearsal, self.start_at = False, 0
        self.box = (0.0, 0.0, 0.0, 0.0)
        self.home = Layout()  # where the file puts it, or as close to that as the pen reaches

    # -- what is on it ----------------------------------------------------------

    async def open(self, source: Source) -> None:
        """Put a file on the page. A second one of the same name keeps its place."""
        options = dict(source.options)
        if source.kind == "test":
            by_id = {p.id: p for p in self.choice}
            tried = [by_id[p] for p in options["pens"]]
            options["pens"] = [p.for_engine() for p in tried]
        try:
            job = await work(lambda: a1pen.load(str(source.path), source.kind, **options))
        except a1pen.TooLong as error:
            raise Unreadable("Too long for one page") from error
        except Exception as error:  # the file is a stranger's: anything can be wrong with it
            log.warning("could not read %s: %s", source.name, error)
            raise Unreadable() from error
        points = [np.asarray(s.points, float) for s in job.strokes if len(s.points)]
        if not points:
            raise Unreadable("Nothing to draw in it")
        same = self.source is not None and self.source.name == source.name and self.source.kind == source.kind
        if not same:
            speed, rehearsal, pens = self.speed, self.rehearsal, self.pens
            self._clean()
            self.speed, self.rehearsal = speed, rehearsal
            # One pen in the file means any pen: keep the one chosen before.
            self.pens = pens if len(job.pens) == len(pens) == 1 else []
            self.program = None
        self.source, self.drawn = source, job
        if source.kind == "test":
            self.pens = tried
        elif len(self.pens) != len(job.pens):
            self.pens = [nearest(p.color, self.choice) for p in job.pens]
        everything = np.concatenate(points)
        self.box = (*everything.min(axis=0).tolist(), *everything.max(axis=0).tolist())
        self.home = self._home()
        if not same:
            self.layout = self.home
        self.version += 1
        self.replan()

    def _home(self) -> Layout:
        """Many forms print closer to the edge than the pen gets: moved a little, smaller only if that is not enough."""
        _, scale = a1pen.fit(self._with_pens(self.drawn.strokes), self.params)
        x0, y0, x1, y1 = self._safe()
        a, b, c, d = self.box
        half_w, half_h, mx, my = (c - a) / 2 * scale, (d - b) / 2 * scale, (a + c) / 2, (b + d) / 2
        dx = max(x0 - (mx - half_w), 0) + min(x1 - (mx + half_w), 0)
        dy = max(y0 - (my - half_h), 0) + min(y1 - (my + half_h), 0)
        return Layout(round(dx, 2), round(dy, 2), scale)

    def _safe(self) -> list[float]:
        """The rectangle with no clamp in it that every pen of the page can reach."""
        return list(a1pen.safe_area(self._with_pens([]), self.params))

    @property
    def is_pen_test(self) -> bool:
        return self.source is not None and self.source.kind == "test" and self.source.path.name == "pens"

    @property
    def order(self) -> list[RealPen]:
        """The pens as they come into the holder. Two colors given to one pen are drawn in one go."""
        return list(dict.fromkeys(self.pens))

    def _with_pens(self, strokes):
        order = self.order
        which = [order.index(p) for p in self.pens]
        if len(order) < len(self.pens):
            strokes = sorted((replace(s, pen=which[s.pen]) for s in strokes), key=lambda s: s.pen)
        return replace(self.drawn, strokes=strokes, pens=[p.for_engine() for p in order])

    def refuse(self, words: str) -> None:
        """What was just typed cannot be drawn: keep the picture, but it cannot be written."""
        self._change += 1
        self.program, self.problem, self.planning = None, words, False
        self.plan += 1
        self.on_change()

    def rechoose(self, choice: list[RealPen]) -> None:
        """The pens to choose from changed: one was measured, added or removed."""
        self.choice = choice
        by_id = {p.id: p for p in choice}
        self.pens = [by_id.get(p.id) or nearest(p.color, choice) for p in self.pens]
        self.replan()

    def refit(self, params) -> None:
        """The same page on another printer, or with the holder on another plate: it reaches elsewhere on the sheet."""
        if params == self.params:
            return
        self.params = params
        if self.drawn and not self.drawn.test:  # a test page is never moved
            was, self.home = self.home, self._home()
            if self.layout == was:
                self.layout = self.home
        self.replan()

    def clear(self) -> None:
        self.source = self.drawn = self.program = self._noted = None
        self.notes = []
        self.problem, self.planning = "", False
        self._clean()
        self._change += 1
        self.version += 1
        self.on_change()

    def set(self, *, layout: dict | None = None, speed: str | None = None, pens: list[str] | None = None,
            rehearsal: bool | None = None, start_at: int | None = None) -> None:
        before = self._how()
        if layout is not None:
            new = replace(self.layout, **{k: float(v) for k, v in layout.items()})
            if not all(map(math.isfinite, (new.dx, new.dy, new.scale, new.turn))):
                raise ValueError("layout")
            self.layout = replace(new, scale=min(max(new.scale, 0.05), 20.0), turn=new.turn % 360)
        if speed is not None:
            if speed not in a1pen.SPEEDS:
                raise ValueError("speed")
            self.speed = speed
        if pens is not None:
            by_id = {p.id: p for p in self.choice}
            if len(pens) != len(self.pens) or self.is_pen_test and pens != [p.id for p in self.pens]:
                raise ValueError("pens")
            if self.source.kind == "test":
                self.source = replace(self.source, options={"pens": pens})
            self.pens = [by_id[p] for p in pens]
        if rehearsal is not None:
            self.rehearsal = bool(rehearsal)
        if start_at is not None:
            self.start_at = min(max(int(start_at), 0), len(self.drawn.strokes) - 1)
        elif layout is not None or pens is not None:
            self.start_at = 0
        if self._how() != before:
            self.replan()

    def _how(self) -> tuple:
        return self.layout, self.speed, tuple(self.pens), self.rehearsal, self.start_at

    # -- planning ----------------------------------------------------------------

    def placed(self):
        """The Job as it lies on the sheet, with the pens that will write it."""
        x0, y0, x1, y1 = self.box
        middle = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
        strokes = [
            replace(s, points=self.layout.apply(np.asarray(s.points, float).reshape(-1, 2), middle).tolist())
            for s in self.drawn.strokes
        ]
        return self._with_pens(strokes)

    def replan(self) -> None:
        if self.drawn is None:
            return
        self._change += 1
        self.planning = True
        self.on_change()
        asyncio.ensure_future(self._replan(self._change))

    async def _replan(self, change: int) -> None:
        await asyncio.sleep(0.12)  # more changes are often on their way
        if change != self._change:
            return
        planned = await work(lambda: self.make() if change == self._change else None)
        if change != self._change:
            return
        program, problem = planned
        self.program, self.problem, self.planning = program, problem, False
        self.plan += 1
        self.on_change()
        await self._note(change)

    async def _note(self, change: int) -> None:
        """Say where a line is too fine for its pen. It takes a moment, so only once nothing changes,
        and not again when the drawing only moved."""
        if self._noted_now:
            return
        of = self._what_is_noted()
        await asyncio.sleep(0.5)
        if change != self._change or not self.drawn:
            return
        notes = await work(lambda: a1pen.notes(self.placed()) if change == self._change else None)
        if notes is None or change != self._change:
            return
        self._noted, self.notes = of, notes
        self.on_change()

    def make(self, homed: bool = False, film: bool | None = None):
        """The program for the page as it lies, or why there is none. `homed`: for a printer that knows where it is, with the
        first pen in its holder already; the page's own program never is that. `film`: with stops for a camera, or without."""
        job = self.placed()
        film = (self.film if film is None else film) and not self.rehearsal
        if self._outside(job):
            return None, "Part of it is out of reach"
        try:
            program = a1pen.plan(job, self.params, speed=self.speed, start_at=self.start_at, air=ABOVE if self.rehearsal else 0.0, homed=homed, photos="auto" if film else None)
            report = a1pen.check(program, self.params)
        except Exception:
            log.exception("could not plan %s", job.name)
            return None, "This page can’t be written"
        if not report.ok:
            log.warning("refused: %s", report)
            return None, "The safety check stopped this page"
        return program, ""

    def _outside(self, job) -> bool:
        for n, pen in enumerate(job.pens):
            points = [np.asarray(s.points, float) for s in job.strokes if s.pen == n and len(s.points)]
            if not points:
                continue
            x, y = np.concatenate(points).T
            rx0, ry0, rx1, ry1 = a1pen.reach_of(pen, self.params)
            out = (x < rx0) | (x > rx1) | (y < ry0) | (y > ry1)
            for x0, y0, x1, y1 in self.params.blocked:
                out |= (x > x0) & (x < x1) & (y > y0) & (y < y1)
            if out.any():
                return True
        return False

    def _reach(self) -> list[float]:
        """Where every pen of the page can get to."""
        held = [p.for_engine() for p in self.pens or self.choice[:1]]
        x0, y0, x1, y1 = zip(*(a1pen.reach_of(p, self.params) for p in held))
        return [max(x0), max(y0), min(x1), min(y1)]

    def recipe(self) -> dict:
        """All it takes to make this program again, as plain JSON."""
        s = self.source
        return {
            "source": {"path": str(s.path), "name": s.name, "kind": s.kind, "options": s.options, "sheets": s.sheets},
            "layout": vars(self.layout), "speed": self.speed, "pens": [p.id for p in self.pens],
            "rehearsal": self.rehearsal, "start_at": self.start_at,
        }

    async def make_again(self, recipe: dict) -> None:
        source = recipe["source"]
        await self.open(Source(**{**source, "path": Path(source["path"])}))
        rest = {k: recipe[k] for k in ("layout", "speed", "pens", "rehearsal")}
        self.set(**rest)
        self.set(start_at=recipe["start_at"])
        await self.planned()

    def follow(self, program) -> None:
        """Show this program, which the printer is running, whatever a new plan would say."""
        self.program, self.problem = program, ""
        self.plan += 1

    def let_go(self) -> None:
        """What was written is over: the page has its own program again, from the top."""
        self.start_at = 0
        self.replan()

    async def planned(self) -> None:
        while self.planning:
            await asyncio.sleep(0.05)

    @property
    def _noted_now(self) -> bool:
        return self._noted == self._what_is_noted()

    def _what_is_noted(self) -> tuple:
        return self.version, self.layout.scale, tuple(self.pens)

    # -- for the screen --------------------------------------------------------------

    def snapshot(self) -> dict:
        program, source = self.program, self.source
        return {
            "version": self.version,
            "plan": self.plan,
            "name": source.name if source else "",
            "kind": source.kind if source else "",
            "penTest": self.is_pen_test,
            "options": source.options if source else {},
            "sheets": source.sheets if source else 1,
            "strokes": len(self.drawn.strokes) if self.drawn else 0,
            "box": self.box,
            "layout": vars(self.layout),
            "home": vars(self.home),
            "safe": self._safe() if self.drawn else None,
            "speed": self.speed,
            "pens": [p.id for p in self.pens],
            "colors": [p.color for p in self.drawn.pens] if self.drawn else [],
            "order": [p.id for p in self.order],
            "notes": [{"pen": self.order[n["pen"]].id, "kind": n["kind"], "text": n["text"]} for n in self.notes] if self._noted_now else [],
            "rehearsal": self.rehearsal,
            "startAt": self.start_at,
            "reach": self._reach(),
            "blocked": self.params.blocked,
            "planning": self.planning,
            "problem": self.problem,
            "seconds": round(program.seconds) if program else None,
            "forFilm": round(program.for_photos) if program else 0,
            # The times it stands still for a person come on top of the writing.
            "waits": [[s.kind, s.seconds] for s in program.steps if s.waits] if program else [],
        }
