"""Step 1 of the SolidCraft designs: what goes in them, as STEP files with their facts beside them.

python designs.py FOLDER [NAME ...]      FOLDER/NAME.step and FOLDER/NAME.facts.json: one for each part, one for the head with each back plate, one for the board

Step 2 is solidcraft_designs.py, in a Python of its own. CadQuery and SolidCraft never go into one Python process: each may bring its own OpenCASCADE, and two of them crash it."""
import json
import sys
from pathlib import Path

import adapter
import export
import together
import versions
from build import PARTS
from kit import LOOSE

BOOK = versions.load()["parts"]
HEAD = {f"head-{mount}": mount for mount in together.MOUNTS}


def contents(name):
    """(what the design is called, its parts)"""
    if name == "board":
        return "Board", together.bed(screws=True)
    if name in HEAD:
        return export.HEAD[HEAD[name]], together.head("medium", 12.0, HEAD[name], screws=True)
    return name, [(name, export.placed(name))] if name.split("-")[0] not in LOOSE else list(zip((name, "jaw"), adapter.apart(export.placed(name))))


def about(name):
    """What a part's properties say."""
    if name.startswith("m3-") or name == "clamp-screw":
        return {"part_number": f"M3 x {together.M3['length'][0]:g}", "description": "Socket head screw", "bom_type": "purchased"}
    if name == "jaw":
        return {"part_number": "clamp", "description": "Prints inside the pen adapter and comes free with the first turn of its screw", "bom_type": "reference"}
    if name == "pen":
        return {"part_number": "pen", "description": "A plain 12 mm pen, to show where it sits", "bom_type": "reference"}
    words = name.split("-")
    for n in range(len(words), 0, -1):     # "bed-jaw-back-left" is a bed-jaw
        file = "-".join(words[:n])
        for handle, part in BOOK.items():
            if file in versions.files(handle, part).values():
                return {"part_number": file, "revision": part["versions"][0]["version"], "description": part["for"]}
    raise KeyError(name)


def facts(shape):
    """What the finished design is held against."""
    solid = shape.val()
    b = solid.BoundingBox()
    return {"volume": solid.Volume(), "box": [[b.xmin, b.ymin, b.zmin], [b.xmax, b.ymax, b.zmax]]}


def write(folder, name):
    title, parts = contents(name)
    export.whole(title, parts).export(str(folder / f"{name}.step"), write_pcurves=False)
    (folder / f"{name}.facts.json").write_text(json.dumps({export.called(n): {"about": about(n), "color": export.look(n), **facts(s)} for n, s in parts}, indent=1))
    print(f"{name}: {len(parts)} parts")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[2:] or [*HEAD, "board", *PARTS]:
        write(folder, name)
