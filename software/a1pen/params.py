"""Where everything is: read from params.json in the printer's own folder. Bed mm (the printer's own X and Y), heights above the bare plate.

The sheet lies upright, its top edge at the back of the bed, or sideways, its top edge at the left; which one follows from
the place params.json gives it.
"""
import json
import os
from dataclasses import dataclass, field, replace
from pathlib import Path

HERE = Path(__file__).parent
SHARED = HERE.parents[1] / "printers" / "bambu-lab-a1" / "params.json"  # the one printer there is so far
MAX_DRAW = 250.0  # mm/s: the fastest any line may be drawn, half of what the printer moves at
STILL = 4  # s it stands still for a picture: the A1's camera sends one every 2.8 s or so, now and then only after 5
MOUNTS = {"clip-on": "clip_on_plate", "flat": "plate"}  # what the holder is screwed to, and where params.json has it
MOUNT = "clip-on"  # unless told: the one the first real pages were drawn with


@dataclass(frozen=True)
class Box:
    name: str
    x0: float
    y0: float
    x1: float
    y1: float
    top: float  # mm above the plate

    def grown(self, by):
        return Box(self.name, self.x0 - by, self.y0 - by, self.x1 + by, self.y1 + by, self.top)


WIPER = Box("wiper pad", 15, 257, 70, 275, 6)  # on every A1, behind the plate at the back left; its height is a guess


@dataclass(frozen=True)
class Params:
    pen_dx: float            # pen tip from the nozzle, bed mm
    pen_dy: float            # for the pen it is set to, see for_pen()
    dy_by_barrel: tuple      # (barrel, dy) pairs: a thicker pen sits further forward
    tip_below: float         # the hanging tip below the nozzle
    float_up: float          # how far the pen can be pushed up from there
    press: dict              # how far it is pushed up while it writes, by kind of pen
    lies: tuple              # the sheet on the bed: x0, y0, x1, y1
    upright: bool
    board: float             # writing board, mm above the plate
    backing: float           # card or paper under the page
    paper: float
    clamps: tuple            # Box, in bed mm
    board_box: Box           # the board itself, with the paper on it
    parts: tuple             # Box around the nozzle, one for each part on the head; top is its LOWEST point above the nozzle's tip
    pen_radius: float        # of the pen near its tip, at the height of the clamps
    nozzle: tuple = (0.0, -0.5, 256.0, 262.5)  # where Bambu's own programs take the nozzle, short of the wiper and the cutter
    nozzle_top: float = 200.0
    home: tuple = (128.0, 261.0)  # the plate's bare back tab, midway between the hooks; Bambu's own start homes Z 10 mm beside it
    load: tuple = (128.0, 0.0)    # nozzle here to change pens: the bed is back, the holder at the front, not over the sheet
    rest: tuple = (128.0, 250.0)  # nozzle here, at load_z, when a page is done: the bed is forward
    wiper_clear: bool = False     # the holder was seen to pass the wiper at X -48
    stiffness: float = 0.45       # N/mm of the holder's spring; only the simulation uses it
    edge: float = 1.5        # keep the tip this far inside the sheet
    source: str = field(default="", compare=False)
    guessed: tuple = field(default=(), compare=False)

    def for_pen(self, pen):
        """The same machine with this pen in the holder."""
        pairs = sorted(self.dy_by_barrel)
        (a, u), (b, v) = pairs[0], pairs[-1]
        for lo, hi in zip(pairs, pairs[1:]):
            if lo[0] <= pen.barrel_mm <= hi[0]:
                (a, u), (b, v) = lo, hi
        dy = u if a == b else u + (v - u) * (pen.barrel_mm - a) / (b - a)
        return replace(self, pen_dy=round(dy, 2))

    @property
    def paper_top(self):
        return self.board + self.backing + self.paper

    def tip_z(self, height):
        """Nozzle height that puts the tip this far above the paper; below zero the pen is pushed up in its holder."""
        return self.paper_top + self.tip_below + height

    @property
    def most_press(self):
        """How far a pen may be pushed up: a little less than its holder gives."""
        return self.float_up - 0.6

    def press_of(self, pen):
        """How far this pen is pushed up: what was found for it, or for its kind. Within what its holder gives, even if it hangs no higher than any other after all."""
        found = self.press.get(pen.kind, self.press["ballpoint"]) if pen.press is None else pen.press
        return min(found, self.most_press + min(pen.lower, 0.0))

    @property
    def lift_z(self):
        """Nozzle height with everything under the head clear of everything on the bed."""
        tallest = max([c.top for c in self.clamps] + [self.paper_top])
        return tallest + max(self.tip_below, *(-p.top for p in self.parts)) + 4.0

    @property
    def load_z(self):
        return self.lift_z + 40.0

    @property
    def sheet(self):
        """Width and height of the page."""
        x0, y0, x1, y1 = self.lies
        return (x1 - x0, y1 - y0) if self.upright else (y1 - y0, x1 - x0)

    def sheet_to_bed(self, x, y):
        """Nozzle position that puts the pen on this point of the sheet."""
        x0, y0, _, y1 = self.lies
        px, py = (x0 + x, y1 - y) if self.upright else (x0 + y, y0 + x)
        return px - self.pen_dx, py - self.pen_dy

    def bed_to_sheet(self, X, Y):
        return self.pen_to_sheet(X + self.pen_dx, Y + self.pen_dy)

    def pen_to_sheet(self, px, py):
        """The point of the sheet under a pen at this place on the bed; numbers or arrays."""
        x0, y0, _, y1 = self.lies
        return (px - x0, y1 - py) if self.upright else (py - y0, px - x0)

    def _rect_on_sheet(self, x0, y0, x1, y1):
        """A rectangle of pen positions in bed mm, as a rectangle on the sheet."""
        (ax, ay), (bx, by) = self.pen_to_sheet(x0, y0), self.pen_to_sheet(x1, y1)
        return min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)

    @property
    def reach(self):
        """Where the pen it is set to can get to on the sheet: x0, y0, x1, y1 in sheet mm."""
        nx0, ny0, nx1, ny1 = self.nozzle
        a = self._rect_on_sheet(nx0 + self.pen_dx, ny0 + self.pen_dy, nx1 + self.pen_dx, ny1 + self.pen_dy)
        w, h = self.sheet
        return max(a[0], self.edge), max(a[1], self.edge), min(a[2], w - self.edge), min(a[3], h - self.edge)

    @property
    def blocked(self):
        """Clamps as the pen meets them: rectangles in sheet mm the tip must stay out of while it is low."""
        return [self._rect_on_sheet(b.x0, b.y0, b.x1, b.y1) for b in (c.grown(self.pen_radius) for c in self.clamps)]


