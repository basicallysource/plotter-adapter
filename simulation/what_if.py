"""How far the ink is from where it should be, and how hard the pen presses, when things are not perfect.

python simulation/what_if.py
"""
import sys
from dataclasses import replace

import numpy as np
from ink import touches
from machine import World, drive, params, tip
from scipy.spatial import cKDTree

import a1pen
from a1pen import PENS, Stroke

HERE = __import__("pathlib").Path(__file__).parent
EXAMPLES = HERE.parent / "software" / "examples"


def fine(strokes, step=0.03):
    """Every stroke as points close together: what the ink should follow."""
    out = []
    for s in strokes:
        p = np.asarray(s.points, float)
        d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        at = np.arange(0, d[-1] + step, step)
        out.append(np.stack([np.interp(at, d, p[:, 0]), np.interp(at, d, p[:, 1])], 1))
    return np.concatenate(out)


def written(program, world, setup, pen):
    trace = drive(program.gcode, world)
    first = next(s.line for s in program.steps if s.kind == "check dot")
    x, y, force, height = tip(trace, setup.for_pen(pen), world)
    keep = trace.line > first
    return trace, x, y, force, height, keep


def error(program, world, setup, pen):
    """Ink from its line AND line without ink (corners cut short, ends missing), so neither can hide:
    middle, 95 of 100, worst (mm); force least, most (N); strokes that reached the paper."""
    trace, x, y, force, _, keep = written(program, world, setup, pen)
    spans = touches(x, y, np.where(keep, force, 0), trace.line)
    # The machine is followed every millisecond, 0.2 mm apart when fast: fill in between, or the gaps count as missing ink.
    want, got = fine(program.job.strokes), fine([Stroke(np.stack([x[a:b], y[a:b]], 1)) for a, b in spans if b - a > 1], 0.02)
    off = cKDTree(want).query(got[::3])[0]
    missing = cKDTree(got).query(want[::3])[0]
    solid = [f.max() for f in (force[a:b] for a, b in spans)]
    worse = lambda f: max(f(off), f(missing))
    return worse(np.median), worse(lambda d: np.percentile(d, 95)), worse(np.max), min(solid), max(solid), len(solid)


# How well the printer's own vibration suppression fits, now that a holder hangs on the head and a board lies on the bed.
# Nobody knows until the first real page: the truth lies between the first and the last.
SHAKING = {"suppression fits": {}, "15% off": {"x_hz": 49.0, "y_hz": 38.0}, "no suppression": {"shaped_x_hz": 499.0, "shaped_y_hz": 499.0}}


def main():
    setup = params()
    pen = PENS["ballpoint"]
    letter = a1pen.load(EXAMPLES / "letter.txt")
    small = a1pen.load("heights", pens=["ballpoint"])
    small.strokes = [replace(s, tip=None) for s in small.strokes]
    sea = a1pen.load(EXAMPLES / "sea.svg", pens=[PENS["marker"]])
    print("INK AGAINST ITS LINE, mm, no play / tip play 0.10 (95 of 100 points, worst)")
    for name, job, one in (("letter, ballpoint", letter, pen), ("small print, ballpoint", small, pen), ("drawing, marker", sea, PENS["marker"])):
        for speed in a1pen.SPEEDS:
            program = a1pen.plan(job, setup, speed)
            row = []
            for what, k in SHAKING.items():
                a, b = (error(program, World(play=p, **k), setup, one) for p in (0.0, 0.10))
                row.append(f"{what}: {a[1]:.3f}, {a[2]:.2f} / {b[1]:.2f}, {b[2]:.2f}")
            print(f"  {name:24} {speed:8} {program.seconds / 60:5.1f} min   " + "    ".join(row))
    print("FORCE at the tip, N (least and most over the page), and strokes that reached the paper")
    for name, one in PENS.items():
        job = replace(letter, pens=[one])
        program = a1pen.plan(job, setup, "normal")
        for what, world in (("all true", World()), ("bed 0.5 mm out of level", World(tilt_y=0.5)), ("pen 0.5 mm too high", World(pen_low=-0.5)),
                            ("pen 0.5 mm too low", World(pen_low=0.5)), ("pen 0.8 too high, 0.5 out of level", World(pen_low=-0.8, tilt_y=0.5))):
            *_, low, high, n = error(program, world, setup, one)
            print(f"  {name:10} {what:36} {low:.2f} to {high:.2f}   {n} of {len(job.strokes)}")
    print("PEN UP between strokes: does it still touch? (letter, normal)")
    program = a1pen.plan(letter, setup, "normal")
    for what, world in (("all true", World()), ("pen 0.5 mm too low", World(pen_low=0.5)), ("pen 1.0 mm too low", World(pen_low=1.0)),
                        ("paper stands up 1 mm in the middle", World(curl=1.0)), ("paper stands up 2 mm", World(curl=2.0))):
        trace, x, y, force, _, keep = written(program, world, setup, pen)
        far = np.concatenate([[0], np.hypot(np.diff(x), np.diff(y))])
        phase = np.array(program.phase)[trace.line - 1]
        smear = far[keep & (force > 0) & (phase == "travel")].sum()
        print(f"  {what:36} {smear / 1000:.2f} m of line that should not be there")


if __name__ == "__main__":
    sys.exit(main())
