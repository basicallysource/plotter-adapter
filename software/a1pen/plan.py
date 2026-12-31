"""Strokes to the A1's G-code, with what every line of it does and when.

Commands come from Bambu's own A1 start and end programs (Bambu Studio, dated 2026-05-13); the words after a semicolon
in capitals are theirs. What is left out on purpose: heating, purging, wiping, bed mesh, vibration test, filament moves.
"""
import math
from dataclasses import asdict, dataclass

import numpy as np
from scipy.spatial import cKDTree

from .motion import durations
from .job import Stroke
from .params import MAX_DRAW, STILL, Params
from .fit import reach_of
from .params import params as read_params

MARK_EVERY = 6.0        # seconds of writing between two progress marks
HOME_XY, HOME_Z = 15.0, 25.0  # guesses: nobody here has timed them
SHORT = 8.0  # mm: a shorter line, and any letter, is pressed down before it starts. Easing in takes 1.5 mm, which is most of a small letter: on the first real page they broke up
WAIT_SECONDS = {"empty holder": 20, "same pen": 15, "load pen": 120, "swap pen": 120, "check dot": 45}
GRACE = ("empty holder", "same pen")  # a last moment to stop it: nobody has to do anything
SETTLE = 4              # seconds after every wait before anything moves
LONGER, LONGEST, FEWEST = 0.25, 180.0, 4  # stops for pictures: at most this share of the writing, and never more seconds; a short page still gets a few


@dataclass(frozen=True)
class Speed:
    name: str
    draw: float      # mm/s on the paper
    travel: float    # mm/s above it
    curve: float     # mm/s2 sideways in a bend: sets the speed of small letters
    accel_x: float   # the head
    accel_y: float   # the bed, which carries board and sheet
    travel_accel: float
    corner: float    # mm/s an axis may jump at a corner (M205)
    hop: float       # tip above the paper between strokes, mm
    clear: float     # from this height on it already moves sideways while it rises
    z: float         # mm/s up and down
    land: float      # mm/s when the tip touches


SPEEDS = {
    "careful": Speed("careful", 40, 120, 700, 1000, 800, 1500, 4, 2.0, 2.0, 20, 12),
    "normal": Speed("normal", 90, 250, 2000, 3000, 2500, 4000, 7, 1.3, 0.8, 30, 20),
    "fast": Speed("fast", 200, 400, 4500, 6000, 4500, 8000, 9, 1.0, 0.5, 30, 30),
}
Z_ACCEL, JERK_Z = 1500.0, 3.0


@dataclass
class Step:
    line: int
    kind: str      # "empty holder" | "same pen" | "load pen" | "check dot" | "swap pen" | "remove pen"
    text: str
    pen: int | None = None
    waits: bool = True
    layer: int = 0      # the layer number the printer shows while it waits
    seconds: int = 0    # how long it waits by itself; 0: until Resume


@dataclass
class Shot:
    """It stands still for a picture, with the whole sheet in the camera's view."""
    line: int
    layer: int      # the layer number the printer shows meanwhile


@dataclass
class Mark:
    seconds: float
    phase: str
    stroke: int | None
    mm: float
    pen: int | None
    layer: int


