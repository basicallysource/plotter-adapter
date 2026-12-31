"""What these pens will not do well on this page."""
import math

import numpy as np
from scipy.spatial import cKDTree

SHARE = 0.05  # of a pen's lines: below this it is a detail, not the page


def notes(job):
    """[{"pen", "kind": "lines" | "letters", "text", "limit_mm"}]: lines closer than the pen is wide, letters too small for it."""
    if job.test:
        return []  # those pages try what fails
    out = []
    for k, pen in enumerate(job.pens):
        mine = [s for s in job.strokes if s.pen == k and len(s.points) > 1]
        near = _closest([s for s in mine if s.letter is None], pen.width_mm)
        if near < pen.width_mm:
            limit = max(_down(near), 0.2)
            out.append({"pen": k, "kind": "lines", "limit_mm": limit,
                        "text": f"Lines run together with the {pen.called}: use a pen under {limit:g} mm."})
        sizes = sorted(s.letter for s in mine if s.letter is not None)
        if sizes and sizes[int(len(sizes) * SHARE)] < pen.smallest - 1e-6:
            small = sizes[int(len(sizes) * SHARE)]
            limit = max(_down(small / 3), 0.1)
            out.append({"pen": k, "kind": "letters", "limit_mm": limit,
                        "text": f"The smallest letters are {small:.1f} mm high, and the {pen.called} writes well from {pen.smallest:.1f} mm up: "
                                f"use a pen under {limit:g} mm, or bigger letters."})
    return out


def _down(v):
    """A round number not above v."""
    step = 0.1 if v >= 0.5 else 0.05
    return round(math.floor(v / step + 1e-6) * step, 2)


def _closest(strokes, width):
    """The distance that one in twenty points of these lines keeps, or less, to a line beside it; infinite beyond the pen's width."""
    if not strokes:
        return math.inf
    long = sum(s.length for s in strokes)
    step = max(width / 3, long / 80000, 0.05)
    points, ways, where = [], [], []
    for n, s in enumerate(strokes):
        p = np.asarray(s.points, float)
        d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        if d[-1] < width:
            continue
        at = np.linspace(0, d[-1], int(d[-1] / step) + 2)
        q = np.stack([np.interp(at, d, p[:, 0]), np.interp(at, d, p[:, 1])], 1)
        i = np.clip(np.searchsorted(d, at, side="right") - 1, 0, len(p) - 2)
        way = p[i + 1] - p[i]
        points.append(q)
        ways.append(way / np.maximum(np.hypot(*way.T), 1e-9)[:, None])
        where.append(np.stack([np.full(len(at), n), at], 1))
    if not points:
        return math.inf
    q, w, where = np.concatenate(points), np.concatenate(ways), np.concatenate(where)
    _, i = cKDTree(q).query(q, k=min(18, len(q)), distance_upper_bound=width * 1.2)
    ok = i < len(q)
    j = np.where(ok, i, 0)
    off = q[j] - q[:, None]
    side = np.abs(off[..., 0] * w[:, None, 1] - off[..., 1] * w[:, None, 0])
    along = np.abs(off[..., 0] * w[:, None, 0] + off[..., 1] * w[:, None, 1])
    same_way = np.abs((w[j] * w[:, None]).sum(-1)) > 0.94
    turn = (where[j, 0] == where[:, None, 0]) & (np.abs(where[j, 1] - where[:, None, 1]) < 12 * width)  # both sides of a sharp turn
    beside = ok & same_way & ~turn & (side > 0.12) & (along < step)  # nearer than 0.12 is the same line, drawn twice
    gap = np.where(beside, side, np.inf).min(1)
    return float(np.quantile(gap, SHARE, method="lower"))
