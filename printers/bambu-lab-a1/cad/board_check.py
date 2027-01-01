"""What holds the sheet, in numbers: what touches what, how it goes on and off the bed, beds of other thickness, screws, and how hard everything presses.

python board_check.py       The bed and the steel plate come from ../printer, so they are as true as its sizes.json says."""
import importlib.util
import math
from pathlib import Path

import board
import together
from board import B, C, H, K, T
from kit import P, box, rod

M3 = P["screws"]["m3"]
PLA = 3000.0            # N/mm2, stiffness of printed PLA: a usual figure, not measured here
GRIP = 0.25             # friction of plastic on plastic and on the steel plate's coating: a guess, on the low side
SNUG = 250.0            # N, a screw M3 turned with a short key and two fingers: a guess
FASTEST = 12.0          # m/s2: the most the software lets the bed speed up
FILLED = {"board-back": 0.9, "board-front": 1.0, "front-corner": 0.9, "bed-jaw": 0.8}


def printer():
    """The printer's own bed and steel plate, in bed coordinates."""
    here = Path(__file__).resolve().parent.parent / "printer" / "a1.py"
    spec = importlib.util.spec_from_file_location("a1", here)
    a1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(a1)
    return {"bed": a1.bed(), "steel plate": a1.plate()}


def overlap(a, b):
    p, q = a.val().BoundingBox(), b.val().BoundingBox()
    if p.xmin > q.xmax or q.xmin > p.xmax or p.ymin > q.ymax or q.ymin > p.ymax or p.zmin > q.zmax or q.zmin > p.zmax:
        return 0.0
    return round(sum(s.Volume() for s in a.intersect(b).solids().vals()), 2)


def meant(a, b):
    """mm3 that two parts may share: the tongues' noses and the side spring are drawn relaxed, and press."""
    return {("board-back", "bed"): 60.0, ("board-back", "steel plate"): 3.0, ("board-front", "front-corner"): 1.5}.get((a, b), 0.05)


def touching(parts, theirs):
    items = [*parts.items(), *theirs.items()]
    hits = [(a, b, overlap(p, q)) for i, (a, p) in enumerate(items) for b, q in items[i + 1:] if not (a in theirs and b in theirs)]
    short = lambda n: n.replace("-left", "").replace("-right", "")
    return [h for h in hits if h[2] > meant(short(h[0]), short(h[1]))]


def leaned(end, down, lower=0.0):
    """The left jaw of this end with its toe `down` mm lower than drawn, turned about its heel."""
    y = C["back_face_y"] + C["post"] - 1 if end == "back" else C["front_face_y"] - C["post"] + 1
    turn = math.degrees(math.atan2(down, C["arm"] + C["post"] - 4)) * (1 if end == "back" else -1)
    return board.jaw_at(end, "left").rotate((0, y, 0), (1, y, 0), turn).translate((0, 0, -lower)), abs(turn)


def on_and_off(theirs):
    """The jaws loosened by one turn. The back piece's back edge is lifted by 4 degrees, more once the jaws are nearly out, over the pad that wipes the nozzle, and it goes off backwards; the front goes off forwards, flat. What is in the way, mm3, by how far it still has to go; in the last mm the tongues' noses press on the steel plate, and give."""
    out, edge = {}, theirs["bed"].val().BoundingBox().xmax
    back = board.back().cut(box((edge - 2, edge + 0.3), (H["spring"]["from_y"] - 1, H["spring"]["root_y"]), (-20, -1)))      # without the spring's bump, which the bed bends out of the way
    for end, way in (("back", 1), ("front", -1)):
        jaw, _ = leaned(end, 2.0, 0.5)
        moving = [jaw, board.mirrored(jaw)] + ([back] if end == "back" else [board.front(), board.front_corner("left"), board.front_corner("right")])
        y = back.val().BoundingBox().ymin
        for far in (3, 8, 14, 20, 27, 34):
            lift = (4.0 + 0.4 * max(0, far - 20)) if end == "back" else 0.0
            out[end, far] = round(sum(overlap(m.rotate((0, y, 0), (1, y, 0), lift).translate((0, way * far, 0)), t) for m in moving for t in theirs.values()), 1)
    return out


def standing(theirs):
    """mm2 of steel plate under each front corner: all of it, and where the bed is under the steel too. The plate's front lip has two openings on the right."""
    up, out = theirs["steel plate"].translate((0, 0, 0.1)), {}
    for side in ("left", "right"):
        on = board.front_corner(side).intersect(up)
        area = lambda p: round(sum(s.Volume() for s in p.solids().vals()) / 0.1)
        out[side] = {"all": area(on), "over the bed": area(on.intersect(box((-10, 270), (1, 99), (-5, 5))))}
    return out


