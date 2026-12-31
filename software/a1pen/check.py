"""The last gate: reads the finished G-code and refuses anything that could hit, push, heat or smear.

It trusts nothing from the planner. Where a pen may be in the holder, it assumes that one is.
"""
import math
from dataclasses import dataclass, field

import numpy as np

from .params import MAX_DRAW, STILL, WIPER, Box, Params
from .params import params as read_params
from .read import read

NOZZLE = Box("nozzle", -4, -4, 4, 4, 0.0)
GAP = 1.0            # mm between anything that moves and a clamp
TOUCH = 0.3          # the tip counts as down below this height over the paper
MAX_ACCEL, MAX_XY, MAX_Z = 12000.0, 500.0, 30.0
QUIET = {"G90": {}, "M17": {}, "M400": {}, "G392": {"S": 0}, "M412": {"S": 0}, "M104": {"S": 0}, "M140": {"S": 0}, "M106": {"S": 0},
         "M220": {"S": 100}, "M221": {"S": 100}, "G29.2": {"S": 0}, "M211": {"X": 0, "Y": 0, "Z": 0}, "M975": {"S": 1}, "M982.2": {"S": 1},
         "M1007": {"S": 0}}


@dataclass
class Problem:
    line: int
    what: str


@dataclass
class Report:
    problems: list = field(default_factory=list)
    seconds: float = 0.0
    waits: int = 0
    strokes: int = 0

    @property
    def ok(self):
        return not self.problems

    def __str__(self):
        if self.ok:
            return f"safe: {self.strokes} strokes, {self.waits} waits, {self.seconds / 60:.1f} minutes of moving"
        return "\n".join(f"line {p.line}: {p.what}" for p in self.problems[:20])


def _inside(x, y, rect, by=0.0):
    return rect[0] - by < x < rect[2] + by and rect[1] - by < y < rect[3] + by


def _hits(a, b, x0, y0, x1, y1):
    """Which moves from a to b (n x 2) pass through the rectangle."""
    t0, t1 = np.zeros(len(a)), np.ones(len(a))
    for k, lo, hi in ((0, x0, x1), (1, y0, y1)):
        d = b[:, k] - a[:, k]
        flat = np.abs(d) < 1e-9
        with np.errstate(divide="ignore", invalid="ignore"):
            u, w = (lo - a[:, k]) / d, (hi - a[:, k]) / d
        inside = (a[:, k] >= lo) & (a[:, k] <= hi)
        lo_t = np.where(flat, np.where(inside, -np.inf, np.inf), np.minimum(u, w))
        hi_t = np.where(flat, np.where(inside, np.inf, -np.inf), np.maximum(u, w))
        t0, t1 = np.maximum(t0, lo_t), np.minimum(t1, hi_t)
    return t0 <= t1


def check(program, setup=None, homed=False):
    """program: from plan(), or G-code as text. homed, for text: it goes on from where the last page ended, a pen in the holder;
    a program says so itself. Then it must begin with the head going straight up to load_z, and may never home or move relative."""
    text = program if isinstance(program, str) else program.gcode
    setup = setup or getattr(program, "params", None) or read_params()
    assert isinstance(setup, Params)
    run = read(text)
    out = Report([Problem(n, w) for n, w in run.problems], float(run.seconds.sum()))
    bad = lambda line, what: out.problems.append(Problem(int(line), what))
    homed = homed or getattr(program, "homed", False)
    pen_from = _order(run, setup, homed, out, bad)
    # How far forward the pen sits and how far below the nozzle its tip hangs: each pen's own when the whole program is given, else as in the numbers.
    dy, hangs = np.full(len(run.line), float(setup.pen_dy)), np.full(len(run.line), float(setup.tip_below))
    if not isinstance(program, str):
        held = program.pen[np.minimum(run.line, len(program.pen)) - 1]
        of = lambda each, otherwise: np.where(held >= 0, np.array(each)[np.maximum(held, 0)], otherwise)
        dy = of([setup.for_pen(p).pen_dy for p in program.job.pens], dy)
        hangs = of([setup.tip_below + p.lower for p in program.job.pens], hangs)
    _space(run, setup, homed, pen_from, dy, hangs, bad)
    if not isinstance(program, str):
        _ink(run, setup, program, pen_from, dy, hangs, bad, out)
    out.problems.sort(key=lambda p: p.line)
    return out


