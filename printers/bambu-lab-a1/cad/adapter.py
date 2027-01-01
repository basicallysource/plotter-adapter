"""The pen's adapter: stays on the pen, above its cap. A V holds the barrel straight; a jaw, printed in place inside, presses it in.
Its outside is one curve, a bell seen from above, that fills the front cover's opening from edge to edge.

It comes in three sizes, for a screw that cuts its thread in the plastic or for a heat insert, and with a click or with magnets.
"""
import functools
import math

import cadquery as cq
from dock import FACE, M, X, finger_relief, magnet_slots, pyramid, tongues
from kit import P, box, rod

A = P["adapter"]
S, J, L = A["screw"], A["jaw"], A["bell"]
Z0, Z1 = A["z"]
MID = (Z0 + Z1) / 2
SIN, TAN = math.sin(math.radians(A["v_deg"] / 2)), math.tan(math.radians(90 - A["v_deg"] / 2))
KINDS = {"adapter": ("plastic", "click"), "adapter-insert": ("insert", "click"), "adapter-magnet": ("plastic", "magnet")}     # {part: (what its screw runs in, what holds it)}


def axis_y(d):
    """Where the axis of a barrel this thick lies."""
    return A["v_apex_y"] - d / 2 / SIN


def front_of(d):
    """The front of a barrel this thick: where the jaw's face stands."""
    return axis_y(d) - d / 2


def sizes(size, thread="plastic"):
    """The places along the screw's axis, from the pen forward."""
    dmin, dmax = A["sizes"][size]
    inner = front_of(dmax) - J["thick"] - 0.3
    floor = inner - S["wall"][thread]
    stud = max(0.0, front_of(dmin) - J["thick"] - floor - S["length"] + 0.1)     # on the jaw: with the thinnest pen the screw's head just reaches the pocket's floor
    return {"room": dmax / 2 + 0.6, "inner": inner, "floor": floor, "crown": floor - (front_of(dmin) - front_of(dmax)) - P["screws"]["m3"]["head_high"] - S["head_hidden"], "stop": front_of(dmin) + J["stop"], "stud": stud}


def ridge(half, y0, y1, grow=0.0):
    """The ridge on a jaw's side, or the groove it runs in: sloped above and below, so that it prints, and holds the jaw at its height."""
    tip, flat = half + J["ridge"] + grow, J["ridge_flat"] / 2 + grow * 0.414
    foot = flat + J["ridge"] + grow
    pts = [(0, MID - foot), (half, MID - foot), (tip, MID - flat), (tip, MID + flat), (half, MID + foot), (0, MID + foot)]
    one = cq.Workplane("XZ", origin=(0, y1, 0)).polyline([(X + a, b) for a, b in pts]).close().extrude(y1 - y0)
    return one.union(one.mirror("YZ", (X, 0, 0)))


def jaw(size, front, thread="plastic"):
    """The jaw with its front face at y = front."""
    g = sizes(size, thread)
    half = g["room"] - J["side_gap"]
    j = box((X - half, X + half), (front, front + J["thick"]), (Z0 + J["end_gap"], Z1)).faces(">Z or <Z").edges().chamfer(0.5)
    j = j.union(ridge(half, front, front + J["thick"]))
    return j.union(rod(J["stud_d"], (X, front + 1, MID), (X, front - g["stud"], MID)))


def bell(g):
    """The bell's right half as one cubic curve: level with the cover at its edge, level again on the crown, and in between just far enough out to leave a wall beside the jaw."""
    half, y0, y1 = L["half"], L["edge_y"], g["crown"]
    rise = lambda t: 3 * (1 - t) * t * t + t ** 3
    lo, hi = 0.0, 1.0
    for _ in range(50):     # where along the curve the jaw's room ends
        t = (lo + hi) / 2
        lo, hi = (t, hi) if rise(t) < (y0 - g["inner"]) / (y0 - y1) else (lo, t)
    foot = g["room"] + L["foot"]
    shoulder = (g["room"] + L["wall"] - (1 - t) ** 3 * half - 3 * (1 - t) ** 2 * t * foot) / (3 * (1 - t) * t * t)
    return [(half, y0), (foot, y0), (shoulder, y1), (0.0, y1)]


