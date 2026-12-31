"""Pages that measure the machine and the pens.

corners: a frame FRAME mm from every edge and a cross in each corner, to see that the page lies where the program thinks.
heights: short lines written at falling heights. The highest number with a line beside it is the pen's "lower".
cross:   two or three pens draw the same scales, one with ticks 1 mm apart, the others 1.1 mm: the tick that meets its
         neighbor, counted from the long one, is the pen's offset in tenths of a millimeter.
pens:    a strip for each pen, to read off what it can do; see strips.py.
"""
from dataclasses import replace

from ..job import LETTER, PENS, Job, Stroke
from ..order import order, simplify
from .letter import Hand
from .strips import strips


# mm. The thickest pen, 18.5, sits so far forward that it writes only from 17.6 mm below the top edge, and further down if its
# tip is off: this leaves 7 mm for that.
FRAME = 25.0


def test_page(which, pens=("ballpoint",), sheet=LETTER):
    if which not in PAGES:
        raise ValueError(f"no test page called {which!r}; there are {', '.join(PAGES)}")
    pens = [replace(PENS[p]) if isinstance(p, str) else p for p in pens]

    def words(t, x, y, left=0.0):
        """In the first pen, as big as it needs if there is room; `left` of their width lies left of x."""
        say = Hand("plain", min(max(1.9, pens[0].smallest), 2.6), 1, 0.0)
        return [Stroke(simplify(s, 0.015)) for s in say.line(t, x - left * say.width(t), y)]

    return Job(f"{which} test", PAGES[which](sheet, pens, words), pens, sheet, which)


def _corners(sheet, pens, words):
    (w, h), m = sheet, FRAME
    out = [Stroke([(m, m), (w - m, m), (w - m, h - m), (m, h - m), (m, m)])]
    for x in (m + 8, w - m - 8):
        for y in (m + 8, h - m - 8):
            out += [Stroke([(x - 5, y), (x + 5, y)]), Stroke([(x, y - 5), (x, y + 5)])]
    out += words(f"The frame is {m:g} mm from every edge of the sheet.", w / 2, h / 2, 0.5)
    return order(out)


def _heights(sheet, pens, words):
    out, y = [], 60
    for k, pen in enumerate(pens[:3]):
        x = 28 + k * 58
        out += words(pen.name, x, y - 14) + words("highest line = lower", x, y - 8)
        for i in range(23):  # high ones first: they cannot press the pen
            tip, row = (12 - i) / 10, y + i * 4
            half = (12 - i) % 5 == 0
            out.append(Stroke([(x, row), (x + (26 if half else 20), row)], k, tip))
            if half:
                out += words(f"{tip:+.1f}", x + 29, row + 1)
    return sorted(out, key=lambda s: s.pen)


def _cross(sheet, pens, words):
    out = []
    for k, pen in enumerate(pens[1:] or pens[:1], 1):
        cx, cy = sheet[0] / 2, 60 + (k - 1) * 90
        other = min(k, len(pens) - 1)
        for i in range(-10, 11):
            a, b = i * 1.0, i * 1.1
            far = 9 if i == 0 else 6 if i % 5 == 0 else 4
            out += [Stroke([(cx + a, cy - far), (cx + a, cy)], 0), Stroke([(cx + b, cy), (cx + b, cy + far)], other),
                    Stroke([(cx - 30 - far, cy + a), (cx - 30, cy + a)], 0), Stroke([(cx - 30, cy + b), (cx - 30 + far, cy + b)], other)]
        out += words(f"{pens[0].name} against {pen.name}: top is 'right', left is 'down', in tenths", cx, cy + 22, 0.5)
    return sorted(out, key=lambda s: s.pen)


PAGES = {"corners": _corners, "heights": _heights, "cross": _cross, "pens": lambda sheet, pens, words: strips(pens)}
