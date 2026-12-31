# Software: from a page to a file the A1 runs

<!-- human -->
Give it a letter, a form or a drawing. It turns it into pen strokes, works out how the printer moves to draw them, checks that nothing can be hit, and writes a file the A1 prints like any other. It never sends anything to a printer.
<!-- /human -->

One Python package, `a1pen`, in this folder. Needs what `pyproject.toml` lists.

```sh
cd a1-pen/software
python -m a1pen write examples/letter.txt --out letter.gcode.3mf
python -m a1pen write form.pdf --set answers=examples/mv44-answers.json --speed fast --out form.gcode.3mf
python -m a1pen write examples/sea.svg --pen marker --speed fast --out sea.gcode.3mf
python -m a1pen write examples/hills.svg --out hills.gcode.3mf      # orange, blue, green: it stops for each pen
python -m a1pen write pens --set 'pens=["gel","felt tip"]' --out pens.gcode.3mf      # the page that measures pens
python -m a1pen write next.svg --homed --out next.gcode.3mf        # right after another page, with its pen still in: no homing
python -m a1pen time form.pdf          # only how long it takes at each speed
python -m pytest -q tests              # what could hurt the machine, a few seconds
```

Also: `--air 20` writes 20 mm above the paper, `--start-at 400` goes on from stroke 400 after a stop, `--waits button` waits for Resume instead of a set time, `--mount clip-on` is for a holder on the older plate, `--photos auto` (or a number) stands still now and then for a camera.

## For a program that uses it

```python
import a1pen

setup        = a1pen.params()                              # where everything is
job          = a1pen.load("form.pdf")                      # strokes, in sheet mm, in drawing order
job, scale   = a1pen.fit(job, setup)                       # moved, or a little smaller, if it goes too close to the edge
program      = a1pen.plan(job, setup, speed="fast")        # G-code, and what every line of it does
report       = a1pen.check(program)                        # reads the G-code alone, as the printer would
path         = a1pen.package(program, "form.gcode.3mf")    # refuses if the check finds anything
```

### Signatures

```python
load(source, kind=None, **options) -> Job
    # source: a path, or a test page: "corners", "heights", "cross", "pens". kind: "text" | "pdf" | "svg" | "test", else from the file's ending.
    # text: hand="print" | "script" | "round" | "slanted" | ..., size_mm, seed, margins_mm, signature="...", wobble. Raises TooLong.
    # pdf:  page=0, answers={field name: words, or true for a tick} or a JSON file, bold, logo. "@x,y,size" as a name signs there.
    # svg:  fit=True (scale to the page inside margin_mm), order=True (the nearest line next; False keeps the file's order)
    # all but text take pens=[Pen, ...]; test pages also take names from PENS
blanks(source, page=0) -> list          # what can be filled in: name, kind, boxes, values, length
params(path=None, mount="flat") -> Params   # a1-pen/params.json; what it does not say yet is in .guessed. mount: one of MOUNTS, what the holder is screwed to
fit(job, setup=None) -> (Job, scale)    # the same job if it fits
safe_area(job, setup) -> (x0, y0, x1, y1)      # what every pen of it reaches; reach_of(pen, setup): what one does
plan(job, setup=None, speed="normal", start_at=0, waits="timed", ask_empty=True, check_dot=True, air=0, homed=False, photos=None) -> Program
    # homed: goes on from where the last page ended, with its pen in the holder. See "Pages that do not home"
    # photos: a number of stops for pictures, or "auto". See "A time-lapse"
check(program_or_gcode, setup=None, homed=False) -> Report   # .ok, .problems -> [Problem(line, what)], .seconds, .strokes, .waits
package(program, path, setup=None) -> Path      # raises Unsafe(report)
SPEEDS                                  # "careful", "normal", "fast": Speed(draw, travel, curve, accel_x, accel_y, ...)
PENS                                    # "ballpoint", "gel", "felt tip", "marker"
MOUNTS                                  # "flat": the plate taped to Bambu's cover; "clip-on": the older one, 5.5 mm further back
FRAME                                   # mm from the sheet's edges to the frame on the "corners" page
readings(job) -> list                   # what to look at on the "pens" page, see below
measured(pen, answers) -> Pen           # the same pen with the numbers read off its strip
notes(job) -> list                      # what these pens will not do well on this page, see below
```

