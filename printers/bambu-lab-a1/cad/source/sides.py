"""The two side pieces of the clip-on back plate. Each goes on from the holder's side, angled in to the head's, reaches back to a
point, and clicks behind the front edge of the window in the head's side. A lip at the point is the finger grip that pulls it off.

Everything they depend on is in params.json, head.front_body: change a size there after measuring, and make the plate again.
"""
import math

import cadquery as cq
from kit import P, box

H, F = P["head"], P["clip_on_plate"]
B, S = H["front_body"], F["sides"]
(CX, CZ), Y0, FACE = H["cover_center"], H["cover_front_y"], B["face_y"]
HALF, EDGE = B["A_width"] / 2, FACE + B["window"]["B_from_face"]      # the head's side, the window's front edge
TAN = math.tan(math.radians(S["tooth"]["slope_deg"]))
END = FACE + S["point"]["y"]


def outer(y):
    """Half the width at this depth: the holder's at its back, then in toward the head."""
    w = F["size"][0] / 2
    return w - (w - S["in_to"]) * (y - Y0) / (END - Y0)


def hull(y0, y1):
    """The plate and its sides as one block, its corners rounded as the holder's are."""
    ring = lambda y: cq.Sketch().rect(2 * outer(y), F["size"][1]).vertices().fillet(F["corner"])
    return cq.Workplane("XZ", origin=(CX, y0, CZ)).placeSketch(ring(y0), ring(y1).moved(cq.Location(cq.Vector(0, 0, y0 - y1)))).loft()


def contact():
    """(x, y) where the tooth rests on the window's rounded edge."""
    r, t = B["window"]["round"], math.radians(S["tooth"]["slope_deg"])
    return HALF - r * (1 - math.sin(t)), EDGE - r * (1 - math.cos(t))


def section(thick, tooth):
    """Seen from above: wall, tooth and grip of the right side, (x, y). The wall as it is before it clicks in, pressing in by `preload` when it has."""
    T, G = S["tooth"], S["grip"]
    cx, cy = contact()
    face = lambda x: cy + (cx - x) * TAN - T["preload"] * TAN      # the tooth's front, sloping back toward its tip: it pulls the plate against the head
    g0, g1 = FACE + G["from_y"], FACE + G["to_y"]
    out0, out1 = outer(g0), outer(g0) + G["out"]
    wall = lambda y: outer(y) - (thick[0] + (thick[1] - thick[0]) * (y - Y0 - S["root_y"]) / (EDGE - Y0 - S["root_y"]))     # thinner toward the tooth, so that it bends along its whole length
    tip = HALF - T["deep"]
    floor = Y0 + S["root_y"]
    root = floor + S["root_round"]
    pts = [(outer(floor - 1), floor - 1), (out0, g0), (out1, g1 - 0.8), (out1 - 0.6, g1), (out1 - G["thick"], g1)]
    if tooth:
        x, back = wall(face(wall(EDGE))), face(tip) + T["flat"]
        pts[-1] = (min(tip + (g1 - back) * math.tan(math.radians(T["lead_deg"])), out1 - 1.2), g1)     # eased behind: pushing the plate on spreads the sides
        pts += [(tip, back), (tip, face(tip)), (x, face(x))]
    else:
        pts += [(wall(g0), g0 + 1.0)]
    pts += [(wall(root), root), (wall(floor) - S["root_round"], floor), (wall(floor) - S["root_round"], floor - 1)]
    return pts


def profile(grow=0.0):
    """Seen from the side: straight from the plate's top corner out to the rounded point, straight back to its bottom corner. grow: with that much room around it."""
    q, r = S["point"], F["corner"]
    top, low = CZ + F["size"][1] / 2 - r, CZ - F["size"][1] / 2 + r
    root, (a, b) = Y0 + S["root_y"] - S["root_round"], q["z"]
    w = cq.Workplane("YZ", origin=(-60, 0, 0)).polyline([(Y0 - 1, low), (root, low), (END, a), (END, b), (root, top), (Y0 - 1, top)]).close()
    p = w.extrude(120).edges(cq.selectors.BoxSelector((-99, END - 1, a - 1), (99, END + 1, b + 1))).fillet(q["round"])
    return p if not grow else p.union(p.translate((0, 0, grow))).union(p.translate((0, 0, -grow)))


def lever_room():
    """The right side is open where the filament cutter's lever swings out, and where the post on the beam's end comes to press it."""
    w, L = S["lever_window"], B["lever"]
    y1 = FACE + max(B["lever"]["E_slot_back"], L["y"][1]) + w["behind"]
    return box((20, 60), (FACE + L["y"][0] - 2.5, y1), (w["from_z"], 140)).edges("|X and <Z").fillet(w["round"])


def slit():
    """Between each side and the plate: a side bends from the plate's face, with a hairline around it where it lies flush in the rim."""
    y0, y1, gap = Y0 + S["root_y"], FACE + 1, S["slit"]
    out = None
    for right, t in ((False, S["thick"][0]), (True, S["thick"][1])):
        c = cq.Workplane("XY").polyline([(outer(y0) - t[0] - gap, y0), (60, y0), (60, y1), (outer(y1) - t[0] - gap, y1)]).close().extrude(200)
        c = c if right else c.mirror("YZ")
        out = c if out is None else out.union(c)
    return out.intersect(profile(S["seam"])).translate((CX, 0, 0))


def side(right):
    z0, z1 = CZ - F["size"][1] / 2, CZ + F["size"][1] / 2
    t = S["thick"][1 if right else 0]
    draw = lambda pts, a, b: cq.Workplane("XY", origin=(0, 0, a)).polyline(pts).close().extrude(b - a)
    p = draw(section(t, False), z0, z1)
    p = p.union(draw(section(t, True), *S["tooth"]["z"]))
    p = p.intersect(profile()).intersect(hull(Y0, FACE + 60).union(box((-99, 99), (FACE + S["grip"]["from_y"], 200), (0, 200))))
    if right:
        return p.cut(lever_room()).translate((CX, 0, 0))
    return p.mirror("YZ").translate((CX, 0, 0))


def sides():
    return side(False).union(side(True))


def guides():
    """Two stiff lips on the rim, one beside each side of the head, eased where the head goes in."""
    G = S["guides"]
    a, end, out = HALF + G["play"], FACE + G["past_face"], None
    for (z0, z1), right in zip(G["z"], (False, True)):
        p = cq.Workplane("XY", origin=(0, 0, z0)).polyline([(a, FACE - 3), (a, end - 1.2), (a + 0.9, end), (a + G["thick"], end), (a + G["thick"], FACE - 3)]).close().extrude(z1 - z0)
        p = p if right else p.mirror("YZ")
        out = p if out is None else out.union(p)
    return out.translate((CX, 0, 0))