def beds(theirs):
    """Beds from the thinnest to the thickest: how far the jaw leans, whether it still reaches, and how much of its screw bites."""
    out, lean = {}, C["lean_deg"]
    for z in (C["bed_thick"][1], C["touch"], C["bed_thick"][0]):
        down = C["touch"] - z
        jaw, turn = leaned("back", down) if down >= 0 else (leaned("back", down))
        gap = (C["post"] - 1 - C["screw_in"]) * math.tan(math.radians(lean + math.copysign(turn, down)))
        out[f"{-z - 1.8:.1f} mm"] = {"leans": round(math.copysign(turn, down), 1), "screw bites": round(M3["length"][0] - C["seat_z"] - gap, 1), "touches the back piece, mm3": overlap(jaw, board.back())}
    return out


def ways_in():
    """Every screw straight from above, head and key: what is in its way, mm3."""
    parts = dict(together.bed())
    return {n: round(sum(overlap(rod(M3["head_d"], (x, y, z + 0.01), (x, y, 90)), p) for p in parts.values()), 2) for n, ((x, y, z), _, _, _) in together.bed_seats().items()}


def beam(b, t, long):
    """N/mm at the end of a strip held at the other end, and its strain for each mm it bends there."""
    return PLA * b * t ** 3 / (4 * long ** 3), 1.5 * t / long ** 2


def forces():
    """N, from the strips' own sizes."""
    L, S, G = K["leaf"], H["spring"], B["shelf"]["tongue"]
    k, e = beam(L["width"], L["thick"], L["nose_x"] - L["root_x"])
    low = -K["nose"]["low"]
    stack = {"one sheet": 0.1, "sheet on its card": P["board"]["backing"] + 0.1, "ten sheets on the card": P["board"]["backing"] + 1.0}
    out = {"each tongue presses, N": {n: round(k * (h + low), 1) for n, h in stack.items()}, "its strain, %": {n: round(100 * e * (h + low), 2) for n, h in stack.items()}}
    k, e = beam(T + C["wall_deep"], S["x"][1] - S["x"][0], S["root_y"] - S["bump_y"])
    out["side spring, bed 0.5 mm narrower, as drawn, 0.5 wider"] = [f"{k * d:.0f} N, {100 * e * d:.1f} %" for d in (S["press"] - 0.5, S["press"], S["press"] + 0.5)]
    wide, reach, short = C["jaw_x"][1] - C["jaw_x"][0], C["arm"] - 3, C["post"] - 1 - C["screw_in"]
    f = SNUG * short / (reach + C["screw_in"] + short)
    strain = lambda moment, b, t: f"{100 * 6 * moment / (b * t ** 2) / PLA:.1f} %"
    out[f"a jaw with {SNUG:.0f} N in its screw"] = {"on the bed, N": round(f), "arm bent": strain(f * reach, wide, C["arm_thick"]), "the front corner's tongue bent": strain(f * (reach - 2), 16.5, T)}
    return out


def holding():
    """What the bed's fastest start asks of the clamps, and what they give with 15 N each, about half of a snug screw."""
    g = lambda n, p: p.val().Volume() / 1000 * 1.24 * next(v for k, v in FILLED.items() if n.startswith(k))
    parts = dict(together.bed())
    out = {}
    for end, own in (("back", ("board-back", "bed-jaw-back")), ("front", ("board-front", "front-corner", "bed-jaw-front"))):
        mass = sum(g(n, p) for n, p in parts.items() if n.startswith(own))
        out[end] = f"{mass:.0f} g, {mass / 1000 * FASTEST:.1f} N asked, {2 * 15 * 2 * GRIP:.0f} N given"
    return out


def main():
    bad = []

    def say(what, value, good=True):
        print(what, value)
        if not good:
            bad.append(what)

    parts, theirs = dict(together.bed()), printer()
    hits = touching(parts, theirs)
    say("on the bed, touching what it should not, mm3:", hits or "nothing", not hits)
    say("the spring and the noses press into (mm3 drawn relaxed):", {b: overlap(parts["board-back"], t) for b, t in theirs.items()})
    way = on_and_off(theirs)
    say("sliding on and off, in the way at so many mm from home, mm3:", {f"{e} {f}": v for (e, f), v in way.items()}, all(v <= (0.1 if e == "front" or f > 3 else 25) for (e, f), v in way.items()))
    stands = standing(theirs)
    say("front corners stand on so much steel, mm2:", stands, all(v["over the bed"] > 200 for v in stands.values()))
    b = beds(theirs)
    say("beds of other thickness:", b, all(v["screw bites"] >= 4 for v in b.values()))
    ways = {n: v for n, v in ways_in().items() if v > 0.01}
    say("board screws with something in their way, mm3:", ways or "none", not ways)
    for what, value in forces().items():
        say(what + ":", value)
    say("held against the bed's fastest start:", holding())
    return bad


if __name__ == "__main__":
    bad = main()
    raise SystemExit(f"NOT RIGHT: {bad}" if bad else print("all right"))