class Program:
    """G-code and its meaning. The arrays have one entry a line; line numbers start at 1, so line n is at index n - 1."""

    def __init__(self, job, speed, setup, lines, rows, steps, shots, waits, start_at, air, homed):
        self.job, self.speed, self.params, self.lines, self.steps, self.shots, self.waits = job, speed, setup, lines, steps, shots, waits
        self.start_at, self.air, self.homed = start_at, air, homed
        self.for_photos = 0.0    # seconds that the stops for pictures take
        cols = list(zip(*rows))
        self.seconds_at = np.cumsum(np.array(cols[0], float))
        self.phase = list(cols[1])
        self.stroke = np.array(cols[2], int)     # -1: none
        self.mm = np.array(cols[3], float)
        self.pen = np.array(cols[4], int)        # -1: none
        self.xyz = np.array(cols[5], float)      # the nozzle, bed mm; nan before homing
        self.layer = np.array(cols[6], int)

    @property
    def gcode(self):
        return "\n".join(self.lines) + "\n"

    @property
    def seconds(self):
        return float(self.seconds_at[-1])

    @property
    def layers(self):
        return int(self.layer.max())

    @property
    def marks(self):
        none = lambda v: None if v < 0 else int(v)
        return [Mark(float(t), p, none(s), float(m), none(q), int(n))
                for t, p, s, m, q, n in zip(self.seconds_at, self.phase, self.stroke, self.mm, self.pen, self.layer)]

    def inked(self, line):
        """(stroke, mm): the strokes before it are on the paper, and this one up to mm."""
        i = min(max(line, 1), len(self.lines)) - 1
        return max(int(self._done_stroke[i]), 0), float(self._done_mm[i])

    def at(self, seconds):
        return int(min(np.searchsorted(self.seconds_at, seconds), len(self.lines) - 1)) + 1

    def head(self, line):
        return tuple(self.xyz[min(max(line, 1), len(self.lines)) - 1])

    def line_of_layer(self, layer):
        """First line that belongs to this progress mark."""
        return int(min(np.searchsorted(self.layer, layer), len(self.lines) - 1)) + 1

    def as_dict(self):
        return {"job": self.job.as_dict(), "speed": asdict(self.speed), "waits": self.waits, "homed": self.homed, "seconds": self.seconds, "layers": self.layers,
                "steps": [asdict(s) for s in self.steps], "shots": [asdict(s) for s in self.shots], "gcode": self.gcode,
                "lines": {"seconds": np.round(self.seconds_at, 3).tolist(), "phase": self.phase, "stroke": self.stroke.tolist(),
                          "mm": np.round(self.mm, 2).tolist(), "pen": self.pen.tolist(), "layer": self.layer.tolist(),
                          "xyz": [[None if math.isnan(v) else round(v, 3) for v in p] for p in self.xyz.tolist()]}}


class Writer:
    """Collects the moves first, since progress marks need the time and the time needs all moves."""

    def __init__(self, setup, speed, air):
        self.p, self.v, self.air = setup, speed, air
        self.ops = []        # (kind, ...) in order
        self.pos = (math.nan,) * 3
        self.pen = -1
        self.accel = 0.0

    def say(self, text, phase="start", seconds=0.0):
        self.ops.append(("say", text, phase, seconds, self.pen, self.pos))

    def mark(self):
        self.ops.append(("mark", None, "start", 0.0, self.pen, self.pos))

    def set_accel(self, a, phase):
        if a != self.accel:
            self.accel = a
            self.say(f"M204 S{a:.0f}", phase)

    def move(self, x=None, y=None, z=None, speed=50.0, phase="travel", stroke=-1, mm=0.0, note=""):
        px, py, pz = self.pos
        to = (px if x is None else x, py if y is None else y, pz if z is None else z + self.air)
        if math.dist(to, self.pos) < 5e-4:
            return
        self.ops.append(("move", to, phase, speed, self.pen, self.pos, stroke, mm, self.accel, note))
        self.pos = to


def _curve_speeds(pts, draw, curve):
    """Speed for each segment: slower in tight bends, so that the pen is never thrown sideways."""
    step = np.diff(pts, axis=0)
    d = np.hypot(step[:, 0], step[:, 1])
    out = np.full(len(d), float(draw))
    if len(d) > 1:
        head = np.arctan2(step[:, 1], step[:, 0])
        turn = np.abs((np.diff(head) + math.pi) % (2 * math.pi) - math.pi)
        radius = (d[:-1] + d[1:]) / 2 / np.maximum(turn, 1e-6)
        ok = np.where(turn > 0.9, draw, np.sqrt(curve * radius))  # a real corner is left to the firmware
        out[:-1] = np.minimum(out[:-1], ok)
        out[1:] = np.minimum(out[1:], ok)
    return np.maximum(np.round(out), 5.0)


def _ramped(pts, speeds, ramp, touch, low):
    """The same line with its height changing along the first and last few tenths."""
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
    extra = np.concatenate([np.linspace(0, ramp, 4), np.linspace(s[-1] - ramp, s[-1], 4)])
    extra = extra[np.abs(extra[:, None] - s[None]).min(1) > 0.02]  # the line's own corners always stay
    cuts = np.unique(np.concatenate([s, extra]))
    out = np.stack([np.interp(cuts, s, pts[:, k]) for k in (0, 1)], 1)
    share = np.clip(np.minimum(cuts, s[-1] - cuts) / ramp, 0, 1)
    f = speeds[np.clip(np.searchsorted(s, (cuts[1:] + cuts[:-1]) / 2) - 1, 0, len(speeds) - 1)]
    return out, f, touch + (low - touch) * share


