"""Our printer against another model of a real A1, section by section: how far our outline is from theirs where parts of ours touch or pass.

python compare.py THEIRS [PICTURE.png]     needs trimesh, scipy, networkx, shapely; matplotlib for the picture. It reads stl/, so run build.py first; CadQuery and trimesh stay in separate Python processes, for two OpenCASCADE libraries in one can crash it.

THEIRS: a folder with toolhead, axis, heatbed, buildplate, frame, body and display as STL, Y up and Z to the front. It is not in this repository: it is someone else's.
Each line is one cut and a window in it. `ours` is the largest distance from our outline to theirs, `theirs` the other way round: large only there when we left something out.
"""
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

STL = Path(__file__).resolve().parent / "stl"
NOZZLE = np.array([-2.23, 157.73, 8.2])     # its tip in their model
PLATE, BED_X, BED_Y = 83.8, 128.0, 129.5    # top of the steel plate, and the printer's X and Y of their zero
FRAMES = {"toolhead": "head", "axis": "beam", "heatbed": "bed", "buildplate": "bed", "frame": "frame", "body": "frame", "display": "frame"}

# what, our parts, theirs, cut across which axis at which place, window (from, to) on the two other axes
CUTS = [
    ("front face, cover off", ["head"], "toolhead", "z", 85, (-27, 27), (-8.6, -8.4)),
    ("left side", ["head"], "toolhead", "z", 85, (-27.6, -25.5), (-7, 21)),
    ("right side", ["head"], "toolhead", "z", 98.5, (22, 27.6), (-8, 16)),
    ("fan on the left side", ["head"], "toolhead", "z", 40, (-28.5, -26.55), (-6.5, 18.5)),
    ("window, front edge, left", ["head"], "toolhead", "z", 80, (-27, -21.5), (14, 21)),
    ("window, front edge, right", ["head"], "toolhead", "z", 80, (24, 27), (14, 21)),
    ("window, back edge", ["head"], "toolhead", "z", 80, (-27, -20), (48, 56)),
    ("window, inside of its side", ["head"], "toolhead", "y", 35, (-27, 27), (60, 102)),
    ("window, seen from the side", ["head"], "toolhead", "x", -15, (15, 54), (69, 104)),
    ("back of the head over the beam", ["head"], "toolhead", "x", -22, (22, 60), (52, 66)),
    ("top edge and pockets for tabs", ["head"], "toolhead", "x", -13.65, (-9, 12), (96, 103)),
    ("cutter's lever", ["lever"], "toolhead", "y", 0, (26, 36), (50, 96)),
    ("knob", ["knob"], "toolhead", "x", 6, (-14.6, -14.4), (53, 80)),
    ("hotend and its sock", ["hotend"], "toolhead", "z", 15, (-13, 13), (-10, -8.2)),
    ("ducts from above", ["ducts"], "toolhead", "z", 8, (9, 30), (-20, 74)),
    ("ducts from the side", ["ducts"], "toolhead", "x", -20, (-20, 74), (3, 24.2)),
    ("cover, front view", ["cover"], "toolhead", "y", -10, (-28, 28), (99.1, 102)),
    ("cover, dome", ["cover"], "toolhead", "x", 6, (-22, -12.6), (45, 90)),
    ("rail's front", ["beam"], "axis", "x", 130, (26, 34), (33, 48)),
    ("beam", ["beam"], "axis", "x", 130, (33.8, 56), (26, 28.5)),
    ("post that presses the lever", ["right-end"], "axis", "z", 88, (295, 341), (-7, 19)),
    ("motor's housing", ["right-end"], "axis", "z", 60, (300, 370), (5, 112)),
    ("wiper's arm and box", ["left-end"], "axis", "z", -5, (-95, -35), (-21, 44)),
    ("steel plate from above", ["plate"], "buildplate", "z", -0.4, (-5, 262), (-12, 270)),
    ("steel plate's tab", ["plate"], "buildplate", "z", -0.4, (88, 168), (257, 268)),
    ("openings in the plate's lip", ["plate"], "buildplate", "z", -0.4, (221, 250), (-8, 0.5)),
    ("bed's front left corner", ["bed", "plate"], "bed and plate", "x", 10, (-12, 30), (-15, 1)),
    ("bed's front right corner", ["bed", "plate"], "bed and plate", "x", 246, (-12, 30), (-15, 1)),
    ("bed's back left corner", ["bed", "plate"], "bed and plate", "x", 10, (228, 262), (-15, 1)),
    ("bed's left edge", ["bed", "plate"], "bed and plate", "y", 12, (-3, 30), (-15, 1)),
    ("bed from above", ["bed"], "heatbed", "z", -10, (-5, 262), (-5, 262)),
    ("bed's edge from the side", ["bed"], "heatbed", "x", 128, (-3, 258.5), (-15, -1.5)),
    ("bed's stoppers", ["bed"], "heatbed", "z", 0.3, (89, 167), (258.5, 269)),
    ("shelves behind the bed", ["bed"], "heatbed", "z", -2, (15, 240), (268.5, 272)),
    ("uprights", ["uprights"], "frame", "z", 60, (-62, -57.8), (72, 117)),
    ("base from above", ["base"], "body", "z", -40, (-26, 279), (-199, 60)),
    ("base's top and channel", ["base"], "body", "y", 0, (-26, 279.5), (-60, -26)),
    ("screen", ["screen"], "display", "x", 340, (-161, -99), (-21, 34)),
]


