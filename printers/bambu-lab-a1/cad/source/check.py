"""Checks with numbers: what touches what, whether the pen moves freely and its adapter goes in, whether every screw has a way in and fits, and what the parts weigh."""
import functools
import math

import adapter
import board
import board_check
import clip_on_plate
import cover
import gauge
import holder
import plate
import together
from kit import P, rod

A, SIZES, PEN = P["adapter"], P["adapter"]["sizes"], P["pen"]
M3 = P["screws"]["m3"]
X = P["dock"]["x"]
# mm3 at most: the finger presses the adapter into its seat; the V and the clamp lie on the pen; the low ribs hold the magnets; the screw and the insert cut into the plastic
MEANT = {("holder", "adapter"): 4.0, ("adapter", "pen"): 2.0, ("jaw", "pen"): 2.0, ("adapter", "clamp"): 20.0, ("adapter", "insert"): 40.0, ("insert", "clamp"): 40.0, ("holder", "magnet"): 2.0, ("adapter", "magnet"): 2.0, ("holder", "m3"): 20.0}


for module, name in ((adapter, "adapter"), (holder, "holder"), (holder, "carriage"), (holder, "frame"), (plate, "plate"), (clip_on_plate, "clip_on_plate"), (cover, "cover"), (board, "back"), (board, "front")):
    setattr(module, name, functools.cache(getattr(module, name)))     # drawn once, asked for often


def overlap(a, b):
    p, q = a.val().BoundingBox(), b.val().BoundingBox()
    if p.xmin > q.xmax or q.xmin > p.xmax or p.ymin > q.ymax or q.ymin > p.ymax or p.zmin > q.zmax or q.zmin > p.zmax:
        return 0.0
    return round(sum(s.Volume() for s in a.intersect(b).solids().vals()), 2)


def touching(size, d, mount="clip-on", thread="plastic", hold="click"):
    """What touches what that is not meant to: (one, other, mm3)."""
    parts = together.head(size, d, mount, True, thread, hold)
    short = lambda n: n.split("-")[0]
    hits = [(n, m, overlap(a, b)) for i, (n, a) in enumerate(parts) for m, b in parts[i + 1:]]
    return [h for h in hits if h[2] > MEANT.get((short(h[0]), short(h[1])), MEANT.get((short(h[1]), short(h[0])), 0.01))]


def stroke(size="thick", hold="click"):
    """What moves, over its whole way: hanging on its stop, and pushed up as far as the pen gives. {mm up: {part: mm3}}"""
    body, jaw = adapter.pieces(size, SIZES[size][1], "plastic", hold)
    moving = {"carriage": holder.carriage(hold), "adapter": body, "jaw": jaw, "screw": together.clamp_screw(size, SIZES[size][1])}
    still = {"frame": holder.frame(), "cover": cover.cover(), "back plate": clip_on_plate.clip_on_plate()}
    out = {}
    for up in (-PEN["rests_down"] + 0.01, 0.0, 2.0, PEN["float_up"] - 0.01):
        out[round(up, 2)] = {f"{m} {s}": v for m, a in moving.items() for s, b in still.items() if (v := overlap(a.translate((0, 0, up)), b)) > 0.01}
    return out


def seating(size="thick", hold="click"):
    """The adapter along its way in, past the cover: straight in at the top, then down to its seat; with magnets straight in. (up, out, overlap with the holder, with the cover): only the finger may touch, on the last bit."""
    a, h, d = adapter.adapter(size, "plastic", hold), holder.holder(hold), P["dock"]["drop"]
    c = cover.cover().translate((0, 0, PEN["rests_down"]))     # the holder is drawn with its blades straight; empty, it hangs this much lower in its frame
    way = [(d, -9), (d, -6), (d, -1), (d, 0), (d - 1, 0), (3, 0), (2, 0), (1, 0), (0, 0)] if hold == "click" else [(0, -9), (0, -4), (0, -1), (0, 0)]
    return [(u, -v, overlap(a.translate((0, v, u)), h), overlap(a.translate((0, v, u)), c)) for u, v in way]


def along(seat, way, a, b, d):
    return rod(d, [p + w * a for p, w in zip(seat, way)], [p + w * b for p, w in zip(seat, way)])


