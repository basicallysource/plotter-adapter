"""A letter from a text file, in handwriting where no two letters are quite the same.

The text file: a blank line is a gap, a line starting with ">" goes to the right half (a date), a line starting with
"~" is signed. Everything random comes from the seed, so the same file gives the same page.
"""
import math
import random
from pathlib import Path

from ..fonts import font, smooth
from ..job import LETTER, Job, Pen, Stroke
from ..order import simplify

HANDS = {"script": ("EMSAllure", True), "print": ("EMSCasualHand", False), "round": ("EMSPepita", True), "slanted": ("EMSFelix", False),
         "tech": ("EMSTech", False), "bird": ("EMSBird", False), "society": ("EMSSociety", True), "plain": ("EMSReadability", False)}


WORD_GAP = 0.6  # the least white between two words at any height, in small-letter heights


class TooLong(ValueError):
    """More words than fit on one page."""


class Hand:
    def __init__(self, name="print", size_mm=2.6, seed=1, wobble=1.0):
        """size_mm: height of a small letter like x."""
        face, self.joined = HANDS.get(name, (name, False))
        self.font, self.k = font(face), size_mm / font(face).x_height
        self.size, self.r, self.wobble = size_mm, random.Random(seed), wobble

    def width(self, words):
        return self.font.width(words) * self.k

    def _letter(self, ch, lean):
        """One letter, a little different every time: its size, its slant, and a slow bend along its strokes."""
        r, w = self.r, self.wobble
        advance, strokes = self.font.glyph(ch)
        sx, sy = self.k * r.gauss(1, 0.028 * w), self.k * r.gauss(1, 0.035 * w)
        lean += r.gauss(0, 0.02 * w)
        turn = r.gauss(0, 0.012 * w)
        # A slow bend of the whole letter, not a tremble: strokes that meet still meet.
        amp, q = 0.055 * self.size * w, 6.28 / (3.2 * self.size)
        ax, px, ay, py = r.gauss(0, amp), r.uniform(0, 6.28), r.gauss(0, amp), r.uniform(0, 6.28)
        out = []
        for s in strokes:
            pts = [(x * sx + y * sy * lean - y * sy * turn, y * sy + x * sx * turn) for x, y in s]
            pts = [(x + ax * math.sin(q * y + px), y + ay * math.sin(q * x + py)) for x, y in pts]
            # A pen seldom starts or stops exactly where it did the last time.
            slip = 0.035 * self.size * w
            pts[-1] = (pts[-1][0] + r.gauss(0, slip), pts[-1][1] + r.gauss(0, slip))
            out.append(smooth(pts, 0.2))
        return advance * sx * r.gauss(1, 0.02 * w), out

    def line(self, words, x, y, tilt=0.0, lean=0.0):
        """Strokes for one line of writing, the baseline starting at x, y (sheet mm)."""
        r, w = self.r, self.wobble
        out, x0 = [], x
        drift = 0.0
        phase, period, height = r.uniform(0, 6.28), r.uniform(55, 95), r.uniform(0.1, 0.28) * w
        rows = lambda y: math.floor(y / (0.5 * self.size))
        ends = {}  # how far right the word before reaches, by height: a slanted d leans over the gap behind it
        for word in words.split(" "):
            word_lean = lean + r.gauss(0, 0.012 * w)
            last, first = None, len(out)
            for i, ch in enumerate(word):
                drift = 0.8 * drift + r.gauss(0, 0.05 * self.size * w * 0.5)
                base = y + drift + (x - x0) * tilt + height * math.sin(6.28 * (x - x0) / period + phase)
                advance, strokes = self._letter(ch, word_lean)
                if i == 0 and strokes:
                    x += max([0.0] + [ends[k] + WORD_GAP * self.size - x - px for s in strokes for px, py in s
                                      for k in range(rows(py) - 1, rows(py) + 2) if k in ends])
                put = [[(px + x, base - py) for px, py in s] for s in strokes]
                if self.joined and last and put and math.dist(last[-1], put[0][0]) < 0.28 * self.size and ch.islower():
                    last.extend(smooth([last[-1], put[0][0]], 0.2)[1:] + put[0][1:])
                    out += put[1:]
                    last = out[-1] if put[1:] else last
                else:
                    out += put
                    last = out[-1] if put else None
                x += advance + (0.13 * self.size if ch.isdigit() else 0)  # figures stand a little apart
            if word:
                ends = {}
                for px, py in (p for s in out[first:] for p in s):
                    k = rows(y - py + (px - x0) * tilt)
                    ends[k] = max(ends.get(k, -math.inf), px)
            x += self.width(" ") * max(0.8, r.gauss(1.05, 0.13 * w))
        return out

    def broken(self, words, width):
        """Words into lines, each a little shorter or longer than the last, as people do."""
        lines, line = [], ""
        limit = width
        for word in words.split():
            trial = f"{line} {word}".strip()
            if line and self.width(trial) > limit:
                lines.append(line)
                line, limit = word, width - abs(self.r.gauss(0, 3.0))
            else:
                line = trial
        return lines + [line] if line else lines


def letter(source, hand="print", size_mm=2.6, seed=1, margins_mm=(24, 24, 20, 20), leading=3.5, signature=None, pen=None, wobble=1.0, sheet=LETTER):
    """margins_mm: left, top, right, bottom. leading: line spacing in small-letter heights."""
    path = Path(source)
    text = path.read_text().replace("\t", " ").rstrip("\n").split("\n")
    if signature:
        text += ["", "~ " + signature]
    h = Hand(hand, size_mm, seed, wobble)
    sign = Hand("society", size_mm * 1.75, seed + 7, wobble * 0.6)
    left, top, right, bottom = margins_mm
    width = sheet[0] - left - right
    y, step, strokes = top + size_mm * 2, size_mm * leading, []
    for raw in text:
        if not raw.strip():
            y += step * 0.62
            continue
        r = h.r
        if raw.startswith("~"):
            y += step * 0.9
            strokes += [(s, sign.size) for s in sign.line(raw[1:].strip(), left + width * 0.5 + r.uniform(0, 4), y, -0.03)]
            y += step
            continue
        x, room = left, width
        if raw.startswith(">"):
            raw, x, room = raw[1:], left + width * 0.5, width * 0.5
        for line in h.broken(raw, room):
            strokes += [(s, size_mm) for s in h.line(line, x + r.gauss(0, 0.7 * wobble), y, r.gauss(-0.002, 0.002) * wobble)]
            y += step * r.gauss(1, 0.012 * wobble)
    if y - step > sheet[1] - bottom:
        raise TooLong(f"the letter is {y - step - sheet[1] + bottom:.0f} mm too long for one page: a smaller size_mm, or less text")
    done = [Stroke(simplify(s, 0.012), letter=size) for s, size in strokes if len(s) > 1]
    return Job(path.stem, done, [pen or Pen("ballpoint", "#1f3a93", 0.35)], sheet)
