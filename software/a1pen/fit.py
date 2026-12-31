"""Moves a page that goes too close to the edge to where the pen can reach, and shrinks it a little if it must."""
from dataclasses import replace

from .params import Params
from .params import params as read_params


def reach_of(pen, setup):
    """x0, y0, x1, y1 on the sheet that this pen can reach. One that lands a little right of where it is sent reaches that much further right, and less far left."""
    x0, y0, x1, y1 = setup.for_pen(pen).reach
    return x0 + max(pen.right, 0), y0 + max(pen.down, 0), x1 + min(pen.right, 0), y1 + min(pen.down, 0)


def safe_area(job, setup):
    """x0, y0, x1, y1 on the sheet that every pen of this job can reach with no clamp in the way."""
    reach = [reach_of(p, setup) for p in job.pens]
    x0, y0, x1, y1 = max(r[0] for r in reach), max(r[1] for r in reach), min(r[2] for r in reach), min(r[3] for r in reach)
    w, h = setup.sheet
    for a, b, c, d in setup.blocked:  # each clamp takes a strip along the edge it sits on
        strips = {"left": c, "top": d, "right": w - a, "bottom": h - b}
        side = min(strips, key=strips.get)
        if side == "left":
            x0 = max(x0, c + 0.1)
        elif side == "top":
            y0 = max(y0, d + 0.1)
        elif side == "right":
            x1 = min(x1, a - 0.1)
        else:
            y1 = min(y1, b - 0.1)
    return x0, y0, x1, y1


def fit(job, setup=None):
    """(job, scale): the same job if it fits, else moved as little as possible, and smaller only if moving is not enough."""
    setup = setup or read_params()
    assert isinstance(setup, Params)
    x0, y0, x1, y1 = safe_area(job, setup)
    if not job.strokes:
        return job, 1.0
    xs, ys = [p[0] for s in job.strokes for p in s.points], [p[1] for s in job.strokes for p in s.points]
    a, b, c, d = min(xs), min(ys), max(xs), max(ys)
    k = min(1.0, (x1 - x0) / max(c - a, 1e-6), (y1 - y0) / max(d - b, 1e-6))
    if k < 1:
        k = int(k * 1000) / 1000
    mx, my = (a + c) / 2, (b + d) / 2
    a, b, c, d = mx + (a - mx) * k, my + (b - my) * k, mx + (c - mx) * k, my + (d - my) * k
    dx = max(x0 - a, 0) + min(x1 - c, 0)
    dy = max(y0 - b, 0) + min(y1 - d, 0)
    if k == 1 and not dx and not dy:
        return job, 1.0
    if job.test:
        raise ValueError(f"the test page {job.test!r} is read by eye against its true size, and it has no room between {x0:.0f}, {y0:.0f} and {x1:.0f}, {y1:.0f} mm")
    move = lambda p: (mx + (p[0] - mx) * k + dx, my + (p[1] - my) * k + dy)
    return replace(job, strokes=[
        replace(s, points=[move(p) for p in s.points], letter=s.letter and s.letter * k) for s in job.strokes]), k