def ways_in():
    """Every screw on the head, straight in along its axis with its key behind it, and a soldering tip to the insert: what is in the way, mm3."""
    out = {}
    for mount in together.MOUNTS:
        back = together.mount_parts(mount)[0][1]
        for name, (seat, way, _, _) in together.head_seats(mount).items():
            out[f"{mount} {name}"] = overlap(along(seat, way, 0.01, 60, M3["head_d"]), back)
    for name, (seat, way, _, _) in together.cover_seats().items():
        out[name] = overlap(along(seat, way, 0.01, 60, M3["head_d"]), cover.cover())
    for size in SIZES:
        for thread in A["screw"]["wall"]:
            floor = adapter.sizes(size, thread)["floor"]
            out[f"clamp, {size}, {thread}"] = overlap(along((X, floor, adapter.MID), (0, -1, 0), 0.01, 60, 9.0), adapter.adapter(size, thread))
    return out


def clamping():
    """The clamp's one screw, M3 x 8, over each size's pens: how much of it is in the thread, and how deep its head lies in the pocket, mm, with the thickest and the thinnest pen."""
    out, long = {}, A["screw"]["length"]
    for size, ds in SIZES.items():
        for thread in A["screw"]["wall"]:
            g = adapter.sizes(size, thread)
            row = []
            for d in reversed(ds):
                tip = adapter.screw_tip(size, d, thread)
                row.append({"in the thread": round(min(tip, g["inner"]) - g["floor"], 1), "head under the crown": round(tip - long - M3["head_high"] - g["crown"], 1), "to the floor": round(g["floor"] - (tip - long), 1)})
            out[f"{size}, {thread}"] = row
    return out


def m3_lengths(tried=(6, 8, 10)):
    """For each length: the least of the screw that bites, and the least hole left past its end, mm. Below zero it hits the bottom before its head is down."""
    seats = {**together.bed_seats(), **together.cover_seats(), **{f"{m} {n}": s for m in together.MOUNTS for n, s in together.head_seats(m).items()}}
    out = {}
    for long in tried:
        spare, where = min((round(deep - (long - clamps), 2), name) for name, (_, _, clamps, deep) in seats.items())
        out[long] = {"bites": round(min(long - clamps for _, _, clamps, _ in seats.values()), 2), "hole left": spare, "at": where}
    return out


def catch(press=1.7, drag=0.5):
    """The back plate's catch on heads whose window starts B mm behind the face, as if nothing rubbed: how far the teeth are pushed aside, how much still holds, mm,
    how many times the worst load of drawing it takes to tip the plate at its bottom (the pen pushed up to its stop, its tip dragged; N), and N to pull it straight off."""
    b, s = P["head"]["front_body"], P["clip_on_plate"]["sides"]
    T, k = s["tooth"], s["spring"]
    a, r, n = math.radians(T["slope_deg"]), b["window"]["round"], k["left"] + k["right"]
    load = press * 38 + drag * 110.5     # N mm about the plate's top edge
    flat, out = T["deep"] - r * (1 - math.sin(a)), {}
    for B in (27.5, 28.0, 28.5, 29.0, 29.5, 30.0):
        aside = T["preload"] + (B - b["window"]["B_from_face"]) / math.tan(a)
        holds = flat - aside
        out[B] = {"aside": round(aside, 2), "holds": round(holds, 2), "tips at, times the load": round(n * aside / math.tan(a) * k["arm"] / load, 1), "pulls off at, N": round(n * flat / math.tan(a))} if holds > 0 else "does not click"
    far = lambda g: (s["grip"]["from_y"] + s["grip"]["to_y"]) / 2 + 7.6
    hand = {side: round(k[side] * T["deep"] * (b["window"]["B_from_face"] + 7.6) / far(0)) for side in ("left", "right")}
    return out, {"strain at the click, %": round(k["strain"] * T["deep"], 2), "N at each grip to free it": hand}


def stand(hold="click", pen_g=50.0, long=145.0):
    """The height stand with a heavy marker in the thick adapter: how far it may lean before it falls, degrees, and the push at the adapter's screw that tips it, N; and what of it is in the adapter's way in."""
    s, a, x = gauge.gauge(hold), adapter.adapter("thick", "plastic", hold), P["dock"]["x"]
    y, table = adapter.axis_y(SIZES["thick"][1]), PEN["tip_z"]
    bodies = [(s.val().Volume() * 1.24e-3 * 0.65, s.val().Center().toTuple()), (a.val().Volume() * 1.24e-3 * 0.65, a.val().Center().toTuple()), (pen_g, (x, y, table + long * 0.5))]
    m = sum(g for g, _ in bodies)
    c = [sum(g * q[i] for g, q in bodies) / m for i in range(3)]
    b, up = s.val().BoundingBox(), c[2] - table
    edges = {"forward": c[1] - b.ymin, "backward": b.ymax - c[1], "to the side": min(c[0] - b.xmin, b.xmax - c[0])}
    in_the_way = max(overlap(a.translate((0, -out, up)), s) for up, out in (((5, 9), (5, 4), (5, 1), (5, 0), (2.5, 0), (0, 0)) if hold == "click" else ((0, 9), (0, 3), (0, 1), (0, 0))))
    return {"grams": round(m), "leans": {k: round(math.degrees(math.atan2(v, up))) for k, v in edges.items()}, "push at the screw": {k: round(m * 9.81e-3 * v / (adapter.MID - table), 2) for k, v in edges.items()}, "in the adapter's way in, mm3": in_the_way}