def params(path=None, mount=MOUNT):
    """The shared numbers, for a holder on this mount (one of MOUNTS); what the design has not settled yet comes from placeholder.json and is listed in .guessed."""
    path = Path(path or os.environ.get("A1PEN_PARAMS") or (SHARED if SHARED.exists() else HERE / "placeholder.json"))
    d, back = json.loads(path.read_text()), json.loads((HERE / "placeholder.json").read_text())
    guessed = []

    def get(group, key):
        if key in d.get(group, {}):
            return d[group][key]
        if path.name != "placeholder.json":
            guessed.append(f"{group}.{key}")
        return back[group][key]

    clamps = d.get("clamps") or guessed.append("clamps") or back["clamps"]
    (x0, x1), (y0, y1) = get("sheet", "x"), get("sheet", "y")
    upright = y1 - y0 > x1 - x0
    pen, holder, adapter = d.get("pen", {}), d.get("holder", {}), d.get("adapter", {})
    forward = d.get(MOUNTS[mount], {}).get("forward", 0.0)  # how far the holder and all on it stand in front of the head's cover
    if "dy_examples" in pen:
        by_barrel = tuple((float(k), float(v) - forward) for k, v in pen["dy_examples"].items())
    else:
        by_barrel = ((8.0, get("pen", "dy")),)
    m = d.get("board", {})
    if "front" in m:
        (bx0, bx1), (_, by1) = m["middle"]["lies_x"], m["middle"]["lies_y"]
        board_box = Box("board", bx0, m["front"]["y"][0], bx1, by1, 0.0)
    else:
        board_box = Box("board", *get("board", "box"), 0.0)
    top = get("board", "thickness") + get("board", "backing") + get("sheet", "thickness")
    if "z" in holder and "z" in adapter:  # the real holder: its own box, and the adapter with the thickest pen in front of it
        front = min(v for _, v in by_barrel) - max(b for b, _ in by_barrel) / 2 - 28  # and the clamping screw's head
        half = adapter.get("back_half_width", 13) + 1
        parts = (Box("holder", holder["x"][0], holder["y"][0] - forward, holder["x"][1], 0.0, holder["z"][0]),
                 Box("adapter", pen["dx"] - half, front, pen["dx"] + half, holder["y"][0] - forward, adapter["z"][0]))
        ducts = d.get("machine", {}).get("ducts")
        if ducts:
            parts += (Box("air duct", ducts["x"][0], ducts["front_y"], ducts["x"][1], 20.0, ducts["z"][0]),)
    else:
        parts = (Box("holder", *back["holder"]["box"], back["holder"]["bottom_above_nozzle"]),)
        guessed.append("holder")
    return Params(
        pen_dx=get("pen", "dx"), pen_dy=by_barrel[0][1], dy_by_barrel=by_barrel,
        # Its own weight pulls the pen down a little in the spring holder.
        tip_below=get("pen", "tip_below_nozzle") + pen.get("rests_down", 0.0), float_up=pen.get("float_up", back["pen"]["float"]) + pen.get("rests_down", 0.0),
        press={k: v for k, v in get("pen", "press").items() if not k.startswith("_")}, pen_radius=get("pen", "radius_low"), lies=(x0, y0, x1, y1), upright=upright,
        load=(250.0, 0.0) if upright else (128.0, 0.0), nozzle=(0.0, -0.5, 256.0, 262.5) if upright else (-13.0, -0.5, 256.0, 262.5),
        board_box=replace(board_box, top=top), board=get("board", "thickness"), backing=get("board", "backing"), paper=get("sheet", "thickness"),
        clamps=tuple(Box(c["name"], *c["box"], c["top"]) for c in clamps), parts=parts,
        wiper_clear=holder.get("clears_wiper", False), source=str(path.name), guessed=tuple(dict.fromkeys(guessed)),
        stiffness=pen.get("stiffness_n_per_mm", 0.45))
