"""The plate that hangs in place of the head's snap-on front cover: two tabs hook over the head's top, a piece on each side clicks in behind."""
import cadquery as cq
from kit import P, box, rod
from sides import guides, hull, sides, slit

H, F = P["head"], P["clip_on_plate"]
(CX, CZ), Y0 = H["cover_center"], H["cover_front_y"]      # Y0 is the plate's face, where the holder's back lies


def slab(w, h, r, y0, y1):
    return cq.Workplane("XZ", origin=(CX, y0, CZ)).rect(w, h).extrude(-(y1 - y0)).edges("|Y").fillet(r)


def prism(points, x, width):
    """A profile in (y, z), as wide as asked, centered at x."""
    return cq.Workplane("YZ", origin=(x - width / 2, 0, 0)).polyline(points).close().extrude(width)


def clip_on_plate(post=False):
    """post: as it comes off the printer, with the post still in the slot of the right side."""
    _, h = F["size"]
    floor, edge = Y0 + F["floor"], Y0 + F["floor"] + F["rim_height"]
    p = hull(Y0, edge).faces("<Y").edges().chamfer(0.4)
    w, hc = F["cavity"]
    p = p.cut(slab(w, hc, F["cavity_corner"], floor, edge + 1).faces("<Y").edges().chamfer(1.0))
    a, b, t = F["rib"]
    p = p.union(box((CX - w / 2 - 1, CX + w / 2 + 1), (floor - 0.5, floor + t), (CZ + a, CZ + b)))
    n = F["fins"]
    p = p.cut(box((CX - n["half"], CX + n["half"]), (Y0 + n["left"], edge + 1), (0, n["to_z"])))
    n = F["hub_room"]
    p = p.cut(box((CX - n["half"], CX + n["half"]), (edge - n["deep"], edge + 1), (n["from_z"], 200)))
    p = p.cut(slit()).union(sides(post)).union(guides())
    T = F["tabs"]
    top, tip = CZ + h / 2, edge + T["past_rim"]
    inner = top - F["rim"]
    for s in (-1, 1):
        g = edge + T["hook_from"]
        p = p.union(prism([(edge - 1, inner), (g, inner), (g + T["hook"], inner - T["hook"]), (tip, inner - T["hook"]), (tip, top), (edge - 1, top)], CX + s * T["at_x"], T["width"]))
    wx, wz = F["gear_window"]["at"]
    p = p.cut(rod(F["gear_window"]["d"], (CX + wx, Y0 - 1, CZ + wz), (CX + wx, floor + 1, CZ + wz)))
    for x, zz in P["plate"]["screws"]:
        p = p.cut(rod(F["screw_hole"], (x, Y0 - 1, zz), (x, floor + 1, zz))).cut(rod(F["head_d"], (x, floor - F["head_deep"], zz), (x, floor + 5, zz)))
    return p
