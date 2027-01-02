"""The parts' versions, kept in parts.json. A part, a version and a variant together name exactly one shape.

python versions.py check                          fails if a shape changed without a new version, or a print file, a SolidCraft design a STEP file or the list in exports/README.md is old
python versions.py bump PART major|minor|patch "what changed"
python versions.py table                          the pictures and downloads of exports/README.md

major: does not fit with the old one. minor: fits, but differs in a way you would want to know. patch: nobody would notice.
"""
import hashlib
import json
import math
import struct
import sys
import tempfile
from datetime import date
from pathlib import Path

import cadquery as cq
import numpy as np

from build import PARTS, printed
from kit import EXPORTS, P, SOURCE, settle, write

BOOK = SOURCE / "parts.json"
STEPS = ("major", "minor", "patch")
CLOSE = {"volume_mm3": 0.02, "area_mm2": 0.02, "box_mm": 0.005, "center_mm": 0.0005, "spread_mm": 0.00005}     # what may differ between two computers


def load():
    return json.loads(BOOK.read_text())


def files(handle, part):
    """{variant: the name of its print file}; a part without variants has one, called ""."""
    return {v: f"{handle}-{v}" for v in part["variants"]} if "variants" in part else {"": handle}


def shape(solid):
    """The numbers that pin a shape, taken as it lies to print. spread: how far its volume lies from its center along each axis, which also moves when two features change places evenly."""
    s, r = solid.val(), lambda v: [round(x, 5) for x in v]
    b, inertia, volume = s.BoundingBox(), cq.Shape.matrixOfInertia(s), s.Volume()
    return {"volume_mm3": round(volume, 4), "area_mm2": round(s.Area(), 4), "box_mm": r((b.xlen, b.ylen, b.zlen)), "center_mm": r(cq.Shape.centerOfMass(s).toTuple()),
            "spread_mm": r(math.sqrt(inertia[i][i] / volume) for i in range(3))}


def pin(numbers):
    """The hash of a shape's numbers: its short name."""
    return hashlib.sha256(json.dumps({k: numbers[k] for k in CLOSE}, separators=(",", ":")).encode()).hexdigest()[:12]


def differs(a, b):
    """The numbers in which two shapes differ."""
    far = lambda k: float(np.abs(np.subtract(a[k], b[k])).max())
    return [f"{k} {a[k]} -> {b[k]}" for k, near in CLOSE.items() if far(k) > max(near, 1e-7 * float(np.max(np.abs(a[k]))))]


def mesh(path):
    """Volume, area and box of a print file."""
    raw = path.read_bytes()
    n = struct.unpack("<I", raw[80:84])[0]
    t = np.frombuffer(raw, np.dtype([("normal", "<3f4"), ("v", "<9f4"), ("rest", "<u2")]), n, 84)["v"].reshape(-1, 3, 3).astype(float)
    across, ends = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), t.reshape(-1, 3)
    return np.array([(t[:, 0] * np.cross(t[:, 1], t[:, 2])).sum() / 6, np.linalg.norm(across, axis=1).sum() / 2, *(ends.max(0) - ends.min(0))])


def check():
    """What is wrong, in words."""
    book, wrong = load()["parts"], []
    made = {name for h, p in book.items() for name in files(h, p).values()}
    if made != set(PARTS):
        wrong.append(f"parts.json and build.py name different parts: {sorted(made ^ set(PARTS))}")
    for handle, part in book.items():
        if part.get("variants", {}) != {v: {"pen_mm": d} for v, d in P["adapter"]["sizes"].items()} and "variants" in part:
            wrong.append(f"{handle}: its variants are not the sizes in params.json")
        now, seen = part["versions"][0], {}
        for old in part["versions"]:
            for variant, numbers in old["shapes"].items():
                if numbers["hash"] != pin(numbers):
                    wrong.append(f"{handle} {old['version']} {variant}: its numbers were edited by hand")
                if seen.setdefault(numbers["hash"], (old["version"], variant)) != (old["version"], variant):
                    wrong.append(f"{handle}: {old['version']} and {seen[numbers['hash']][0]} are the same shape")
        for variant, name in files(handle, part).items():
            solid = settle(name, printed(name))
            changed = differs(now["shapes"][variant], shape(solid))
            if changed:
                wrong.append(f"{name}: changed since {now['version']}, needs a new version: {'; '.join(changed)}")
            file = EXPORTS / "stl" / f"{name}.stl"
            with tempfile.TemporaryDirectory() as scratch:
                cq.exporters.export(solid, f"{scratch}/part.stl", tolerance=0.02, angularTolerance=0.15)
                fresh = mesh(Path(scratch) / "part.stl")
            if not file.exists() or not np.allclose(mesh(file), fresh, rtol=1e-4, atol=0.005):
                wrong.append(f"stl/{name}.stl is not this part: python build.py {name}")
            step = EXPORTS / "step" / f"{name}.step"
            held = cq.importers.importStep(str(step)).val() if step.exists() else None
            if not held or not np.allclose([held.Volume(), held.Area()], [now["shapes"][variant][k] for k in ("volume_mm3", "area_mm2")], rtol=1e-4):
                wrong.append(f"step/{name}.step is not this part: python export.py step {name}")
    now = {name: part["versions"][0]["version"] for handle, part in book.items() for name in files(handle, part).values()}
    for design in sorted((EXPORTS / "solidcraft").glob("*.json")):
        for held in (c.get("metadata", {}) for c in json.loads(design.read_text())["components"]):
            if "revision" in held and now.get(held["part_number"]) != held["revision"]:
                wrong.append(f"solidcraft/{design.name} holds {held['part_number']} {held['revision']}: python designs.py FOLDER {design.stem}, then python solidcraft_designs.py FOLDER")
    readme = EXPORTS / "README.md"
    if readme.exists() and table() not in readme.read_text():
        wrong.append("the parts in exports/README.md are old: python versions.py table")
    return wrong


