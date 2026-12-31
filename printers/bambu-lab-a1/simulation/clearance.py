"""Real shapes against each other, wherever the program takes them: holder, adapter, pen, head, beam, frame, screen, bed, board.

python clearance.py PARTS PRINTER page.gcode.3mf [thin|medium|thick]     (a page planned with --mount flat)

PARTS: what cad/export.py writes: head/ (seen from the nozzle's tip) and bed/ (on the plate).
PRINTER: a folder with a model of the A1 as STL (toolhead, frame, body, display, axis, buildplate, heatbed: Y up, Z to the front).
The model is not in this repository: it is someone else's, measured on a real A1 to 0.2 mm by its maker.
"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from machine import gcode_of, params

from a1pen import Pen
from a1pen.read import read

NOZZLE = np.array([-2.23, 157.73, 8.2])  # its tip in the printer's model
PLATE = 83.8                             # top of the steel plate in the model
BED_X, BED_Y = 128.0, 129.5              # printer X and Y of the model's zero, from the plate's edges


def shapes(ours, printer, setup, size):
    load = lambda p: trimesh.load(p, force="mesh")

    def model(name, moves_with):
        m = load(Path(printer) / f"{name}.stl")
        x, y, z = m.vertices.T
        if moves_with == "beam":
            m.vertices = np.stack([x + BED_X, NOZZLE[2] - z, y - NOZZLE[1]], 1)
        elif moves_with == "bed":
            m.vertices = np.stack([x + BED_X, BED_Y - z, y - PLATE], 1)
        else:
            m.vertices = np.stack([x + BED_X, NOZZLE[2] - z, y - PLATE], 1)
        return m

    x0, y0, x1, y1 = setup.lies
    ours = Path(ours)
    tool = load(Path(printer) / "toolhead.stl")
    x, y, z = tool.vertices.T
    tool.vertices = np.stack([x - NOZZLE[0], NOZZLE[2] - z, y - NOZZLE[1]], 1)
    head = {"holder": load(ours / "head/holder.stl"), "plate": load(ours / "head/plate.stl"), "head": tool}
    pen = {"adapter": load(ours / f"head/adapter-{size}.stl"), "clamp screw": load(ours / "head/m5.stl"), "pen": load(ours / "head/pen.stl")}
    paper = trimesh.creation.box(bounds=[[x0, y0, setup.board], [x1, y1, setup.paper_top]])
    bed = {"steel plate": model("buildplate", "bed"), "bed": model("heatbed", "bed"), "paper": paper, **{p.stem: load(p) for p in sorted((ours / "bed").glob("*.stl"))}}
    frame = {n: model(n, "frame") for n in ("frame", "body", "display")}
    return head, pen, bed, frame, {"beam": model("axis", "beam")}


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


def poses(path):
    """Where the nozzle goes, thinned out: every corner of its way and one spot in each 12 mm square, at each height."""
    run = read(gcode_of(path))
    p = run.b[np.isfinite(run.b).all(1)]
    keep = {}
    for q in p:
        keep.setdefault((round(q[0] / 12), round(q[1] / 12), round(q[2] / 2)), q)
    far = [p[i] for k in (0, 1) for i in (p[:, k].argmin(), p[:, k].argmax())]
    return np.array(list(keep.values()) + far)


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    ours, printer, page = sys.argv[1:4]
    size = sys.argv[4] if len(sys.argv) > 4 else "medium"
    setup = params(mount="flat").for_pen(Pen(barrel_mm=12.0))  # the plate and the pen in the shapes
    head, pen, bed, frame, beam = shapes(ours, printer, setup, size)
    our_side = {**{k: v for k, v in head.items() if k != "head"}, **pen}
    load = {k: v for k, v in bed.items() if k not in ("steel plate", "bed")}  # what we put on the bed; the bed itself runs in the frame
    g_head, g_pen, g_ours, g_bed, g_load, g_frame, g_beam = map(group, (head, pen, our_side, bed, load, frame, beam))

    def worst(label, where, with_pen=True, paper_ok=False):
        """The tightest place of each pair over these nozzle positions."""
        best = {}
        for x, y, z in where:
            place(g_head, head, x, 0, z)
            place(g_ours, our_side, x, 0, z)
            place(g_pen, pen, x, 0, z)
            place(g_bed, bed, 0, -y, 0)
            place(g_load, load, 0, -y, 0)
            place(g_beam, beam, 0, 0, z)
            pairs = [("head and bed", g_head, g_bed), ("head and board", g_head, g_load), ("head and frame", g_head, g_frame), ("board and frame", g_load, g_frame), ("board and beam", g_load, g_beam)]
            if with_pen:
                pairs += [("ours and beam", g_ours, g_beam), ("ours and frame", g_ours, g_frame), ("pen and bed", g_pen, g_bed)]
            for name, a, b in pairs:
                d = gap(a, b)
                if name not in best or d[0] < best[name][0]:
                    best[name] = (*d, x, y, z)
        for name, (d, a, b, x, y, z) in best.items():
            print(f"{label:28} {name:15} {d:6.1f} mm   {a} / {b}   at X {x:.0f} Y {y:.0f} Z {z:.1f}")

    way = poses(page)
    low = setup.tip_z(0.4)
    worst("the page, pen up", [p for p in way if p[2] > low])
    worst("the page, writing", [p for p in way if p[2] <= low])  # here pen and paper touch, as they should
    hx, hy = setup.home
    worst("homing, holder empty", [(hx, hy, 0.0), (hx, hy, 10.0), (128, 254, 0.0)], with_pen=False)
    worst("homing with a pen in", [(hx, hy, z) for z in (0.0, 5.0, 10.0, 15.0)])
    worst("parked by the printer", [(-48.2, y, z) for y in (0, 130, 262) for z in (20.0, 40.0, 70.0)])
    worst("the cutter", [(267, 128, z) for z in (20.0, 40.0)])
    worst("changing pens", [(*setup.load, setup.load_z)])
    worst("bed at both ends", [(128, y, setup.tip_z(1)) for y in (-0.5, 60, 130, 200, 262.5)])


if __name__ == "__main__":
    main()
