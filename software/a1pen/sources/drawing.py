"""An SVG as it is: every path and outline becomes a stroke. Colors become pens, up to eight."""
import math
from dataclasses import replace
from pathlib import Path

from svgelements import SVG, Close, Line, Move, Shape
from svgelements import Path as SvgPath

from ..job import LETTER, PENS, Job, Stroke, color_word
from ..order import order as put_in_order
from ..order import simplify


def drawing(source, fit=True, margin_mm=14, step_mm=0.4, order=True, pens=None, sheet=LETTER):
    """fit: scale to the page inside the margin. Otherwise SVG units are used as they are, 96 to the inch. order=False keeps the file's own."""
    svg = SVG.parse(str(source))
    raw, colors = [], []
    for e in svg.elements():
        if not isinstance(e, Shape) or str(getattr(e, "values", {}).get("display", "")) == "none":
            continue
        color = e.stroke.hexrgb if e.stroke is not None and e.stroke.value is not None else "#000000"
        if color not in colors:
            colors.append(color)
        for sub in SvgPath(e).as_subpaths():
            pts = []
            for seg in SvgPath(sub):
                if isinstance(seg, Move):
                    continue
                n = 1 if isinstance(seg, (Line, Close)) else max(4, math.ceil(seg.length(error=1e-3) / 1.5))
                pts += [(p.x, p.y) for p in (seg.point(i / n) for i in range(0 if not pts else 1, n + 1))]
            if len(pts) > 1:
                raw.append((pts, colors.index(color)))
    if not raw:
        raise ValueError(f"{source}: nothing to draw")
    xs, ys = [p[0] for s, _ in raw for p in s], [p[1] for s, _ in raw for p in s]
    k, dx, dy = 25.4 / 96, 0.0, 0.0
    if fit:
        k = min((sheet[0] - 2 * margin_mm) / max(max(xs) - min(xs), 1e-6), (sheet[1] - 2 * margin_mm) / max(max(ys) - min(ys), 1e-6))
        dx, dy = (sheet[0] - k * (min(xs) + max(xs))) / 2, (sheet[1] - k * (min(ys) + max(ys))) / 2
    strokes = [Stroke(simplify([(x * k + dx, y * k + dy) for x, y in s], 0.015), min(c, 7)) for s, c in raw]
    strokes = put_in_order(strokes) if order else sorted(strokes, key=lambda s: s.pen)
    return Job(Path(source).stem, strokes, pens or [replace(PENS["felt tip"], name=f"{color_word(c)} felt tip", color=c) for c in colors[:8]], sheet)
