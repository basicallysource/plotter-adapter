# Plotter Slicer

Plotter Slicer turns a letter, a form or a drawing into pen strokes for your printer, checks them, and sends them.

![The app, halfway through a drawing](https://assets.basically.website/web/plotter-adapter-app-writing-full-1b43dcfd87e3.jpg)

- **Text** becomes handwriting, in eight hands. No two letters come out quite the same.
- **PDF** forms are drawn with single pen lines, and you fill in the blanks on the screen.
- **SVG** drawings are drawn line by line. Each color is a pen, and it stops for you to swap them.

It knows one printer so far, the full-size Bambu Lab A1.

## Install

```sh
git clone -b refined-a1-parts https://github.com/basicallysource/plotter-adapter.git
cd plotter-adapter
```

**The Mac app**, for Macs with Apple silicon. It needs [Homebrew](https://brew.sh). This builds "Plotter Slicer" and puts it into Applications:

```sh
brew install node python@3.11
/opt/homebrew/opt/python@3.11/libexec/bin/python -m pip install -r software/app/requirements.txt
cd software/app/electron
npm install && node node_modules/electron/install.js
npm run install-app
```

**The same app in a browser**, with nothing to build. It needs [uv](https://docs.astral.sh/uv/) (`brew install uv`). Run it, then open the address it prints:

```sh
cd software
uv run --with-requirements app/requirements.txt python app
```

**Only the command line**, to make files:

```sh
cd software
uv run python -m a1pen write examples/letter.txt --out letter.gcode.3mf
```

All three were tried on macOS only.

## Connect the printer

Without a printer the app practices: everything works the same against a printer that is not there. Try a page that way first.

On the printer's screen, under Settings, turn on **LAN Only Mode** and then **Developer Mode**. The printer then takes commands from your own network and no longer from the maker's cloud or phone app. [How to do it](https://wiki.bambulab.com/en/knowledge-sharing/enable-developer-mode).

The app reads its printers from a file, `~/Library/Application Support/Plotter Slicer/printers.json` (in the browser version `software/app/local/printers.json`):

```json
[{ "name": "My A1", "serial": "039...", "host": "192.0.2.10" }]
```

The serial number is on the printer's screen, under Settings, Device, and on the label at its back. The address (`host`) and the access code are shown with LAN Only Mode. Then, in the app:

1. Open **Options**, pick the printer, type the access code, and press Connect. If macOS asks about devices on your network, press Allow.
2. Check **Holder on**. It says clip-on plate. If yours is the flat plate, taped to the cover, change it: the pen sits 5.5 mm further forward there, so the wrong choice moves the whole page.

## Write a page

1. Put the board on the printer. Tuck the sheet's four corners under their tongues.
2. Drop a file on the app, or type a letter. Pick the pen. The hatched edge is out of the pen's reach.
3. Press **Get ready** and follow the steps. It homes with the holder empty, comes to the front for the pen, draws a small zigzag in the margin and asks if the line is solid. Then it draws the page.

![The step where the pen goes in](https://assets.basically.website/web/plotter-adapter-app-pen-in-full-9ef7588e1843.jpg)

Each question has a time limit. If nobody answers, the page is stopped with the pen up.

**A new pen**: open My pens and add it. "Test pens" draws a page that shows how wide, how fast and how small the pen writes, and "Measure where it is" finds where its tip lands. If a line skips, give the pen more press, 0.2 mm at a time.

**Without the network**: "Save file" makes a file for the printer's card. Start it on the printer's screen with bed leveling, flow calibration and timelapse off.

From the command line:

```sh
uv run python -m a1pen time examples/sea.svg --pen marker                                # only how long it takes
uv run python -m a1pen write examples/sea.svg --pen marker --speed fast --out sea.gcode.3mf
uv run python -m a1pen write form.pdf --set answers=answers.json --out form.gcode.3mf
uv run python -m a1pen write corners --out corners.gcode.3mf                             # a test page
```

Flat taped plate: add `--mount flat`. Without it the command line plans for the clip-on plate.

## Safety rules

- **The holder is empty whenever the printer homes.** The nozzle touches the plate then, and a pen hangs 10 mm below the nozzle.
- **Someone stands at the printer** when a page starts and when a pen goes in.
- **Hands stay clear** except while it waits for you at the front.
- **All four corners of the sheet are under their tongues.** On an earlier board, a sheet that was not held at its edges slid 8 mm in the middle of a page.
- **"Same pen, next page" does not home.** Use it only if nobody pushed the head or the bed since the last page.
- **Never change a file after it was made.** The check read the file as it was.
- **Take the board and the holder off** before the next 3D print.

## What was tried

On a real A1, on December 31, 2026: files from this planner and the app's connection to the printer, with a felt tip and the clip-on plate. The app's own steps were tested against its practice printer; [what is still open](app/README.md#not-proven-on-a-real-machine-yet) is listed with the app. The flat plate has not been tried.

## More

- [docs/for-agents.md](../docs/for-agents.md): for an AI agent that sets this up and writes pages for you.
- [docs/planner.md](../docs/planner.md): the planner's functions, and how it works.
- [app/README.md](app/README.md): how the app talks to the printer.
- [Simulation](../printers/bambu-lab-a1/simulation/README.md): a pretend printer that shows what lands on the paper.
