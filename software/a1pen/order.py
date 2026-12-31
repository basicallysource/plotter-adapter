"""Fewer and shorter moves above the paper: simpler paths, joined ends, and a good order."""
import math
from dataclasses import replace

import numpy as np


def simplify(points, within):
    """Leaves out points that lie within so many mm of the line without them (Douglas-Peucker)."""
    p = np.asarray(points, float)
    if len(p) < 3:
        return [tuple(q) for q in p.tolist()]
    keep = np.zeros(len(p), bool)
    keep[[0, -1]] = True
    stack = [(0, len(p) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        d = p[b] - p[a]
        n = math.hypot(*d)
        q = p[a + 1 : b] - p[a]
        off = np.abs(q[:, 0] * d[1] - q[:, 1] * d[0]) / n if n > 1e-9 else np.hypot(q[:, 0], q[:, 1])
        i = int(np.argmax(off))
        if off[i] > within:
            keep[a + 1 + i] = True
            stack += [(a, a + 1 + i), (a + 1 + i, b)]
    return [tuple(q) for q in p[keep].tolist()]


def _alike(a, b):
    return (a.pen, a.tip, a.speed, a.soaks, a.letter is None) == (b.pen, b.tip, b.speed, b.soaks, b.letter is None)


def order(strokes, start=(0.0, 0.0), join=0.22):
    """The nearest stroke end next, drawn from that end. Ends closer than join (well under a line's width) become one stroke."""
    out = []
    for pen in sorted({s.pen for s in strokes}):
        mine = [s for s in strokes if s.pen == pen and len(s.points)]
        ends = np.array([[s.points[0], s.points[-1]] for s in mine], float)
        left = np.ones(len(mine), bool)
        here = np.array(start, float)
        for _ in mine:
            d = np.abs(ends - here).max(2)  # the two axes move at the same time
            d[~left] = np.inf
            i, side = np.unravel_index(int(np.argmin(d)), d.shape)
            left[i] = False
            s = mine[i]
            pts = list(s.points)[::-1] if side else list(s.points)
            last = out[-1] if out else None
            if last and _alike(last, s) and math.dist(last.points[-1], pts[0]) < join:
                last.points.extend(pts[1:] if math.dist(last.points[-1], pts[0]) < 1e-6 else pts)
                last.letter = min(last.letter, s.letter) if s.letter else None
            else:
                out.append(replace(s, points=pts))
            here = np.array(pts[-1], float)
    return out


def empty_travel(strokes):
    return sum(math.dist(a.points[-1], b.points[0]) for a, b in zip(strokes, strokes[1:]))
