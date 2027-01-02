"""The dock between the holder and a pen's adapter: a click, or magnets.

Click: the adapter goes in from the front 6 mm above its seat and slides down onto the groove's floor. A printed finger clicks
behind the adapter's nub and keeps pressing it left, back and down, so it always lies on the same faces.

Magnets: a blunt pyramid on the adapter's back finds its place in the carriage; magnets on both sides only pull it in.
"""
import math

import cadquery as cq
from kit import P, box, rod

D = P["dock"]
M = D["magnets"]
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
    """What the adapter has on its back: two tongues and the nub. The lower tongue has only its left half, so that the finger's nose passes beside it."""
    deep, r, free = D["tongue_deep"], D["rib"], D["low_right"]
    out = None
    for z0, z1 in (D["low"], D["high"]):
        t = dovetail(z0, z1, deep, out=1.0).cut(under_45(z1))
        out = t.cut(box((X + free, X + 40), (FACE, 0), (0, 99))) if out is None else out.union(t)
    out = out.cut(box((X + r["x"][0] - r["air"], X + r["x"][1] + r["air"]), (FACE, 0), (0, 99)))
    left, (_, bottom), (right, top) = D["nub"][0][0], D["nub"][0], D["nub"][-2]
    roof = [(left, top - 0.01), (right, top - 0.01), (right, top + deep), (left, top + deep)]
    block = [(left, bottom), (free, bottom), (free, top + deep), (left, top + deep)]
    out = out.union(slab(D["nub"], FACE, FACE + deep, deep * FLANK).cut(box((X - 40, X + left), (-60, 0), (0, 99))))
    for points, lean in ((roof, deep * FLANK), (block, 0.0)):
        out = out.union(slab(points, FACE - 0.5 if not lean else FACE, FACE + deep, lean).cut(under_45(top + deep)).cut(box((X - 40, X + left), (-60, 0), (0, 99))))
    return out


def groove(top, standing=False):
    """The way for the tongues, open at the top and closed under the lower one: that floor carries the adapter. Two pairs of lips, windows above them, an eased front edge.
    standing: the part prints upright, so the upper lips grow out of the sides at 45 degrees."""
    deep, l, r, a = D["groove_deep"], D["clear_left"], D["clear_right"], D["half_width"]
    floor, free = D["low"][0], D["nub"][0][1] - 0.3
    w = a + deep * FLANK + 1.0
    g = dovetail(floor, top + 1, deep, l, r)
    ease = cq.Workplane("XY", origin=(0, 0, floor)).polyline([(X - a - l - 0.6, FACE - 0.01), (X + a + r + 0.6, FACE - 0.01), (X + a + r, FACE + 0.6), (X - a - l, FACE + 0.6)]).close().extrude(top + 1 - floor)
    g = g.union(ease).cut(box((X + D["low_right"] + 0.6, X + 40), (-60, 0), (0, free)))
    lips = D["high"][0] - 0.3
    windows = box((X - w, X), (FACE - 1, FACE + deep), (D["low"][1] - 0.3, lips)).union(box((X, X + w), (FACE - 1, FACE + deep), (free, lips)))
    if standing:
        for s, inner in ((-1, a + l), (1, a + r)):
            windows = windows.cut(slab([(s * inner, lips), (s * (w + 1), lips), (s * (w + 1), lips - (w + 1 - inner))], FACE - 2, FACE + deep + 1))
    return g.union(windows).union(box((X - w, X + w), (FACE - 1, FACE + deep), (D["high"][1] - 0.3, top + 1)))


def rib(z0, z1):
    return box((X + D["rib"]["x"][0], X + D["rib"]["x"][1]), (FACE, FACE + D["groove_deep"] + 0.5), (z0, z1))


