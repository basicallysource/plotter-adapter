"""Step 2 of the SolidCraft designs: from the STEP files and facts of step 1 to a design each, opened again and compared with the facts, body by body.

python designs.py FOLDER [NAME ...]                          with CadQuery
python solidcraft_designs.py FOLDER [OUT]                    with SolidCraft, in a Python of its own; OUT is solidcraft/ beside this file

It makes a design of every NAME.step in FOLDER. They are copies: change the Python of the parts, then run both steps."""
import json
import sys
from pathlib import Path

import solidcraft


def hexed(color):
    return "#" + "".join(f"{round(c * 255):02x}" for c in color)


def make(step, facts, design):
    with solidcraft.headless(allow_paths=[str(step.parent), str(design.parent)]) as d:
        d.cmd.doc.open(path=str(step))
        for body, f in facts.items():
            d.cmd.component.metadata.set(component=body, **f["about"])
            d.cmd.appearance.assign(bodies=[body], color=hexed(f["color"]))
        d.cmd.file.save_as(path=str(design), overwrite=True)


def compare(facts, design):
    """Opens the saved design in a session of its own. What is wrong, in words. CadQuery's volume of a pen adapter, with its one long curve, is up to 0.08 % small: a fine mesh agrees with SolidCraft."""
    with solidcraft.headless(allow_paths=[str(design.parent)]) as d:
        d.cmd.doc.open(path=str(design))
        there = {b["name"]: b for b in d.cmd.inspect.measure()["bodies"]}
    wrong, worst = [], 0.0
    if set(there) != set(facts):
        wrong.append(f"{design.stem}: other bodies: {sorted(set(there) ^ set(facts))}")
    for body in set(there) & set(facts):
        f, b = facts[body], there[body]
        far = max(abs(p - q) for end, corner in zip(("min", "max"), f["box"]) for p, q in zip(b["bbox"][end], corner))
        off = abs(b["volume_mm3"] / f["volume"] - 1)
        worst = max(worst, off)
        if off > 1e-3 or far > 0.02 or not b.get("closed", True):
            wrong.append(f"{design.stem}, {body}: volume {f['volume']:.3f} -> {b['volume_mm3']:.3f}, box off by {far:.3f} mm")
    print(f"{design.stem}: {len(there)} of {len(facts)} bodies, volumes within {worst:.1e}, {design.stat().st_size / 1e3:.0f} KB", flush=True)
    return wrong


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    folder, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2] if len(sys.argv) > 2 else Path(__file__).resolve().parents[1] / "exports" / "solidcraft").resolve()
    out.mkdir(parents=True, exist_ok=True)
    steps, wrong = sorted(folder.glob("*.step")), []
    for step in steps:
        facts, design = json.loads(step.with_name(f"{step.stem}.facts.json").read_text()), out / f"{step.stem}.json"
        make(step, facts, design)
        wrong += compare(facts, design)
    raise SystemExit("\n".join(wrong) or (None if steps else f"no STEP files in {folder}"))
