"""The Bambu Lab A1, our own drawing of it: simple where nothing of ours comes near, true where our parts touch or pass. Sizes are in sizes.json.

    import a1
    a1.printer()                        every part as (name, shape), each in the frame it moves with
    a1.printer(nozzle=(128, 128, 20))   all of them in one place: x the printer's X, y back from the nozzle, z over the steel plate

Head and cover count from the nozzle's tip, bed and plate from the plate's front left corner, as params.json does.
"""
import json
import math
from pathlib import Path

import cadquery as cq
import numpy as np

HERE = Path(__file__).resolve().parent
S = json.loads((HERE / "sizes.json").read_text())
H, B, F = S["head"], S["beam"], S["frame"]


def box(x, y, z):
    return cq.Workplane("XY").box(x[1] - x[0], y[1] - y[0], z[1] - z[0], centered=False).translate((x[0], y[0], z[0]))


def rod(d, a, b, d2=None):
    """A round bar from a to b; a cone if d2, its far end, is given."""
    a, b = cq.Vector(*a), cq.Vector(*b)
    if d2 is None:
        return cq.Workplane(obj=cq.Solid.makeCylinder(d / 2, (b - a).Length, a, b - a))
    return cq.Workplane(obj=cq.Solid.makeCone(d / 2, d2 / 2, (b - a).Length, a, b - a))


def side(yz, x):
    """A side view (y, z), drawn out over a width."""
    return cq.Workplane("YZ", origin=(x[0], 0, 0)).polyline([tuple(p) for p in yz]).close().extrude(x[1] - x[0])


def front(xz, y):
    """A front view (x, z), drawn out over a depth."""
    return cq.Workplane("XZ", origin=(0, y[1], 0)).polyline([tuple(p) for p in xz]).close().extrude(y[1] - y[0])


def plan(xy, z):
    """A top view (x, y), drawn out over a height."""
    return cq.Workplane("XY", origin=(0, 0, z[0])).polyline([tuple(p) for p in xy]).close().extrude(z[1] - z[0])


def join(first, *others):
    for o in others:
        first = first.union(o)
    return first


# the head, from the nozzle's tip


def body():
    """The white housing without its front cover."""
    b, c, up = H["body"], H["box"], H["top_pockets"]
    w, i, o = (-b["half_width"], b["half_width"]), b["inside"], b["opening"]
    p = box(w, (b["front_y"], b["back_y"]), (b["bottom_z"], b["top_z"]))
    p = p.edges("|Z and >Y").fillet(b["edge"]).edges("|Y and >Z").edges("<Y or >Y").fillet(b["corner"])
    p = p.cut(box((w[0] - 1, w[1] + 1), (b["step_y"], 99), (c["z"][0] + b["edge"], 200)))
    top = box(w, c["y"], c["z"]).edges("|Z and >Y").fillet(b["edge"]).edges("|Y or (|X and >Y)").fillet(b["edge"])
    g = c["window"]
    hole = box((w[0] - 1, w[1] + 1), g["y"], g["z"]).edges("|X and <Z and <Y").fillet(g["round"])
    top, r, (y0, y1), (z0, z1) = top.cut(hole), g["rim"], g["y"], g["z"]
    turn = [(r * (1 - math.sin(a)), r * (1 - math.cos(a))) for a in np.linspace(0, math.pi / 2, 7)]     # mm under the face, mm wider: the rim is round on both sides
    for (deep, small), (high, wide) in zip(turn, turn[1:]):
        for face, out in ((w[0], -1), (w[1], 1)):
            ring = cq.Workplane("YZ", origin=(face - out * deep, (y0 + y1) / 2, (z0 + z1) / 2)).rect(y1 - y0 + 2 * small, z1 - z0 + 2 * small)
            top = top.cut(ring.extrude(out * (deep - high + 0.001), taper=-math.degrees(math.atan((wide - small) / (deep - high)))))
    t = g["strut"]
    for x in (-t["x"], t["x"]):
        top = top.union(rod(t["wide"], (x, g["y"][0] - 1, t["sum"] - g["y"][0] + 1), (x, g["y"][1] + 1, t["sum"] - g["y"][1] - 1)))
    wedge = c["wedge"]
    p = join(p, top, side(wedge["yz"], wedge["x"]))
    q = c["bolts"]
    for x in (-q["x"], q["x"]):
        p = p.union(rod(q["d"], (x, q["front_y"], q["z"]), (x, c["y"][0] + 1, q["z"])))
    slot = rod(i["y"][1] - i["y"][0], (up["x"][1][1], sum(i["y"]) / 2, i["z"][1] - i["y"][1]), (w[1] + 1, sum(i["y"]) / 2, i["z"][1] - i["y"][1]))
    slot = slot.union(box((up["x"][1][1], w[1] + 1), i["y"], (i["z"][0], i["z"][1] - i["y"][1])))
    p = p.cut(box((i["x"][0], up["x"][1][1]), i["y"], i["z"])).cut(slot)
    for x in up["x"]:
        p = p.cut(box(x, up["y"], (i["z"][1] - 1, b["top_z"] + 1)))
    lip = o["lip"]
    hot = box((o["x"][0], o["x"][1] + 1), (b["front_y"] - 1, i["y"][1]), (o["z"][0] - 1, o["z"][1]))
    keep = box(lip["x"], (b["front_y"], i["y"][0]), (lip["z"], o["z"][1])).union(box((lip["x"][0], lip["tooth_x"]), (b["front_y"], i["y"][0]), (lip["tooth_z"], o["z"][1])))
    p = p.cut(hot.cut(keep))
    f, (y, z) = H["fan"], H["fan"]["center"]
    r = f["bevel"] * 2
    p = p.union(rod(f["d"] - r, (w[0] - f["out"], y, z), (w[0], y, z), f["d"]))
    k = H["block"]
    rail = B["rail"]
    grip = box(k["x"], k["y"], k["z"]).cut(box((-99, 99), (rail["y"][0] - k["air"], 99), (rail["z"][0] - k["air"], rail["z"][1] + k["air"])))
    return p.union(grip)


