# The parts

| Part | What it is for | How many | How it lies to print | Version |
| --- | --- | --- | --- | --- |
| **Holder**<br>`holder` | Carries the pen on two thin printed blades that bend, so the pen can rise 4 mm and presses on the paper like on a spring. | 1 | Front face down. | 2.0.0 |
| **Front cover**<br>`cover` | Closes the holder's front over everything that moves. Two screws in opposite corners hold it. | 1 | Front face down. | 1.0.0 |
| **Clip-on back plate**<br>`clip-on-plate` | Hangs in place of the head's front cover, reaches around both sides and clicks in behind. The holder screws to it. | 1 | Smooth face down, side pieces up. | 2.0.0 |
| **Holder for magnets**<br>`holder-magnet` | Instead of the holder: four round magnets, 5 x 3 mm, hold the pen adapters. Goes with the magnet adapters and the magnet height stand. | 1, if you choose this kind | Front face down. | 1.0.0 |
| **Flat back plate**<br>`plate` | Tapes onto the head's own front cover; the holder screws to it. | 1, in place of the clip-on one | Holder side down, screw pockets up. | 1.1.0 |
| **Pen adapter**<br>`adapter-thin`: pens 7 to 10.5 mm<br>`adapter-medium`: pens 10 to 14.5 mm<br>`adapter-thick`: pens 14 to 18.5 mm | Stays on the pen, above its cap. A clamp printed inside it presses the pen into a V; one screw in front tightens it. | 1 for each pen | Top end down. | 2.0.0 |
| **Pen adapter for a heat insert**<br>`adapter-insert-thin`: pens 7 to 10.5 mm<br>`adapter-insert-medium`: pens 10 to 14.5 mm<br>`adapter-insert-thick`: pens 14 to 18.5 mm | Like the pen adapter, but its screw runs in a brass heat insert, M3 x 5.7. | 1 for each pen, if you choose this kind | Top end down. | 1.0.0 |
| **Pen adapter with magnets**<br>`adapter-magnet-thin`: pens 7 to 10.5 mm<br>`adapter-magnet-medium`: pens 10 to 14.5 mm<br>`adapter-magnet-thick`: pens 14 to 18.5 mm | Like the pen adapter, but four round magnets, 5 x 3 mm, hold it in the holder for magnets. | 1 for each pen, if you choose this kind | Top end down. | 1.0.0 |
| **Height stand**<br>`gauge` | Holds an adapter over the table while you set how far its pen sticks out. | 1 | Standing, as it is used. | 2.0.0 |
| **Height stand for magnets**<br>`gauge-magnet` | The height stand for pen adapters with magnets; it takes four magnets too. | 1, if you choose this kind | Standing, as it is used. | 1.0.0 |
| **Back piece**<br>`board-back` | Holds the sheet's two back corners. Lies against the bed's left side and back edge, so it always lands in the same place. | 1 | Top down, from corner to corner of the plate. | 1.0.0 |
| **Front shelf**<br>`board-front` | Carries the last 48 mm of the sheet in front of the bed, level with the steel plate. | 1 | Top down, from corner to corner of the plate. | 2.0.0 |
| **Left front corner**<br>`front-corner-left` | Clasps the bed's corner, carries the shelf and holds the sheet's corner. | 1 | Top down. | 1.0.0 |
| **Right front corner**<br>`front-corner-right` | Clasps the bed's corner, carries the shelf and holds the sheet's corner. | 1 | Top down. | 1.0.0 |
| **Jaw**<br>`bed-jaw` | Hooks under the bed at each corner; one screw from above pulls it up. | 4 | On its side. | 1.0.0 |

- **Printing:** PLA, 0.2 mm layers, 0.4 mm nozzle, no supports, 3 walls and 25 % infill. The jaws and the flat plate take 4 walls and 40 %. The files in `stl/` lie the way they print. The back piece and the front shelf are longer than the A1's plate is wide: they lie from corner to corner.
- **Screws:** socket heads M3 x 8, and no other kind: 8 in the board, 3 behind the holder, 2 in its cover and 1 in each pen adapter. They cut their own thread.
- **The right side of the clip-on back plate:** a thin strip closes its slot, so that the slot prints without support. Bend that side outward once before you use the plate: the strip cracks along one line and comes loose. It is meant to.
- **The pen adapter** comes off the printer with its clamp inside. The first turn of the screw frees it.

## Other ways to build the head

The set above needs only screws. Three parts of it come in another kind:

- **With a heat insert:** in `adapter-insert-…` the screw runs in a brass insert, M3 x 5.7, for a pen that is changed often. Everything else stays the same.
- **With magnets:** `holder-magnet`, `adapter-magnet-…` and `gauge-magnet` hold with four round magnets each, 5 x 3 mm, in place of the click. They fit only each other.
- **Flat back plate:** it tapes onto the A1's own front cover, so nothing reaches behind the cover. The holder then sits 5.5 mm further forward, which the software has to know (`--mount flat`). Drawn and printed, not tried on a printer.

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
