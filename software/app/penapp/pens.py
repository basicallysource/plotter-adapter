"""The pens a person can choose from: some we guess, their own, and what was measured of each.

`pens.json` in the app's folder takes the place of the first list once a pen
was added, changed or measured.
"""

from __future__ import annotations

import json
import re
import secrets
from dataclasses import asdict, dataclass, replace
from datetime import date
from pathlib import Path

from .engine import a1pen


@dataclass(frozen=True)
class RealPen:
    id: str
    name: str
    kind: str  # one of a1pen.PENS: how fast it may go, how far it is pressed
    color: str
    width: float  # mm on the paper
    barrel: float  # its thickness where it is held, mm: a thicker pen sits further forward
    # Where its tip really is, against where it should be, mm. From the corners and heights pages.
    right: float = 0.0
    down: float = 0.0
    lower: float = 0.0
    # Read off its strip of the pen test, and when. Until then its kind says.
    speed: float | None = None  # mm/s its ink follows
    smallest: float | None = None  # mm, the smallest letter that can be read
    soaks: bool | None = None  # it blots when it stands: it has to land while it moves
    tested: str = ""
    press: float | None = None  # mm it is pushed up in the holder while it writes; None: as its kind

    def for_engine(self):
        """This pen as the engine knows its kind, with all that is known of this one."""
        kind = a1pen.PENS[self.kind]
        return replace(
            kind, name=self.name, kind=self.kind, color=self.color, width_mm=self.width, barrel_mm=self.barrel, press=self.press,
            right=self.right, down=self.down, lower=self.lower,
            top_speed=self.speed or kind.top_speed,
            smallest_mm=self.smallest or kind.smallest_mm,
            soaks=kind.soaks if self.soaks is None else self.soaks,
        )

    def shown(self) -> dict:
        """For the window: with what its kind says where nothing was measured."""
        kind = a1pen.PENS[self.kind]
        return {**asdict(self), "speed": self.speed or kind.top_speed, "smallest": round(self.smallest or 3 * self.width, 1)}


FRAME = a1pen.FRAME  # mm from the edge of the sheet to the frame on the corners page
THINNEST, THICKEST = 7.0, 18.5  # mm, a barrel that one of the three adapters holds
LEAST_PRESS = 0.3  # mm
MOST = 60

PENS = [
    RealPen("blue-ballpoint", "Blue ballpoint", "ballpoint", "#1f3a93", 0.35, 8.0),
    RealPen("black-ballpoint", "Black ballpoint", "ballpoint", "#22232a", 0.35, 8.0),
    RealPen("black-gel", "Black gel pen", "gel", "#1b1b22", 0.5, 10.5),
    RealPen("black-felt", "Black felt tip", "felt tip", "#111114", 0.5, 9.0),
    RealPen("red-felt", "Red felt tip", "felt tip", "#c0272d", 0.5, 9.0),
    RealPen("green-felt", "Green felt tip", "felt tip", "#1f7a4d", 0.5, 9.0),
    RealPen("black-marker", "Black marker", "marker", "#0c0c0e", 1.0, 12.0),
]


def pens(local: Path) -> list[RealPen]:
    path = local / "pens.json"
    return [RealPen(**p) for p in json.loads(path.read_text())] if path.exists() else PENS


def save(local: Path, choice: list[RealPen]) -> None:
    new = local / "pens.new"
    new.write_text(json.dumps([asdict(p) for p in choice], indent=2) + "\n")
    new.replace(local / "pens.json")


def written_down(choice: list[RealPen], pen: str, params, *, name: str, kind: str, color: str, barrel: float, press: float | None) -> list[RealPen]:
    """The list with a new pen at its top (`pen` is ""), or with one of them changed."""
    name = " ".join(name.split())[:MOST]
    if not name or kind not in a1pen.PENS or not re.fullmatch(r"#[0-9a-f]{6}", color.lower()) or not THINNEST <= barrel <= THICKEST:
        raise ValueError("pen")
    if press is not None and not LEAST_PRESS <= press <= params.most_press:
        raise ValueError("press")
    told = {"name": name, "kind": kind, "color": color.lower(), "barrel": round(barrel, 2), "press": press and round(press, 2)}
    if not pen:
        return [RealPen(id=secrets.token_hex(4), width=a1pen.PENS[kind].width_mm, **told), *choice]

    def changed(p: RealPen) -> RealPen:
        if p.kind != kind:  # another kind of pen: what was read off the old one means nothing
            p = replace(p, width=a1pen.PENS[kind].width_mm, speed=None, smallest=None, soaks=None, tested="")
        return replace(p, **told)

    if pen not in [p.id for p in choice]:
        raise ValueError("pen")
    return [changed(p) if p.id == pen else p for p in choice]


def measured(pen: RealPen, *, left: float, top: float, highest: float, barrel: float) -> RealPen:
    """The pen after its test pages: how far the frame came out from the left and
    the top edge, and the number beside the highest line that shows.

    The pages were written with what was known before, so what they show adds to it.
    """
    if not all(abs(v) <= 15 for v in (left - FRAME, top - FRAME)) or abs(highest) > 3 or not 5 <= barrel <= 20:
        raise ValueError("measured")
    return replace(pen, barrel=round(barrel, 2), right=round(pen.right + left - FRAME, 2),
                   down=round(pen.down + top - FRAME, 2), lower=round(pen.lower + highest, 2))


def read_off(pen: RealPen, answers: dict) -> RealPen:
    """The pen after its strip of the pen test: width, speed, smallest letter, and how it lands."""
    if not answers:
        return pen
    now = a1pen.measured(pen.for_engine(), answers)
    return replace(pen, width=now.width_mm, speed=now.top_speed, smallest=now.smallest_mm, soaks=now.soaks, tested=date.today().isoformat())


def nearest(color: str, choice: list[RealPen]) -> RealPen:
    """The pen whose ink is closest to a color asked for; among inks nobody can tell apart, the first."""
    want = _rgb(color)
    return min(choice, key=lambda p: sum((a - b) ** 2 for a, b in zip(want, _rgb(p.color))) // 1500)


def _rgb(color: str) -> tuple[int, ...]:
    digits = color.lstrip("#")
    if len(digits) == 3:
        digits = "".join(c * 2 for c in digits)
    try:
        return tuple(int(digits[i : i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return (0, 0, 0)
