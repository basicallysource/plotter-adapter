"""The page that measures pens: one strip for each, read by eye, and what the readings mean.

A strip has groups of three lines that get closer, one curved line at six speeds, one word in five sizes, and the same
short dashes and dots landed in two ways. Lines that are compared are drawn in the same direction, so that play in the
holder moves them alike. Everything has its true size: this page is never scaled.
"""
from dataclasses import replace
from math import pi, sin

from ..job import Stroke
from ..order import simplify
from .letter import Hand

LEFT = 9.0
COLUMN = 38.0                                    # right of the pen's name
GAPS = (2.4, 2.0, 1.6, 1.3, 1.0, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2)  # mm between the middles of two lines
SPEEDS = (40, 80, 120, 160, 200, 250)
SIZES = (3.2, 2.4, 1.8, 1.3, 0.9)                # height of a small letter
WORD = "page"
NONE = "none"


def _top(k, pens):
    """Where strip k starts: as far down as the thickest pen needs, which sits furthest forward. A strip is up to 39 mm high; with six pens they stand a little closer."""
    return 21.0 + k * 41.5 if pens > 5 else 26.0 + k * 46.0


def _groups(top):
    """(gap, x of its middle line, y0, y1)"""
    x = COLUMN + 5
    for g in GAPS:
        yield g, x + g, top, top + 7
        x += 2 * g + 12


