"""Make the zip of a release: python release.py FOLDER. It holds the print files with their versions in their names, STEP files, the SolidCraft designs and a page on what to print.

It stops if a check fails. The zip goes on the GitHub release of its tag, never into the repository."""
import sys
import tempfile
import zipfile
from pathlib import Path

import cadquery as cq

import check
import export
import together
import versions
from kit import CAD, P

REPO = "https://github.com/basicallysource/plotter-adapter"


def settings(parts):
    """How to print, in lines: parts that print alike together."""
    alike = {}
    for part in parts.values():
        how = part["print"]
        words = f"{how['walls']} walls, {how['infill_percent']} % infill" + (f", {how['brim_mm']} mm brim" if "brim_mm" in how else "")
        alike.setdefault(words, []).append(part["name"])
    most = max(alike, key=lambda words: len(alike[words]))
    return [f"PLA, 0.2 mm layers, 0.4 mm nozzle, no supports, {most}.", *(f"{', '.join(names)}: {words}." for words, names in alike.items() if words != most)]


def readme(book):
    parts, tag = book["parts"], book["release"]["tag"]
    lines = [f"Plotter Adapter for the Bambu Lab A1, {tag}, {book['release']['date']}", REPO, "",
             "stl/         print files, lying the way they print. The number after the v is the part's version.",
             "step/        every part where it sits, the head with each back plate (head-...), and the whole board.",
             "solidcraft/  the same as SolidCraft designs, made with SolidCraft 0.67.1.", "", "PRINT", ""]
    for handle, part in parts.items():
        if part.get("mount") == "flat" or "choice" in part:
            continue
        count, names = versions.amount(part), versions.files(handle, part)
        for variant, name in names.items():
            pens = "pens {:g} to {:g} mm thick".format(*part["variants"][variant]["pen_mm"]) if variant else count
            lines.append(f"  {name + '-v' + part['versions'][0]['version'] + '.stl':28} {versions.title(name) + ':':24} {pens}")
    m3, flat = P["screws"]["m3"]["length"][0], parts["plate"]["versions"][0]["version"]
    bed, head, front = len(together.bed_seats()), len(together.head_seats()), len(together.cover_seats())
    lines += ["", "One adapter for each pen, in the size that fits it.",
              *settings(parts), "", "SCREWS", "",
              f"  {bed + head + front} socket heads M3 x {m3:g}: {bed} in the board, {head} behind the holder, {front} in its cover; and 1 for each pen adapter.",
              "  All of them cut their own thread in the print.", "", "OTHER WAYS TO BUILD IT", "",
              "Everything above is one set, and it needs only screws. Instead of some of its parts:", "",
              "  adapter-insert-...: the adapter's screw runs in a brass heat insert, M3 x 5.7.",
              f"  holder-magnet, adapter-magnet-..., gauge-magnet: magnets in place of the click, {len(P['dock']['magnets']['at'])} round ones of {P['dock']['magnets']['d']:g} x {P['dock']['magnets']['thick']:g} mm in each. They fit only each other.",
              f"  plate-v{flat}.stl: a flat back plate that tapes onto the printer's own front cover, in place of the clip-on one.", "",
              f"How it goes together: {REPO}/blob/main/printers/bambu-lab-a1/assembly/README.md", ""]
    return "\n".join(lines)


def release(folder):
    wrong = versions.check() + check.main()
    if wrong:
        raise SystemExit("\n".join(["not released:", *wrong]))
    book = versions.load()
    out = Path(folder) / f"plotter-adapter-{book['release']['tag']}.zip"
    designs = sorted((CAD / "solidcraft").glob("*.json"))
    with tempfile.TemporaryDirectory() as scratch, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("README.txt", readme(book))
        for handle, part in book["parts"].items():
            for name in versions.files(handle, part).values():
                named = f"{name}-v{part['versions'][0]['version']}"
                z.write(CAD / "stl" / f"{name}.stl", f"stl/{named}.stl")
                cq.exporters.export(export.placed(name), f"{scratch}/{named}.step")
                z.write(f"{scratch}/{named}.step", f"step/{named}.step")
        for name, it in [(f"head-{mount}", export.head(mount)) for mount in together.MOUNTS] + [("board", export.bed())]:
            it.export(f"{scratch}/{name}.step")
            z.write(f"{scratch}/{name}.step", f"step/{name}.step")
        for file in designs:
            z.write(file, f"solidcraft/{file.name}")
    print(f"{out}: {out.stat().st_size / 1e6:.1f} MB, {len(designs)} SolidCraft designs")


if __name__ == "__main__":
    release(sys.argv[1])
