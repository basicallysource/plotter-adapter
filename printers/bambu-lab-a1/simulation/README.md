# Simulation of the A1 with a pen

A pretend printer that reads the finished file and nothing else. It shows what lands on the paper, how hard the pen presses, and how much air there is around every part.

Everything here is calculated. Speeds and limits are the maker's published ones, the printer's shape is [our own drawing of it](../printer/README.md), made after a hobbyist's model of a real A1, and the frame's frequencies, the play in the holder and friction are estimates (`World` in `source/machine.py`). The first real pages corrected one of its answers, the press of a felt tip; nothing else has been measured against a real page.

```sh
cd software                            # the planner's own environment
S=../printers/bambu-lab-a1/simulation/source
uv run python -m a1pen write examples/letter.txt --out letter.gcode.3mf
uv run --with opencv-python-headless python $S/ink.py letter.gcode.3mf letter.png ballpoint
uv run --with opencv-python-headless python $S/what_if.py
```

They take the holder to be on the clip-on plate, as the planner does; `clearance.py` takes the flat one, with a page planned with `--mount flat`.

`film.py` also needs `ffmpeg`, and `clearance.py` the packages `trimesh`, `python-fcl` and `manifold3d`, and the parts written by `cad/source/export.py FOLDER flat`.

The scripts are in [`source/`](source).

| Run | What it does |
|---|---|
| `ink.py FILE OUT.png [pen ...]` | the page as it would look, at the pens' width, one pen or several |
| `film.py FILE OUT.mp4 [pen]` | the head from above, first at real speed, then the whole page |
| `what_if.py` | error of the line at each speed, force, smears, when things are not perfect |
| `mishaps.py` | forgotten pen, stop, power cut, landing, the warming pause |
| `clearance.py PARTS FILE` | real shapes against each other along the whole program |

## What it says

| Question | Answer |
|---|---|
| Page times, ballpoint, normal / fast | letter of 170 words 6.6 / 5.4 min, New York's form MV-44 41.7 / 34.5 min, beside the 3 minutes for the pen |
| With a felt tip or a marker | the letter the same: since the first real pages they are pressed as deep, 2.6 mm |
| `sea.svg` with a marker, fast | 3.5 min for 20 m of line |
| Ink from its line, 95 of 100 points | 0.015 mm, up to 0.07 when fast if the printer's vibration suppression does not fit the new weight on head and bed |
| The same with 0.1 mm of play at the tip | 0.05 mm, worst 0.17, at every speed: play matters more than speed |
| Ballpoint force, bed 0.5 mm out of level | 1.03 to 1.16 N; pen set 0.5 mm wrong: 0.91 or 1.32 N |
| Felt tip, marker | 1.03 to 1.16 N with the bed 0.5 mm out of level, and it still writes everywhere with the pen 0.8 mm too high as well |
| Felt tip pressed 0.65 mm, as first planned | wrote everywhere here; the real one still skipped on the right half of the sheet at 1.35, so the real sheet is further from flat than this assumes |
| Pen up between strokes | clean with the pen 0.5 mm too low; drags with 1 mm, or where the sheet stands up 1 mm |
| Least air while writing | 6.2 mm, print head over the back rail |
| Homing | 3.6 mm between holder and back rail, 6 mm from the air ducts back to it |

An error that hardly changes with speed looked too good. It came from assuming that the vibration suppression fits, and from measuring only how far ink is from its line and never where ink is missing. Now both are measured, and the suppression is tried fitting, 15 % off and absent.
