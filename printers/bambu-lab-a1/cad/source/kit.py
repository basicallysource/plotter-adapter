"""What every part file shares: the sizes, and how a part is measured and written out."""
import json
from pathlib import Path

import cadquery as cq

SOURCE = Path(__file__).resolve().parent
EXPORTS = SOURCE.parent / "exports"
P = json.loads((SOURCE.parents[1] / "params.json").read_text())


def box(x, y, z):
    """A box from three (from, to) pairs."""
    return cq.Workplane("XY").box(x[1] - x[0], y[1] - y[0], z[1] - z[0], centered=False).translate((x[0], y[0], z[0]))


def rod(d, a, b):
    """A round bar from point a to point b."""
    a, b = cq.Vector(*a), cq.Vector(*b)
    return cq.Workplane(obj=cq.Solid.makeCylinder(d / 2, (b - a).Length, a, b - a))


LOOSE = {"adapter": 2}     # parts printed with a piece that moves inside them: how many pieces they are


def settle(name, part):
    """One valid solid, or as many as the part is meant to have, resting on z = 0 and centered over the origin."""
    pieces = LOOSE.get(name.split("-")[0], 1)
    assert part.solids().size() == pieces, f"{name}: {part.solids().size()} pieces"
    assert part.val().isValid(), f"{name}: not a valid solid"
    b = part.val().BoundingBox()
    return part.translate((-(b.xmin + b.xmax) / 2, -(b.ymin + b.ymax) / 2, -b.zmin))


def write(name, part, folder=EXPORTS / "stl"):
    """The print file, lying as it prints."""
    part = settle(name, part)
    b = part.val().BoundingBox()
    out = Path(folder) / f"{name}.stl"
    out.parent.mkdir(parents=True, exist_ok=True)
    cq.exporters.export(part, str(out), tolerance=0.02, angularTolerance=0.15)
    print(f"{name}: {b.xlen:.1f} x {b.ylen:.1f} x {b.zlen:.1f}, {part.val().Volume() / 1000:.1f} cm3")
    return out