def _lines(top):
    """(speed, x0, x1, y)"""
    for i, v in enumerate(SPEEDS):
        x = COLUMN + 8 + (i // 3) * 87
        yield v, x, x + 74, top + 15 + (i % 3) * 4.7


def _sizes(top):
    """(size, x0, x1, baseline)"""
    x = COLUMN + 1
    for size in SIZES:
        wide = Hand("plain", size, 1, 0.0).width(WORD)
        yield size, x, x + wide, top + 32
        x += wide + 5


def _landings(top):
    """(how, label, y)"""
    return (("standing", "A", top + 30.5), ("moving", "B", top + 35.5))


DASHES = 124.0  # x of the landing rows


def strips(pens):
    if not 1 <= len(pens) <= 6:
        raise ValueError(f"the pens page has room for 1 to 6 pens, not {len(pens)}")
    clerk = min(range(len(pens)), key=lambda i: pens[i].width_mm)  # the finest pen writes all the numbers
    out = []
    small = min(max(1.35, pens[clerk].smallest), 2.4)  # as big as that pen needs, and no bigger than there is room for
    high = 1.33 * small  # of a figure

    def note(text, x, y, left=0.5):
        """Figures around the height y, so far apart that this pen leaves white between them; `left` of their width lies left of x."""
        put, wide, apart = [], 0.0, pens[clerk].width_mm + 0.3 * small
        for figure in text:
            strokes = Hand("plain", small, 1, 0.0).line(figure, 0, y + high / 2)
            a, b = min(p[0] for s in strokes for p in s), max(p[0] for s in strokes for p in s)
            put += [[(px - a + wide, py) for px, py in s] for s in strokes]
            wide += b - a + apart
        out.extend(Stroke(simplify([(px + x - left * (wide - apart), py) for px, py in s], 0.015), clerk) for s in put)

    for k, pen in enumerate(pens):
        top = _top(k, len(pens))
        _name(pen, k, top, out)
        for gap, x, y0, y1 in _groups(top):
            out += [Stroke([(x + i * gap, y0), (x + i * gap, y1)], k) for i in (-1, 0, 1)]
            note(f"{gap:g}", x, y1 + 1.7 + high / 2)
        for speed, x0, x1, y in _lines(top):
            n = 190  # so many points that no bend between two of them slows the printer down
            out.append(Stroke([(x0 + (x1 - x0) * i / n, y + 1.2 * sin(2 * pi * i / n * (x1 - x0) / 37)) for i in range(n + 1)], k, speed=float(speed)))
            note(str(speed), x0 - 2, y, left=1)
        for size, x0, x1, y in _sizes(top):
            out += [Stroke(simplify(s, 0.01), k) for s in Hand("plain", size, 1, 0.0).line(WORD, x0, y)]
            note(f"{size:g}", (x0 + x1) / 2, y + 2.9 + high / 2)
        for how, label, y in _landings(top):
            note(label, DASHES - 2, y, left=1)
            for i in range(6):
                out.append(Stroke([(DASHES + 8.5 * i, y), (DASHES + 8.5 * i + 4.5, y)], k, soaks=how == "moving"))
            for i in range(5):
                x = DASHES + 54 + 5 * i
                out.append(Stroke([(x, y), (x + 0.1, y)], k, soaks=how == "moving"))
    return sorted(out, key=lambda s: s.pen)


def _name(pen, k, top, out):
    """The pen's name in its own ink, in the column at the left, on up to three lines."""
    size = min(max(2.3, 4 * pen.width_mm), 5.0)
    room = COLUMN - LEFT - 5
    lines = Hand("print", size, k + 1, 0.6).broken(" ".join(pen.name.split()) or "pen", room)[:3]
    widest = max(Hand("print", size, 1, 0.0).width(line) for line in lines)
    size *= min(1.0, room / (widest * 1.08))
    hand = Hand("print", size, k + 1, 0.6)
    for i, line in enumerate(lines):
        out += [Stroke(simplify(s, 0.012), k) for s in hand.line(line, LEFT + 1, top + 5 + i * size * 3.1)]


# ---- What a person looks at, and what the answer changes.

def _choice(value, label, box, means, **sets):
    return {"value": value, "label": label, "box": box and [round(v, 1) for v in box], "means": means, "sets": sets}


def _width(top):
    out = []
    for i, (gap, x, y0, y1) in enumerate(_groups(top)):
        wide = round((gap + GAPS[i - 1]) / 2, 2) if i else 2.8
        out.append(_choice(gap, f"{gap:g}", (x - gap - 5, y0 - 1.5, x + gap + 5, y1 + 6.5), f"about {wide:g} mm wide" if i else "2.4 mm wide or more", width_mm=wide))
    return out + [_choice(NONE, "none of them", None, "under 0.2 mm wide", width_mm=0.2)]


def _speed(top):
    out = []
    for i, (v, x0, x1, y) in enumerate(_lines(top)):
        clean = SPEEDS[i - 1] if i else 25
        out.append(_choice(v, str(v), (x0 - 10.5, y - 2.2, x1 + 1.5, y + 2.2), f"clean up to {clean} mm/s", top_speed=float(clean)))
    return out + [_choice(NONE, "none of them", None, "clean as fast as this printer draws", top_speed=float(SPEEDS[-1]))]


def _letters(top):
    out = [_choice(size, f"{size:g}", (x0 - 1.5, y - size * 1.4 - 1, x1 + 1.5, y + 7), f"letters from {size:g} mm up", smallest_mm=size)
           for size, x0, x1, y in _sizes(top)]
    return out + [_choice(NONE, "none of them", None, "only big letters, from 4.5 mm up", smallest_mm=4.5)]


def _landing(top):
    means = {"standing": "comes down before it moves: exact starts", "moving": "comes down while it moves: no blots"}
    out = [_choice(how, label, (DASHES - 6.5, y - 2.4, DASHES + 76.5, y + 2.4), means[how], soaks=how == "moving") for how, label, y in _landings(top)]
    return out + [_choice("missing", "starts are missing in both", None, "it hangs too high or is dry: write the page heights")]


READINGS = {"width": ("Which is the first group of lines that has run together?", _width),
            "speed": ("Which is the first line with gaps, or clearly thinner than the ones before it?", _speed),
            "letters": ("Which is the smallest word that still reads well?", _letters),
            "landing": ("Which row looks better, without blots and with all its starts? If both do, take A.", _landing)}


def readings(job):
    """For each strip of a "pens" page: what to look at, where it is, and the choices."""
    if job.test != "pens":
        raise ValueError(f"{job.name!r} is not the page that measures pens")
    out = []
    for k in range(len(job.pens)):
        for name, (question, choices) in READINGS.items():
            found = choices(_top(k, len(job.pens)))
            boxes = [c["box"] for c in found if c["box"]]
            out.append({"pen": k, "reading": name, "question": question,
                        "box": [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)], "choices": found})
    return out


def measured(pen, answers):
    """The pen with the numbers read off its strip. answers: {"width": 0.8, "speed": "none", ...}; what is left out stays."""
    new = {}
    for name, value in answers.items():
        if name not in READINGS:
            raise ValueError(f"no reading called {name!r}; there are {', '.join(READINGS)}")
        choices = READINGS[name][1](0.0)
        hit = [c for c in choices if _same(c["value"], value)]
        if not hit:
            raise ValueError(f"{name}: {value!r} is none of {[c['value'] for c in choices]}")
        new.update(hit[0]["sets"])
    return replace(pen, **new)


def _same(a, b):
    try:
        return abs(float(a) - float(b)) < 1e-6
    except (TypeError, ValueError):
        return a == b
