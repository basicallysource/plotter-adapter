"""A PDF page as single pen strokes, and its blanks filled in by hand.

Text becomes a single-line font at the same place, size and width. A rule or the edge of a box becomes one stroke, once,
even where two boxes share it. Dark bars with white words become an outlined box with the words inside; gray shading
is left out. Small pictures (a logo) become their outlines.
"""
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pymupdf
from scipy import ndimage
from skimage import measure, morphology

from ..fonts import font, smooth
from ..job import Job, Pen, Stroke
from ..order import order as put_in_order
from ..order import simplify
from .letter import Hand

MM = 25.4 / 72
CAP = 0.714          # height of a capital in the usual text faces, of the type size
SIGNS = ("wingding", "zapf", "symbol", "dingbat")


_kept = {}  # the printed part of the last few pages, so that changing an answer is quick


def form(source, page=0, answers=None, hand="print", seed=1, bold=True, logo=True, pens=None):
    """answers: {field name, or the start of it: words, or true for a tick} or a JSON file with that.
    "@x,y" as a name writes at that point of the page (mm from the top left corner); "@x,y,size" also sets the size."""
    printed, fields, ticks, sheet, _ = _page(source, page, bold, logo)
    filled = [Stroke(simplify(s, 0.012), letter=size) for s, size in _answers(fields, ticks, answers, Hand(hand, 2.0, seed))]
    pens = pens or [Pen("ballpoint", "#1c1c20", 0.35)]
    if len(pens) > 1:  # the second pen fills in
        filled = [replace(s, pen=1) for s in filled]
    return Job(Path(source).stem, [replace(s, points=list(s.points)) for s in printed] + filled, pens, sheet)


def blanks(source, page=0):
    """What can be filled in, in reading order: name (a key for answers), kind ("words" or "choice"), boxes in sheet mm,
    values (for a choice, what to answer for each box; true for a lone checkbox) and length (most letters, or 0)."""
    _, fields, ticks, _, _ = _page(source, page, True, True)
    out = {}
    for w in fields:
        choice = w.field_type_string in ("CheckBox", "RadioButton")
        one = out.setdefault(w.field_name, {"name": w.field_name, "kind": "choice" if choice else "words", "boxes": [], "values": [],
                                            "length": 0 if choice else w.text_maxlen or 0})
        one["boxes"].append([round(v * MM, 2) for v in (ticks[w.xref] if choice else w.rect)])
        if choice:
            one["values"].append(True if w.field_type_string == "CheckBox" else _choice(w))
    return sorted(out.values(), key=lambda f: (round(f["boxes"][0][1] / 4), f["boxes"][0][0]))


def _page(source, page, bold, logo):
    """Everything about a page that no answer changes: its printed strokes, fields, tick boxes and size."""
    path = Path(source).resolve()
    key = (str(path), path.stat().st_mtime_ns, page, bold, logo)
    if key not in _kept:
        while len(_kept) > 3:
            _kept.pop(next(iter(_kept)))
        _kept[key] = _read_page(path, page, bold, logo)
    return _kept[key]


def _read_page(path, page, bold, logo):
    doc = pymupdf.open(str(path))
    p = doc[page]
    if p.rotation:
        p.set_rotation(0)
    sheet = (round(p.rect.width * MM, 1), round(p.rect.height * MM, 1))
    fields = list(p.widgets() or [])
    rules, strokes, boxes = _drawings(p)
    words, signs = _words(p, bold)
    for ink, full in signs:
        if 0.8 < ink.width / max(ink.height, 0.1) < 1.25 and full < 0.6:  # a box to tick, from a font of signs
            half = min(ink.width, ink.height) * 0.05
            boxes.append((ink.x0 + half, ink.y0 + half, ink.x1 - half, ink.y1 - half))
            rules += _box(*boxes[-1])
        else:
            strokes += _traced(p, ink)
    middle = lambda b: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    ticks = {}
    for w in fields:
        if w.field_type_string in ("CheckBox", "RadioButton"):
            box = min(boxes, key=lambda b: math.dist(middle(b), middle(w.rect)), default=None)
            if box is None or math.dist(middle(box), middle(w.rect)) > 8:
                box = _square(w.rect)
                rules += _box(*box)
            ticks[w.xref] = box
    strokes += _joined(rules)
    if logo:
        strokes += _pictures(p)
    printed = put_in_order([Stroke(simplify(s, 0.015)) for s in strokes if s] + [Stroke(simplify(s, 0.015), letter=size) for s, size in words])
    return printed, fields, ticks, sheet, (doc, p)  # the fields need their page


