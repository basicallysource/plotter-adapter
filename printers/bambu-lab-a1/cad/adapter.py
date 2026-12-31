"""The pen's adapter: stays on the pen. A V holds the barrel straight, one M5 screw presses it in through a round shoe."""
import math

import cadquery as cq
from dock import FACE, leaf_edge_relief, tongues
from kit import P, box, rod

A, X = P["adapter"], P["dock"]["x"]
SIN = math.sin(math.radians(A["v_deg"] / 2))


def axis_y(d):
    """Where the axis of a barrel this thick lies."""
    return A["v_apex_y"] - d / 2 / SIN


def adapter(size):
    dmin, dmax = A["sizes"][size]
    z0, z1 = A["z"]
    room = dmax / 2 + 0.6
    front_in = axis_y(dmax) - dmax / 2 - A["shoe"]["thick"] - 0.5
    front = front_in - A["screw"]["wall"]
    half = room + A["wall"]
    back = half if half > A["back_half_width"] - 1.5 else A["back_half_width"]
    body = box((X - half, X + half), (front, FACE), (z0, z1)).edges("|Z and <Y").fillet(min(6.0, half - 5))
    body = body.union(box((X - back, X + back), (FACE - 3.5, FACE), (z0, z1)).edges("|Z and <Y").fillet(2.5))
    tan = math.tan(math.radians(90 - A["v_deg"] / 2))
    apex = A["v_apex_y"]

    def bore(push):
        """The V, opening forward; `push` moves its two faces back."""
        y = apex + push
        pts = [(X, y), (X + room, y - room * tan), (X + room, front_in), (X - room, front_in), (X - room, y - room * tan)]
        return cq.Workplane("XY", origin=(0, 0, z0 - 1)).polyline(pts).close().extrude(z1 - z0 + 2).edges("|Z and <Y").fillet(2.0)

    body = body.cut(bore(0.0))
    mid = box((X - 40, X + 40), (-90, 0), (z0 + A["land"], z1 - A["land"]))
    body = body.cut(bore(A["relief"]).intersect(mid))
    body = body.faces(">Z").edges().chamfer(0.6).faces("<Z").edges().chamfer(0.5)
    s = A["screw"]
    body = body.cut(rod(s["hole"], (X, front - 1, s["z"]), (X, front_in + 1, s["z"])))
    return body.cut(leaf_edge_relief()).union(tongues())


def shoe():
    s = A["shoe"]
    return rod(s["d"], (0, 0, 0), (0, 0, s["thick"])).edges().chamfer(0.5).cut(rod(s["pocket_d"], (0, 0, s["thick"] - s["pocket_deep"]), (0, 0, s["thick"] + 1)))
