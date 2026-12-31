"""Reads finished G-code as the printer would, knowing nothing of how it was made. The check and the simulations use it."""
import math
import re
from dataclasses import dataclass

import numpy as np

from .motion import profile

WORD = re.compile(r"([A-Z])(-?\d+(?:\.\d*)?|-?\.\d+)?")


@dataclass
class Event:
    line: int
    code: str
    words: dict
    moves: int      # how many moves came before it
    pos: tuple      # nozzle, nan while unknown


@dataclass
class Run:
    line: np.ndarray    # line number of each move
    a: np.ndarray       # from, bed mm; nan where not known yet
    b: np.ndarray       # to
    speed: np.ndarray   # asked for
    accel: np.ndarray
    seconds: np.ndarray
    v0: np.ndarray
    v1: np.ndarray
    peak: np.ndarray
    real_accel: np.ndarray
    events: list        # everything that is not a move
    problems: list      # (line, text): what could not be read
    axis_accel: tuple


def read(gcode):
    line_no, a, b, speed, accel, events, problems, stop = [], [], [], [], [], [], [], []
    pos, relative, f, acc = [math.nan] * 3, False, 0.0, 500.0
    axis, jerk = [500.0, 500.0, 200.0], [9.0, 9.0, 3.0]
    for n, raw in enumerate(gcode.split("\n"), 1):
        text = raw.split(";", 1)[0].strip()
        if not text:
            continue
        code, *rest = text.split()
        words = {}
        for r in rest:
            m = WORD.fullmatch(r)
            if not m or m.group(1) in words:
                problems.append((n, f"cannot read {r!r}"))
                continue
            words[m.group(1)] = float(m.group(2)) if m.group(2) else None
        if code in ("G0", "G1"):
            if any(v is None for v in words.values()) or set(words) - set("XYZF"):
                problems.append((n, f"a move with something other than X, Y, Z and F: {text}"))
                continue
            f = words.get("F", f * 60) / 60
            to = [p if k not in words else (p + words[k] if relative else words[k]) for k, p in zip("XYZ", pos)]
            if any(k in words for k in "XYZ"):
                line_no.append(n); a.append(tuple(pos)); b.append(tuple(to)); speed.append(f); accel.append(acc); stop.append(False)
                pos = to
            continue
        events.append(Event(n, code, words, len(a), tuple(pos)))
        if code == "G90":
            relative = False
        elif code == "G91":
            relative = True
        elif code == "M204":
            acc = words.get("S") or acc
        elif code == "M201":
            axis = [words.get(k) or v for k, v in zip("XYZ", axis)]
        elif code == "M205":
            jerk = [words.get(k) or v for k, v in zip("XYZ", jerk)]
        elif code == "G28":
            if "X" in words or not words:
                pos[0] = pos[1] = math.nan  # known, but where is the firmware's business
            if "Z" in words or not words:
                pos[2] = 0.0
        elif code == "G380":
            pos[2] = math.nan
        if code in ("G28", "G380", "G4", "M400") and stop:
            stop[-1] = True
    n = len(a)
    arr = lambda v: np.array(v, float)
    A, B = arr(a).reshape(-1, 3), arr(b).reshape(-1, 3)
    # Moves whose start is unknown have no length: they count for order, not for time.
    known = np.isfinite(A).all(1) & np.isfinite(B).all(1)
    pts, sp, ac, at = [(0.0, 0.0, 0.0)], [], [], []
    for i in range(n):
        if known[i]:
            if tuple(A[i]) != tuple(pts[-1]):
                pts.append(tuple(A[i])); sp.append(1.0); ac.append(1.0); at.append(-1)
            pts.append(tuple(B[i])); sp.append(max(speed[i], 0.01)); ac.append(accel[i]); at.append(i)
        if stop[i] and pts:
            pts.append(pts[-1]); sp.append(1.0); ac.append(1.0); at.append(-1)
    out = [np.zeros(n) for _ in range(5)]
    got = profile(pts, sp, ac, axis, jerk)
    at = np.array(at, int)
    keep = at >= 0
    for o, g in zip(out, got):
        o[at[keep]] = g[keep]
    return Run(np.array(line_no, int), A, B, arr(speed), arr(accel), *out, events, problems, tuple(axis))