### What they return

```python
Job
    name, sheet (width, height in mm), pens: list[Pen], strokes: list[Stroke]
Stroke
    points: list[(x, y)]           # sheet mm, x across from the left edge, y down from the top edge
    pen: int                       # index into job.pens; all of pen 0 is drawn first, then pen 1 ...
    length: float
    speed: float | None            # mm/s for this line, over the pen's top_speed, never over the machine's MAX_DRAW (250)
    soaks: bool | None             # lands moving (True) or standing (False), whatever its pen does
    letter: float | None           # height in mm of a small x, if this line is part of a word: scale it with the points
Pen
    name, color "#rrggbb", width_mm
    barrel_mm                      # thickness where it is held, 7 to 18.5: sets how far forward it sits
    kind                           # one of PENS: decides the press; the name is free
    top_speed, press, soaks        # mm/s its ink follows; mm pushed down (None: its kind's, from params.json), never more than the holder gives; lands while it moves
    smallest_mm                    # smallest letters it writes well, height of a small x (None: 3 times its width)
    right, down, lower             # its measured error in mm, from the test pages
Params
    for_pen(pen) -> Params         # the same machine with this pen in
    sheet_to_bed(x, y), bed_to_sheet(X, Y)      # nozzle position with the pen on that point of the sheet
    reach, blocked, lift_z, upright, lies, clamps, guessed
Program
    job, speed, lines              # line number n of the file is lines[n - 1]
    steps: list[Step]              # Step(line, kind, text, pen, waits, layer, seconds); seconds 0: until Resume
                                   #   kind: "empty holder" | "same pen" | "load pen" | "check dot" | "swap pen" | "remove pen"
    seconds, layers, homed
    shots: list[Shot]              # Shot(line, layer): the stops for pictures; it stands still there while that layer is the newest
    for_photos                     # seconds of `seconds` that go into them
    seconds_at, phase, stroke, mm, pen, xyz, layer      # arrays, one entry a line; stroke and pen are -1 for none
                                   #   phase: "start" | "travel" | "down" | "draw" | "up" | "wait" | "end"
    inked(line) -> (stroke, mm)    # every stroke before this one is done, and this one up to mm
    line_of_layer(layer), at(seconds) -> line; head(line) -> (x, y, z); marks -> list[Mark]
```

`job.as_dict()` and `program.as_dict()` give the same as plain JSON.

### Measuring pens

`load("pens", pens=[pen, ...])` is a page for 1 to 6 pens: a strip each, one swap between strips, everything read by eye. It is never scaled: `fit()` returns it as it is, or raises if it has no room.

`readings(job)` says what to look at, as plain dicts, strip by strip:

```python
{"pen": 0,                              # index into job.pens
 "reading": "width",                    # "width" | "speed" | "letters" | "landing"
 "question": "Which is the first group of lines that has run together?",
 "box": [x0, y0, x1, y1],               # this piece of the strip, sheet mm: show it
 "choices": [{"value": 0.8,             # what to put in answers
              "label": "0.8",           # as written on the page
              "box": [x0, y0, x1, y1],  # where it is, sheet mm; None for an answer that has no place
              "means": "about 0.9 mm wide",
              "sets": {"width_mm": 0.9}},   # what measured() will change
             ...]}
```

The person picks one choice for each reading: for width and speed the first that fails, for letters the smallest that works. Then `measured(pen, {"width": 0.8, "speed": 160, "letters": 1.8, "landing": "moving"})` returns the pen with `width_mm`, `top_speed`, `smallest_mm` and `soaks` changed. The last choice of each reading has the value `"none"` ("none of them"), for landing `"missing"`. Readings that were left out change nothing; an answer that is no choice raises `ValueError`.

`notes(job)` returns `[{"pen": 0, "kind": "lines" | "letters", "text": "Lines run together with the black marker: use a pen under 0.6 mm.", "limit_mm": 0.6}, ...]`, empty when all is well. It takes a moment on a big page, so ask once when the page or its pens change, not at every move.