def lever():
    return front(H["lever"]["xz"], H["lever"]["y"])


def knob():
    k, (x, z) = H["knob"], H["knob"]["center"]
    return rod(k["d"], (x, k["y"][0], z), (x, k["y"][1], z)).union(rod(k["shaft_d"], (x, k["y"][1], z), (x, H["body"]["front_y"], z)))


def hotend():
    h, t, n = H["hotend"], H["hotend"]["tip"], H["hotend"]["nozzle"]
    fins, sock = box(*[h["fins"][a] for a in "xyz"]), box(*[h["sock"][a] for a in "xyz"]).edges("|Y").fillet(h["sock"]["corner"])
    low = rod(2 * t["r"], (0, 0, t["z"][0]), (0, 0, t["z"][1])).union(box((-t["r"], t["r"]), (0, t["back_y"]), t["z"]))
    return join(fins, sock, low, rod(n["d"][0], (0, 0, 0), (0, 0, n["z"]), n["d"][1]), box((-3, 3), (-3, 3), (h["sock"]["z"][1] - 1, h["fins"]["z"][0] + 1)))


def ducts():
    d, s, e = H["ducts"], H["ducts"]["slot"], H["ducts"]["ears"]
    (a, b), y0 = d["half_width"], d["side_yz"][0][0]
    whole = cq.Workplane("XY").moveTo(-a, y0).lineTo(a, y0).lineTo(b, d["widest_from_y"]).lineTo(b, d["round_y"]).threePointArc((0, d["round_y"] + b), (-b, d["round_y"])).lineTo(-b, d["widest_from_y"]).close().extrude(60)
    p = whole.intersect(side(d["side_yz"], (-40, 40)))
    lo, hi = s["half_width"]
    p = p.cut(plan([(-lo, y0 - 1), (lo, y0 - 1), (lo, s["widest_from_y"]), (hi, s["back_y"]), (-hi, s["back_y"]), (-lo, s["widest_from_y"])], (0, 40)))
    for x in (e["x"], [-v for v in reversed(e["x"])]):
        p = p.union(side(e["yz"], x))
    return p