def _hop(w, v, to, clear, up, stroke):
    """Over to the next stroke. Above the clear height it rises and sinks on the way."""
    x0, y0, z0 = w.pos
    z0 -= w.air
    far = math.hypot(to[0] - x0, to[1] - y0)
    reach = v.travel * (up - clear) / v.z / 2  # sideways while it rises
    if far > 0.02 and z0 > clear - 1e-3 and up > clear + 1e-3:
        part = min(0.5, reach / far)
        top = clear + (up - clear) * min(1.0, far / 2 / reach)
        at = lambda t: (x0 + (to[0] - x0) * t, y0 + (to[1] - y0) * t)
        w.move(*at(part), top, speed=v.travel, stroke=stroke)
        w.move(*at(1 - part), speed=v.travel, stroke=stroke)
        w.move(*to, clear, speed=v.travel, stroke=stroke)
    else:
        w.move(z=max(up, z0), speed=v.z, stroke=stroke)
        w.move(*to, speed=v.travel, stroke=stroke)


def _crosses(a, b, rects):
    """Does the straight way from a to b touch a blocked rectangle?"""
    for x0, y0, x1, y1 in rects:
        t0, t1 = 0.0, 1.0
        for p, q, lo, hi in ((a[0], b[0], x0, x1), (a[1], b[1], y0, y1)):
            d = q - p
            if abs(d) < 1e-9:
                if p < lo or p > hi:
                    t0, t1 = 1.0, 0.0
            else:
                u, w = sorted(((lo - p) / d, (hi - p) / d))
                t0, t1 = max(t0, u), min(t1, w)
        if t0 <= t1:
            return True
    return False


def _free_spot(job, pen, setup, used, size=(5.0, 2.0)):
    """A place near the sheet's edge for a test tick, as far as possible from anything drawn."""
    x0, y0, x1, y1 = reach_of(pen, setup)
    x0, y0, x1, y1 = x0 + 2, y0 + 2, x1 - size[0] - 2, y1 - size[1] - 2
    grid = [(x, y) for x in np.linspace(x0, x1, 19) for y in np.linspace(y0, y1, 25)
            if min(x - x0, x1 - x, y - y0, y1 - y) < 12 and not _crosses((x - 1, y - 1), (x + size[0] + 1, y + size[1] + 1), setup.blocked)]
    ink = [np.array(used).reshape(-1, 2)]
    for s in job.strokes:  # every 2 mm along each line, since a long rule has only its two ends
        p = np.asarray(s.points, float)
        d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        at = np.linspace(0, d[-1], int(d[-1] / 2) + 2)
        ink.append(np.stack([np.interp(at, d, p[:, 0]), np.interp(at, d, p[:, 1])], 1))
    ink = cKDTree(np.concatenate(ink))
    mid = np.array(grid) + np.array(size) / 2
    gap = ink.query(mid)[0]
    return grid[int(np.argmax(np.minimum(gap, 12) + 0.02 * mid[:, 1]))]


def _tick(x, y, w=5.0, h=2.0):
    """A short zigzag: wakes a dry ballpoint and shows whether the line is solid."""
    return [(x + w * i / 10, y + (h if i % 2 else 0)) for i in range(11)]


def plan(job, setup=None, speed="normal", start_at=0, waits="timed", ask_empty=True, check_dot=True, air=0.0, homed=False, photos=None):
    """G-code for the whole page.

    start_at: go on from this stroke. waits: "timed" (G4: the head stays at the front and goes on by itself after
    WAIT_SECONDS) or "button" (M400 U1: until Resume; the printer parks the head at the left wiper and is said to warm
    the nozzle meanwhile, so check() refuses it until params.json says that the holder clears the wiper). ask_empty: lift the head, then wait 20 s before homing, to take out a forgotten pen.
    check_dot: after a pen goes in, draw a tick at the edge of the sheet and wait. air: mm to run the whole page
    higher than normal, for a first try. homed: the printer still knows where it is, since nothing has happened to it after
    the last of these pages, and the first pen is in its holder: nothing is looked for, which would push that pen into the
    board. Only for such a printer; on any other it drives blind. photos: stop this many times between two strokes, evenly
    over the writing, and before the first and after the last, for a picture by the printer's own camera: the head up over
    the place where every page ends. "auto": as many as LONGER and LONGEST allow. None: never.
    """
    setup = setup or read_params()
    v = SPEEDS[speed] if isinstance(speed, str) else speed
    if not isinstance(setup, Params):
        raise TypeError("setup must come from a1pen.params()")
    how = (job, setup, v, start_at, waits, ask_empty, check_dot, air, homed)
    program = _plan(*how, None)
    if photos is not None:
        plain, program = program, _plan(*how, _stops(program, photos))
        program.for_photos = program.seconds - plain.seconds
    return program


