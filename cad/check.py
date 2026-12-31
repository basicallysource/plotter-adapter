"""Checks with numbers: what touches what, at rest, pushed up, and on the way into the dock."""
import adapter
import holder
import plate
import together
from kit import P, rod


def overlap(a, b):
    r = a.intersect(b)
    return round(sum(s.Volume() for s in r.solids().vals()), 2)


def seating(size="thick"):
    """The adapter along its way in: straight in at the top, then down to its seat. What it overlaps with the holder, mm3; only the finger should."""
    a, h, d = adapter.adapter(size), holder.holder(), P["dock"]["drop"]
    return [(u, -v, overlap(a.translate((0, v, u)), h)) for u, v in ((d, -6), (d, -1), (d, 0), (6, 0), (4, 0), (2, 0), (0, 0))]


def screws_go_in(length=8.0, head=(5.6, 3.0)):
    """Whether every M3 screw has a way in and its key a way to it: what each path overlaps, mm3. A screw comes along its axis, except a hook's: there the hook slides up onto the screw."""
    J, H, F, B = P["board"]["joint"], P["board"]["hook"], P["plate"], P["board"]
    parts, z, out = {n: s for n, s in together.bed() if not n.startswith("clip")}, J["z"], {}
    (x0, x1), (y0, y1) = B["middle"]["lies_x"], B["middle"]["lies_y"]
    leg = B["rail"]["leg"]
    along = lambda at, way, a, b, d: rod(d, [p + w * a for p, w in zip(at, way)], [p + w * b for p, w in zip(at, way)])
    ways = {f"front {x:.0f}": ((x, y0 - B["front"]["web"], z), (0, -1, 0)) for x in (x0 + a for a in J["short_edges_at"])}
    for y in [y1 - a for a in J["long_edges_at"]] + [B["front"]["side_screw"]["y"]]:
        ways |= {f"left {y:.0f}": ((x0 - leg, y, z), (-1, 0, 0)), f"right {y:.0f}": ((x1 + leg, y, z), (1, 0, 0))}
    ways |= {f"back {x:.0f}": ((x, y1 + leg, z), (0, 1, 0)) for x in B["back_rail"]["screws_at_x"]}
    for name, (seat, way) in ways.items():
        path = along(seat, way, 0.01, 60, head[0])
        out[name] = sum(overlap(path, s) for s in parts.values())
    for i, name in enumerate(("hook-left", "hook-right")):
        x = H["hole_x"][i]
        loose = rod(3.0, (x, y1 - 1, z), (x, y1 + leg + 0.4, z)).union(rod(head[0], (x, y1 + leg + 0.4, z), (x, y1 + leg + 0.4 + head[1], z)))
        key = rod(2.9, (x, y1 + leg + head[1], z), (x, y1 + 80, z))
        out[name] = max(overlap(parts[name].translate((0, 0, -d)), loose) for d in (0, 1, 2, 4, 6, 8, 10)) + overlap(parts[name], key)
    face = plate.plate()
    back = face.val().BoundingBox().ymax
    for x, zz in F["screws"]:
        sunk = rod(head[0], (x, back - head[1] - 0.2, zz), (x, back - 0.2, zz))     # its head must sink under the tape
        out[f"holder {x:.0f} {zz:.0f}"] = overlap(sunk, face) + overlap(rod(head[0], (x, back - 0.2, zz), (x, back + 40, zz)), face)
    return out


def masses():
    """Grams, printed with 3 walls and 15 % infill: about 0.6 of solid."""
    g = lambda s: round(s.val().Volume() / 1000 * 1.31 * 0.6, 1)
    return {"moving part of the holder": g(holder.carriage()), "whole holder": g(holder.holder()), **{f"adapter {s}": g(adapter.adapter(s)) for s in P["adapter"]["sizes"]}}


if __name__ == "__main__":
    for size, d in (("thin", 7.0), ("thin", 10.5), ("medium", 14.5), ("thick", 14.0), ("thick", 18.5)):
        parts = together.head(size, d)
        hits = [(n, m, overlap(a, b)) for i, (n, a) in enumerate(parts) for m, b in parts[i + 1:]]
        print(size, d, "axis y", round(adapter.axis_y(d), 1), "touching:", [h for h in hits if h[2] > 0.01] or "nothing")
    print("seating (up, out, overlap):", seating())
    stuck = {n: v for n, v in screws_go_in().items() if v > 0.01}
    print("screws with no way in:", stuck or "none")
    print("masses, g:", masses())
    print("holder lowest point above the nozzle:", round(holder.holder().val().BoundingBox().zmin, 1))
