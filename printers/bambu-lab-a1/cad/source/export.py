"""Write STEP and STL of every part where it works, and one STEP each of the head's and the board's parts together, screws and all.

python export.py FOLDER [clip-on|flat]      head/ (seen from the nozzle's tip), bed/ (bed coordinates), head-together.step, bed-together.step; simulation/source/clearance.py reads the flat one
python export.py step [PART ...]            exports/step/: these parts, and the head and the board put together"""
import re
import sys
from pathlib import Path

import cadquery as cq

import adapter
import board
import clip_on_plate
import gauge
import together
from build import PARTS
from kit import EXPORTS, P
from versions import title

ORANGE, TEAL, PURPLE, BLUE, GRAY, DARK = (0.98, 0.69, 0.16), (0.18, 0.65, 0.59), (0.46, 0.35, 0.82), (0.2, 0.36, 0.85), (0.76, 0.78, 0.81), (0.16, 0.16, 0.2)
LOOK = {"m3": BLUE, "m5": BLUE, "pen": DARK, "board-middle": TEAL, "clip-on-plate": TEAL, "adapter": TEAL, "latch": PURPLE, "shoe": PURPLE, "gauge": PURPLE, "plate": GRAY}
HEAD = {"clip-on": "Holder on the clip-on back plate", "flat": "Holder on the flat back plate"}
# where a part sits, for those that build.py draws lying or at the origin
SITS = {"board-middle": board.middle_in_place, "latch": lambda: clip_on_plate.latch(P["clip_on_plate"]["latch"]["at_x"][0]), "shoe": lambda: together.shoe_at(12.0)[0], "clip": lambda: board.clip(P["board"]["clip"]["at_x"][0])}


def look(name):
    return next((color for start, color in LOOK.items() if name.startswith(start)), ORANGE)


def called(name):
    """A part's name in the whole: "Front clip 2", "M3 screw, front 1"."""
    if name.startswith("m3-"):
        return "M3 screw, " + name[3:].replace("-", " ")
    if name in ("m5", "pen"):
        return {"m5": "M5 screw", "pen": "Pen"}[name]
    handle, number = re.fullmatch(r"(.+?)(-\d)?", name).groups()
    return title(handle) + (number or "").replace("-", " ")


def placed(name):
    """A part where it sits with the clip-on plate: head or bed coordinates."""
    return SITS.get(name, PARTS[name][0])()


def whole(name, parts):
    out = cq.Assembly(name=name)
    for part, shape in parts:
        out.add(shape, name=called(part), color=cq.Color(*look(part)))
    return out


def head(mount):
    return whole(HEAD[mount], together.head("medium", 12.0, mount, screws=True))


def bed():
    return whole("Board", together.bed(screws=True))


def save(out, name, shape):
    cq.exporters.export(shape, str(out / f"{name}.step"))
    cq.exporters.export(shape, str(out / f"{name}.stl"), tolerance=0.03, angularTolerance=0.2)


def export(folder, mount="clip-on"):
    out = Path(folder)
    for where, parts, all_of_it in (("head", together.head("medium", 12.0, mount), head(mount)), ("bed", together.bed(), bed())):
        (out / where).mkdir(parents=True, exist_ok=True)
        for name, shape in parts:
            save(out / where, name, shape)
        all_of_it.export(str(out / f"{where}-together.step"))
    back = -together.forward(mount)
    for size in ("thin", "thick"):
        save(out / "head", f"adapter-{size}", adapter.adapter(size).translate((0, back, 0)))
    save(out / "head", "gauge", gauge.gauge().translate((0, back, 0)))


# the STEP files of several parts put together
WHOLES = {**{f"head-{mount}": lambda mount=mount: head(mount) for mount in together.MOUNTS}, "board": bed}


def step(names):
    """The STEP files in exports/step/: these parts, each where it sits, and the wholes."""
    for name in names:
        cq.exporters.export(placed(name), str(EXPORTS / "step" / f"{name}.step"))
    for name, whole in WHOLES.items():
        whole().export(str(EXPORTS / "step" / f"{name}.step"))


if __name__ == "__main__":
    step(sys.argv[2:]) if sys.argv[1] == "step" else export(*sys.argv[1:3])