def hub():
    h, half = H["hub"], (-H["hub"]["half"], H["hub"]["half"])
    foot = box(half, half, (H["body"]["top_z"] - 1, h["foot_z"])).edges("|Z").fillet(h["corner"])
    return join(foot, rod(h["neck_d"], (0, 0, h["foot_z"] - 1), (0, 0, h["z"][0] + 1)), box(half, half, h["z"]).edges("|Z").fillet(h["corner"]))


def plug():
    p = H["plug"]
    y = sum(p["y"]) / 2
    return join(box(p["x"], p["y"], p["z"]).edges("|Z").fillet(3), rod(p["stem_d"], (0, y, p["z"][1] - 1), (0, y, p["stem_z"])), rod(p["cable_d"], (0, y, p["stem_z"] - 1), (0, y, p["cable_z"])))


def cover():
    """The front cover that comes off: a shell with a dome over the knob and a vented corner that reaches back."""
    c, b, d, k = S["cover"], H["body"], S["cover"]["dome"], S["cover"]["corner_box"]
    x, (cx, cz) = (-b["half_width"], b["half_width"]), d["center"]

    def shell(inset, y0):
        s = box((x[0] + inset, x[1] - inset), (y0, c["y"][1] + inset), (c["z"][0] + inset, c["z"][1] - inset)).edges("|Y").fillet(b["corner"] - inset)
        return s.faces("<Y").edges().chamfer(c["bevel"])

    def dome(inset):
        high = d["foot_y"] - d["front_y"] - inset
        r = (d["d"] / 2 - inset)
        big = (r * r + high * high) / (2 * high)
        ball = cq.Workplane("XY").sphere(big).translate((cx, d["front_y"] + inset + big, cz)).intersect(box((cx - 40, cx + 40), (d["front_y"] - 1, d["foot_y"] + 0.01), (cz - 40, cz + 40)))
        return ball.union(rod(2 * r, (cx, d["foot_y"], cz), (cx, c["y"][0] + inset + 0.01, cz), d["foot_d"] - 2 * inset))

    w = c["wall"]
    p = shell(0, c["y"][0]).union(dome(0)).cut(shell(w, c["y"][0] + w)).cut(dome(w))
    corner = box(k["x"], k["y"], k["z"]).edges("|Y and >X and <Z").fillet(b["corner"])
    return p.union(corner)


# the beam, which goes up and down with the nozzle


def beam():
    r, b, s, g = B["rail"], B["bar"], B["sliders"], B["rail"]["groove"]
    bar = box(b["x"], b["y"], b["z"]).cut(box((b["x"][0] - 1, b["x"][1] + 1), b["slot"]["y"], (b["slot"]["z"], b["z"][1] + 1)))
    rail = box(r["x"], r["y"], r["z"]).edges("|X and <Y").chamfer(0.5)
    for z, way in ((r["z"][0], 1), (r["z"][1], -1)):
        rail = rail.cut(box((r["x"][0] - 1, r["x"][1] + 1), g["y"], sorted((z - way, z + way * g["deep"]))))
    p = bar.union(rail)
    for x in s["x"]:
        p = p.union(box(x, s["y"], s["z"]))
    return p.union(box(s["pulley"]["x"], s["pulley"]["y"], s["z"]).edges("|X and >Y").fillet(2.5))


def left_end():
    e, b = B["left_end"], B["bar"]
    cap = box(e["cap_x"], b["y"], b["z"]).edges("<X").fillet(4.0)
    n = e["nose"]
    nose = plan([(n["slope_x"], n["y"][1] + 0.01), (n["x"][0], n["y"][0]), (n["x"][1], n["y"][0]), (n["x"][1], n["y"][1] + 0.01)], n["z"])
    a, t = e["arm"], e["tray"]
    top, foot = a["yz"], a["foot_yz"]
    arm = side([foot[0], foot[1], top[1], top[2], top[3], top[0]], a["x"])
    low = box(e["box"]["x"], e["box"]["y"], e["box"]["z"]).edges("|Z and >X").fillet(2.5)
    w, (tx, ty, tz) = t["wall"], (t["x"], t["y"], t["z"])
    tray = box(tx, ty, tz).cut(box((tx[0] - 1, tx[1] + 1), (ty[0] + w, ty[1] - w), (tz[0] + w, tz[1] + 1)))
    return join(cap, nose, arm, low, tray, box(t["scraper"]["x"], (ty[0] + w / 2, ty[1]), (tz[0], t["scraper"]["z"])))


