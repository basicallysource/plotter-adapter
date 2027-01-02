# For an AI agent: set it up, write pages

Your person has a Bambu Lab A1 with the pen holder and the paper board, and asks you to write or draw something with it. This page is what you need. To change the repo itself, read [AGENTS.md](../AGENTS.md).

Plotter Slicer turns a letter, a form or a drawing into pen strokes for your printer, checks them, and sends them.

**Who does what.** You install the software, make the page, check it and look at it. The person puts the board, the sheet and the pen in place, and starts every page in the app. There is no command that sends a page: the app does that, with a person at the printer.

## 1. Ask first

- Is it a full-size A1? The A1 mini and other models do not fit, and the app refuses them.
- Are the parts printed and put together? If not, start with the [assembly](../printers/bambu-lab-a1/assembly/README.md).
- Which plate is the holder on? **Clip-on** hangs in place of the head's front cover. **Flat** is taped onto the cover, and has not been tried yet. The two put the pen 5.5 mm apart.
- Which pen, and how thick is it where the holder grips it? It holds 7 to 18.5 mm.

## 2. Install

```sh
brew install uv
git clone -b refined-a1-parts https://github.com/basicallysource/plotter-adapter.git
cd plotter-adapter/software
uv run python -m a1pen write examples/letter.txt --out letter.gcode.3mf
```

The last line should print `safe:` and `wrote letter.gcode.3mf`. All commands below run in `software`.

