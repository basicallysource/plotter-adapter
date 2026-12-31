"""Fonts whose letters are single pen strokes, read from SVG font files."""
import html
import math
import re
from functools import lru_cache
from pathlib import Path

FOLDER = Path(__file__).parent / "sources" / "fonts"
SAME = {"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u00a0": " ", "\u2022": "\u00b7", "\u2011": "-",
        "\u2010": "-", "\u00ad": "-", "\ufb01": "fi", "\ufb02": "fl", "\u2026": "..."}


class Font:
    def __init__(self, name):
        text = (FOLDER / f"{name}.svg").read_text()
        self.name, self.glyphs = name, {}
        for tag in re.findall(r"<glyph ([^>]*)/>", text):
            a = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
            if "unicode" in a:
                self.glyphs[html.unescape(a["unicode"])] = (float(a.get("horiz-adv-x", 400)), _strokes(a.get("d", "")))
        top = lambda c: max(y for s in self.glyphs[c][1] for _, y in s)
        self.cap, self.x_height = top("H"), top("x")
        self.glyphs = {c: (a, _linked(s, 0.07 * self.cap, 1.7 * self.cap)) for c, (a, s) in self.glyphs.items()}

    def glyph(self, ch):
        """(advance, strokes) in font units, y up from the baseline."""
        ch = SAME.get(ch, ch)
        if len(ch) > 1:
            x, out = 0.0, []
            for c in ch:
                a, s = self.glyph(c)
                out += [[(px + x, py) for px, py in one] for one in s]
                x += a
            return x, out
        return self.glyphs.get(ch) or (self.glyphs.get(" ", (300, []))[0], [])

    def width(self, words):
        return sum(self.glyph(c)[0] for c in words)


def _strokes(d):
    out = []
    for c, x, y in re.findall(r"([ML])\s*(-?[\d.]+(?:e-?\d+)?)[ ,]+(-?[\d.]+(?:e-?\d+)?)", d):
        if c == "M":
            out.append([])
        out[-1].append((float(x), float(y)))
    return [s for s in out if len(s) > 1 or s]


def _linked(strokes, near, back):
    """Fewer lifts: a stroke that starts on ink already there is reached by going back along that ink.

    A lift costs about 0.3 s, going back over 2 mm of a line about 0.05 s, and the line only gets a little darker.
    """
    left, out = [list(s) for s in strokes], []
    while left:
        cur = left.pop(0)
        while left:
            best = None
            for i, s in enumerate(left):
                for flip in (False, True):
                    way = _way_back(cur, s[-1] if flip else s[0], near)
                    if way and way[0] <= back and (best is None or way[0] < best[0]):
                        best = (*way, i, flip)
            if best is None:
                break
            _, path, i, flip = best
            s = left.pop(i)
            cur += path + (s[::-1] if flip else s)
        out.append(cur)
    return out


def _way_back(line, to, near):
    """(length, points) from the end of a line back along it to the place nearest this point, if it is near enough."""
    gone, path = 0.0, []
    if math.dist(line[-1], to) <= near:
        return 0.0, []
    for a, b in zip(line[::-1], line[-2::-1]):
        d = math.dist(a, b)
        t = 0.0 if d == 0 else min(1.0, max(0.0, ((to[0] - a[0]) * (b[0] - a[0]) + (to[1] - a[1]) * (b[1] - a[1])) / d**2))
        foot = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        if math.dist(foot, to) <= near:
            return gone + d * t, path + [foot]
        gone += d
        path.append(b)
    return None


@lru_cache(None)
def font(name):
    return Font(name)


def smooth(points, step, corner=1.15):
    """The same path with its bends rounded (centripetal Catmull-Rom), its real corners kept."""
    if len(points) < 3:
        return list(points)
    cuts = [0]
    for i in range(1, len(points) - 1):
        (ax, ay), (bx, by), (cx, cy) = points[i - 1 : i + 2]
        t = math.atan2(cy - by, cx - bx) - math.atan2(by - ay, bx - ax)
        if abs((t + math.pi) % (2 * math.pi) - math.pi) > corner:
            cuts.append(i)
    cuts.append(len(points) - 1)
    out = [points[0]]
    for a, b in zip(cuts, cuts[1:]):
        run = points[a : b + 1]
        if len(run) == 2:
            out.append(run[1])
            continue
        p = [(2 * run[0][0] - run[1][0], 2 * run[0][1] - run[1][1]), *run, (2 * run[-1][0] - run[-2][0], 2 * run[-1][1] - run[-2][1])]
        for i in range(1, len(p) - 2):
            p0, p1, p2, p3 = p[i - 1 : i + 3]
            t = [0.0]
            for q, r in ((p0, p1), (p1, p2), (p2, p3)):
                t.append(t[-1] + max(math.dist(q, r), 1e-6) ** 0.5)
            n = max(1, round(math.dist(p1, p2) / step))
            for k in range(1, n + 1):
                u = t[1] + (t[2] - t[1]) * k / n
                mix = lambda q, r, a, b: tuple((b - u) / (b - a) * m + (u - a) / (b - a) * w for m, w in zip(q, r))
                a1, a2, a3 = mix(p0, p1, t[0], t[1]), mix(p1, p2, t[1], t[2]), mix(p2, p3, t[2], t[3])
                out.append(mix(mix(a1, a2, t[0], t[2]), mix(a2, a3, t[1], t[3]), t[1], t[2]))
    return out
