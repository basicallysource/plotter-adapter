"""What every part file shares: the sizes, and how a part is written out."""
import json
from pathlib import Path

import cadquery as cq

HOME = Path(__file__).resolve().parent.parent
P = json.loads((HOME / "params.json").read_text())


def box(x, y, z):
    """A box from three (from, to) pairs."""
    return cq.Workplane("XY").box(x[1] - x[0], y[1] - y[0], z[1] - z[0], centered=False).translate((x[0], y[0], z[0]))


def rod(d, a, b):
    """A round bar from point a to point b."""
    a, b = cq.Vector(*a), cq.Vector(*b)
    return cq.Workplane(obj=cq.Solid.makeCylinder(d / 2, (b - a).Length, a, b - a))


def write(name, part):
    """The print file, lying as it prints, resting on z = 0 and centered."""
    assert part.solids().size() == 1, f"{name}: {part.solids().size()} pieces"
    assert part.val().isValid(), f"{name}: not a valid solid"
    b = part.val().BoundingBox()
    part = part.translate((-(b.xmin + b.xmax) / 2, -(b.ymin + b.ymax) / 2, -b.zmin))
    out = HOME / "print" / f"{name}.stl"
    out.parent.mkdir(exist_ok=True)
    cq.exporters.export(part, str(out), tolerance=0.02, angularTolerance=0.15)
    print(f"{name}: {b.xlen:.1f} x {b.ylen:.1f} x {b.zlen:.1f}, {part.val().Volume() / 1000:.1f} cm3")
    return out