def masses():
    """Grams, printed with 3 walls and 25 % infill: about 0.65 of solid."""
    g = lambda s: round(s.val().Volume() / 1000 * 1.24 * 0.65, 1)
    return {"moving part of the holder": g(holder.carriage()), "holder": g(holder.holder()), "cover": g(cover.cover()), "back plate": g(clip_on_plate.clip_on_plate()), **{f"adapter {s}": g(adapter.adapter(s)) for s in SIZES}}


def main():
    bad = []

    def say(what, value, good=True):
        print(what, value, flush=True)
        if not good:
            bad.append(what)

    tries = [("thin", 7.0), ("thin", 10.5), ("medium", 10.0), ("medium", 14.5), ("thick", 14.0), ("thick", 18.5)]
    for size, d in tries:
        hits = touching(size, d)
        say(f"{size} adapter, {d} mm pen, axis y {adapter.axis_y(d):.1f}, touching what it should not:", hits or "nothing", not hits)
    for thread, hold in (("insert", "click"), ("plastic", "magnet"), ("insert", "magnet")):
        hits = touching("medium", 11.0, "clip-on", thread, hold)
        say(f"medium, {thread}, {hold}, touching what it should not:", hits or "nothing", not hits)
    hits = touching("medium", 11.0, "flat")
    say("on the flat back plate, touching what it should not:", hits or "nothing", not hits)
    for hold in ("click", "magnet"):
        way = stroke(hold=hold)
        say(f"the pen's whole stroke, {hold}:", way, not any(way.values()))
        way = seating(hold=hold)
        say(f"the adapter's way in, {hold} (up, out, in the holder, in the cover):", way, not any(c for *_, c in way) and not any(v for up, out, v, _ in way[:-1] if up > 3 or out > 0) and way[-1][2] <= MEANT["holder", "adapter"])
    stuck = {n: v for n, v in ways_in().items() if v > 0.01}
    say("screws and soldering tip, what is in the way, mm3:", stuck or "nothing", not stuck)
    say("M3 screws:", f"{len(together.bed_seats())} in the board, {len(together.head_seats())} behind the holder, {len(together.cover_seats())} in its cover, 1 in each adapter")
    for long, fit in m3_lengths().items():
        say(f"M3 x {long}:", fit, long not in M3["length"] or (fit["hole left"] >= 0.5 and fit["bites"] >= 4))
    grip = clamping()
    say("the clamp's screw with the thickest and the thinnest pen:", grip, all(v["in the thread"] >= 3 and v["head under the crown"] >= -0.05 and v["to the floor"] >= 0 for row in grip.values() for v in row))
    say("holder screws' heads stand out of the plate's back, mm:", {m: round(M3["head_high"] - P[together.MOUNTS[m]]["head_deep"], 2) for m in together.MOUNTS})
    held, click = catch()
    say("the back plate's catch, by how far the window is behind the face:", held, all(held[B]["tips at, times the load"] >= 2 and held[B]["holds"] >= 0.25 for B in (28.0, 28.5, 29.0, 29.5)))
    say("clicking it on and off:", click, click["strain at the click, %"] <= 1.0 and max(click["N at each grip to free it"].values()) <= 20)
    for hold in ("click", "magnet"):
        s = stand(hold)
        say(f"the height stand with a 50 g marker, {hold}:", s, min(s["leans"].values()) >= 15 and s["in the adapter's way in, mm3"] < 0.1)
    print("masses, g:", masses())
    print("holder's lowest point above the nozzle:", round(holder.holder().val().BoundingBox().zmin, 1))
    return bad


if __name__ == "__main__":
    bad = main() + board_check.main()
    raise SystemExit(f"NOT RIGHT: {bad}" if bad else print("all right"))