def outline(g, n=12):
    """The body: the bell, straight from top to bottom, its curve one single edge."""
    c = bell(g)
    at = lambda t: [(1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * d + t ** 3 * e for a, b, d, e in zip(*c)]
    half = [at(k / n) for k in range(n + 1)]
    pts = [cq.Vector(X + x, y, Z0) for x, y in half] + [cq.Vector(X - x, y, Z0) for x, y in reversed(half[:-1])]
    along = cq.Vector(3 * (c[1][0] - c[0][0]), 0, 0)
    curve = cq.Edge.makeSpline(pts, tangents=[along, along], parameters=[k / n for k in range(2 * n + 1)], scale=False)
    right, left = cq.Vector(X + L["half"], L["back_y"], Z0), cq.Vector(X - L["half"], L["back_y"], Z0)
    ring = cq.Wire.assembleEdges([cq.Edge.makeLine(left, right), cq.Edge.makeLine(right, pts[0]), curve, cq.Edge.makeLine(pts[-1], left)])
    return cq.Workplane(obj=cq.Solid.extrudeLinear(ring, [], cq.Vector(0, 0, Z1 - Z0))).faces("<Z or >Z").edges().chamfer(L["edge_break"])


def pad():
    """Behind the body, out of sight: the flat pad that lies on the carriage and carries the dock. It ends below the holder's upper blade."""
    y, z, e = L["back_y"], A["dock_to"], L["edge_break"]
    side = [(y - 0.5, Z0 + e), (FACE, Z0 + e), (FACE, z), (y, z + FACE - y), (y - 0.5, z + FACE - y)]
    return cq.Workplane("YZ", origin=(X - L["pad_half"], 0, 0)).polyline(side).close().extrude(2 * L["pad_half"])


def adapter(size, thread="plastic", hold="click", jaw_front=None):
    """Body and jaw, two pieces printed as one. jaw_front: where the jaw stands; as printed if not given."""
    dmin, dmax = A["sizes"][size]
    g = sizes(size, thread)
    room, apex = g["room"], A["v_apex_y"]
    body = outline(g).union(pad())

    def bore(push, z0=Z0 - 1, z1=Z1 + 1, grow=0.0):
        """The V, opening forward; `push` moves its two faces back, `grow` moves all of them out."""
        y = apex + push
        pts = [(X, y), (X + room, y - room * TAN), (X + room, g["inner"]), (X - room, g["inner"]), (X - room, y - room * TAN)]
        w = cq.Workplane("XY", origin=(0, 0, z0)).polyline(pts).close()
        return (w.offset2D(grow, "intersection") if grow else w).extrude(z1 - z0).edges("|Z and <Y").fillet(1.0 + grow)

    body = body.cut(bore(0.0)).cut(bore(0.0, Z1 - 0.4, Z1 + 1, 0.35))     # a little wider where the print begins, so that nothing sticks to the jaw
    body = body.cut(bore(A["relief"]).intersect(box((X - 40, X + 40), (apex - room * TAN - 0.5, 0), (Z0 + A["land"], Z1 - A["land"]))))
    body = body.cut(ridge(room - J["side_gap"], g["inner"], g["stop"], J["side_gap"]))
    body = body.cut(rod(S["hole"][thread], (X, g["floor"] - 1, MID), (X, g["inner"] + 1, MID)))
    body = body.cut(rod(S["pocket_d"], (X, g["crown"] - 1, MID), (X, g["floor"], MID)))
    if thread == "insert":
        d = A["insert"]["head_d"]
        body = body.cut(cq.Workplane(obj=cq.Solid.makeCone(d / 2 + 0.1, S["hole"][thread] / 2, 0.8, cq.Vector(X, g["floor"], MID), cq.Vector(0, 1, 0))))
    if hold == "click":
        body = body.cut(finger_relief()).union(tongues())
    else:
        body = body.cut(box((X - 40, X + 40), (FACE - M["face_gap"], 0), (0, 99))).cut(magnet_slots()).union(pyramid(M["plug"]["deep"], M["face_gap"] + 0.5))
    front = g["inner"] + g["stud"] + J["printed_gap"] if jaw_front is None else jaw_front
    return cq.Workplane(obj=cq.Compound.makeCompound([body.val() if body.solids().size() == 1 else body.solids().val(), jaw(size, front, thread).solids().val()]))


def apart(whole):
    """An adapter's two pieces: (body, jaw)."""
    return tuple(cq.Workplane(obj=s) for s in sorted(whole.solids().vals(), key=lambda s: -s.Volume()))


@functools.cache
def pieces(size, d, thread="plastic", hold="click"):
    """(body, jaw) with the jaw against a pen this thick."""
    return apart(adapter(size, thread, hold, front_of(d) - J["thick"]))


def screw_tip(size, d, thread="plastic"):
    """Where the screw's tip stands with a pen this thick: on the jaw's stud."""
    return front_of(d) - J["thick"] - sizes(size, thread)["stud"]
