"""Write the printer's files: python build.py [FOLDER]

stl/NAME.stl     each part in the frame it moves with, for the clearance study and for pictures
a1.step          the whole printer, nozzle at X 128, Y 128, 100 mm over the plate
FOLDER           the same STEP with its facts, for the SolidCraft design a1.json, which is made in a Python of its own:

uv run --no-project --python 3.11 --with cadquery python build.py FOLDER
uv run --no-project --python 3.11 --with solidcraft python ../cad/solidcraft_designs.py FOLDER .
"""
import json
import shutil
import sys
from pathlib import Path

import cadquery as cq

import a1

AT = (128.0, 128.0, 100.0)


def stl():
    (a1.HERE / "stl").mkdir(exist_ok=True)
    for name, shape in a1.printer():
        assert shape.solids().size() == 1 and shape.val().isValid(), f"{name}: not one valid solid"
        file = a1.HERE / "stl" / f"{name}.stl"
        cq.exporters.export(shape, str(file), tolerance=0.05, angularTolerance=0.25)
        print(f"{file.name}: {file.stat().st_size / 1e3:.0f} KB")


def agree():
    """The sizes the back plate holds on to stand in ../params.json too; the letters are those of the sheet they are measured with."""
    held = json.loads((a1.HERE.parent / "params.json").read_text())["head"].get("front_body")
    if not held:
        return
    b, win, half = a1.H["body"], a1.H["box"]["window"], a1.H["body"]["half_width"]
    ours = {"A": 2 * half, "B": win["y"][0] - b["front_y"], "C": b["top_z"] - win["z"][0], "D": a1.H["fan"]["out"], "E": b["inside"]["y"][1] - b["front_y"],
            "F": max(x for x, _ in a1.H["lever"]["xz"]) - half, "H": a1.B["right_end"]["post"]["x"] - a1.S["travel"]["x"][1] - half}
    flat = {k[0]: v for part in (held, *(v for v in held.values() if isinstance(v, dict))) for k, v in part.items() if k[1:2] == "_" and k[0].isupper()}
    wrong = [f"{k}: {ours[k]:g} here, {flat[k]:g} in params.json" for k in ours if k in flat and abs(ours[k] - flat[k]) > 0.05]
    if wrong:
        raise SystemExit("sizes.json and params.json disagree about the printer:\n" + "\n".join(wrong))


def step():
    """The STEP, and what a design made from it is held against."""
    whole, facts = cq.Assembly(name="Bambu Lab A1"), {}
    for name, shape in a1.printer(AT):
        _, moves_with, color = a1.PARTS[name]
        whole.add(shape, name=name, color=cq.Color(*color))
        solid, b = shape.val(), shape.val().BoundingBox()
        facts[name] = {"about": {"part_number": f"A1 {name}", "description": f"The printer, not one of our parts; moves with the {moves_with}", "bom_type": "reference"}, "color": color,
                       "volume": solid.Volume(), "box": [[b.xmin, b.ymin, b.zmin], [b.xmax, b.ymax, b.zmax]]}
    file = a1.HERE / "a1.step"
    whole.export(str(file), write_pcurves=False)
    print(f"{file.name}: {file.stat().st_size / 1e3:.0f} KB")
    return file, facts


if __name__ == "__main__":
    agree()
    stl()
    file, facts = step()
    if len(sys.argv) > 1:
        out = Path(sys.argv[1])
        out.mkdir(parents=True, exist_ok=True)
        shutil.copy(file, out)
        (out / "a1.facts.json").write_text(json.dumps(facts, indent=1))