def right_end():
    e = B["right_end"]
    q, a = e["post"], e["arm"]
    r = q["d"][0] / 2
    post = rod(q["d"][0], (q["x"] + r, q["y"], q["z"]), (a["x"][0] + 0.01, q["y"], q["z"]), q["d"][1]).union(cq.Workplane("XY").sphere(r).translate((q["x"] + r, q["y"], q["z"])))
    h = plan(e["housing"]["xy"], e["housing"]["z"]).edges("|Z").edges("<X").edges(">Y").fillet(4)
    return join(box(*[e["bracket"][k] for k in "xyz"]), h, box(*[e["belly"][k] for k in "xyz"]).edges("|X and <Z").fillet(8), side(a["yz"], a["x"]), post)


# the bed, which goes back and forth


def bed():
    s, t, e, u = (S["bed"][k] for k in ("slab", "stoppers", "ears", "under"))
    p = box(s["x"], s["y"], s["z"]).edges("|Z").fillet(s["corner"])
    i = s["step"]
    p = p.union(box((s["x"][0] + i, s["x"][1] - i), (s["y"][0] + i, s["y"][1] - i), (s["z"][1] - 0.1, s["top_z"])).edges("|Z").fillet(s["corner"] - i))
    left = [tuple(q) for q in t["left_xy"]]
    p = p.union(plan(t["shelf"]["xy"], t["shelf"]["z"])).union(plan(left, t["z"])).union(plan([(2 * t["mirror_x"] - x, y) for x, y in left], t["z"]))
    for x in t["pins"]["x"]:
        p = p.union(box(x, t["pins"]["y"], (s["top_z"] - 1, t["pins"]["z"])))
    for x in e["x"]:
        p = p.union(box(x, (e["y"][0] - 0.1, e["y"][1]), e["z"]).edges("|Z and >Y").fillet(4))
    pad, k = e["pad"], u["cable"]
    p = p.union(box(pad["x"], pad["y"], (e["z"][1] - 0.1, pad["z"])))
    under = box(u["x"], u["y"], (u["z"][0], u["z"][1] + 0.1))
    for x in u["legs_x"]:
        under = under.union(box(x, u["legs_y"], (u["legs_z"], u["z"][0] + 0.1)))
    return join(p, under, rod(k["d"], (k["x"], k["y"][0] - 1, k["z"]), (k["x"], k["y"][1], k["z"])))


def plate():
    """The steel plate, its front lip and the tab at the back that the bed's stoppers center."""
    p, lip, tab = S["plate"], S["plate"]["lip"], S["plate"]["tab"]
    (x0, x1), (y0, y1), r, z = p["x"], p["y"], p["corner"], (-p["thick"], 0.0)
    s = box((x0, x1), (y0, y1), z).edges("|Z and (<X or >Y)").fillet(r)
    front = plan([(lip["x"] - lip["slope"] - 20, y0 + 20), (lip["x"] - lip["slope"] - 20, y0), (lip["x"] - lip["slope"], y0), (lip["x"], lip["y"]), (x1, lip["y"]), (x1, y0 + 20)], z)
    turns = [cq.selectors.BoxSelector((x - 1, y - 1, -9), (x + 1, y + 1, 9)) for x, y in ((lip["x"] - lip["slope"], y0), (lip["x"], lip["y"]))]
    s = s.union(front.edges("|Z and >X and <Y").fillet(r).edges(turns[0] + turns[1]).fillet(p["round"]))
    a, b, d = *tab["x"], tab["slope"]
    back = plan([(a - 9, y1 - 9), (a - 9, y1), (a, y1), (a + d, tab["y"]), (b - d, tab["y"]), (b, y1), (b + 9, y1), (b + 9, y1 - 9)], z)
    turns = [cq.selectors.BoxSelector((x - 1, y - 1, -9), (x + 1, y + 1, 9)) for x, y in ((a, y1), (a + d, tab["y"]), (b - d, tab["y"]), (b, y1))]
    s = s.union(back.edges(turns[0] + turns[1] + turns[2] + turns[3]).fillet(p["round"]))
    for xy in lip["openings"]:
        s = s.cut(plan(xy, (z[0] - 1, 1)).edges("|Z").fillet(1.0))
    return s.cut(box(tab["slot"]["x"], tab["slot"]["y"], (z[0] - 1, 1)))


