"""Real shapes against each other, wherever the program and the printer itself take them, and what is left if the printer is not quite as we drew it.

python clearance.py PARTS [page.gcode.3mf]

PARTS: what cad/export.py writes: head/ (seen from the nozzle's tip) and bed/ (on the plate).
The printer is our own drawing of it, ../printer; its sizes.json says by how much each size may be off. For every part of the
printer this finds the least air between it and anything of ours, takes off what both may be off, and says so when nothing is left.
"""
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from machine import gcode_of, params

from a1pen import Pen
from a1pen.read import read

HERE = Path(__file__).resolve().parent.parent
SIZES = json.loads((HERE / "printer" / "sizes.json").read_text())
SHAPES = json.loads((HERE / "params.json").read_text())
# the printer's parts by what they move with, and where sizes.json says how far they may be off
HEAD = {"head": "head.body", "lever": "head.lever", "knob": "head.knob", "hotend": "head.hotend", "ducts": "head.ducts", "hub": "head.hub", "plug": "head.plug"}
BEAM = {"beam": "beam.bar", "left-end": "beam.left_end", "right-end": "beam.right_end"}
BED = {"plate": "plate", "bed": "bed.slab"}
FRAME = {"uprights": "frame.uprights", "base": "frame.base", "screen": "frame.screen"}
OURS = 0.3          # mm: how far a printed part may be off where it ends
FACE = SHAPES["head"]["front_body"]["face_y"] - SIZES["head"]["body"]["front_y"]      # mm: our plate lies on the head's face, which the drawing has this much nearer to the nozzle than the plan
SEATS = (0.0, -FACE / 2, -FACE)     # so over the bed the nozzle may stand anywhere from the plan's distance to the drawing's; what hangs on the beam is measured from the head itself


WRITES = ("writing, over the whole sheet", "pen up between lines")


def off(where):
    """By how much this part of the printer may be off."""
    node, error = SIZES, 0.0
    for key in where.split("."):
        node = node[key]
        error = node.get("error", error) if isinstance(node, dict) else error
    return error


def load(path):
    return trimesh.load(path, force="mesh")


def group(parts):
    m = trimesh.collision.CollisionManager()
    for name, mesh in parts.items():
        m.add_object(name, mesh)
    return m


def place(manager, names, x, y, z):
    t = np.eye(4)
    t[:3, 3] = (x, y, z)
    for n in names:
        manager.set_transform(n, t)


def gap(a, b):
    """(mm, what, what); 0 when they touch."""
    hit, names = a.in_collision_other(b, return_names=True)
    if hit:
        return 0.0, *sorted(names)[0]
    d, names = a.min_distance_other(b, return_names=True)
    return d, *names


def shared(a, b, least=0.2):
    """What two shapes have in common, piece by piece, over `least` mm3. A shape drawn from several solids is taken one solid at a time."""
    out = []
    for p in a.split(only_watertight=True):
        for q in b.split(only_watertight=True):
            if (p.bounds[0] < q.bounds[1]).all() and (q.bounds[0] < p.bounds[1]).all():
                both = trimesh.boolean.intersection([p, q], engine="manifold")
                out += [s for s in both.split(only_watertight=False) if abs(s.volume) > least] if len(both.faces) else []
    return out