def _stops(program, photos):
    """The strokes after which it stops for a picture."""
    mine = program.stroke >= 0
    strokes = np.unique(program.stroke[mine])
    if len(strokes) < 2:
        return set()
    done = np.cumsum(np.bincount(program.stroke[mine], np.diff(program.seconds_at, prepend=0.0)[mine])[strokes])  # when each is
    if photos == "auto":
        p, v = program.params, program.speed
        one = STILL + 2 * (p.load_z - p.tip_z(0)) / v.z  # up and over, and back
        photos = max(int((min(LONGER * done[-1], LONGEST) - 2 * STILL) / one), FEWEST)
    evenly = np.arange(1, photos + 1) * done[-1] / (photos + 1)
    return {int(strokes[i]) for i in np.abs(done[:-1, None] - evenly).argmin(0)}


def _plan(job, setup, v, start_at, waits, ask_empty, check_dot, air, homed, stops):
    """stops: None, or the strokes after which it stands still for a picture, as it does before the first and after the last."""
    # The limits of the fastest speed, if any line asks for a speed of its own.
    top = max(v, SPEEDS["fast"], key=lambda s: s.accel_x) if any(s.speed is not None for s in job.strokes) else v
    w = Writer(setup, v, air)
    steps = []

    def wait(kind, text, pen=None):
        w.say("M400 ; WAIT FOR ALL MOVES TO FINISH", "wait")
        w.mark()
        # The printer's own pause parks the head at the left: only once it is homed.
        timed = WAIT_SECONDS[kind] if waits == "timed" or kind in GRACE else 0
        text += f" It goes on by itself after {timed} seconds." if timed else " Then press Resume."
        steps.append(Step(0, kind, text, pen, seconds=timed))
        how = f"G4 S{timed} ; waits {timed} seconds" if timed else "M400 U1 ; waits until Resume is pressed"
        w.ops.append(("wait", how, len(steps) - 1, 0.0, w.pen, w.pos))
        w.mark()
        w.say(f"G4 S{SETTLE} ; hands out of the way, and time to stop the job", "wait", SETTLE)
        w.say("M104 S0 ; the printer's own pause may have warmed the nozzle", "wait")
        w.say("M140 S0", "wait")
        w.say("G90", "wait")
        if not math.isnan(w.pos[0]):  # the printer's pause may have moved the head: up first, then back
            w.say(f"G1 Z{w.pos[2]:g} F1200", "wait")
            w.say(f"G1 X{w.pos[0]:g} Y{w.pos[1]:g} F6000", "wait")

    def go_front():
        w.set_accel(min(v.travel_accel, 3000), "travel")
        w.move(z=setup.load_z, speed=v.z, note="everything clear of the clamps")
        w.move(*setup.load, speed=min(v.travel, 150), note="bed back, holder at the front over nothing")

    def glide(x, y, z):
        """Sideways while it rises or sinks, above everything on the bed."""
        far, high = math.hypot(x - w.pos[0], y - w.pos[1]), abs(z + air - w.pos[2])
        w.set_accel(min(v.travel_accel, 3000), "travel")
        w.move(x, y, z, speed=math.hypot(far, high) / max(far / v.travel, high / v.z, 1e-3))

    def photo():
        """The camera rides on the beam and the bed runs under it: only from one place does it always see the sheet the same way."""
        if w.pos[2] - air < setup.lift_z:
            w.move(z=setup.lift_z, speed=v.z)
        glide(*setup.rest, setup.load_z)
        w.say("M400 ; WAIT FOR ALL MOVES TO FINISH", "photo")
        w.mark()
        w.ops.append(("photo", f"G4 S{STILL} ; stands still for a picture", "photo", STILL, w.pen, w.pos))
        w.mark()

    def draw(points, stroke, pen, like=Stroke([])):
        at, own = like.tip, like.speed is not None
        soaks = pen.soaks if like.soaks is None else like.soaks
        mine = setup.for_pen(pen)
        pts = np.array([mine.sheet_to_bed(x - pen.right, y - pen.down) for x, y in points], float)
        tip = lambda height: setup.tip_z(height) + pen.lower
        up, press = tip(v.hop), setup.press_of(pen)
        x, y = pts[0]
        if w.pos[:2] == setup.rest:
            glide(x, y, setup.lift_z)
        w.set_accel(v.travel_accel, "travel")
        here = mine.bed_to_sheet(w.pos[0], w.pos[1])
        if w.pos[2] - air > up + 1e-6 or _crosses(here, points[0], setup.blocked):
            w.move(z=setup.lift_z, speed=v.z)
            w.move(x, y, speed=v.travel, stroke=stroke)
        else:
            _hop(w, v, (x, y), tip(v.clear), up, stroke)
        gaps = np.hypot(*np.diff(pts, axis=0).T) if len(pts) > 1 else np.zeros(0)
        ramp = 1.5 if soaks and at is None and gaps.sum() > SHORT and not like.letter else 0.0
        low = tip(-press if at is None else at)
        w.move(z=max(tip(0.3), low), speed=v.z, stroke=stroke)
        w.move(z=max(tip(-0.1), low), speed=v.land, phase="down", stroke=stroke)
        if not ramp:
            w.move(z=low, speed=v.z, phase="down", stroke=stroke)
        mm = 0.0
        if len(pts) > 1:
            if own:  # a line with a speed of its own really has to reach it
                w.set_accel(max(top.accel_x, top.accel_y), "draw")
                speeds = _curve_speeds(pts, min(like.speed, MAX_DRAW), max(v.curve, top.curve))
            else:
                w.set_accel(max(v.accel_x, v.accel_y) if top is v else min(v.accel_x, v.accel_y), "draw")
                speeds = _curve_speeds(pts, min(v.draw, pen.top_speed, MAX_DRAW), v.curve)
            if ramp:  # goes down to full pressure along the first bit of the line, and eases off along the last
                pts, speeds, heights = _ramped(pts, speeds, ramp, tip(-0.1), low)
                gaps = np.hypot(*np.diff(pts, axis=0).T)
            else:
                heights = np.full(len(pts), low)
            along = np.cumsum(gaps)
            for (x, y), z, f, m in zip(pts[1:].tolist(), heights[1:].tolist(), speeds.tolist(), along.tolist()):
                w.move(x, y, z, speed=f, phase="draw", stroke=stroke, mm=m)
            mm = float(along[-1])
        w.set_accel(v.travel_accel, "up")
        w.move(z=tip(v.clear), speed=v.z, phase="up", stroke=stroke, mm=mm)

    todo = [(i, s) for i, s in enumerate(job.strokes) if i >= start_at and len(s.points)]
    # Start: nothing heats, and the head goes up before anything moves sideways, since the board lies on the bed.
    for line in ("M104 S0 ; nozzle heater off", "M140 S0 ; bed heater off", "M106 S0 ; fan off", "G392 S0 ; NOZZLE CLOG DETECT off",
                 "M412 S0 ; filament runout check off", f"M201 X{top.accel_x:.0f} Y{top.accel_y:.0f} Z{Z_ACCEL:.0f} ; fastest speeding up, by axis",
                 "M203 X500 Y500 Z30 ; top speeds, by axis", f"M205 X{v.corner:.0f} Y{v.corner:.0f} Z{JERK_Z:.0f} ; speed step allowed at a corner",
                 "M220 S100 ; RESET FEEDRATE", "M221 S100 ; RESET FLOWRATE", "M1007 S0 ; TURN OFF MASS ESTIMATION"):
        w.say(line)
    quiet, unlimited = "M982.2 S1 ; COG NOISE REDUCTION", "M211 X0 Y0 Z0 ; TURN OFF SOFT ENDSTOP: this file has its own limits"
    no_mesh, calm = "G29.2 S0 ; TURN OFF ABL: no bed mesh", "M975 S1 ; TURN ON VIBRATION SUPPRESSION"
    w.say("M17 ; motors on")
    if homed:
        w.pos, w.pen = (*setup.rest, setup.load_z + air), todo[0][1].pen if todo else -1
        for line in ("G90", quiet, unlimited, no_mesh, calm, f"G1 Z{w.pos[2]:g} F1200 ; no homing: it stands where the last page ended, with the pen in"):
            w.say(line)
        if stops is not None:
            w.say(f"G1 X{setup.rest[0]:g} Y{setup.rest[1]:g} F6000")
    else:
        for line, seconds in (("G91", 0), ("G380 S2 Z40 F1200 ; AVOID END STOP: head up 40 mm, or until it stops", 2),
                              ("G380 S3 Z-15 F1200 ; and 15 mm down", 1), ("G90", 0)):
            w.say(line, "start", seconds)
        if ask_empty:
            wait("empty holder", "Is a pen still in the holder? Take it out now: the nozzle is about to touch the plate.")
        for line, seconds in ((quiet, 0), ("G28 X ; HOME XY, head in the air", HOME_XY), (unlimited, 0), ("G91", 0), ("G1 Z5 F1200", 0.3), ("G90", 0),
                              (f"G0 X{setup.home[0]:g} F12000 ; to the plate's bare back tab, behind the board", 1), (f"G0 Y{setup.home[1]:g} F3000", 3),
                              ("G28 Z P0 T300 ; HOME Z WITH LOW PRECISION: the nozzle touches the plate, cold", HOME_Z), (no_mesh, 0), (calm, 0)):
            w.say(line, "start", seconds)
        w.pos = (setup.home[0], setup.home[1], 0.0)
        w.move(z=setup.load_z, speed=20, phase="start", note="straight up from the plate")
    if stops is not None:
        photo()  # the empty sheet
    used, ticks, now = [], [], None
    for i, s in todo:
        if s.pen != now:
            go_front()
            pen, kept = job.pens[s.pen], homed and now is None
            if kept:
                wait("same pen", f"The {pen.called} is in already. Hands away: it is about to write.", s.pen)
            else:
                wait("load pen" if now is None else "swap pen",
                     f"{'Slot in' if now is None else 'Swap to'} the {pen.called}, tip down, until it stops, and take your hands away.", s.pen)
            now, w.pen = s.pen, s.pen
            if check_dot and not kept:
                spot = _free_spot(job, pen, setup, used)
                used.append((spot[0] + 2.5, spot[1] + 1.0))
                ticks.append(_tick(*spot))
                draw(ticks[-1], -1, pen)
                go_front()
                wait("check dot", "Look at the small zigzag at the edge of the sheet. If its line is not solid, stop the job.", s.pen)
        draw(s.points, i, job.pens[s.pen], s)
        if stops and i in stops:
            photo()
    w.move(z=setup.lift_z, speed=v.z, phase="end", note="pen up")
    w.move(z=setup.load_z, speed=v.z, phase="end")
    w.set_accel(1500, "end")
    w.move(*setup.rest, speed=80, phase="end", note="bed forward")
    if stops is not None:
        photo()
    w.say("M400 ; WAIT FOR ALL MOVES TO FINISH", "end")
    w.mark()
    # The motors stay on: they hold the place, which the next page may go on from.
    w.say("M220 S100 ; RESET FEEDRATE", "end")
    program = _write(job, v, top, setup, w.ops, steps, waits, start_at, air, homed)
    program.ticks = ticks
    steps.append(Step(len(program.lines), "remove pen", "Take the pen out and put its cap on, or leave it in for another page. Then take the sheet.",
                      now, False, program.layers))
    return program


