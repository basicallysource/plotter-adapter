# The parts

![Every part with its name](https://assets.basically.website/web/plotter-adapter-parts-full-7b0f20c01b7f.jpg)

| Part | What it is for | How many | How it lies to print | Version |
| --- | --- | --- | --- | --- |
| **Holder**<br>`holder` | Carries the pen on two thin printed blades that bend, so the pen can rise 4 mm and presses on the paper like on a spring. | 1 | Front face down. | 1.0.0 |
| **Clip-on back plate**<br>`clip-on-plate` | Hangs in place of the head's front cover; the holder screws to it. | 1 | Smooth face down, rim up. | 1.0.0 |
| **Small clip**<br>`latch` | Snaps the clip-on plate to the bottom of the head. | 2 | On its side. | 1.0.0 |
| **Flat back plate**<br>`plate` | Tapes onto the head's own front cover; the holder screws to it. | 1 | Holder side down, screw pockets up. | 1.0.0 |
| **Pen adapter**<br>`adapter-thin`: pens 7 to 10.5 mm<br>`adapter-medium`: pens 10 to 14.5 mm<br>`adapter-thick`: pens 14 to 18.5 mm | Stays on the pen and clicks into the holder. | 1 for each pen | Top end down. | 1.0.0 |
| **Pad**<br>`shoe` | Sits on the tip of the adapter's screw and presses on the pen. | 1 for each adapter | Pocket up. | 1.0.0 |
| **Height stand**<br>`gauge` | Holds an adapter over the table while you set how far its pen sticks out. | 1 | Flat face down, feet up. | 1.0.0 |
| **Middle**<br>`board-middle` | Lies on the steel plate and carries the paper. | 1 | Paper side up. | 1.0.0 |
| **Front piece**<br>`board-front` | Carries the last 33 mm of the page, in front of the steel plate. | 1 | Paper side up. | 1.0.0 |
| **Left rail**<br>`rail-left` | Holds down the page's left edge and guides it. | 1 | Lip down. | 1.0.0 |
| **Right rail**<br>`rail-right` | Holds down the page's right edge and guides it. | 1 | Lip down. | 1.0.0 |
| **Back rail**<br>`rail-back` | Stops and holds down the page's top edge. | 1 | Lip down. | 1.0.0 |
| **Left hook**<br>`hook-left` | Holds the board to the back edge of the bed. | 1 | On its side, toe up. | 2.0.0 |
| **Right hook**<br>`hook-right` | Holds the board to the back edge of the bed. | 1 | On its side, toe up. | 2.0.0 |
| **Front clip**<br>`clip` | Clamps the page to the board's front edge. | 3 | On its side. | 1.0.0 |

- **Printing:** PLA, 0.2 mm layers, 0.4 mm nozzle, no supports, 3 walls and 25 % infill. The middle takes 15 %; the hooks and the flat plate 4 walls and 40 %, the hooks with a 3 mm brim. The files in `stl/` lie the way they print. The middle needs the whole 250 mm of the A1's plate.
- **Screws:** 21 socket heads M3 x 8 (17 in the board, 4 in the holder) and one socket head M5 x 16 to 20 for each pen adapter. They cut their own thread. M3 x 10 works too, but it just reaches the bottom of the holes in the front piece's sides, and behind the flat back plate it is 0.3 mm too long.

## Two back plates

Print one or the other; the holder screws to either.

- **Clip-on back plate, with two small clips.** It wrote every real page so far, and it is what the assembly shows. Its tabs hang well on the head's top. The small clips do not seat: one lands on a screw head of the printer. A rubber band around the head held it on.
- **Flat back plate.** It tapes onto the A1's own front cover, so nothing reaches behind the cover. The holder then sits 5.5 mm further forward, which the software has to know (`--mount flat`). Drawn and printed, not tried on a printer.

## Changing a part

The parts are drawn in Python with [CadQuery](https://github.com/CadQuery/cadquery), and all sizes are in `../params.json`. Run everything in this folder like this:

```
uv run --no-project --python 3.11 --with cadquery python build.py holder
```

| Script | What it does |
| --- | --- |
| `build.py [PART ...]` | writes the print files |
| `check.py` | measures whether parts collide, the adapter goes in, and every screw has a way in and the right length |
| `versions.py check` | finds a part that changed without a new version |
| `versions.py bump PART major\|minor\|patch "what changed"` | gives it one, and writes its print file |
| `versions.py table` | prints the table above |
| `designs.py FOLDER [NAME ...]` | writes what goes into the SolidCraft designs: STEP files and their facts |
| `solidcraft_designs.py FOLDER` | makes the designs in `solidcraft/` from that folder and compares them; runs with `--with solidcraft` instead of `--with cadquery`, never with both |
| `export.py FOLDER [clip-on\|flat]` | writes STEP and STL of every part where it sits, and the whole |
| `release.py FOLDER` | runs the checks and makes the zip of a release |

## SolidCraft

`solidcraft/` holds the same parts as [SolidCraft](https://solidcraft.io) designs: `head-clip-on.json` and `head-flat.json` (the holder on each back plate, with a pen in it), `board.json`, and one for each part. Every part has its name, version and color, and sits where it works. They are copies made from the Python, so they have no sketches or features to edit: change the Python, then make them again. Made with SolidCraft 0.67.1.

## Versions

A part, a version and a variant together name exactly one shape. `parts.json` keeps every version of every part with its message and the numbers that pin its shape: volume, area, box, center and spread, and a hash of them.

- **major:** does not fit with the old one.
- **minor:** fits, but differs in a way you would want to know.
- **patch:** nobody would notice.

The print files here carry no version in their names; those in a release do. What each release holds is in [`../VERSIONS.md`](../VERSIONS.md).
