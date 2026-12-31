"""The writing board for a letter sheet: a middle piece on the steel plate, a front piece that hangs out, and what holds the paper."""
import cadquery as cq
from kit import P, box, rod

B, J, S = P["board"], P["board"]["joint"], P["sheet"]
M, F, R = B["middle"], B["front"], B["rail"]
TOP = B["thickness"]
(X0, X1), (Y0, Y1) = M["lies_x"], M["lies_y"]
SHORT = [X0 + a for a in J["short_edges_at"]]
LONG = [Y1 - a for a in J["long_edges_at"]]


def middle():
    """A plain plate, lying as it prints. Everything else screws into its edges, so nothing on it depends on another part's shape."""
    (x0, x1), (y0, y1), h = (3.0, 3.0 + M["length"]), (0.0, M["width"]), TOP
    p = box((x0, x1), (y0, y1), (0, h))
    p = p.faces(">Z").edges("|X").fillet(M["top_round"]).faces("<Z").edges().chamfer(M["bottom_chamfer"])
    z, d, deep = J["z"], J["hole"], J["depth"]
    for y in J["short_edges_at"]:
        p = p.cut(rod(d, (x0 - 1, y, z), (x0 + deep, y, z))).cut(rod(d, (x1 + 1, y, z), (x1 - deep, y, z)))
    for x in (x0 + a for a in J["long_edges_at"]):
        p = p.cut(rod(d, (x, y0 - 1, z), (x, y0 + deep, z))).cut(rod(d, (x, y1 + 1, z), (x, y1 - deep, z)))
    return p


def middle_in_place():
    """The same plate where it lies on the printer: turned by 90 degrees."""
    c = middle().translate((-3.0, 0, 0)).rotate((0, 0, 0), (0, 0, 1), -90)
    return c.translate((X0, Y1, 0))


def front():
    """Carries the page's last 33 mm in front of the steel plate. Its tongue holds the middle's edge from below and bears on the plate's front lip."""
    (y0, y1), low, t, side = F["y"], -F["below"], F["tongue"], F["side_screw"]
    p = box((X0, X1), (y0, y1), (low, TOP)).edges("|Z and <Y").fillet(F["corner"])
    p = p.faces("<Y").edges(">Z").fillet(1.0).faces("<Z").edges().chamfer(0.5)
    for part in t["parts"]:
        p = p.union(box(part["x"], (y1 - 4, part["to_y"]), (low, t["top"])).edges("|Z and >Y").fillet(1.5))
    for x in SHORT:
        channel = rod(F["head_d"], (x, y0 - 1, J["z"]), (x, y1 - F["web"], J["z"]))
        flat = box((x - 9, x + 9), (y0 - 2, y1), (J["z"] + F["head_flat"], TOP))  # lets the long channel's roof bridge straight across
        p = p.cut(rod(F["through"], (x, y0 - 1, J["z"]), (x, y1 + 1, J["z"]))).cut(channel.cut(flat))
    for x, s in ((X0, 1), (X1, -1)):
        p = p.cut(rod(J["hole"], (x - s, side["y"], J["z"]), (x + s * side["deep"], side["y"], J["z"])))
    return p


def rail_profile(stop, edge, out):
    """A rail seen along its length: a leg on the board's edge, a stop for the sheet, a thin lip over it. `out` is +1 or -1."""
    lip, top = TOP + R["gap"], TOP + R["gap"] + R["lip"]
    a = stop - out * R["over_sheet"]
    b = edge + out * R["leg"]
    r = R["round"]
    return [(a, lip), (stop, lip), (stop, TOP), (edge, TOP), (edge, 0.2), (b, 0.2), (b, top - r), (b - out * r, top), (a, top)]


def side_rail(side):
    """Left or right: holds the page's long edge down and guides it. Runs on over the front piece."""
    left = side == "left"
    out, edge = (-1, X0) if left else (1, X1)
    stop = S["x"][0] - R["stop_play"] if left else S["x"][1] + R["side_play_right"]
    y0, y1 = R["side_y"]
    p = cq.Workplane("XZ", origin=(0, y1, 0)).polyline(rail_profile(stop, edge, out)).close().extrude(y1 - y0)
    for y in LONG + [F["side_screw"]["y"]]:
        p = p.cut(rod(R["through"], (edge - out, y, J["z"]), (edge + 9 * out, y, J["z"])))
    return p