def _order(run, setup, homed, out, bad):
    """Commands one by one: only known ones, homing in the right order, waits in a safe place. Returns the move from which a pen may be in."""
    raised = xy = z = homed
    pen_from = 0 if homed else None
    settle = 0.0     # seconds still owed after a wait before anything may move
    layer = after_wait = None
    moves_seen = 0
    for e in run.events + [None]:
        upto = e.moves if e else len(run.line)
        for i in range(moves_seen, upto):
            n = run.line[i]
            sideways = not np.array_equal(run.a[i][:2], run.b[i][:2], equal_nan=True)
            if homed and not np.isfinite(run.a[i]).all() and not run.b[i][2] >= setup.load_z - 1e-6:
                bad(n, "moves before the head went up: only the last page says where it stands")
            if after_wait:
                bad(n, "moves within 4 seconds after a wait")
                after_wait = False
            if sideways and not xy:
                bad(n, "moves sideways before X and Y are homed")
            if not sideways and not xy and not raised:
                bad(n, "moves before the head was raised")
            if run.speed[i] <= 0 or run.speed[i] > MAX_XY:
                bad(n, f"speed {run.speed[i]:.0f} mm/s")
            if abs(np.nan_to_num(run.b[i][2] - run.a[i][2])) > 1e-6 and not sideways and run.speed[i] > MAX_Z:
                bad(n, f"{run.speed[i]:.0f} mm/s up or down")
        moves_seen = upto
        if e is None:
            break
        n, w = e.line, e.words
        if e.code in QUIET and w == QUIET[e.code]:
            pass
        elif e.code == "G91" and not w:
            if pen_from is not None:
                bad(n, "relative moves when a pen may be in the holder")
        elif e.code == "M400" and w == {"U": 1.0} or e.code == "G4" and set(w) == {"S"} and w["S"] >= 15:
            out.waits += 1
            if e.code == "M400" and not setup.wiper_clear:
                bad(n, "the printer's own pause parks the head at the left wiper, and nobody has shown yet that the holder clears it: use timed waits")
            after_wait, settle = True, 4.0
            if z:
                if pen_from is None:
                    pen_from = e.moves
                p = e.pos
                if any(math.isnan(v) for v in p) or p[2] < setup.lift_z - 1e-6:
                    bad(n, "waits for a person with the head low")
                elif any(_inside(p[0] + setup.pen_dx, p[1] + v, setup.lies, 2.0) for _, v in setup.dy_by_barrel):
                    bad(n, "waits for a person with the pen over the sheet")
        elif e.code == "G4" and set(w) == {"S"} and 0 <= w["S"] < 15 and after_wait:
            settle -= w["S"]
            if settle <= 0:
                after_wait = False
        elif e.code == "G4" and w == {"S": STILL}:
            if not (np.allclose(e.pos[:2], setup.rest, atol=1e-3) and e.pos[2] >= setup.load_z - 1e-6):
                bad(n, "stands still for a picture somewhere other than high over the place where a page ends")
        elif e.code == "M73":
            if "L" in w:
                if layer is not None and w["L"] != layer + 1:
                    bad(n, "progress marks do not count up by one")
                layer = w["L"]
        elif e.code == "G380":
            if xy or z or w.get("S") not in (2.0, 3.0) or not (w.get("Z") == 40.0 or raised and w.get("Z") == -15.0):
                bad(n, "a move until something stops it, other than the first lift of the head")
            raised = raised or w.get("Z") == 40.0
            if after_wait:
                bad(n, "moves within 4 seconds after a wait")
        elif e.code == "G28":
            if pen_from is not None:
                bad(n, "homes when a pen may be in the holder")
            elif not raised:
                bad(n, "homes before the head was raised: the board is on the bed")
            elif w == {"X": None}:
                xy = True
            elif w == {"Z": None, "P": 0.0, "T": 300.0}:
                last = run.b[e.moves - 1] if e.moves else (math.nan,) * 3
                at = tuple(last[:2])
                if not xy:
                    bad(n, "homes Z before X and Y")
                elif at != tuple(setup.home) or at[1] < setup.lies[3] + 5 or any(_inside(*at, (c.x0, c.y0, c.x1, c.y1), 5) for c in (*setup.clamps, setup.board_box)):
                    bad(n, "homes Z somewhere other than the bare plate behind the sheet")
                z = True
            else:
                bad(n, "a kind of homing this program does not use")
        elif e.code == "M204" and set(w) == {"S"} and 0 < w["S"] <= MAX_ACCEL:
            pass
        elif e.code == "M201" and all(0 < v <= (1500 if k == "Z" else MAX_ACCEL) for k, v in w.items()):
            pass
        elif e.code == "M203" and w == {"X": 500.0, "Y": 500.0, "Z": 30.0}:
            pass
        elif e.code == "M205" and all(0 < v <= 10 for v in w.values()):
            pass
        else:
            bad(n, f"a command this program does not use: {e.code} {w}")
    if not z:
        bad(len(run.line), "never homes")
    return len(run.line) if pen_from is None else pen_from


