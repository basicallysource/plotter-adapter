"""The printer with our parts on it, in one STEP: python with_parts.py PARTS OUT.step [X Y Z] [cover]

PARTS: what ../cad/export.py writes; its head-together.step and bed-together.step are used.
X Y Z: where the nozzle stands; without them over the middle of the plate, 40 mm up. cover: with the head's own front cover, which the clip-on back plate replaces.

uv run --no-project --python 3.11 --with cadquery python with_parts.py PARTS OUT.step
"""
import sys
from pathlib import Path

import cadquery as cq

import a1


def together(parts, nozzle, cover):
    out = cq.Assembly(name="Bambu Lab A1 with the pen holder")
    for name, shape in a1.printer(nozzle, cover):
        out.add(shape, name=f"A1 {name}", color=cq.Color(*a1.PARTS[name][2]))
    for where in ("head", "bed"):
        out.add(cq.Assembly.importStep(str(Path(parts) / f"{where}-together.step")), name=f"our parts, {where}", loc=cq.Location(cq.Vector(*a1.offset(where, nozzle))))
    return out


if __name__ == "__main__":
    words = [w for w in sys.argv[1:] if w != "cover"]
    if len(words) not in (2, 5):
        sys.exit(__doc__)
    at = tuple(float(v) for v in words[2:]) or (128.0, 128.0, 40.0)
    together(words[0], at, "cover" in sys.argv).export(words[1])
    print(words[1])