def _square(r):
    """The small box of a tick field: fields are a little larger than the box people see."""
    side = min(r.width, r.height) * 0.72
    cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
    return cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2


def _box(x0, y0, x1, y1):
    return [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]


def _drawings(p):
    """Straight rules in points, everything else as strokes in mm, and the small square boxes among the rules."""
    rules, strokes, boxes = [], [], []
    for g in p.get_drawings():
        stroked, fill = "s" in g["type"], g.get("fill")
        shade = sum(fill) / len(fill) if fill else 1.0
        items = list(g["items"])
        if not stroked and items and all(i[0] == "l" for i in items) and math.dist(items[-1][2], items[0][1]) > 0.5:
            items.append(("l", items[-1][2], items[0][1]))  # a filled shape closes by itself
        for item in items:
            if item[0] == "re":
                r = item[1].normalize()
                if min(r.width, r.height) < 2.2 and (stroked or shade < 0.6):  # a rule drawn as a thin box
                    cx, cy = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2
                    rules.append(((r.x0, cy), (r.x1, cy)) if r.width > r.height else ((cx, r.y0), (cx, r.y1)))
                elif stroked or shade < 0.6:
                    rules += _box(r.x0, r.y0, r.x1, r.y1)
                    if 4 < r.width < 16 and 0.8 < r.width / r.height < 1.25:
                        boxes.append((r.x0, r.y0, r.x1, r.y1))
            elif item[0] == "l" and (stroked or shade < 0.6):
                rules.append(((item[1].x, item[1].y), (item[2].x, item[2].y)))
            elif item[0] == "c" and (stroked or shade < 0.6):
                a, b, c, d = item[1:]
                n = max(4, int(math.dist(a, d) / 1.5))
                strokes.append([tuple(MM * ((1 - t) ** 3 * a[k] + 3 * t * (1 - t) ** 2 * b[k] + 3 * t * t * (1 - t) * c[k] + t**3 * d[k]) for k in (0, 1))
                                for t in (i / n for i in range(n + 1))])
            elif item[0] == "qu" and (stroked or shade < 0.6):
                q = item[1]
                corners = [q.ul, q.ur, q.lr, q.ll, q.ul]
                rules += [((a.x, a.y), (b.x, b.y)) for a, b in zip(corners, corners[1:])]
    return rules, strokes, boxes


def _joined(rules, same=0.35, double=1.3, gap=0.7):
    """Rules in points to strokes in mm: those on the same line that touch or overlap become one, and a long rule beside
    a longer one (the edge of a shaded bar beside the edge of its box) is left out."""
    out, lines = [], {0: [], 1: []}
    for a, b in rules:
        for k in (0, 1):  # k = 0: level, k = 1: upright
            if abs(a[1 - k] - b[1 - k]) < 0.15 and abs(a[k] - b[k]) > 0.5:
                lines[k].append(((a[1 - k] + b[1 - k]) / 2, *sorted((a[k], b[k]))))
                break
        else:
            if math.dist(a, b) > 0.5:
                out.append([(a[0] * MM, a[1] * MM), (b[0] * MM, b[1] * MM)])
    for k, group in lines.items():
        rows = []
        for at, lo, hi in sorted(group):
            if rows and at - rows[-1][0] < same:
                rows[-1][1].append((lo, hi))
            else:
                rows.append((at, [(lo, hi)]))
        parts = []
        for at, spans in rows:
            merged = []
            for lo, hi in sorted(spans):
                if merged and lo <= merged[-1][1] + gap:
                    merged[-1][1] = max(merged[-1][1], hi)
                else:
                    merged.append([lo, hi])
            parts += [(at, lo, hi) for lo, hi in merged]
        kept = []
        for at, lo, hi in sorted(parts, key=lambda s: s[1] - s[2]):
            if hi - lo > 40 and any(abs(at - o) < double and lo > a - 1.5 and hi < b + 1.5 for o, a, b in kept):
                continue
            kept.append((at, lo, hi))
        for at, lo, hi in kept:
            ends = [(lo, at), (hi, at)] if k == 0 else [(at, lo), (at, hi)]
            out.append([(x * MM, y * MM) for x, y in ends])
    return out