def _space(run, setup, homed, pen_from, dy, hangs, bad):
    """Where nozzle, holder and pen go, from the moment their place is known."""
    known = 0 if homed else next((e.moves for e in run.events if e.code == "G28" and "Z" in e.words), len(run.line))
    a, b, line, speed, dy, hangs = (v[known:] for v in (run.a, run.b, run.line, run.speed, dy, hangs))
    if not len(a):
        return
    # Where that is: the end of the last page, or the homing spot, where the last moves before G28 Z went.
    start = (*setup.rest, setup.load_z) if homed else (*setup.home, 0.0)
    a, b = (np.where(np.isfinite(v), v, start) for v in (a, b))
    low = np.minimum(a[:, 2], b[:, 2])
    sideways = np.abs(b[:, :2] - a[:, :2]).max(1) > 1e-6
    slow = lambda mask, what: [bad(n, what) for n in line[mask][:3]]
    x0, y0, x1, y1 = setup.nozzle
    slow((b[:, 0] < x0 - 1e-6) | (b[:, 0] > x1 + 1e-6) | (b[:, 1] < y0 - 1e-6) | (b[:, 1] > y1 + 1e-6), "the nozzle leaves its safe area")
    slow((b[:, 2] < 0) | (b[:, 2] > setup.nozzle_top), "the head goes too low or too high")
    slow(sideways & (low < setup.paper_top + 1.5), "the nozzle comes too close to the paper")
    for c in (*setup.clamps, WIPER, setup.board_box):
        for part in (NOZZLE, *setup.parts):
            near = _hits(a, b, c.x0 - part.x1 - GAP, c.y0 - part.y1 - GAP, c.x1 - part.x0 + GAP, c.y1 - part.y0 + GAP)
            slow(near & (low + part.top < c.top + GAP), f"the {part.name} hits the {c.name}")
    pen = np.arange(known, len(run.line)) >= pen_from
    tip = low - hangs
    lowest = low - np.maximum(hangs, setup.tip_below)  # if a pen that is said to hang higher does not
    offset = np.stack([np.full(len(a), setup.pen_dx), dy], 1)
    pa, pb = a[:, :2] + offset, b[:, :2] + offset
    for c in (*setup.clamps, WIPER):
        g = c.grown(setup.pen_radius)
        slow(pen & (lowest < c.top + GAP) & _hits(pa, pb, g.x0, g.y0, g.x1, g.y1), f"the pen hits the {c.name}")
    slow(pen & (setup.paper_top - lowest > setup.float_up - 0.5), "the pen is pushed further up than it floats")
    down = pen & (tip < setup.paper_top + TOUCH - 1e-4)
    slow(down & sideways & (speed > MAX_DRAW + 1e-6), f"draws faster than {MAX_DRAW:.0f} mm/s")
    w, h = setup.sheet
    e = setup.edge - 1e-6
    for p in (pa, pb):
        x, y = setup.pen_to_sheet(p[:, 0], p[:, 1])
        slow(down & ((x < e) | (y < e) | (x > w - e) | (y > h - e)), "the pen is down beside the sheet")
    high = np.maximum(a[:, 2], b[:, 2]) - hangs
    slow(down & sideways & (np.abs(b[:, 2] - a[:, 2]) > 1e-6) & (high > setup.paper_top), "the pen lands or lifts while it moves sideways")
    if len(b) and b[-1, 2] < setup.lift_z:
        bad(line[-1], "ends with the pen low")


def _ink(run, setup, program, pen_from, dy, hangs, bad, out):
    """What lands on the paper is the job, all of it and nothing else."""
    job = program.job
    tip = np.minimum(run.a[:, 2], run.b[:, 2]) - hangs - program.air
    down = (np.arange(len(run.line)) >= pen_from) & (tip < setup.paper_top + TOUCH - 1e-4) & np.isfinite(tip)
    drawn, now = [], None
    on_sheet = lambda i, p: setup.pen_to_sheet(p[0] + setup.pen_dx, p[1] + dy[i])
    for i in np.nonzero(down)[0]:
        a, b = run.a[i], run.b[i]
        still = abs(b[0] - a[0]) < 1e-6 and abs(b[1] - a[1]) < 1e-6
        if still:
            if b[2] < a[2] and now is not None:
                pass  # further down after it touched
            elif b[2] < a[2]:
                now = [on_sheet(i, b)]
                drawn.append((run.line[i], now))
            else:
                now = None
        elif now is None:
            bad(run.line[i], "moves sideways with the pen on the paper, outside any stroke")
            return
        else:
            now.append(on_sheet(i, b))
    want = [(s.points, job.pens[s.pen]) for s in job.strokes[program.start_at:] if len(s.points) and (s.tip is None or s.tip < TOUCH)]
    out.strokes = len(want)
    extra = [(t, None) for t in program.ticks]
    if len(drawn) != len(want) + len(extra):
        bad(len(program.lines), f"draws {len(drawn)} strokes, the page has {len(want)} and {len(extra)} test ticks")
        return
    k = 0
    for n, points in drawn:
        if k < len(want) and _same(*want[k], points):
            k += 1
        elif not any(_same(t, None, points) or any(_same(t, p, points) for p in job.pens) for t, _ in extra):
            bad(n, "draws something that is not on the page")
            return


def _same(points, pen, drawn):
    """The planner leaves out points closer together than half a hundredth, so the ends and the length are compared."""
    p, q = np.array(points, float) - ((pen.right, pen.down) if pen else (0, 0)), np.array(drawn)
    long = lambda r: float(np.hypot(*np.diff(r, axis=0).T).sum())
    return np.abs(p[0] - q[0]).max() < 0.02 and np.abs(p[-1] - q[-1]).max() < 0.02 and abs(long(p) - long(q)) < 0.02 + 0.002 * long(p)