# what stands still


def uprights():
    u = F["uprights"]
    out = None
    for i, x in enumerate(u["x"]):
        inner = ">X" if i == 0 else "<X"
        outer = "<X" if i == 0 else ">X"
        post = box(x, u["y"], u["z"]).edges(f"|Z and {outer}").fillet(u["outer_corner"])
        deep = (x[1] - u["slot_deep"], x[1] + 1) if inner == ">X" else (x[0] - 1, x[0] + u["slot_deep"])
        post = post.cut(box(deep, u["slot_y"], (u["foot"]["z"][1], u["top"][0])))
        g, n = u["foot"]["grow"], u["foot"]["inner"]
        fx = (x[0] - g, x[1] + n) if i == 0 else (x[0] - n, x[1] + g)
        foot = box(fx, (u["y"][0] - g, u["y"][1] + g), u["foot"]["z"]).edges(f"|Z and {outer}").fillet(u["outer_corner"] + g)
        out = post.union(foot) if out is None else join(out, post, foot)
    return out.union(box((u["x"][0][1] - 1, u["x"][1][0] + 1), u["y"], u["top"]))


def base():
    b, c, f = F["base"], F["base"]["channel"], F["base"]["foot"]
    p = box(b["x"], b["y"], b["z"]).edges("|Z").fillet(b["corner"]).faces(">Z").edges().fillet(b["edge"])
    p = p.cut(box(c["x"], (c["from_y"], b["y"][1] + 1), (c["z"], b["z"][1] + 1)))
    return p.union(box(f["x"], f["y"], (f["z"], b["z"][0] + 1)))


def screen():
    s = F["screen"]
    h, a = s["hinge"], s["arm"]
    hinge = rod(h["d"], (h["x"][0], h["y"], h["z"]), (h["x"][1], h["y"], h["z"]))
    return join(side(s["yz"], s["x"]), hinge, rod(a["d"], a["from"], a["to"]))


PARTS = {   # name: (shape, what it moves with, color)
    "head": (body, "head", (0.90, 0.91, 0.92)), "cover": (cover, "head", (0.95, 0.95, 0.95)), "lever": (lever, "head", (0.86, 0.87, 0.88)), "knob": (knob, "head", (0.25, 0.26, 0.28)),
    "hotend": (hotend, "head", (0.35, 0.36, 0.38)), "ducts": (ducts, "head", (0.45, 0.46, 0.48)), "hub": (hub, "head", (0.86, 0.87, 0.88)), "plug": (plug, "head", (0.30, 0.31, 0.33)),
    "beam": (beam, "beam", (0.72, 0.74, 0.76)), "left-end": (left_end, "beam", (0.45, 0.46, 0.48)), "right-end": (right_end, "beam", (0.86, 0.87, 0.88)),
    "bed": (bed, "bed", (0.55, 0.57, 0.60)), "plate": (plate, "bed", (0.62, 0.55, 0.42)),
    "uprights": (uprights, "frame", (0.78, 0.80, 0.82)), "base": (base, "frame", (0.86, 0.87, 0.88)), "screen": (screen, "frame", (0.18, 0.19, 0.21)),
}


def offset(moves_with, nozzle):
    """Where a part's own frame lies when the nozzle stands at the printer's X, Y, Z: x the printer's X, y back from the nozzle, z over the plate."""
    x, y, z = nozzle
    return {"head": (x, 0, z), "beam": (0, 0, z), "bed": (0, -y, 0), "frame": (0, 0, 0)}[moves_with]


def printer(nozzle=None, cover=True):
    out = []
    for name, (shape, moves_with, _) in PARTS.items():
        if name == "cover" and not cover:
            continue
        s = shape()
        out.append((name, s if nozzle is None else s.translate(offset(moves_with, nozzle))))
    return out