**Several pens.** The colors of an SVG become pens, in the order of the file. The printer homes once, before the first pen. For each pen the head comes to the front and waits 120 seconds, then the pen draws its own test zigzag on a free spot and waits 45 seconds: 2 minutes 45 a pen, beside the writing. `start_at` with a stroke of the second pen asks for that pen first.

**Pages that do not home.** The motors stay on when a page is done and hold the head over the end of it (`Params.rest`, `load_z`), so the printer still knows where it is. `plan(..., homed=True)` goes on from there with the pen that is in: straight up to `load_z`, to the front, 15 seconds of grace, then it writes, without a test zigzag. There is no homing in it and no move until something stops it or relative to where it is, since any of them would push the pen, which hangs 10 mm below the nozzle, into the board. Such a file drives blind on a printer that was switched off, let go of its motors, ran anything else, was stopped, or whose head or bed somebody pushed: whoever starts it has to know that none of this happened. A page may have more pens after the first; they are swapped as always.

**A time-lapse.** The A1's camera rides on the beam and the bed runs under it, so while it writes no two pictures are taken from the same place. With `photos`, the program goes to the place where every page ends (`Params.rest`, `load_z`) between two strokes, evenly over the writing, and stands still there for `STILL` (4) seconds: the camera sends a picture about every 2.5. A stop costs about 7 seconds with the way there and back, 8.5 at the careful speed. The first (the empty sheet, before the first pen) and the last (the finished page, where it ends anyway) are always there, on top of the number, and cost 4 seconds each. `"auto"` takes one for about every half minute of writing: at most a quarter longer, never more than 3 minutes, and at least 4 on a short page.

**Live progress.** The full-size A1 is reported to leave its line number at 0, so follow `layer_num`: the program sends `M73 L` with a new number every 6 seconds of writing and right after every wait, beside `M73 P` (percent) and `R` (minutes). `line_of_layer()` turns it into a line, `inked()` into ink, and between two marks run on with `at()`.

## How it works

- **Handwriting** (`sources/letter.py`): single-line fonts (`sources/fonts/`, open license). Every letter gets its own size, slant and slow bend, lines drift and end unevenly. The same `seed` gives the same page.
- **Forms** (`sources/form.py`): text becomes a single-line font at the same place, size and width. A rule shared by two boxes is drawn once. Dark bars become outlined boxes, gray is left out, a small logo becomes lines.
- **Lifts are the time.** A lift costs about 0.3 s because the A1's Z tops out at 30 mm/s and a pen is pressed 2.6 mm deep. So letters go back over their own ink where that saves a lift, ends that meet are joined, and the pen already moves sideways once it is clear of the paper.
- **Pens that soak** (gel, felt tip, marker) come down and go up along the line's first and last 1.5 mm, never standing still on the paper.
- **Program** (`plan.py`): every command comes from Bambu's own A1 programs, with their comment in capitals. Left out: heat, purge, wipe, bed mesh, vibration test, filament. The order is fixed: head up, 20 seconds to take out a forgotten pen, home X and Y, home Z on the bare tab behind the board, lift, wait for the pen at the front right, a test zigzag in the margin, wait, the page. The motors are never let go of.
- **Check** (`check.py`): only known commands with known values. No homing and no relative move once a pen can be in; a page that does not home must first go straight up. Nozzle, air ducts, holder, adapter and pen against board, rails, clips, hooks and the wiper pad on every move. Pen down only on the sheet, never dragged between strokes, never pushed further than it gives. What is drawn is the page, all of it and nothing else. It stands still only for a person, or for exactly those 4 seconds at the place where a page ends, up there.

## Settings that are not settled

The press of a felt tip was measured on the real printer (2026-12-31, a Paper Mate Flair: 1.35 mm skipped on the right half of the sheet, 2.6 to 2.8 was solid everywhere). A marker's is assumed from it, a gel's and a ballpoint's are calculated.

`M400 U1`, the printer's own pause, drives the head to the wiper at the left and is said to warm the nozzle. Files use timed waits instead, and `check()` refuses that pause until `params.json` has `holder.clears_wiper: true`.
