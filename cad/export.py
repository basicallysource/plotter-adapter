"""Write STEP and STL of every part where it works, and one STEP each of the head's and the bed's parts together: python export.py FOLDER."""
import sys
from pathlib import Path

import cadquery as cq

import adapter
import gauge
import together

WHITE = (0.95, 0.94, 0.9)
LOOK = {"m5": (0.2, 0.2, 0.2), "pen": (0.1, 0.2, 0.6), "board-middle": (0.6, 0.6, 0.62)}


def save(out, name, shape):
    cq.exporters.export(shape, str(out / f"{name}.step"))
    cq.exporters.export(shape, str(out / f"{name}.stl"), tolerance=0.03, angularTolerance=0.2)


def export(folder):
    out = Path(folder)
    for where, parts in (("head", together.head("medium", 12.0)), ("bed", together.bed())):
        (out / where).mkdir(parents=True, exist_ok=True)
        whole = cq.Assembly(name=where)
        for name, shape in parts:
            whole.add(shape, name=name, color=cq.Color(*LOOK.get(name, WHITE)))
            save(out / where, name, shape)
        whole.export(str(out / f"{where}-together.step"))
    for size in ("thin", "thick"):
        save(out / "head", f"adapter-{size}", adapter.adapter(size))
    save(out / "head", "gauge", gauge.gauge())


if __name__ == "__main__":
    export(sys.argv[1])
