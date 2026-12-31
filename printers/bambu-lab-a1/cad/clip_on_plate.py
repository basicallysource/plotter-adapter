"""The plate that hangs in place of the head's snap-on front cover. Two tabs hook over the head's top, two latches snap in below.

It wrote every real page so far. The tabs hold well; the latches do not seat, because one of them lands on a screw head of the printer: a rubber band around the head held it on."""
import cadquery as cq
from kit import P, box, rod

H, F = P["head"], P["clip_on_plate"]
(CX, CZ), Y0 = H["cover_center"], H["cover_front_y"]      # Y0 is the plate's face, where the holder's back lies


def slab(w, h, r, y0, y1):
    return cq.Workplane("XZ", origin=(CX, y0, CZ)).rect(w, h).extrude(-(y1 - y0)).edges("|Y").fillet(r)


def prism(points, x, width):
    """A profile in (y, z), as wide as asked, centered at x."""
    return cq.Workplane("YZ", origin=(x - width / 2, 0, 0)).polyline(points).close().extrude(width)


def clip_on_plate():
    w, h = F["size"]
    floor, edge = Y0 + F["floor"], Y0 + F["floor"] + F["rim_height"]
    p = slab(w, h, F["corner"], Y0, edge).faces("<Y").edges().chamfer(0.8)
    p = p.cut(slab(w - 2 * F["rim"], h - 2 * F["rim"], F["corner"] - F["rim"], floor, edge + 1).faces("<Y").edges().chamfer(1.0))
    a, b, t = F["rib"]
    p = p.union(box((CX - w / 2 + 1, CX + w / 2 - 1), (floor - 0.5, floor + t), (CZ + a, CZ + b)))
    T = F["tabs"]
    top, tip = CZ + h / 2, edge + T["past_rim"]
    inner = top - F["rim"]
    for s in (-1, 1):
        g = edge + T["hook_from"]
        p = p.union(prism([(edge - 1, inner), (g, inner), (g + T["hook"], inner - T["hook"]), (tip, inner - T["hook"]), (tip, top), (edge - 1, top)], CX + s * T["at_x"], T["width"]))
    L = F["latch"]
    top_z, t, (ft, fh) = CZ + L["inner_y"], L["thick"], L["flange"]
    mid, g = top_z - t / 2, L["play"]
    for x in L["at_x"]:
        half = L["width"] / 2 + g
        p = p.cut(box((CX + x - half, CX + x + half), (Y0 - 1, Y0 + ft + g), (mid - fh / 2 - g, mid + fh / 2 + g)))
        p = p.cut(box((CX + x - half, CX + x + half), (Y0, floor + 1), (top_z - t - L["room"], top_z + 0.1)))
    wx, wz = F["gear_window"]["at"]
    p = p.cut(rod(F["gear_window"]["d"], (CX + wx, Y0 - 1, CZ + wz), (CX + wx, floor + 1, CZ + wz)))
    for x, zz in P["plate"]["screws"]:
        p = p.cut(rod(F["screw_hole"], (x, Y0 - 1, zz), (x, floor + 1, zz))).cut(rod(F["head_d"], (x, floor - F["head_deep"], zz), (x, floor + 5, zz)))
    return p


def latch(x=0.0):
    """One of two, put in from the front: printed flat, so it bends along its lines."""
    L = F["latch"]
    edge = Y0 + F["floor"] + F["rim_height"]
    z, t, (ft, fh) = CZ + L["inner_y"], L["thick"], L["flange"]
    tip, k, mid = edge + L["past_rim"], edge + L["hook_from"], z - t / 2
    pts = [(Y0, mid - fh / 2), (Y0 + ft, mid - fh / 2), (Y0 + ft, z - t - 0.6), (Y0 + ft + 0.6, z - t), (tip - 0.7, z - t), (tip, z - t + 0.6), (tip, z - 0.2), (tip - 0.6, z + L["hook"]), (k + 0.35, z + L["hook"]), (k, z), (Y0 + ft + 0.1, z), (Y0 + ft, z + 0.1), (Y0 + ft, mid + fh / 2), (Y0, mid + fh / 2)]
    return prism(pts, CX + x, L["width"])