def on_the_head(ours):
    """Our parts against the head they hang on, the plate's rim on the head's face: how much each goes into each, mm3, and where. The hooks, the two teeth and the rim are meant to touch."""
    print("\nON THE HEAD, hung in its place")
    for n, where in HEAD.items():
        theirs = load(HERE / "printer" / "stl" / f"{n}.stl").apply_translation((0, FACE, 0))
        for m, mesh in ours.items():
            near = trimesh.collision.CollisionManager()
            near.add_object(m, mesh)
            d = near.min_distance_single(theirs)
            if near.in_collision_single(theirs):
                for piece in shared(mesh, theirs):
                    lo, hi = piece.bounds
                    print(f"  {m:16} {n:8} share {abs(piece.volume):6.1f} mm3 at x {lo[0]:.1f} to {hi[0]:.1f}, y {lo[1]:.1f} to {hi[1]:.1f}, z {lo[2]:.1f} to {hi[2]:.1f}")
            elif d < 4:
                print(f"  {m:16} {n:8} {d:5.1f} mm apart, {d - off(where) - OURS:+.1f} at the bad end")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ours = Path(sys.argv[1])
    printer = lambda names: {n: load(HERE / "printer" / "stl" / f"{n}.stl") for n in names}
    fixed = {p.stem: load(p) for p in sorted((ours / "head").glob("*.stl"))}
    on_the_head({n: m for n, m in fixed.items() if n != "pen"})
    pen = {n: fixed.pop(n) for n in list(fixed) if n in ("pen", "jaw", "clamp-screw") or n.startswith("adapter")}
    empty = {n: m for n, m in fixed.items()}
    bed = {"bed: " + p.stem: load(p) for p in sorted((ours / "bed").glob("*.stl"))}
    beam, frame, slab = printer(BEAM), printer(FRAME), printer(BED)
    head = printer(HEAD)
    setup = params(mount="clip-on").for_pen(Pen(barrel_mm=18.0))
    x0, y0, x1, y1 = setup.lies
    slab["paper"] = trimesh.creation.box(bounds=[[x0, y0, setup.board], [x1, y1, setup.paper_top]])
    error = {**{n: off(w) for n, w in {**HEAD, **BEAM, **BED, **FRAME}.items()}, "paper": off("plate"), **{n: off("plate") for n in bed}}
    travel = SIZES["travel"]["error"]
    g_fixed, g_pen, g_head = group(empty), group(pen), group(head)
    others = {"beam": group(beam), "bed": group(slab), "our parts on the bed": group(bed), "frame": group(frame)}
    least = {}

    def look(label, where, with_pen=True, skip=(), theirs_too=False):
        """The tightest place of every part over these nozzle positions, for every way our parts may sit. The pen over the sheet is over the shelf under it too: that is left out."""
        for seat in SEATS:
            for x, y, z in where:
                place(g_fixed, empty, x, seat, z)
                place(g_pen, pen, x, seat, z)
                place(others["beam"], beam, 0, 0, z)
                place(others["bed"], slab, 0, -y, 0)
                place(others["our parts on the bed"], bed, 0, -y, 0)
                sides = [g_fixed] + ([g_pen] if with_pen else [])
                if theirs_too and seat == SEATS[0]:
                    place(g_head, head, x, 0, z)
                    sides.append(g_head)
                for mine in sides:
                    for what, other in others.items():
                        if what in skip or (mine is g_head and what != "our parts on the bed") or (what == "beam" and seat != -FACE):
                            continue
                        d, a, b = gap(mine, other)
                        spare = d - error.get(a, OURS) - error[b] - travel
                        if a == "pen" and b == "bed: board-front" and label in WRITES:
                            continue
                        key = (label, "the printer's " + a if mine is g_head else a, b)
                        if key not in least or spare < least[key][0]:
                            least[key] = (spare, d, seat, x, y, z)

    low, up, over = setup.tip_z(-0.5), setup.tip_z(1.6), setup.lift_z
    xs, ys = np.linspace(-48.2, 267, 12), np.linspace(0, 262.5, 8)
    edge = [(x, y) for x in np.linspace(x0 + 1.5, x1 - 1.5, 7) for y in np.linspace(y0 + 1.5, y1 - 1.5, 9)]
    page = [(x - setup.pen_dx, y - setup.pen_dy) for x, y in edge]
    page = [(x, float(np.clip(y, 0, 262.5))) for x, y in page]
    blocked = lambda x, y: any(b.x0 - 7 < x + setup.pen_dx < b.x1 + 7 and b.y0 - 7 < y + setup.pen_dy < b.y1 + 7 for b in setup.clamps)
    look("writing, over the whole sheet", [(x, y, low) for x, y in page], with_pen=False, theirs_too=True)
    look("writing, over the whole sheet", [(x, y, low + 0.6) for x, y in page if not blocked(x, y)], skip=("bed",))
    look("pen up between lines", [(x, y, up) for x, y in page if not blocked(x, y)])
    look("anywhere at all, lifted", [(x, y, over) for x in xs for y in ys], theirs_too=True)
    hx, hy = setup.home
    look("homing X and Y, the head lifted", [(x, y, z) for x in (-48.2, hx, 267) for y in (0, hy, 262.5) for z in (25.0, 40.0)], with_pen=False, theirs_too=True)
    look("homing Z, no pen in", [(hx, hy, z) for z in (-0.3, 5.0, 10.0)], with_pen=False, theirs_too=True)
    look("the wiper, far left", [(-48.2, y, z) for y in (0, 130, 262.5) for z in (over, 40.0, 70.0, 120.0)])
    look("the cutter, far right", [(x, y, z) for x in (255.0, 262.0, 267.0) for y in (0, 130, 262.5) for z in (over, 40.0, 70.0, 120.0)])
    look("changing pens", [(*setup.load, setup.load_z)])
    if len(sys.argv) > 2:
        p = read(gcode_of(sys.argv[2])).b
        p = p[np.isfinite(p).all(1)]
        keep = {(round(q[0] / 12), round(q[1] / 12), round(q[2] / 2)): q for q in p}
        look("a real page", [tuple(q) for q in keep.values() if q[2] > up - 0.1])
    print(f"\nEVERYWHERE, with the nozzle {', '.join(f'{-s:.1f}' for s in SEATS)} mm behind the plan. Left over: the air less what both may be off, and {travel} mm of travel.")
    for label in dict.fromkeys(k[0] for k in least):
        print(label)
        rows = sorted((v, k) for k, v in least.items() if k[0] == label)
        for i, ((spare, d, seat, x, y, z), (_, a, b)) in enumerate(rows):
            if i < 4 or spare < 2:
                print(f"  {'COULD HIT ' if spare < 0 else ''}{a} / {b}: {d:.1f} mm of air, {spare:+.1f} left over, at X {x:.0f} Y {y:.0f} Z {z:.1f}, seat {seat:.1f}")


if __name__ == "__main__":
    main()
