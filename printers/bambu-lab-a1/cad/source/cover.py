"""The front cover: one plate over everything that moves, with an opening the pen's adapter moves in. Two M3 screws in opposite
corners hold it; their sunk heads sit in cups that fit the frame and keep the cover straight."""
import cadquery as cq
from kit import P, box, rod

C, H = P["cover"], P["holder"]
(X0, X1), (Z0, Z1) = H["x"], H["z"]
BACK, FRONT = H["y"][0], H["y"][0] - C["thick"]      # the frame's front, and the cover's own
CUP_END = FRONT + C["head_deep"] + C["floor"]        # how far the screws' cups reach into the frame


def easy_ceiling(d, small, x, z, y):
    """Cuts for a hole that ends on a narrower one while it prints: two layers that bridge straight across, so nothing hangs in the air."""
    a, b, layer = d / 2, small / 2, 0.2
    first = box((x - b, x + b), (y - 0.01, y + layer), (z - a, z + a)).intersect(rod(d, (x, y - 1, z), (x, y + 1, z)))
    return first.union(box((x - b, x + b), (y - 0.01, y + 2 * layer), (z - b, z + b)))


def cover():
    r = H["corner"]
    p = box((X0, X1), (FRONT, BACK), (Z0, Z1)).edges("|Y").fillet(r).faces("<Y").edges().chamfer(0.8)
    m, o, c = C["moving"], C["opening"], C["channel"]
    p = p.cut(box(m["x"], (BACK - C["over_moving"], BACK + 1), m["z"]).edges("|Y").fillet(2.0).cut(corner_boss(0.4)))
    x, w, y = P["dock"]["x"], c["half"], FRONT + c["deep"]
    wide = P["adapter"]["bell"]["half"] + o["room"]
    p = p.cut(box((x - wide, x + wide), (FRONT - 1, BACK + 1), o["z"]).edges("|Y").fillet(o["round"]))
    way = cq.Workplane("XY", origin=(0, 0, Z0 - 1)).polyline([(x - w - 2, FRONT - 0.01), (x + w + 2, FRONT - 0.01), (x + w, y), (x - w, y)]).close().extrude(Z1 - Z0 + 2)
    p = p.cut(way)
    for sx, sz in C["screws"]:
        p = p.union(rod(C["cup"], (sx, FRONT + 1, sz), (sx, CUP_END, sz)))
        seat = FRONT + C["head_deep"]
        p = p.cut(rod(C["head_bore"], (sx, FRONT - 1, sz), (sx, seat, sz))).cut(rod(C["through"], (sx, seat - 1, sz), (sx, CUP_END + 1, sz)))
        p = p.cut(easy_ceiling(C["head_bore"], C["through"], sx, sz, seat))
    return p


def holes_in_frame():
    """What the frame gives way for: the screws' cups and their holes."""
    g, out = C["play"], None
    for x, z in C["screws"]:
        h = rod(C["cup"] + 2 * g, (x, BACK - 1, z), (x, CUP_END + g, z)).union(rod(C["hole"], (x, BACK - 1, z), (x, CUP_END + C["hole_deep"], z)))
        h = h.union(easy_ceiling(C["cup"] + 2 * g, C["hole"], x, z, CUP_END + g))
        out = h if out is None else out.union(h)
    return out


def corner_boss(grow=0.0):
    """The frame's lower right corner, filled for the lower screw."""
    b = C["corner_boss"]
    return box((b["x_from"] - grow, X1), (BACK - (1 if grow else 0), CUP_END + C["hole_deep"] + 1.2), (Z0, b["to_z"] + grow))


def seats():
    """Where the two screws' heads lie: (seat, way out)."""
    return [((x, FRONT + C["head_deep"], z), (0, -1, 0)) for x, z in C["screws"]]