def _write(job, v, top, setup, ops, steps, waits, start_at, air, homed):
    # Times first. Anything that is not a move stops the head, except a progress mark or an acceleration change.
    here, xyz, speed, accel, where = (0.0, 0.0, 0.0), [(0.0, 0.0, 0.0)], [], [], []
    for i, op in enumerate(ops):
        if op[0] == "move":
            a = op[5] if not math.isnan(op[5][0]) else op[1]
            if a != here:
                xyz.append(a); speed.append(1.0); accel.append(1.0); where.append(-1)
            xyz.append(op[1]); speed.append(op[3]); accel.append(op[8] or 1000); where.append(i)
            here = op[1]
        elif op[0] in ("wait", "photo") or (op[0] == "say" and op[3] > 0):
            xyz.append(here); speed.append(1.0); accel.append(1.0); where.append(-1)
    took = np.zeros(len(ops))
    d = durations(xyz, speed, accel, (top.accel_x, top.accel_y, Z_ACCEL), (v.corner, v.corner, JERK_Z))
    for i, t in zip(where, d):
        if i >= 0:
            took[i] = t
    for i, op in enumerate(ops):
        if op[0] in ("say", "photo"):
            took[i] = op[3]
    total = took.sum()

    lines, rows, shots, layer, last, clock, f = [], [], [], 0, 0.0, 0.0, None
    done = (start_at, 0.0)
    ink = []

    def put(text, seconds, phase, stroke, mm, pen, pos):
        lines.append(text)
        rows.append((seconds, phase, stroke, mm, pen, pos, layer))
        ink.append(done)

    def progress(phase, stroke, mm, pen, pos):
        nonlocal layer, last
        layer, last = layer + 1, clock
        put(f"M73 P{100 * clock / total:.0f} R{max(0, math.ceil((total - clock) / 60 - 0.05))}", 0, phase, stroke, mm, pen, pos)
        put(f"M73 L{layer}", 0, phase, stroke, mm, pen, pos)

    for i, op in enumerate(ops):
        kind = op[0]
        if kind in ("say", "photo"):
            put(op[1], op[3], op[2], -1, 0.0, op[4], op[5])
            if kind == "photo":
                shots.append(Shot(len(lines), layer))
        elif kind == "mark":
            progress("wait", -1, 0.0, op[4], op[5])
        elif kind == "wait":
            put(op[1], 0.0, "wait", -1, 0.0, op[4], op[5])
            steps[op[2]].line, steps[op[2]].layer = len(lines), layer
        else:
            _, to, phase, mms, pen, was, stroke, mm, _, note = op
            if clock - last > MARK_EVERY and phase in ("travel", "draw"):
                progress(phase, stroke, 0.0 if phase == "travel" else done[1], pen, was)
            words = [f"{a}{t:.3f}".rstrip("0").rstrip(".") for a, t, b in zip("XYZ", to, was) if abs(t - b) > 5e-4 or math.isnan(b)]
            if not words:
                continue
            if mms != f:
                words.append(f"F{mms * 60:.0f}")
                f = mms
            if stroke >= 0:
                done = (stroke, mm if phase in ("draw", "up") else 0.0)
            put("G1 " + " ".join(words) + (f" ; {note}" if note else ""), took[i], phase, stroke, mm, pen, to)
        clock += took[i]
    head = ["; HEADER_BLOCK_START", "; a1pen: pen strokes for a Bambu Lab A1, no filament, no heat", f"; page: {_plain(job.name)}",
            f"; model printing time: {_words(total)}; total estimated time: {_words(total)}", f"; total layer number: {layer}",
            "; total filament length [mm] : 0.00", "; total filament weight [g] : 0.00", f"; max_z_height: {setup.load_z:.2f}",
            f"; speed: {v.name}", *(f"; pen {i}: {_plain(p.name)}, {setup.pen_dx:g}, {setup.for_pen(p).pen_dy:g} from the nozzle, tip {setup.tip_below:g} mm below it" for i, p in enumerate(job.pens)),
            "; HEADER_BLOCK_END", "", "; EXECUTABLE_BLOCK_START"]
    blank = [(0.0, "start", -1, 0.0, -1, (math.nan,) * 3, 0)] * len(head)
    for s in (*steps, *shots):
        s.line += len(head)
    tail = (0.0, "end", -1, 0.0, -1, rows[-1][5], layer)
    program = Program(job, v, setup, head + lines + ["; EXECUTABLE_BLOCK_END"], blank + rows + [tail], steps, shots, waits, start_at, air, homed)
    ink = [(start_at, 0.0)] * len(head) + ink + [ink[-1]]
    program._done_stroke = np.array([a for a, _ in ink])
    program._done_mm = np.array([b for _, b in ink])
    return program


def _plain(name):
    """A name as a comment: one line, whatever is in it."""
    return "".join(c if c.isprintable() and c not in ";\\" else " " for c in str(name))[:80].encode("ascii", "replace").decode()


def _words(seconds):
    m, s = divmod(int(round(seconds)), 60)
    h, m = divmod(m, 60)
    return (f"{h}h " if h else "") + f"{m}m {s}s"
