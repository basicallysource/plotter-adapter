"""Draws sea.svg: a moon over the sea, our own, made of long lines that are good to watch being drawn.

python examples/sea.py     (from a1-pen/software)
"""
import math
import random
from pathlib import Path

W, H, M = 215.9, 279.4, 14.0
MOON, R = (138.0, 84.0), 31.0
SHORE = 172.0  # the horizon
rnd = random.Random(4)


def noise(seed):
    r = random.Random(seed)
    waves = [(r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(0, 6.28)) for _ in range(7)]
    return lambda x, y: sum(math.sin(a * x + b * y + p) for a, b, p in waves) / 7


def moon():
    """One spiral from the middle out; it trembles where the moon is dark."""
    seas, out, t, pitch = noise(11), [], 0.6, 1.9
    while pitch * t / 6.2832 < R:
        r = pitch * t / 6.2832
        x, y = r * math.cos(t), r * math.sin(t)
        dark = max(0.0, seas(x / 9, y / 9) * 3.2 + 0.25) * min(1, (R - r) / 5)
        wob = 0.8 * min(dark, 1) * math.sin(r * t / 0.42)
        out.append((MOON[0] + (r + wob) * math.cos(t), MOON[1] + (r + wob) * math.sin(t)))
        t += 0.16 / max(r, 0.5)
    out += [(MOON[0] + R * math.cos(t + a / 40), MOON[1] + R * math.sin(t + a / 40)) for a in range(int(6.2832 * 40) + 2)]
    return [out]


def wind(x, y):
    """Which way the air flows: along the horizon, around the moon, and round two eddies of its own."""
    wx, wy = 1.0, 0.22 * math.sin(x / 23 + y / 31)
    for cx, cy, size, turn in ((*MOON, 46, 1.5), (52, 52, 26, -1.5), (62, 128, 22, 1.2), (190, 146, 16, -1.0)):
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy) + 1e-6
        pull = turn * math.exp(-((d / size) ** 2)) * 2.2
        wx, wy = wx - pull * dy / d, wy + pull * dx / d
    n = math.hypot(wx, wy)
    return wx / n, wy / n


def sky(gap=2.5, step=0.7):
    """Lines along the wind, evenly spaced (after Jobard and Lefer)."""
    cell, taken = gap, {}

    def free(x, y, dist, own=None):
        cx, cy = int(x // cell), int(y // cell)
        for i in range(cx - 1, cx + 2):
            for j in range(cy - 1, cy + 2):
                for px, py, who, n in taken.get((i, j), ()):
                    if math.hypot(px - x, py - y) < dist and not (who == own and abs(n) < 12):
                        return False
        return True

    def inside(x, y):
        return M < x < W - M and M < y < SHORE - 2.5 and math.hypot(x - MOON[0], y - MOON[1]) > R + 2.4

    lines, seeds = [], [(M + 2, SHORE - 5)]
    while seeds:
        x0, y0 = seeds.pop(0)
        if not (inside(x0, y0) and free(x0, y0, gap)):
            continue
        halves = []
        for way in (1, -1):
            x, y, half = x0, y0, []
            while len(half) < 900:
                ax, ay = wind(x, y)
                bx, by = wind(x + way * ax * step / 2, y + way * ay * step / 2)
                x, y = x + way * bx * step, y + way * by * step
                if not (inside(x, y) and free(x, y, gap * 0.55)):
                    break
                if any(math.hypot(px - x, py - y) < gap * 0.55 for px, py in half[:-14] + (halves[0][14:] if halves else [])):
                    break
                half.append((x, y))
            halves.append(half)
        line = halves[1][::-1] + [(x0, y0)] + halves[0]
        if len(line) * step < 9:
            continue
        lines.append(line)
        for n, (x, y) in enumerate(line):
            taken.setdefault((int(x // cell), int(y // cell)), []).append((x, y, len(lines), 99))
        for x, y in line[::4]:
            ax, ay = wind(x, y)
            seeds += [(x - ay * gap * 1.02, y + ax * gap * 1.02), (x + ay * gap * 1.02, y - ax * gap * 1.02)]
    return lines


def sea():
    """Swells from the horizon to the shore, each hiding what is behind it, joined at the sides."""
    swell, chop = noise(21), noise(22)
    xs = [M + i * 0.8 for i in range(int((W - 2 * M) / 0.8) + 1)]
    rows, y, near = [], SHORE, 0.0
    while y < H - M + 12:
        near = (y - SHORE) / (H - M - SHORE)
        tall = 0.6 + 17 * near**1.1
        rows.append([y - tall * (1.1 * swell(x / (16 + 30 * near), y / (9 + 16 * near)) + 0.3 * chop(x / (6 + 10 * near), y / 7)) for x in xs])
        y += 1.3 + 2.9 * near
    lines, top = [], [1e9] * len(xs)
    for ys in rows[::-1]:  # the nearest swell hides the ones behind it
        run = []
        for i, v in enumerate(ys):
            if v < top[i] - 0.45 and v < H - M:
                run.append((xs[i], v))
            else:
                if len(run) > 5:
                    lines.append(run)
                run = []
            top[i] = min(top[i], v)
        if len(run) > 5:
            lines.append(run)
    return lines[::-1]


def main():
    paths = []
    for name, lines in (("moon", moon()), ("sky", sky()), ("sea", sea())):
        paths += [f'<path id="{name}{i}" d="M{" L".join(f"{x:.2f},{y:.2f}" for x, y in line)}"/>' for i, line in enumerate(lines)]
        print(name, len(lines), "lines", round(sum(math.dist(a, b) for l in lines for a, b in zip(l, l[1:])) / 1000, 1), "m")
    out = Path(__file__).with_suffix(".svg")
    out.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">\n'
                   f'<g fill="none" stroke="#14325c" stroke-width="0.6">\n' + "\n".join(paths) + "\n</g>\n</svg>\n")


main()
