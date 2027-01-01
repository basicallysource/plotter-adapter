# How the parts are made

The parts are drawn in Python with [CadQuery](https://github.com/CadQuery/cadquery), and all sizes are in [`params.json`](../../params.json). Run everything in this folder like this:

```
uv run --no-project --python 3.11 --with cadquery python build.py holder
```

| Script | What it does |
| --- | --- |
| `build.py [PART ...]` | writes the print files in `../exports/stl/` |
| `check.py` | measures whether parts collide, the adapter goes in, and every screw has a way in and the right length |
| `versions.py check` | finds a part that changed without a new version |
| `versions.py bump PART major\|minor\|patch "what changed"` | gives it one, and writes its print file |
| `versions.py table` | prints the pictures and downloads of `../exports/README.md` |
| `designs.py FOLDER [NAME ...]` | writes what goes into the SolidCraft designs: STEP files and their facts |
| `solidcraft_designs.py FOLDER` | makes the designs in `../exports/solidcraft/` from that folder and compares them; runs with `--with solidcraft` instead of `--with cadquery`, never with both |
| `export.py FOLDER [clip-on\|flat]` | writes STEP and STL of every part where it sits, and the whole |
| `export.py step [PART ...]` | writes the STEP files in `../exports/step/` |
| `release.py FOLDER` | runs the checks and makes the zip of a release |

## SolidCraft

`../exports/solidcraft/` holds the same parts as [SolidCraft](https://solidcraft.io) designs: `head-clip-on.json` and `head-flat.json` (the holder on each back plate, with a pen in it), `board.json`, and one for each part. Every part has its name, version and color, and sits where it works. They are copies made from the Python, so they have no sketches or features to edit: change the Python, then make them again. Made with SolidCraft 0.67.1.

## Versions

A part, a version and a variant together name exactly one shape. [`parts.json`](parts.json) keeps every version of every part with its message and the numbers that pin its shape: volume, area, box, center and spread, and a hash of them.

- **major:** does not fit with the old one.
- **minor:** fits, but differs in a way you would want to know.
- **patch:** nobody would notice.

The print files here carry no version in their names; those in a release do. What each release holds is in [`../../VERSIONS.md`](../../VERSIONS.md).
