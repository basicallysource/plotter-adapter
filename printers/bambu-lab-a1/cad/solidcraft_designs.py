"""Make the SolidCraft designs in solidcraft/ from the parts: one for each part, one for the head with each back plate, one for the board.

uv run --no-project --python 3.11 --with cadquery --with solidcraft python solidcraft_designs.py [NAME ...]

Each is opened again and compared with the parts it came from, body by body. They are copies: change the Python, then run this."""
import sys
import tempfile
from pathlib import Path

import numpy as np
import solidcraft

import export
import together
import versions
from build import PARTS
from kit import CAD, P

BOOK = versions.load()["parts"]
FOLDER = CAD / "solidcraft"
HEAD = {f"head-{mount}": mount for mount in together.MOUNTS}


def contents(name):
    """(what the design is called, its parts)"""
    if name == "board":
        return "Board", together.bed(screws=True)
    if name in HEAD:
        return export.HEAD[HEAD[name]], together.head("medium", 12.0, HEAD[name], screws=True)
    return name, [(name, export.placed(name))]


def about(name):
    """What a part's properties say."""
    if name.startswith("m3-"):
        return {"part_number": f"M3 x {P['screws']['m3']['length'][0]:g}", "description": "Socket head screw", "bom_type": "purchased"}
    if name == "m5":
        return {"part_number": f"M5 x {P['screws']['m5']['length'][-1]:g}", "description": f"Socket head screw, {P['screws']['m5']['length'][0]:g} mm also fits", "bom_type": "purchased"}
    if name == "pen":
        return {"part_number": "pen", "description": "A plain 12 mm pen, to show where it sits", "bom_type": "reference"}
    for handle, part in BOOK.items():
        if any(name == file or name.rstrip("0123456789").rstrip("-") == file for file in versions.files(handle, part).values()):
            file = next(f for f in versions.files(handle, part).values() if name.startswith(f))
            return {"part_number": file, "revision": part["versions"][0]["version"], "description": part["for"]}
    raise KeyError(name)


def hexed(color):
    return "#" + "".join(f"{round(c * 255):02x}" for c in color)


def make(name):
    called, parts = contents(name)
    FOLDER.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch, solidcraft.headless(allow_paths=[scratch, str(FOLDER)]) as d:
        step = f"{scratch}/{name}.step"
        export.whole(called, parts).export(step, write_pcurves=False)
        d.cmd.doc.open(path=step)
        for part, _ in parts:
            d.cmd.component.metadata.set(component=export.called(part), **about(part))
            d.cmd.appearance.assign(bodies=[export.called(part)], color=hexed(export.look(part)))
        d.cmd.file.save_as(path=str(FOLDER / f"{name}.json"), overwrite=True)


def compare(name):
    """Opens the saved design in a session of its own. What is wrong, in words."""
    parts, wrong = {export.called(n): s for n, s in contents(name)[1]}, []
    with solidcraft.headless(allow_paths=[str(FOLDER)]) as d:
        d.cmd.doc.open(path=str(FOLDER / f"{name}.json"))
        there = {b["name"]: b for b in d.cmd.inspect.measure()["bodies"]}
    if set(there) != set(parts):
        wrong.append(f"{name}: other bodies: {sorted(set(there) ^ set(parts))}")
    worst = 0.0
    for body in set(there) & set(parts):
        solid, b = parts[body].val(), there[body]
        box = solid.BoundingBox()
        far = np.abs(np.subtract([b["bbox"]["min"], b["bbox"]["max"]], [(box.xmin, box.ymin, box.zmin), (box.xmax, box.ymax, box.zmax)])).max()
        off = abs(b["volume_mm3"] / solid.Volume() - 1)
        worst = max(worst, off)
        if off > 1e-4 or far > 0.02 or not b.get("closed", True):
            wrong.append(f"{name}, {body}: volume {solid.Volume():.3f} -> {b['volume_mm3']:.3f}, box off by {far:.3f} mm")
    print(f"{name}: {len(there)} of {len(parts)} bodies, volumes within {worst:.1e}, {(FOLDER / f'{name}.json').stat().st_size / 1e3:.0f} KB")
    return wrong


if __name__ == "__main__":
    wrong = []
    for name in sys.argv[1:] or [*HEAD, "board", *PARTS]:
        make(name)
        wrong += compare(name)
    raise SystemExit("\n".join(wrong) or None)