def back_rail():
    """The stop for the page's top edge. Open where the hooks sit, and without its leg where the head comes down to home."""
    K = B["back_rail"]
    x0, x1 = X0 - R["leg"], X1 + R["leg"]
    p = cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(rail_profile(S["y"][1] + R["stop_play"], Y1, 1)).close().extrude(x1 - x0)
    for a, b in ((x0 - 1, X0), (X1, x1 + 1)):
        p = p.cut(box((a, b), (0, Y1), (-1, 20)))
    for x in K["screws_at_x"]:
        p = p.cut(rod(R["through"], (x, Y1 - 1, J["z"]), (x, Y1 + 9, J["z"])))
    for a, b in K["hook_notches"]:
        p = p.cut(box((a, b), (Y1, Y1 + 9), (-1, TOP)))
    return p.cut(box(K["homing_notch"], (Y1, Y1 + 9), (-1, 20)))


def hook(i):
    """0 left, 1 right. Reaches over the plate's bare back strip and holds the bed's back edge; the bend in it is the spring.
    There is no room behind the leg for a screw to go in, so the leg has a slot open at the top: the screw is already in the board, loose, and the hook slides up onto it. The key reaches the screw through the bend."""
    H = B["hook"]
    t, s = H["strip"], H["spring"]
    a, b = H["bend_y"]
    face, top = H["face_y"] - H["preload"], H["bend_top"]
    end = [(face + H["toe"], t), (face + H["toe"], -H["down"]), (face + 1.0, -H["down"]), (face, -H["down"] + 1.5), (face, 0.2)]
    pts = [(Y1, 0.2), (Y1, H["height"]), (Y1 + H["leg"], H["height"]), (Y1 + H["leg"], t), (a, t), (a, top), (b, top), (b, t)] + end + [(b - s, 0.2), (b - s, top - s), (a + s, top - s), (a + s, 0.2)]
    (x0, x1), toe, y = H["body"][i], H["toe_to"][i], H["toe_from_y"]
    p = cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(pts).close().extrude(x1 - x0)
    u, v = (x1 - 0.5, toe) if i == 0 else (toe, x0 + 0.5)
    p = p.union(cq.Workplane("YZ", origin=(u, 0, 0)).polyline([(y, t)] + end + [(y, 0.2)]).close().extrude(v - u))
    x, z, up = H["hole_x"][i], J["z"], 1 if i == 0 else -1       # `up` is the side that is on top in the print
    y0, y1, r = Y1 + H["leg"], a, H["head_d"] / 2                 # between leg and bend: a cradle for the screw's head, open at the top
    p = p.union(box((x0, x1), (y0 - 0.1, y1 + 0.1), (0.2, z))).cut(rod(2 * r, (x, y0, z), (x, y1, z))).cut(box((x - r, x + r), (y0, y1), (z, 20)))
    w = R["through"] / 2
    rise, t45 = H["height"] + 1 - z, w * 0.7071                   # that side of the slot leans at 45 degrees from the hole's edge on, to print without support
    slot = cq.Workplane("XZ", origin=(0, Y1 + H["leg"] + 0.01, 0)).polyline([(x - up * w, z), (x, z - 0.1), (x + up * t45, z - t45), (x + up * (2 * t45 + rise), z + rise), (x - up * w, z + rise)]).close().extrude(H["leg"] + 1)
    return p.cut(rod(R["through"], (x, Y1 - 1, z), (x, face + H["toe"] + 1, z))).cut(slot)


def clip(x, open_by=0.0):
    """A spring clip over the front edge, reaching over the page. Drawn as printed, its mouth narrower than the edge it goes on; `open_by` widens it for pictures."""
    C = B["clip"]
    t, half = C["thick"], C["width"] / 2
    up, low = TOP - (C["closed_by"] - open_by) / 2, -F["below"] + (C["closed_by"] - open_by) / 2
    tip = S["y"][0] + C["grip"]
    back = tip - C["throat"]
    p = box((x - half, x + half), (back - t, tip), (low - t, up + t)).edges("|X and <Y").fillet(4.0 + t)
    p = p.cut(box((x - half - 1, x + half + 1), (back, tip + 9), (low, up)).edges("|X and <Y").fillet(4.0))
    for z, s in ((up, 1), (low, -1)):
        lead = cq.Workplane("YZ", origin=(x - half - 1, 0, 0)).polyline([(tip - 1.6, z - s * 0.01), (tip + 1, z - s * 0.01), (tip + 1, z + s * 1.4)]).close().extrude(2 * half + 2)
        p = p.cut(lead)
    return p