def steps(names):
    from export import step  # export.py reads the parts' names from here
    step(names)


def bump(handle, step, message, day=None):
    book = load()
    part = book["parts"][handle]
    old, names = (part["versions"] or [{"version": "0.0.0", "shapes": {}}])[0], files(handle, part)
    shapes = {v: shape(settle(n, printed(n))) for v, n in names.items()}
    if set(shapes) == set(old["shapes"]) and not any(differs(old["shapes"][v], s) for v, s in shapes.items()):
        raise SystemExit(f"{handle} is still the shape of {old['version']}: nothing to name")
    n, i = [int(x) for x in old["version"].split(".")], STEPS.index(step)
    version = ".".join(str(x) for x in n[:i] + [n[i] + 1] + [0] * (2 - i))
    part["versions"].insert(0, {"version": version, "date": day or date.today().isoformat(), "message": message, "shapes": {v: {"hash": pin(s), **s} for v, s in shapes.items()}})
    for name in names.values():
        write(name, printed(name))
        steps([name])
    BOOK.write_text(json.dumps(book, indent=1) + "\n")
    print(f"{handle} {old['version']} -> {version}. Put it in ../VERSIONS.md and the new list in exports/README.md, and run designs.py and solidcraft_designs.py.")


def amount(part):
    return f"{part['needed']}" + (f" for each {part['per']}" if "per" in part else "") + (f", {part['choice']}" if "choice" in part else "")


def title(name):
    """What a person would call the part in this print file: "Pen adapter, thin"."""
    for handle, part in load()["parts"].items():
        for variant, file in files(handle, part).items():
            if file == name:
                return part["name"] + (f", {variant}" if variant else "")
    raise KeyError(name)


# GitHub shows a STEP file as text instead of saving it; this copy of the repository hands it over as a file
STEPS_AT = "https://cdn.jsdelivr.net/gh/basicallysource/plotter-adapter@{tag}/printers/bambu-lab-a1/cad/exports/step"
PLACES = {"head": "On the print head", "pen": "On the pen", "bed": "On the bed", "other": "Other ways to build it"}


def table():
    """Every print file with its picture and its download, three in a row: the set first, then what may take the place of some of it."""
    book, out = load(), []
    steps_at = STEPS_AT.format(tag=book["release"]["tag"])
    for place, heading in PLACES.items():
        cells = []
        for handle, part in book["parts"].items():
            for variant, file in files(handle, part).items():
                if ("other" if "choice" in part else part["where"]) == place:
                    note = part["for"] if not variant else "For pens {:g} to {:g} mm thick.".format(*part["variants"][variant]["pen_mm"])
                    cells.append(f'<td align="center" valign="top" width="33%"><a href="stl/{file}.stl"><img src="{part["pictures"][variant]}" alt="{title(file)}"></a><br>'
                                 f'<b>{title(file)}</b><br>{note}<br>Print {amount(part)}<br><br><b>Download <a href="stl/{file}.stl?raw=true">STL</a> or <a href="{steps_at}/{file}.step">STEP</a></b></td>')
        rows = ["<tr>\n" + "\n".join(cells[i:i + 3]) + "\n</tr>" for i in range(0, len(cells), 3)]
        out += [f"### {heading}", "", "<table>", *rows, "</table>", ""]
    return "\n".join(out).strip()


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["check"]:
            wrong = check()
            raise SystemExit("\n".join(wrong) if wrong else print("every part is the shape its version says"))
        case ["bump", handle, step, message] if step in STEPS:
            bump(handle, step, message)
        case ["table"]:
            print(table())
        case _:
            raise SystemExit(__doc__)