def finger(back):
    """(what to cut from the carriage, the finger itself): a leaf standing up from below, an arm, and a round nose."""
    F = D["finger"]
    nx, nz = F["nose"]
    (a, b), foot = F["leaf_x"], F["anchor_z"]
    lo, hi = nz - F["arm_half"], nz + F["arm_half"]
    room = 0.9
    cut = slab([(a - F["slot_left"], foot), (b + F["slot_right"], foot), (b + F["slot_right"], hi + room), (a - F["slot_left"], hi + room)], FACE - 1, back + 9)
    edge = D["rib"]["x"][1]
    cut = cut.union(slab([(edge, lo - room), (a, lo - room), (a, hi + room), (edge, hi + room)], FACE - 1, back + 9))
    leaf = slab([(a, foot - 0.5), (b, foot - 0.5), (b, hi), (a, hi)], FACE, back)
    for x, s in ((a, -1), (b, 1)):
        r = 1.0
        leaf = leaf.union(slab([(x, foot + r), (x + s * r, foot), (x, foot - 0.1)], FACE, back))
    r, deep = F["nose_r"], D["tongue_deep"]
    arm = slab([(nx + deep * FLANK + 0.3, lo), (a + 0.5, lo), (a + 0.5, hi), (nx + deep * FLANK + 0.3, hi)], FACE, back)
    octagon = [(nx + r * math.cos(math.radians(t)), nz + r * math.sin(math.radians(t))) for t in range(0, 360, 20)]
    nose = slab(octagon, FACE, FACE + deep, deep * FLANK)
    web = slab([(nx, nz - r * 0.98), (nx + 4, lo), (nx + 4, hi), (nx, nz + r * 0.98)], FACE, FACE + deep, deep * FLANK)
    return cut, leaf.union(arm).union(web).union(nose)


def finger_relief():
    """The finger's front edge lies in the carriage's face: the adapter keeps a little air over it, and over the way it bends."""
    F, y = D["finger"], (FACE - P["adapter"]["finger_relief"], FACE + 0.01)
    (a, b), z = F["leaf_x"], F["nose"][1]
    arm = box((X + 1.0, X + b + 1.8), y, (z - F["arm_half"] - 1.2, z + F["arm_half"] + 1.2))
    return arm.union(box((X + a - 1.0, X + b + 1.8), y, (0, z)))


def pyramid(deep, front=0.0):
    """The blunt pyramid, from `front` before the carriage's face to `deep` behind it."""
    p, out = M["plug"], []
    side, end = math.tan(math.radians(p["side_deg"])), math.tan(math.radians(p["end_deg"]))
    for y in (-front, deep):
        w, (a, b) = p["half"] - y * side, p["z"]
        out.append(cq.Workplane("XZ", origin=(0, FACE + y, 0)).polyline([(X - w, a + y * end), (X + w, a + y * end), (X + w, b - y * end), (X - w, b - y * end)]).close().wire().val())
    return cq.Workplane(obj=cq.Solid.makeLoft(out, True))


def ribs_in(hole, x, z, y0, y1):
    """Three low ribs along a magnet's hole, so that it stays where it is pushed."""
    r = M["hole"] / 2
    for t in (90, 210, 330):
        c, s = math.cos(math.radians(t)), math.sin(math.radians(t))
        far = r + 0.4 - M["rib"]
        hole = hole.cut(rod(0.8, (x + far * c, y0, z + far * s), (x + far * c, y1, z + far * s)))
    return hole


def magnet_holes(back):
    """In the carriage or the stand: holes from behind, a thin skin left in front, where the magnets end up."""
    out = pyramid(M["plug"]["deep"] + 0.4, 0.01)
    for x, z in M["at"]:
        y0 = FACE + M["skin"]
        out = out.union(ribs_in(rod(M["hole"], (X + x, y0, z), (X + x, back + 1, z)), X + x, z, y0 - 1, back + 2))
    return out


def magnet_slots():
    """In the adapter: on each side one hole from behind, and from it a slot up and down, behind a thin skin. The two magnets push each other to its ends."""
    y1 = FACE - M["face_gap"] - M["skin"]
    y0, h, out = y1 - M["slot"], M["hole"] / 2, None
    for x in sorted({x for x, _ in M["at"]}):
        zs = sorted(z for a, z in M["at"] if a == x)
        mid = sum(zs) / 2
        cut = box((X + x - h, X + x + h), (y0, y1), tuple(zs)).union(rod(M["entry"], (X + x, y0, mid), (X + x, FACE + 1, mid)))
        for z in zs:
            cut = cut.union(rod(M["hole"], (X + x, y0, z), (X + x, y1, z)))
        for s in (-1, 1):     # a low bump each is pushed over
            z = mid + s * (abs(zs[1] - mid) - M["d"] / 2 - 0.3)
            cut = cut.cut(rod(0.8, (X + x - 9, y0 - 0.4 + M["bump"], z), (X + x + 9, y0 - 0.4 + M["bump"], z)))
        out = cut if out is None else out.union(cut)
    return out
