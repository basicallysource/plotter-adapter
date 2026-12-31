"""Checks with numbers: what touches what, whether the pen's adapter goes in, whether every screw has a way in and fits, and what the parts weigh."""
import functools

import adapter
import board
import clip_on_plate
import holder
import plate
import together
from kit import P, rod

SIZES = P["adapter"]["sizes"]
M3, M5 = P["screws"]["m3"], P["screws"]["m5"]
MEANT = {("holder", "adapter"): 3.0, ("adapter", "m5"): 15.0}     # mm3 at most: the finger presses the adapter into its seat, the screw cuts its own thread
BRUSH = 0.5     # mm3: one head behind the clip-on plate brushes its rim on the way in, by 0.3 mm; a slight tilt lets it by


for module, name in ((adapter, "adapter"), (holder, "holder"), (plate, "plate"), (clip_on_plate, "clip_on_plate"), (board, "middle_in_place"), (board, "front")):
    setattr(module, name, functools.cache(getattr(module, name)))     # drawn once, asked for often


def overlap(a, b):
    r = a.intersect(b)
    return round(sum(s.Volume() for s in r.solids().vals()), 2)


def touching(size, d):
    """What touches what that is not meant to, for both plates: (one, other, mm3)."""
    parts, mounts = together.head(size, d, "clip-on"), {m: together.mount_parts(m) for m in together.MOUNTS}
    parts = [p for p in parts if p[0] not in dict(mounts["clip-on"])]
    pairs = [(a, b) for i, a in enumerate(parts) for b in parts[i + 1:]]
    for own in mounts.values():
        pairs += [(a, b) for i, a in enumerate(own) for b in own[i + 1:] + parts]
    hits = [(n, m, overlap(a, b)) for (n, a), (m, b) in pairs]
    return [h for h in hits if h[2] > MEANT.get((h[0].split("-")[0], h[1].split("-")[0]), 0.01)]


def seating(size="thick"):
    """The adapter along its way in: straight in at the top, then down to its seat. (up, out, overlap with the holder, mm3): only the finger should touch, at the end."""
    a, h, d = adapter.adapter(size), holder.holder(), P["dock"]["drop"]
    return [(u, -v, overlap(a.translate((0, v, u)), h)) for u, v in ((d, -6), (d, -1), (d, 0), (6, 0), (4, 0), (2, 0), (0, 0))]


def screws_go_in():
    """Whether every M3 screw has a way in and its key a way to it: what each way overlaps, mm3. A screw comes along its axis, except a hook's: there the hook slides up onto the screw."""
    parts, wide, out = {n: s for n, s in together.bed() if not n.startswith("clip")}, M3["head_d"], {}

    def along(seat, way, a, b, d):
        return rod(d, [p + w * a for p, w in zip(seat, way)], [p + w * b for p, w in zip(seat, way)])

    for name, (seat, way, clamps, _) in together.bed_seats().items():
        if name.startswith("hook"):
            loose = along(seat, way, -clamps - 1, 0.4, M3["d"]).union(along(seat, way, 0.4, 0.4 + M3["head_high"], wide))
            key = along(seat, way, M3["head_high"], 77, M3["key"])
            out[name] = max(overlap(parts[name].translate((0, 0, -d)), loose) for d in (0, 1, 2, 4, 6, 8, 10)) + overlap(parts[name], key)
        else:
            path = along(seat, way, 0.01, 60, wide)
            out[name] = sum(overlap(path, s) for s in parts.values())
    for mount in together.MOUNTS:
        back = together.mount_parts(mount)[0][1]
        for name, (seat, way, _, _) in together.head_seats(mount).items():
            out[f"{mount} {name}"] = overlap(along(seat, way, 0.01, 60, wide), back)
    return out


def m3_lengths(tried=(6, 8, 10, 12)):
    """For each length: the least of the screw that bites, and the least hole left past its end, mm. Below zero it hits the bottom before its head is down."""
    seats = {**together.bed_seats(), **{f"{m} {n}": s for m in together.MOUNTS for n, s in together.head_seats(m).items()}}
    out = {}
    for long in tried:
        spare, where = min((round(deep - (long - clamps), 2), name) for name, (_, _, clamps, deep) in seats.items())
        out[long] = {"bites": round(min(long - clamps for _, _, clamps, _ in seats.values()), 2), "hole left": spare, "at": where}
    return out


def m5_reach():
    """How much of the M5 is inside, from the adapter's front to the screw's tip in its shoe, with the thickest and the thinnest pen, mm. The screw must be longer."""
    out = {}
    for size, (thin, thick) in SIZES.items():
        front = adapter.adapter(size).val().BoundingBox().ymin
        out[size] = [round(together.shoe_at(d)[1] - front, 1) for d in (thick, thin)]
    return out


def sunk(mount):
    """How far the holder screws' heads stand out of the plate's back, mm; below zero they lie under it."""
    p = P[together.MOUNTS[mount]]
    return round(M3["head_high"] - p["head_deep"], 2)


def masses():
    """Grams, printed with 3 walls and 15 % infill: about 0.6 of solid."""
    g = lambda s: round(s.val().Volume() / 1000 * 1.31 * 0.6, 1)
    return {"moving part of the holder": g(holder.carriage()), "whole holder": g(holder.holder()), **{f"adapter {s}": g(adapter.adapter(s)) for s in SIZES}}


def main():
    bad = []

    def say(what, value, good=True):
        print(what, value)
        if not good:
            bad.append(what)

    for size, d in (("thin", 7.0), ("thin", 10.5), ("medium", 14.5), ("thick", 14.0), ("thick", 18.5)):
        hits = touching(size, d)
        say(f"{size} adapter, {d} mm pen, axis y {adapter.axis_y(d):.1f}, touching what it should not:", hits or "nothing", not hits)
    way = seating()
    say("seating (up, out, overlap):", way, not any(v for up, _, v in way if up > 2) and way[-1][2] <= MEANT["holder", "adapter"])
    stuck = {n: v for n, v in screws_go_in().items() if v > 0.01}
    say("screws that touch something on their way in, mm3:", stuck or "none", all(n.startswith("clip-on") and v < BRUSH for n, v in stuck.items()))
    n = len(together.bed_seats()), len(together.head_seats())
    say("M3 screws:", f"{sum(n)}, {n[0]} in the board and {n[1]} in the holder")
    lengths = m3_lengths()
    for long, fit in lengths.items():
        say(f"M3 x {long}:", fit, long not in M3["length"] or (fit["hole left"] >= 0.5 and fit["bites"] >= 4))
    reach, longest = m5_reach(), max(M5["length"])
    say("M5 inside with the thickest and the thinnest pen, one screw an adapter:", reach, all(r + 1 < min(M5["length"]) for v in reach.values() for r in v))
    say("holder screws' heads stand out of the plate's back:", {m: sunk(m) for m in together.MOUNTS}, sunk("flat") < 0)
    print("masses, g:", masses())
    print("holder's lowest point above the nozzle:", round(holder.holder().val().BoundingBox().zmin, 1))
    return bad


if __name__ == "__main__":
    bad = main()
    raise SystemExit(f"NOT RIGHT: {bad}" if bad else print("all right"))