def theirs(folder, name):
    m = trimesh.load(Path(folder) / f"{name}.stl", force="mesh")
    x, y, z = m.vertices.T
    if FRAMES[name] == "head":
        m.vertices = np.stack([x - NOZZLE[0], NOZZLE[2] - z, y - NOZZLE[1]], 1)
    else:
        m.vertices = np.stack([x + BED_X, (BED_Y if FRAMES[name] == "bed" else NOZZLE[2]) - z, y - (NOZZLE[1] if FRAMES[name] == "beam" else PLATE)], 1)
    return m


def outline(mesh, axis, at):
    """The cut as short pieces, and points every 0.05 mm along them."""
    k = "xyz".index(axis)
    normal, origin = np.eye(3)[k], np.eye(3)[k] * at
    s = mesh.section(plane_normal=normal, plane_origin=origin)
    keep = [i for i in range(3) if i != k]
    lines = [] if s is None else [np.asarray(e)[:, keep] for e in s.discrete]
    dots = [a + (b - a) * t for e in lines for a, b in zip(e, e[1:]) for t in [np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 0.05)))[:, None]]]
    return lines, np.concatenate(dots) if dots else np.zeros((0, 2))


def within(p, a, b, grow=0.0):
    return p[(p[:, 0] > a[0] - grow) & (p[:, 0] < a[1] + grow) & (p[:, 1] > b[0] - grow) & (p[:, 1] < b[1] + grow)]


def far(p, q):
    """(largest distance from p to q, where)"""
    if not len(p) or not len(q):
        return float("nan"), (float("nan"),) * 2
    d, _ = cKDTree(q).query(p)
    return d.max(), p[d.argmax()]


def compare(folder):
    ours, other, rows = {f.stem: trimesh.load(f, force="mesh") for f in STL.glob("*.stl")}, {n: theirs(folder, n) for n in FRAMES}, []
    other["bed and plate"] = trimesh.util.concatenate([other["heatbed"], other["buildplate"]])
    for what, parts, name, axis, at, a, b in CUTS:
        mine, his = outline(trimesh.util.concatenate([ours[n] for n in parts]), axis, at), outline(other[name], axis, at)
        there, back = far(within(mine[1], a, b), his[1]), far(within(his[1], a, b), mine[1])
        rows.append((what, axis, at, there, back, mine[0], his[0], a, b))
    return rows


def picture(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(-(-len(rows) // 6), 6, figsize=(27, 4.6 * -(-len(rows) // 6)))
    for ax in axes.ravel()[len(rows):]:
        ax.axis("off")
    for ax, (what, axis, at, there, back, mine, his, a, b) in zip(axes.ravel(), rows):
        for e in his:
            ax.plot(e[:, 0], e[:, 1], color="0.6", lw=2.5)
        for e in mine:
            ax.plot(e[:, 0], e[:, 1], color="tab:red", lw=1)
        pad = 0.08 * max(a[1] - a[0], b[1] - b[0])
        ax.set(xlim=(a[0] - pad, a[1] + pad), ylim=(b[0] - pad, b[1] + pad), aspect="equal", title=f"{what} ({axis} {at:g}): {there[0]:.2f}, {back[0]:.2f}")
        ax.tick_params(labelsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=70)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    rows = compare(sys.argv[1])
    print(f"{'':32} cut        ours   at               theirs at")
    for what, axis, at, (d, p), (e, q), *_ in rows:
        print(f"{what:32} {axis} {at:7g} {d:6.2f} ({p[0]:6.1f}, {p[1]:6.1f}) {e:6.2f} ({q[0]:6.1f}, {q[1]:6.1f})")
    if len(sys.argv) > 2:
        picture(rows, sys.argv[2])
