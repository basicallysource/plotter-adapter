"""The dock between the holder and a pen's adapter.

The adapter goes in from the front 9 mm above its seat and slides down until its shoulder lies on the carriage. A printed
finger clicks behind the adapter's nub and keeps pressing it left, back and down, so it always lies on the same faces.
"""
import math

import cadquery as cq
from kit import P, box, rod

D = P["dock"]
X, FACE = D["x"], P["holder"]["y"][0]
FLANK = math.tan(math.radians(D["flank_deg"]))
DEPTH = tuple(P["holder"]["blades"]["y"])


def slab(points, y0, y1, lean=0.0):
    """A shape in (x, z), x counted from the dock's middle, between two depths; `lean` moves the far side to the right."""
    def ring(y, dx):
        return cq.Workplane("XZ", origin=(0, y, 0)).polyline([(X + x + dx, z) for x, z in points]).close()
    if not lean:
        return ring(y0, 0).extrude(-(y1 - y0))
    a, b = ring(y0, 0).wire().val(), ring(y1, lean).wire().val()
    return cq.Workplane(obj=cq.Solid.makeLoft([a, b], True))


def dovetail(z0, z1, deep, left=0.0, right=0.0, out=0.0):
    a = D["half_width"]
    p = [(X - a - left + out * FLANK, FACE - out), (X + a + right - out * FLANK, FACE - out), (X + a + right + deep * FLANK, FACE + deep), (X - a - left - deep * FLANK, FACE + deep)]
    return cq.Workplane("XY", origin=(0, 0, z0)).polyline(p).close().extrude(z1 - z0)


def under_45(z1):
    """Cuts a tongue's upper side to 45 degrees: the adapter prints standing on its head."""
    return cq.Workplane("YZ", origin=(X - 30, 0, 0)).polyline([(FACE, z1), (FACE + 9, z1 - 9), (FACE + 9, z1 + 9), (FACE, z1 + 9)]).close().extrude(60)


def tongues():
    """What the adapter has on its back: two tongues, the nub between them, the shoulder on top."""
    deep, s = D["tongue_deep"], D["shoulder"]
    out = None
    for z0, z1 in (D["low"], D["high"]):
        t = dovetail(z0, z1, deep, out=1.0).cut(under_45(z1))
        out = t if out is None else out.union(t)
    r = D["rib"]
    out = out.cut(box((X + r["x"][0] - r["air"], X + r["x"][1] + r["air"]), (FACE, 0), (0, D["shoulder"]["z"])))
    left, (_, bottom), (right, top) = D["nub"][0][0], D["nub"][0], D["nub"][-2]
    roof = [(left, top - 0.01), (right, top - 0.01), (right, top + deep), (left, top + deep)]
    wide = 2.6
    block = [(left, bottom), (left + wide, bottom), (left + wide, top + deep), (left, top + deep)]
    out = out.union(slab(D["nub"], FACE, FACE + deep, deep * FLANK).cut(box((X - 40, X + left), (-60, 0), (0, 99))))
    for points, lean in ((roof, deep * FLANK), (block, 0.0)):
        out = out.union(slab(points, FACE - 0.5 if not lean else FACE, FACE + deep, lean).cut(under_45(top + deep)).cut(box((X - 40, X + left), (-60, 0), (0, 99))))
    return out.union(box((X - s["half_width"], X + s["half_width"]), (FACE - 1, s["back_y"]), (s["z"], s["z"] + s["thick"])).edges("|Z and >Y").fillet(2.0))


def groove(z0, z1):
    """The way for the tongues: two pairs of lips with windows above them, and an eased front edge."""
    deep, l, r = D["groove_deep"], D["clear_left"], D["clear_right"]
    g = dovetail(z0 - 1, z1 + 1, deep, l, r)
    ease = cq.Workplane("XY", origin=(0, 0, z0 - 1)).polyline([(X - D["half_width"] - l - 0.6, FACE - 0.01), (X + D["half_width"] + r + 0.6, FACE - 0.01), (X + D["half_width"] + r, FACE + 0.6), (X - D["half_width"] - l, FACE + 0.6)]).close().extrude(z1 - z0 + 2)
    g = g.union(ease)
    w = D["half_width"] + deep * FLANK + 1.0
    for a, b in ((D["low"][1] - 0.3, D["high"][0] - 0.3), (D["high"][1] - 0.3, z1 + 1)):
        g = g.union(box((X - w, X + w), (FACE - 1, FACE + deep), (a, b)))
    return g


def rib(z0, z1):
    return box((X + D["rib"]["x"][0], X + D["rib"]["x"][1]), (FACE, FACE + D["groove_deep"] + 0.5), (z0, z1))


def finger(back):
    """(what to cut from the carriage, the finger itself): a leaf hanging from the carriage's top, an arm, and a round nose."""
    F = D["finger"]
    nx, nz = F["nose"]
    a, b = F["leaf_x"]
    lo, hi = nz - F["arm_half"], nz + F["arm_half"]
    room = 0.9
    cut = slab([(a - F["slot_left"], lo - room), (b + F["slot_right"], lo - room), (b + F["slot_right"], F["anchor_z"]), (a - F["slot_left"], F["anchor_z"])], FACE - 1, back + 9)
    rib = D["rib"]["x"][1]
    cut = cut.union(slab([(rib, lo - room), (a, lo - room), (a, hi + room), (rib, hi + room)], FACE - 1, back + 9))
    leaf = slab([(a, lo), (b, lo), (b, F["anchor_z"] + 0.5), (a, F["anchor_z"] + 0.5)], FACE, back)
    for x, s in ((a, -1), (b, 1)):
        r = 1.0
        leaf = leaf.union(slab([(x, F["anchor_z"] - r), (x + s * r, F["anchor_z"]), (x, F["anchor_z"] + 0.1)], FACE, back))
    r, deep = F["nose_r"], D["tongue_deep"]
    arm = slab([(nx + deep * FLANK + 0.3, lo), (a + 0.5, lo), (a + 0.5, hi), (nx + deep * FLANK + 0.3, hi)], FACE, back)
    octagon = [(nx + r * math.cos(math.radians(t)), nz + r * math.sin(math.radians(t))) for t in range(0, 360, 20)]
    nose = slab(octagon, FACE, FACE + deep, deep * FLANK)
    web = slab([(nx, nz - r * 0.98), (nx + 4, lo), (nx + 4, hi), (nx, nz + r * 0.98)], FACE, FACE + deep, deep * FLANK)
    return cut, leaf.union(arm).union(web).union(nose)


def leaf_edge_relief():
    """The finger's front edge lies in the carriage's face: the adapter keeps this much air over it."""
    F = D["finger"]
    return box((X + 1.0, X + 40), (FACE - P["adapter"]["finger_relief"], FACE + 0.01), (F["nose"][1] - F["arm_half"] - 1.2, F["nose"][1] + F["arm_half"] + 1.2))