Then the app, Plotter Slicer, for your person: [software/README.md](../software/README.md#install) has the steps for the Mac app and for the version in a browser. Both were tried on macOS only.

## 3. Connect the printer

Your person does this on the printer's screen, under **Settings**. The names move a little between firmware versions.

1. **LAN Only Mode**: on. Tell them first what it costs: the maker's cloud and phone app stop working with the printer until it is off again.
2. **Developer Mode**: on. It is below LAN Only Mode and only there while that is on. [The maker's page about it](https://wiki.bambulab.com/en/knowledge-sharing/enable-developer-mode).
3. A memory card is in the printer.

Ask them for the **address** (shown with LAN Only Mode, such as 192.0.2.10) and the **serial number** (Settings, Device, or the label on the back; an A1's begins with 039). You do not need the **access code**: they type it into the app themselves. Never ask for it in the chat.

Write what you got into the app's list of printers. For the Mac app:

```sh
mkdir -p "$HOME/Library/Application Support/Plotter Slicer"
cd "$HOME/Library/Application Support/Plotter Slicer"
ls printers.json                 # there already? then add to it, and do not print it: it holds access codes
(umask 077; echo '[{"name": "My A1", "serial": "SERIAL", "host": "ADDRESS"}]' > printers.json)
```

For the version in a browser the file is `software/app/local/printers.json`.

Then your person opens **Options** in the app, picks the printer, types the access code and presses **Connect**. macOS may ask about devices on the local network: the answer is Allow. In the same window they set **Holder on** to their plate. It says clip-on until it is told otherwise.

Until a printer is connected the app writes to a practice printer that is not there. Let them try a page that way first.

## 4. Make a page

| from | how |
|---|---|
| words | a `.txt` file. A blank line is a gap, a line that starts with `>` goes to the right half, one that starts with `~` is signed |
| a form | a `.pdf`, one page at a time. The answers go in a JSON file, field name to words |
| a drawing | an `.svg`. Lines and outlines are drawn, fills are not. Each color is one pen, up to eight |
| a photo | not directly. Make an SVG of lines from it first |

A drawing for a felt tip looks best with long lines that stay at least one and a half line widths apart. Lift the pen as little as you can: every lift takes about 0.3 seconds.

```sh
uv run python -m a1pen time page.svg --pen "felt tip"                             # how long it takes at each speed
uv run python -m a1pen write page.svg --pen "felt tip" --out page.gcode.3mf      # makes the file, or refuses
uv run python -m a1pen write letter.txt --set hand=script --set size_mm=2.6 --out letter.gcode.3mf
uv run python -c "import a1pen; print(*(b['name'] for b in a1pen.blanks('form.pdf')), sep='\n')"  # the blanks of a form
uv run python -m a1pen write form.pdf --set answers=answers.json --out form.gcode.3mf
```

- `--pen` is `ballpoint`, `gel`, `felt tip` or `marker`.
- Flat taped plate: add `--mount flat`. Without it the page is planned for the clip-on plate.
- Hands: `print`, `script`, `round`, `slanted`, `tech`, `bird`, `society`, `plain`.
- A line that starts with `note:` says what the pen will not do well, such as lines that run together. Change the page or the pen.
- **If it refuses, the page is wrong.** Change the page. Never edit the file, and never work around the check.

**Look at the page before your person sees it.** The file has a picture of it inside, and the simulation draws it at the pen's real width, as `kind:color:width`:

```sh
unzip -p page.gcode.3mf Metadata/plate_1.png > page.png
uv run --with opencv-python-headless python ../printers/bambu-lab-a1/simulation/source/ink.py page.gcode.3mf ink.png "felt tip:#c2187f:0.7"
```

Then show it to them, with the time it takes.

## 5. Write it

Your person opens the page itself (the text, PDF or SVG, not the `.gcode.3mf`) in the app, picks the pen, and presses **Get ready**. Before every start, tell them:

- **The holder is empty.** The printer homes first and presses its nozzle on the plate. A pen would be driven into the board.
- The board is on, and the sheet is tucked under **all four tongues**, one at each corner.
- The nozzle is cold, and hands stay clear while it moves.
- Stay at the printer until the pen is writing.

Then the app asks, one step at a time:

1. It lifts, waits 20 seconds and homes.
2. The head comes to the front right. **Two minutes** to slot the pen in, tip down, until it stops. Press "Pen is in".
3. It draws a small zigzag in the margin. **45 seconds** to say if the line is solid.
4. It writes. With several colors it comes to the front again for each pen, two minutes each.
5. At the end: pen out and capped first, then the sheet.

If nobody answers in time, the page is stopped with the pen up.

**Watch**: the app shows where the pen is and how long is left. **Stop**: the button in the app lifts the pen, then stops. If the link is gone, Stop is on the printer's own screen, and in an emergency there is the power switch. After either of those: lift the head on the printer's screen before anything else moves, and take the pen out.

**Go on after a stop**: the app offers it, on the same sheet, if the paper has not moved. From the command line it is `--start-at` with the number of the stroke.

**Without the network**: put the `.gcode.3mf` on the printer's card and start it on its screen, with bed leveling, flow calibration, timelapse and the filament unit off. The waits are the same, but nobody is asked: it goes on by itself when they are over.

## 6. Learn what a pen can do

Do this once for each new pen. In the app: **My pens**, **Add a pen**, then **Test pens** and **Measure where it is**. The app asks about one thing at a time and keeps the answers. The same pages from the command line:

```sh
uv run python -m a1pen write corners --pen "felt tip" --out corners.gcode.3mf
uv run python -m a1pen write heights --pen "felt tip" --out heights.gcode.3mf
uv run python -m a1pen write pens --set 'pens=["felt tip"]' --out pens.gcode.3mf
```

| page | what to look at |
|---|---|
| `corners` | the frame should be 25 mm from the left and the top edge. What it is off belongs to this printer and this holder |
| `heights` | the number beside the highest line that shows: how much lower the pen hangs |
| `pens` | the first three lines that run together (width), the first line with gaps (speed), the smallest word that reads well, and which row has no blots |

If a line skips on part of the sheet, the pen needs more press, 0.2 mm at a time.

A measured pen, as an example: a **Paper Mate Flair, magenta, felt tip**, on December 31, 2026.

| | |
|---|---|
| line | 0.7 mm wide |
| speed | dark up to 80 mm/s |
| smallest letters | 1.8 mm, the height of a small x |
| press | 2.8 mm |
| landing | stands still without a blot |

It dries when it stands open: cap it between pages. To add it in the app: kind felt tip, thickness 10 mm, press 2.8 mm. From Python:

```python
from dataclasses import replace
import a1pen

flair = replace(a1pen.PENS["felt tip"], name="Magenta Flair", color="#c2187f", width_mm=0.7, barrel_mm=10,
                top_speed=80, smallest_mm=1.8, press=2.8, soaks=False)
setup = a1pen.params()
job, scale = a1pen.fit(a1pen.load("page.svg", pens=[flair]), setup)
for note in a1pen.notes(job):
    print(note["text"])
a1pen.package(a1pen.plan(job, setup), "page.gcode.3mf", setup)      # raises Unsafe if the check finds anything
```

`right`, `down` and `lower` are where this pen's tip really lands, in mm, from `corners` and `heights`. They are different on every printer. Everything else is in [planner.md](planner.md).

## 7. The next page

After a page the motors stay on and the printer still knows where it is. With the pen still in, the app may offer **"Same pen, next page"**: new sheet, hands clear, and it writes without homing.

It must home again, with the pen **out**, if the head or the bed was pushed, the page was paused or stopped, the printer was switched off or ran anything else, the holder was moved to another plate, or anyone is not sure.

## 8. Never

- Never let it home with a pen in the holder.
- Never start a page, or tell your person to, before they said that the holder is empty, the board is on and their hands are clear.
- Never change a file after it was checked, and never send G-code of your own.
- Never put a file made with `--homed` on a card. It does not home, so on a printer that lost its place it drives blind.
- Never print or repeat an access code.
- Never run a normal 3D print with the board or the holder on.

## What is proven

Files from this planner and the app's connection were used on a real A1, with a felt tip and the clip-on plate. The app's steps, its Stop, "Same pen, next page" and the time-lapse were tested against the practice printer; [the open points](../software/app/README.md#not-proven-on-a-real-machine-yet) are listed with the app. Two parts are known to need work: the clip-on plate's lower clips do not seat, and the board can shift on the bed by a few mm, for example when the paper is changed. Check both before a page.
