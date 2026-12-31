"""What gets drawn: strokes on a sheet, in sheet mm, x across from the left edge and y down from the top edge."""
import colorsys
import math
from dataclasses import dataclass, field

LETTER = (215.9, 279.4)


KINDS = ("ballpoint", "gel", "felt tip", "marker")


@dataclass
class Pen:
    name: str = "ballpoint"
    color: str = "#1f3a93"
    width_mm: float = 0.35
    barrel_mm: float = 8.0    # thickness where it is held: sets how far forward it sits
    top_speed: float = 110.0  # mm/s before its ink stops following
    kind: str = ""            # one of PENS; from the name if that is one, else a ballpoint. The name is free.
    smallest_mm: float | None = None  # smallest letters it writes well, height of a small x; None: 3 times its width
    press: float | None = None  # mm the holder goes on down after the tip touches; None: params.json says
    soaks: bool = False       # leaves a blot when it stands still: it lands and lifts while it moves
    # Where this pen's tip really is, from the cross and height test pages: sheet mm to the right, sheet mm down, mm lower
    # than it should hang.
    right: float = 0.0
    down: float = 0.0
    lower: float = 0.0

    def __post_init__(self):
        if not self.kind:
            self.kind = self.name if self.name in KINDS else "ballpoint"

    @property
    def called(self):
        """The pen in words: with its color, if its name is only its kind."""
        return f"{color_word(self.color)} {self.name}" if self.name in KINDS else self.name

    @property
    def smallest(self):
        return self.smallest_mm or 3 * self.width_mm


# Line widths and top speeds are makers' and plotter users' figures, not measured here.
PENS = {
    "ballpoint": Pen(),
    "gel": Pen("gel", "#1b1b22", 0.5, 10.5, 65, soaks=True),
    "felt tip": Pen("felt tip", "#c4321f", 0.5, 9.0, 120, soaks=True),
    "marker": Pen("marker", "#14532d", 1.0, 12.0, 200, soaks=True),
}


def color_word(color):
    """"#c4321f" -> "red": to tell pens apart in words."""
    r, g, b = (int(color[i : i + 2], 16) / 255 for i in (1, 3, 5))
    h, light, s = colorsys.rgb_to_hls(r, g, b)
    if light < 0.13 or s < 0.12:
        return "black" if light < 0.3 else "gray" if light < 0.85 else "white"
    if 15 <= h * 360 < 45 and light < 0.35:
        return "brown"
    for top, word in ((14, "red"), (42, "orange"), (68, "yellow"), (165, "green"), (195, "teal"), (255, "blue"), (290, "purple"), (335, "pink"), (361, "red")):
        if h * 360 < top:
            return word


@dataclass
class Stroke:
    points: list
    pen: int = 0
    tip: float | None = None  # height of the tip over the paper, mm, instead of pressing on it; for the height test page
    speed: float | None = None    # mm/s for this line, over the pen's top_speed, never over the machine's MAX_DRAW
    soaks: bool | None = None     # lands moving (True) or standing (False), whatever its pen does
    letter: float | None = None   # height of a small x in mm, if this line is part of a word

    @property
    def length(self):
        return sum(math.dist(a, b) for a, b in zip(self.points, self.points[1:]))


@dataclass
class Job:
    name: str
    strokes: list
    pens: list = field(default_factory=lambda: [Pen()])
    sheet: tuple = LETTER
    test: str = ""  # which test page this is; those are never moved or scaled

    @property
    def ink(self):
        return sum(s.length for s in self.strokes)

    def as_dict(self):
        return {"name": self.name, "sheet": list(self.sheet), "pens": [vars(p) for p in self.pens],
                "strokes": [{"pen": s.pen, "points": [[round(float(x), 3), round(float(y), 3)] for x, y in s.points]} for s in self.strokes]}
