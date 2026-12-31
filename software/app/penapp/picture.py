"""The drawing and its program as plain numbers, for the browser to draw from.

One blob: the length of a JSON header, the header, then 32-bit floats. The
browser gets every piece of ink with the second it is written, so it can draw
any moment of the page by itself.
"""

from __future__ import annotations

import json
import struct

import numpy as np

LONG_AGO = -1000.0  # when ink was written that no line of the program writes
SEGMENT = 7  # x0 y0 x1 y1 on the sheet in mm, seconds it begins and ends, stroke
STEP = 4  # seconds, pen x and y on the sheet, nozzle height


def _blob(header: dict, *arrays: np.ndarray) -> bytes:
    head = json.dumps(header).encode()
    head += b" " * (-len(head) % 4)
    return struct.pack("<I", len(head)) + head + b"".join(np.asarray(a, "<f4").tobytes() for a in arrays)


def _of_strokes(strokes, first: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Every stroke's pieces, dry already, and the pen of each."""
    parts, pens = [], []
    for i, s in enumerate(strokes, first):
        p = np.asarray(s.points, float).reshape(-1, 2)
        if not len(p):
            continue
        if len(p) == 1:
            p = np.repeat(p, 2, axis=0)
        n = len(p) - 1
        parts.append(np.column_stack([p[:-1], p[1:], np.full((n, 2), LONG_AGO), np.full(n, float(i))]))
        pens.append(np.full(n, s.pen))
    if not parts:
        return np.zeros((0, SEGMENT)), np.zeros(0, int)
    return np.concatenate(parts), np.concatenate(pens)


def _runs(pens: np.ndarray) -> list[dict]:
    """Stretches written with one pen, in order."""
    if not len(pens):
        return []
    cuts = np.flatnonzero(np.diff(pens)) + 1
    return [{"pen": int(pens[a]), "from": int(a), "to": int(b)} for a, b in zip([0, *cuts], [*cuts, len(pens)])]


def drawing(job) -> bytes:
    """The drawing as the file has it, before it is moved."""
    segments, pens = _of_strokes(job.strokes)
    return _blob({"segments": len(segments), "steps": 0, "runs": _runs(pens)}, segments)


def timed(program, params, start_at: int) -> bytes:
    """What the G-code itself draws, piece by piece with its seconds, and the way of the pen."""
    at = np.asarray(program.seconds_at, float)
    xyz = np.asarray(program.xyz, float)
    pen = np.asarray(program.pen, int)
    phase = np.asarray(program.phase)
    known = ~np.isnan(xyz[:, 0])
    first = int(np.argmax(known))
    xyz = np.where(np.isnan(xyz), xyz[first], xyz)

    pens = program.job.pens
    tip = np.empty((len(pen), 2))
    for n, held in [*enumerate(pens), (-1, None)]:  # -1: nothing in the holder
        mine = pen == n
        here = params.for_pen(held) if held else params
        tip[mine] = np.column_stack(here.bed_to_sheet(xyz[mine, 0], xyz[mine, 1]))
        if held:
            tip[mine] += (held.right, held.down)

    draw, down = phase == "draw", phase == "down"
    here = np.flatnonzero(draw | down)
    before = np.maximum(here - 1, 0)
    start = np.where(down[here][:, None], tip[here], tip[before])
    ink = np.column_stack([start, tip[here], at[before], at[here], np.asarray(program.stroke)[here]])
    written, written_pens = _of_strokes(program.job.strokes[:start_at])
    segments = np.concatenate([written, ink])
    segment_pens = np.concatenate([written_pens, pen[here]])

    moves = np.flatnonzero(np.any(np.diff(xyz, axis=0, prepend=xyz[:1]), axis=1) | (np.diff(at, prepend=0) > 0))
    way = np.column_stack([at[moves], tip[moves], xyz[moves, 2]])
    header = {
        "segments": len(segments),
        "steps": len(way),
        "runs": _runs(segment_pens),
        "total": float(at[-1]),
        "rest": [*map(float, tip[first]), float(xyz[first, 2])],
        "up": float(params.tip_z(0)),
        "waits": [{"at": float(at[s.line - 1]), "kind": s.kind, "pen": s.pen} for s in program.steps if s.waits],
    }
    return _blob(header, segments, way)
