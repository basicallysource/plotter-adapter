"""Draws hills.svg: a sun going down behind hills, our own, for three pens: orange, blue, green.

python examples/hills.py     (from a1-pen/software)
"""
import math
import random
from pathlib import Path

W, H, M = 215.9, 279.4, 14.0
SUN, R = (133.0, 88.0), 39.0
STEP = 0.5
XS = [M + i * STEP for i in range(int((W - 2 * M) / STEP) + 1)]
SLIM = 0.27  # half a tree's width, of its height
rnd = random.Random(7)


def ridge(seed, base, tall, long, rough):
    """The top of one hill range, from left to right."""
    r = random.Random(seed)
    waves = [(tall / n**1.25, long / n, r.uniform(0, 6.28)) for n in range(1, 4)]
    small = [(rough / n**0.8, 23.7 / n**1.27, r.uniform(0, 6.28)) for n in range(1, 7)]
    return [base - sum(a * math.sin(6.2832 * x / l + p) for a, l, p in waves + small) for x in XS]


#        seed base  tall long rough
RIDGES = [ridge(3, 124, 9, 150, 1.6), ridge(12, 146, 11, 190, 1.0), ridge(5, 173, 11, 170, 0.5), ridge(8, 204, 10, 230, 0.0)]


def at(line, x):
    i = min(max((x - M) / STEP, 0), len(line) - 1.001)
    return line[int(i)] + (line[int(i) + 1] - line[int(i)]) * (i - int(i))


def runs(points, shown, least=4.0):
    """The parts of a line that can be seen."""
    out, run = [], []
    for p in points + [None]:
        if p is not None and shown(*p):
            run.append(p)
        else:
            if len(run) > 1 and math.dist(run[0], run[-1]) + len(run) * 0.1 > least:
                out.append(run)
            run = []
    return out


def forest():
    """(x, foot, height) of every tree, the far ones first, so that none stands in another."""
    out = []
    for _ in range(4000):
        x, deep = rnd.uniform(M + 7, W - M - 7), rnd.random()
        foot = at(RIDGES[3], x) + 5 + 50 * deep
        tall = (15 + 15 * deep) * rnd.uniform(0.85, 1.15)
        thick = 0.5 + 0.5 * math.sin(x / 19 + 0.8)  # they stand in groups
        if foot < H - M - 1 and rnd.random() < thick and all(abs(x - a) > SLIM * (tall + t) + 1.0 or abs(foot - b) > max(tall, t) + 2.5 for a, b, t in out):
            out.append((x, foot, tall))
        if len(out) == 24:
            break
    return sorted(out, key=lambda t: t[1])


TREES = forest()


def in_tree(x, y, room=1.4):
    return any(foot - tall - room < y < foot + room and abs(x - a) < SLIM * tall * (y - foot + tall) / tall + room for a, foot, tall in TREES)


def tree(x, foot, tall):
    """One line: down the crown in ever wider swings, then the trunk."""
    rows, crown = max(8, round(tall / 1.55)), tall * 0.86
    out = [(x, foot - tall), (x, foot - tall * 0.94)]
    for i in range(1, rows + 1):
        wide = SLIM * crown * (i / rows) ** 0.85 * rnd.uniform(0.86, 1.08)
        out.append((x + (wide if i % 2 else -wide), foot - tall * 0.94 + (crown - tall * 0.06) * i / rows))
    return out + [(x, foot - tall + crown - 0.4), (x, foot)]


def sun():
    """One spiral, open where the first range stands in front of it."""
    pitch, t, out = 2.1, 0.8, []
    while pitch * t / 6.2832 < R:
        r = pitch * t / 6.2832
        out.append((SUN[0] + r * math.cos(t), SUN[1] + r * math.sin(t)))
        t += 0.4 / max(r, 0.5)
    out += [(SUN[0] + R * math.cos(t + a / 80), SUN[1] + R * math.sin(t + a / 80)) for a in range(int(6.2832 * 80 * 0.72))]  # until it meets itself
    return runs(out, lambda x, y: y < at(RIDGES[0], x) - 1.6)


def hills():
    """Under each ridge the same line again and again, always further apart, as if mist lay between the ranges."""
    out = []
    for k, top in enumerate(RIDGES[:3]):
        low, gap = 0.0, 1.5
        front = RIDGES[k + 1]
        while low < 60:
            line = [(x, y + low) for x, y in zip(XS, top)]
            out += runs(line, lambda x, y: y < at(front, x) - 1.6 and not in_tree(x, y))
            low += gap
            gap *= 1.16
    return out


def birds():
    out = []
    for x, y, s in ((52, 62, 7), (66, 53, 5.5), (72, 70, 4.5)):
        out.append([(x + s * (i / 12 - 1), y - 0.42 * s * math.sin(math.pi * (abs(i - 12) / 12) ** 0.7) + 0.12 * (i - 12) / 12 * s) for i in range(25)])
    return out


def meadow():
    """The near hill in green: its ridge, and lines down its slope that make room for the trees."""
    out, low, gap = [], 0.0, 3.2
    while low < 80:
        line = [(x, y + low * (1 + 0.12 * math.sin(x / 31))) for x, y in zip(XS, RIDGES[3])]
        out += runs(line, lambda x, y: y < H - M and not in_tree(x, y), 6.0)
        low += gap
        gap *= 1.13
    return out


def main():
    parts = (("sun", "#e8742c", sun()), ("hills", "#23508e", hills() + birds()), ("trees", "#2c7a4b", meadow() + [tree(*t) for t in TREES]))
    groups = []
    for name, color, lines in parts:
        paths = [f'<path d="M{" L".join(f"{x:.2f},{y:.2f}" for x, y in line)}"/>' for line in lines]
        groups.append(f'<g id="{name}" fill="none" stroke="{color}" stroke-width="0.5">\n' + "\n".join(paths) + "\n</g>")
        print(name, len(lines), "lines", round(sum(math.dist(a, b) for l in lines for a, b in zip(l, l[1:])) / 1000, 1), "m")
    Path(__file__).with_suffix(".svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">\n' + "\n".join(groups) + "\n</svg>\n")


main()
