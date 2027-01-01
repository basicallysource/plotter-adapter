"""The holder: a frame, and in it the carriage on two printed blades. The carriage rises when the pen meets the paper.

It comes with a click for the pens' adapters, or with magnets.
"""
import cadquery as cq
import cover
from dock import FACE, finger, groove, magnet_holes, rib
from kit import P, box, rod

H, S = P["holder"], P["plate"]["screws"]


def frame():
    """The ring that carries everything, with two bosses on its left wall for screws and, later, a spring."""
    (x0, x1), (y0, y1), (z0, z1) = H["x"], H["y"], H["z"]
    low, t = H["low_back"], H["top_pocket"]
    whole = box((x0, x1), (y0, y1), (z0, z1)).edges("|Y").fillet(H["corner"])
    p = whole.cut(box((x0 + H["wall_left"], x1 - H["wall_right"]), (y0 - 1, y1 + 1), (z0 + H["bar_low"], H["bar_top_from"])).edges("|Y").fillet(1.0))
    for b in H["bosses"]:
        p = p.union(box(b["x"], (y0, y1), b["z"]).edges("|Y and >X").fillet(1.2))
    p = p.cut(box((x0 - 1, x1 + 1), (low["y"], y1 + 1), (z0 - 1, low["below_z"])))
    p = p.cut(box(t["x"], (t["from_y"], y1 + 1), t["z"]).edges("|Y").fillet(1.5))
    for x, z in S:
        p = p.cut(rod(H["screw_hole"], (x, y1 + 1, z), (x, y1 - H["screw_deep"], z)))
    p = p.union(cover.corner_boss().intersect(whole))
    return p.cut(cover.holes_in_frame()).faces(">Y").edges().edges("<X or >X or >Z").chamfer(0.4)


def carriage(hold="click"):
    """What moves: the dock's block, the post that joins it to both blades, and the arm under the spring's place."""
    c, q, a, depth = H["carriage"], H["post"], H["arm"], tuple(H["blades"]["y"])
    shallow, back = c["shallow"], (depth[0], c["y_back"])
    post = box(q["x"], depth, q["z"]).cut(box((q["slim_x"], 99), (-99, 0), (0, q["slim_below"])))
    p = box(c["x"], back, c["z"]).edges("|Y and <X").fillet(1.2).union(post)
    thin = box((c["x"][0] - 1, q["x"][0]), (shallow["y"], depth[1] + 1), (shallow["above_z"], c["z"][1] + 1))
    p = p.cut(thin)
    p = p.union(box((a["x"][0], c["x"][0] + 2), back, a["z"]).edges("|Y and <X").fillet(1.0))
    if hold == "magnet":
        p = p.cut(magnet_holes(c["y_back"]))
    else:
        hole, spring = finger(c["y_back"])
        p = p.cut(groove(c["z"][1])).union(rib(*c["z"])).cut(hole).union(spring.cut(thin))
    return p


def notch(r, z0, z1):
    """Takes the back edge of a blade away over part of its length, with sloped ends. Near the middle, where a blade hardly bends."""
    (a, b), y, far = r["x"], r["y"], H["y"][1] + 1
    return cq.Workplane("XY", origin=(0, 0, z0)).polyline([(a, y), (b, y), (b + far - y, far), (a - far + y, far)]).close().extrude(z1 - z0)


def root(x, z, s, k, r, depth):
    """A quarter round in the corner between a blade and what it grows from."""
    sq = box(sorted((x, x + s * r)), depth, sorted((z, z + k * r)))
    return sq.cut(rod(2 * r, (x + s * r, depth[0] - 1, z + k * r), (x + s * r, depth[1] + 1, z + k * r)))


def holder(hold="click"):
    b, c, s = H["blades"], H["carriage"], H["spring_pocket"]
    depth, t, (xa, xb) = tuple(b["y"]), b["thick"], b["x"]
    p = frame().union(carriage(hold))
    for z in (b["low_z"], b["high_z"]):
        p = p.union(box((xa - 0.5, xb + 0.5), depth, (z, z + t)))
        for x, side in ((xa, 1), (xb, -1)):
            for face, k in ((z, -1), (z + t, 1)):
                tight = side < 0 and k > 0 and z == b["low_z"]
                r = min(b["root_round"], (c["z"][0] - face) / 2) if tight else b["root_round"]
                p = p.union(root(x, face, side, k, r, depth))
    for z, n in ((b["low_z"], b["neck"]), (b["high_z"], b.get("neck_high"))):
        if n:
            mid, half = z + t / 2, n["thick"] / 2
            p = p.union(box(n["x"], depth, (mid - half, mid + half)).edges("|Y").chamfer((n["thick"] - t) / 2 - 0.01))
    heat, knob = H["heat_relief"], H["knob_relief"]
    p = p.cut(notch(heat, z0 := H["z"][0] - 1, heat["below_z"]).intersect(box((xa + 2, xb - 2), (-40, 0), (z0, 40))))
    p = p.cut(notch(knob, knob["above_z"], knob["below_z"]).intersect(box((xa + 2, xb - 2), (-40, 0), (0, 99))))
    return p.cut(rod(s["d"], (s["x"], s["y"], s["from_z"]), (s["x"], s["y"], s["to_z"])))
