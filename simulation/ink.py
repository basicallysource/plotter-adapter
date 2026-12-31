"""What lands on the paper, drawn at the pens' real width.

python simulation/ink.py page.gcode.3mf out.png [pen ...]

A pen is kind[:color[:width]], in the order they go in: ballpoint, "felt tip:#c4321f", "marker:#111111:1.4".
"""
import sys
from dataclasses import replace

import cv2
import numpy as np
from machine import DT, World, drive, gcode_of, params, tip

from a1pen import PENS

FULL = {"ballpoint": 1.0, "gel": 0.5, "felt tip": 0.3, "marker": 0.4}  # N for a full line, estimates


def pen_of(words):
    kind, *rest = words.split(":")
    pen = PENS[kind]
    return replace(pen, color=rest[0] if rest and rest[0] else pen.color, width_mm=float(rest[1]) if len(rest) > 1 else pen.width_mm)


def touches(x, y, force, line):
    """Each time the pen is down: (first, last) index."""
    down = np.concatenate([[0], (force > 0).astype(int), [0]])
    edge = np.diff(down)
    return list(zip(np.nonzero(edge == 1)[0].tolist(), np.nonzero(edge == -1)[0].tolist()))


def swaps(trace):
    """Line numbers after which each pen is in: the long waits, in order, after the start of a page that does not home."""
    start = [] if any(e.code == "G28" for e in trace.run.events) else [0]
    return start + [e.line for e in trace.run.events if e.code == "M400" and e.words == {"U": 1.0} or e.code == "G4" and e.words["S"] == 120]


def held(trace, pens):
    """[(first line, pen)], as tip() takes it."""
    return list(zip(swaps(trace), pens))


def mask_of(x, y, force, spans, pen, shape, k):
    """Ink of one pen, 0 to 255, at k dots a millimeter."""
    ink = np.zeros(shape, np.uint8)
    rng = np.random.default_rng(5)
    for a, b in spans:
        f = min(1.0, float(force[a:b].mean()) / FULL[pen.kind])
        wide = pen.width_mm * (0.86 + 0.14 * f)
        one = (245 if pen.soaks else int(255 * (0.55 + 0.45 * f)),)
        xy = np.stack([x[a:b], y[a:b]], 1)
        far = np.concatenate([[0], np.hypot(*np.diff(xy, axis=0).T)])
        parts = [slice(0, b - a)]
        over = np.median(far[far > 0.004]) / DT / pen.top_speed - 1 if (far > 0.004).any() else 0
        if over > 0.05:  # too fast for its ink: the line gets thinner and has gaps, more the faster it goes (a guess at how it looks)
            wide *= 1 - 0.25 * min(over, 1)
            gone, at, parts = np.cumsum(far), 0.0, []
            while at < gone[-1]:
                on = at + rng.uniform(3, 9) / (1 + 2 * over)
                i, j = np.searchsorted(gone, [at, on])
                parts.append(slice(int(i), int(j) + 1))
                at = on + rng.uniform(0.3, 1.2) * min(over * 2, 2)
        for part in parts:
            pts = xy[part]
            keep = np.concatenate([[True], np.hypot(*np.diff(pts, axis=0).T) > 0.004]) if len(pts) > 1 else np.ones(len(pts), bool)
            pts = np.int32(np.round(pts[keep] * k * 16))
            if len(pts):
                cv2.polylines(ink, [np.repeat(pts, 2, 0) if len(pts) == 1 else pts], False, one, max(1, round(wide * k)), cv2.LINE_AA, 4)
        if pen.soaks:  # a blot grows while it stands still
            for q, still in ((0, _still(xy)), (-1, _still(xy[::-1]))):
                r = pen.width_mm * (0.5 + 0.12 * min(still / 0.05, 2.5))
                cv2.circle(ink, tuple(int(round(v * k * 16)) for v in xy[q]), round(r * k * 16), one, -1, cv2.LINE_AA, 4)
    return ink


def _still(xy):
    """Seconds the tip stands on the spot where it lands."""
    away = np.nonzero(np.hypot(*(xy - xy[0]).T) > 0.1)[0]
    return (away[0] if len(away) else len(xy)) * DT


def paint(layers, sheet, px_mm=12, fine=2):
    """The sheet with the ink of each (pen, x, y, force, spans) on it, as a picture. px_mm: dots a millimeter."""
    w, h = sheet
    k = px_mm * fine
    size = (round(w * px_mm), round(h * px_mm))
    rng = np.random.default_rng(3)
    grain = cv2.GaussianBlur(rng.normal(0, 1, size[::-1]).astype(np.float32), (0, 0), 1.3) * 3.2
    fiber = cv2.GaussianBlur(rng.normal(0, 1, size[::-1]).astype(np.float32), (0, 0), 9) * 20
    out = np.array([244, 249, 250], np.float32) + (fiber * 0.5 + grain * 0.5)[..., None]
    for pen, x, y, force, spans in layers:
        ink = mask_of(x, y, force, spans, pen, (round(h * k), round(w * k)), k)
        ink = cv2.resize(ink, size, interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        if pen.kind == "ballpoint":
            ink = np.clip(ink * (0.90 + 0.10 * np.clip(grain, -1.5, 1)), 0, 1)
        color = np.array([int(pen.color[i : i + 2], 16) for i in (5, 3, 1)], np.float32)
        out = out * (1 - ink[..., None] * 0.95) + np.minimum(color, out) * ink[..., None] * 0.95
    return np.clip(out, 0, 255).astype(np.uint8)


def layers_of(trace, setup, world, pens):
    """What each pen puts on the paper."""
    inside = held(trace, pens)
    x, y, force, height = tip(trace, setup, world, inside)
    spans = touches(x, y, force, trace.line)
    starts = [line for line, _ in inside] + [1 << 60]
    out = [(pen, x, y, force, [s for s in spans if lo < trace.line[s[0]] <= hi]) for pen, lo, hi in zip(pens, starts, starts[1:])]
    return out, height


def main():
    path, out, *pens = sys.argv[1:]
    pens = [pen_of(p) for p in pens or ["ballpoint"]]
    setup = params()
    world = World(tilt_x=0.2, tilt_y=0.3)
    trace = drive(gcode_of(path), world)
    if len(swaps(trace)) != len(pens):
        sys.exit(f"the file takes {len(swaps(trace))} pens, not {len(pens)}")
    layers, _ = layers_of(trace, setup, world, pens)
    cv2.imwrite(out, paint(layers, setup.sheet))
    force = layers[0][3]
    print(f"{sum(len(l[4]) for l in layers)} times down, {trace.t[-1] / 60:.1f} min, force {force[force > 0].mean():.2f} N -> {out}")


if __name__ == "__main__":
    main()