def _words(p, bold):
    """Strokes in mm for all words with the height of their small letters, and where the ink of each sign (a box, a heart, an arrow from a font of signs) is."""
    out, signs = [], []
    plain, italic = font("EMSReadability"), font("EMSReadabilityItalic")
    for block in p.get_text("rawdict", flags=pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES)["blocks"]:
        for line in block.get("lines", []):
            c, s = line["dir"]
            for span in line["spans"]:
                name, chars = span["font"].lower(), span["chars"]
                slanted = "ital" in name or name.endswith("it") or "obliq" in name or bool(span["flags"] & 2)
                heavy = "bold" in name or "black" in name or bool(span["flags"] & 16)
                face = italic if slanted else plain
                k = span["size"] * CAP / face.cap
                passes = 2 if bold and heavy and span["size"] >= 8.5 else 1
                for i, ch in enumerate(chars):
                    ox, oy = ch["origin"]
                    if any(n in name for n in SIGNS):
                        ink = _ink_box(p, pymupdf.Rect(ch["bbox"])) if ch["c"].strip() else None
                        if ink:
                            signs.append(ink)
                        continue
                    if not ch["c"].strip():
                        continue
                    if i + 1 < len(chars):
                        nx, ny = chars[i + 1]["origin"]
                        room = (nx - ox) * c + (ny - oy) * s
                    else:
                        room = (ch["bbox"][2] - ch["bbox"][0]) if abs(c) > 0.7 else (ch["bbox"][3] - ch["bbox"][1])
                    advance, strokes = face.glyph(ch["c"])
                    wide = min(max(room / max(advance * k, 1e-6), 0.7), 1.2)
                    side = (room - advance * k * wide) / 2
                    for one in strokes:
                        pts = smooth(one, 60) if len(one) > 2 else list(one)
                        put = lambda q, extra: [((ox + (x * k * wide + side + extra) * c + y * k * s) * MM,
                                                 (oy + (x * k * wide + side + extra) * s - y * k * c) * MM) for x, y in q]
                        # Bold: there and back, half a line's width apart, without lifting the pen.
                        out.append((put(pts, 0) + (put(pts[::-1], 0.19 / MM) if passes == 2 else []), k * face.x_height * MM))
    return out, signs


def _ink_box(p, r):
    """The part of a rectangle that is dark, in points, and how much of that part is."""
    r = pymupdf.Rect(r.x0 - 1, r.y0 - 2, r.x1 + 1, r.y1 + 2) & p.rect
    pix = p.get_pixmap(clip=r, dpi=288, colorspace=pymupdf.csGRAY, annots=False)
    dark = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.stride)[:, : pix.width] < 110
    # Only what is joined to the darkest middle: the words beside it are not part of the sign.
    label = morphology.label(dark, connectivity=2)
    sizes = np.bincount(label.ravel())[1:]
    if not len(sizes) or sizes.max() < 12:
        return None
    ys, xs = np.nonzero(label == sizes.argmax() + 1)
    k = r.width / pix.width
    box = pymupdf.Rect(r.x0 + xs.min() * k, r.y0 + ys.min() * k, r.x0 + (xs.max() + 1) * k, r.y0 + (ys.max() + 1) * k)
    return box, len(xs) / (np.ptp(xs) + 1) / (np.ptp(ys) + 1)


def _pictures(p):
    out = []
    for info in p.get_image_info():
        r = pymupdf.Rect(info["bbox"])
        if not r.is_empty and r.width * r.height < 0.08 * p.rect.width * p.rect.height:  # a scan of a page is not a logo
            out += _traced(p, r)
    return out


def _traced(p, r, dpi=450, thick_mm=1.3):
    """A small picture in black and white: thin parts, such as words, as their middle line, thick parts as their outline."""
    pix = p.get_pixmap(clip=r, dpi=dpi, colorspace=pymupdf.csGRAY, annots=False)
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.stride)[:, : pix.width].astype(float)
    dark = np.pad(ndimage.gaussian_filter(img, 1.0) < 128, 2)
    k = r.width * MM / pix.width
    out = []
    label = morphology.label(dark, connectivity=2)
    for n in range(1, label.max() + 1):
        blob = label == n
        if blob.sum() * k * k < 0.05:
            continue
        thick = 2 * k * ndimage.distance_transform_edt(blob).max()
        lines = _middle(morphology.skeletonize(blob)) if thick < thick_mm else [
            c[:, ::-1].tolist() for c in measure.find_contours(blob.astype(float), 0.5)]
        for line in lines:
            pts = [(r.x0 * MM + (x - 1.5) * k, r.y0 * MM + (y - 1.5) * k) for x, y in line]
            if len(pts) > 1 and sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) > 0.35:
                out.append(smooth(simplify(pts, 0.05), 0.3))
    return out


