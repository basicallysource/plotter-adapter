"""Write STEP and STL of every part where it works, and one STEP each of the head's and the board's parts together, screws and all.

python export.py FOLDER [clip-on|flat] [thin|medium|thick]      head/ (seen from the nozzle's tip), with the thickest pen of that size, bed/ (bed coordinates), head-together.step, bed-together.step; simulation/source/clearance.py reads them
python export.py step [PART ...]                                exports/step/: these parts, and the head and the board put together"""
import re
import sys
from pathlib import Path

import cadquery as cq

import board
import together
from build import PARTS
from kit import EXPORTS, P
from versions import title

ORANGE, TEAL, PURPLE, BLUE, GRAY, DARK, RED, BRASS = (0.98, 0.69, 0.16), (0.18, 0.65, 0.59), (0.46, 0.35, 0.82), (0.2, 0.36, 0.85), (0.76, 0.78, 0.81), (0.16, 0.16, 0.2), (1.0, 0.38, 0.28), (0.84, 0.67, 0.27)
LOOK = {"m3": BLUE, "clamp-screw": BLUE, "pen": DARK, "jaw": RED, "insert": BRASS, "magnet": DARK, "board-front": TEAL, "bed-jaw": PURPLE, "clip-on-plate": TEAL, "adapter": PURPLE, "gauge": PURPLE, "cover": GRAY, "plate": GRAY}
HEAD = {"clip-on": "Holder on the clip-on back plate", "flat": "Holder on the flat back plate"}


def look(name):
    return next((color for start, color in LOOK.items() if name.startswith(start)), ORANGE)


def called(name):
    """A part's name in the whole: "Jaw under the bed back left", "M3 screw, front 1"."""
    if name.startswith("m3-"):
        return "M3 screw, " + name[3:].replace("-", " ")
    plain = {"clamp-screw": "M3 screw, clamp", "pen": "Pen", "jaw": "Clamp inside the adapter", "insert": "Heat insert"}
    if name in plain or name.startswith("magnet-"):
        return plain.get(name, "Magnet " + name[7:])
    words = name.split("-")
    for n in range(len(words), 0, -1):     # "bed-jaw-back-left" is a bed-jaw
        try:
            return " ".join([title("-".join(words[:n])), *words[n:]])
        except KeyError:
            continue
    raise KeyError(name)


def placed(name):
    """A part where it sits with the clip-on plate: head or bed coordinates."""
    return PARTS[name][0]()


def whole(name, parts):
    out = cq.Assembly(name=name)
    for part, shape in parts:
        out.add(shape, name=called(part), color=cq.Color(*look(part)))
    return out


def head(mount, size="medium", d=12.0):
    return whole(HEAD[mount], together.head(size, d, mount, screws=True))


def bed():
    return whole("Board", together.bed(screws=True))


def save(out, name, shape):
    cq.exporters.export(shape, str(out / f"{name}.step"))
    cq.exporters.export(shape, str(out / f"{name}.stl"), tolerance=0.03, angularTolerance=0.2)


def export(folder, mount="clip-on", size="medium"):
    out, d = Path(folder), P["adapter"]["sizes"][size][1]
    for where, parts, all_of_it in (("head", together.head(size, d, mount, screws=True), head(mount, size, d)), ("bed", together.bed(screws=True), bed())):
        (out / where).mkdir(parents=True, exist_ok=True)
        for name, shape in parts:
            save(out / where, name, shape)
        all_of_it.export(str(out / f"{where}-together.step"))


# the STEP files of several parts put together
WHOLES = {**{f"head-{mount}": lambda mount=mount: head(mount) for mount in together.MOUNTS}, "board": bed}


def step(names):
    """The STEP files in exports/step/: these parts, each where it sits, and the wholes."""
    for name in names:
        cq.exporters.export(placed(name), str(EXPORTS / "step" / f"{name}.step"))
    for name, whole in WHOLES.items():
        whole().export(str(EXPORTS / "step" / f"{name}.step"))


if __name__ == "__main__":
    step(sys.argv[2:]) if sys.argv[1] == "step" else export(*sys.argv[1:4])
