"""A printer that runs a finished file: where the nozzle and the tip are at every moment, and how the frame shakes.

Reads only the G-code out of the .gcode.3mf. What the A1's firmware does inside is closed, so its look-ahead is a
Marlin-like model, and stiffness and frequencies are estimates; each one says so.
"""
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.signal import lfilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "software"))
from a1pen.params import params  # noqa: E402
from a1pen.read import read  # noqa: E402

DT = 0.001


@dataclass
class World:
    """What is not perfect. Everything here is an estimate until the first real run."""
    x_hz: float = 54.7        # the head, heavier by the holder
    y_hz: float = 44.0        # the bed with board and paper
    shaped_x_hz: float = 58.0  # what the printer's vibration suppression was tuned to, without the holder
    shaped_y_hz: float = 45.0
    damping: float = 0.10
    play: float = 0.05        # how far the tip can trail its holder, from play in the dock
    kx: float = 46.0          # N/mm at the tip, spring blades in line
    ky: float = 8.0           # N/mm at the tip, the holder reaching forward
    first: float = 0.05       # N as soon as it touches
    drag: float = 0.25        # friction of the tip over its force
    tilt_x: float = 0.0       # mm the paper rises over the width of the page
    tilt_y: float = 0.0       # ... and over its height
    pen_low: float = 0.0      # mm the tip hangs lower than the numbers say
    curl: float = 0.0         # mm the paper stands up in the middle

    def paper(self, u, v):
        """Height error of the paper at u, v, both 0 to 1 over the page."""
        return self.tilt_x * (u - 0.5) + self.tilt_y * (v - 0.5) + self.curl * 16 * u * (1 - u) * v * (1 - v)


def gcode_of(path):
    path = Path(path)
    if path.suffix == ".3mf":
        with zipfile.ZipFile(path) as z:
            return z.read("Metadata/plate_1.gcode").decode()
    return path.read_text()


@dataclass
class Trace:
    t: np.ndarray        # seconds of moving
    cmd: np.ndarray      # nozzle as told, bed mm
    real: np.ndarray     # nozzle over the bed as it is, with the frame's shaking
    line: np.ndarray     # which line of the file
    run: object = field(repr=False, default=None)


def drive(text, world=None, dt=DT, after=None, setup=None):
    """Follow the file. after: start at this line of it (the first pen wait by default)."""
    world = world or World()
    run = read(text)
    if after is None:
        homed = max((e.moves for e in run.events if e.code == "G28"), default=0)  # a page may go on from the last one, without
        after = next((e.line for e in run.events if e.moves > homed and (e.code == "M400" and e.words == {"U": 1.0} or e.code == "G4" and e.words["S"] >= 15)), 0)
    keep = (run.line > after) & np.isfinite(run.a).all(1) & (run.seconds > 0)
    a, b, line = run.a[keep], run.b[keep], run.line[keep]
    sec, v0, v1, peak, acc = (x[keep] for x in (run.seconds, run.v0, run.v1, run.peak, run.real_accel))
    ends = np.cumsum(sec)
    t = np.arange(0, ends[-1], dt)
    i = np.minimum(np.searchsorted(ends, t, side="right"), len(ends) - 1)
    s = t - (ends[i] - sec[i])
    up, down = (peak - v0) / acc, (peak - v1) / acc
    long = np.linalg.norm(b - a, axis=1)
    flat = np.maximum(sec - up - down, 0)
    s1, s2 = np.minimum(s, up[i]), np.clip(s - up[i], 0, flat[i])
    s3 = np.maximum(s - up[i] - flat[i], 0)
    gone = v0[i] * s1 + acc[i] * s1**2 / 2 + peak[i] * s2 + peak[i] * s3 - acc[i] * s3**2 / 2
    share = np.clip(gone / np.maximum(long[i], 1e-9), 0, 1)
    cmd = a[i] + (b[i] - a[i]) * share[:, None]
    real = cmd.copy()
    for k, hz, tuned in ((0, world.x_hz, world.shaped_x_hz), (1, world.y_hz, world.shaped_y_hz)):
        real[:, k] = _shake(_shaped(cmd[:, k], tuned, world.damping, dt), hz, world.damping, dt)
    return Trace(t, cmd, real, line[i], run)


def _shaped(x, hz, z, dt):
    """Input shaping with two pulses, half a swing apart, as the vibration suppression of these printers does."""
    k = np.exp(-z * np.pi / np.sqrt(1 - z * z))
    half = max(1, round(0.5 / hz / dt))
    late = np.concatenate([np.full(half, x[0]), x[:-half]])
    out = (x + k * late) / (1 + k)
    lead = max(1, round(half * k / (1 + k)))  # the delay itself changes nothing on the paper
    return np.concatenate([out[lead:], np.full(lead, out[-1])])


def _shake(x, hz, z, dt):
    """The frame as a weight on a spring that follows x."""
    w = 2 * np.pi * hz
    a1, a2 = 2 * np.exp(-z * w * dt) * np.cos(w * np.sqrt(1 - z * z) * dt), -np.exp(-2 * z * w * dt)
    gain = 1 - a1 - a2
    y = lfilter([0, gain], [1, -a1, -a2], x - x[0]) + x[0]
    late = max(0, round(2 * z / w / dt))
    return np.concatenate([y[late:], np.full(late, y[-1])]) if late else y


def tip(trace, setup, world, pens=None):
    """The tip on the sheet: x, y in sheet mm, and the force on it in N (0 while it is in the air).

    It trails its holder by the play in the dock and by how far the holder bends under the drag of the paper.
    """
    dy = np.full(len(trace.t), setup.pen_dy)
    if pens is not None:  # line numbers from which each pen is in
        for start, one in pens:
            dy[trace.line >= start] = setup.for_pen(one).pen_dy
    px, py = trace.real[:, 0] + setup.pen_dx, trace.real[:, 1] + dy
    x, y = setup.pen_to_sheet(px, py)
    w, h = setup.sheet
    height = trace.cmd[:, 2] - setup.tip_below - world.pen_low - setup.paper_top - world.paper(x / w, y / h)
    force = np.where(height < 0, world.first - setup.stiffness * height, 0.0)
    bend_x, bend_y = (world.kx, world.ky) if setup.upright else (world.ky, world.kx)
    rx = world.play + world.drag * force / bend_x
    ry = world.play + world.drag * force / bend_y
    tx, ty = x.copy(), y.copy()
    ox = oy = 0.0
    X, Y, RX, RY, F = x.tolist(), y.tolist(), rx.tolist(), ry.tolist(), force.tolist()
    lx, ly = X[0], Y[0]
    for i in range(len(X)):
        if F[i] > 0:  # on the paper: it stays where it is until the holder has taken up the slack
            ox += lx - X[i]
            oy += ly - Y[i]
            far = ((ox / RX[i]) ** 2 + (oy / RY[i]) ** 2) ** 0.5 if RX[i] > 0 else 0
            if far > 1:
                ox, oy = ox / far, oy / far
            tx[i], ty[i] = X[i] + ox, Y[i] + oy
        else:
            ox, oy = ox * 0.9, oy * 0.9
            tx[i], ty[i] = X[i] + ox, Y[i] + oy
        lx, ly = X[i], Y[i]
    return tx, ty, force, height