def _middle(thin):
    """Lines one pixel wide to lists of points (x, y), from end to end and between crossings."""
    left = {(x, y) for y, x in np.argwhere(thin).tolist()}
    ring = ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (-1, -1), (1, -1))
    near = lambda q: [(q[0] + dx, q[1] + dy) for dx, dy in ring if (q[0] + dx, q[1] + dy) in left]
    out = []
    while left:
        start = min(left, key=lambda q: (len(near(q)) != 1, q))
        line = [start]
        left.discard(start)
        while near(line[-1]):
            ahead = near(line[-1])
            if len(line) > 1:  # straight on at a crossing
                dx, dy = line[-1][0] - line[-2][0], line[-1][1] - line[-2][1]
                ahead.sort(key=lambda q: -((q[0] - line[-1][0]) * dx + (q[1] - line[-1][1]) * dy))
            line.append(ahead[0])
            left.discard(ahead[0])
        out.append(line)
    return out


def _answers(fields, ticks, answers, hand):
    if not answers:
        return []
    if not isinstance(answers, dict):
        answers = json.loads(Path(answers).read_text())
    out = []
    for name, value in answers.items():
        if value in (None, "", False) or name.startswith("_"):
            continue
        if name.startswith("@"):
            at = [float(v) for v in name[1:].split(",")]
            h = Hand("society", at[2], 5, 0.6) if len(at) > 2 else hand
            out += [(s, h.size) for s in h.line(str(value), at[0], at[1])]
            continue
        mine = [w for w in fields if (w.field_name or "").lower() == name.lower()] or [
            w for w in fields if (w.field_name or "").lower().startswith(name.lower())]
        if not mine:
            raise ValueError(f"no field on this page starts with {name!r}")
        ticked = [w for w in mine if w.field_type_string in ("CheckBox", "RadioButton")]
        if ticked:
            said = str(value).lower()
            hit = ticked if value is True else [w for w in ticked if _choice(w).lower() == said] or [w for w in ticked if said in _choice(w).lower()]
            if not hit:
                raise ValueError(f"{name}: no box called {value!r}; there are {[_choice(w) for w in ticked]}")
            out += [(s, None) for s in _cross(ticks[hit[0].xref], hand)]
        else:
            for w in mine if len({m.field_name for m in mine}) == 1 else mine[:1]:  # one name twice: the same words in both
                out += _written(w, str(value), hand)
    return out


def _choice(w):
    names = (w.button_states() or {}).get("normal") or []
    return " ".join(n.replace("#20", " ").replace("#28", "(").replace("#29", ")").replace("#2F", "/").replace("#2f", "/") for n in names)


def _cross(box, hand):
    x0, y0, x1, y1 = (v * MM for v in box)
    g = lambda: hand.r.gauss(0, 0.2)
    return [smooth([(x0 - 0.3 + g(), y0 + 0.2 + g()), ((x0 + x1) / 2 + g() * 0.5, (y0 + y1) / 2 + g() * 0.5), (x1 + 0.3 + g(), y1 - 0.1 + g())], 0.3),
            smooth([(x1 + 0.4 + g(), y0 - 0.4 + g()), ((x0 + x1) / 2 + g() * 0.5, (y0 + y1) / 2 + g() * 0.5), (x0 + g(), y1 + 0.2 + g())], 0.3)]


def _written(w, words, hand):
    """The words in their field, as (points, height of a small letter)."""
    x0, y0, x1, y1 = (v * MM for v in w.rect)
    size = min(2.3, 0.36 * (y1 - y0))
    base = y1 - 0.27 * (y1 - y0)
    room = x1 - x0 - 2.4

    def like(size):  # the same hand in another size, going on with its variation
        h = Hand("print", size, 0, hand.wobble)
        h.r = hand.r
        return h

    h = like(size)
    if w.text_maxlen and w.field_flags & (1 << 24):  # one letter to a box
        cell = (x1 - x0) / w.text_maxlen
        return [(s, h.size) for i, ch in enumerate(words[: w.text_maxlen]) if ch.strip()
                for s in h.line(ch, x0 + cell * (i + 0.5) - h.width(ch) / 2, base)]
    if h.width(words) * 1.06 > room:
        h = like(size * room / (h.width(words) * 1.06))
    return [(s, h.size) for s in h.line(words, x0 + 1.4, base)]
