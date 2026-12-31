# The app: put a page on the sheet, watch the printer write it

<!-- human -->
Drop in a PDF, a drawing or a text, or type a letter. You see it on the sheet exactly as the pen will write it, and how long it takes. "Get ready" walks you through the board, the pen and a test line, in the one order that is safe. Then the page inks in on the screen in step with the machine.

A drawing in several colors is written pen by pen: it says when to swap, and which pen goes in. Your own pens go on a list, and a test page finds out how thick, how fast and how small each one writes.

Without a printer it practices: everything works the same against a printer that is not there, at one, five or twenty times the speed.
<!-- /human -->

It is a Mac app, "Pen Printer". One command builds it and puts it into /Applications, in place of an older one:

```sh
cd a1-pen/app/electron
npm install && node node_modules/electron/install.js    # once
npm run install-app
```

It refuses while a page is being written. The installed app carries its own copy of the engine and `params.json`, so a change
of either needs this again. It needs Python 3.11 from Homebrew with the packages in `requirements.txt`; if one is missing, its
window says which and how to get it.

To work on it, without building anything:

```sh
pip install -r a1-pen/app/requirements.txt
python a1-pen/app                                       # then open the address it prints
cd a1-pen/app/electron && npm start                     # the same in its own window
cd a1-pen/app && python -m pytest -q tests
```

It listens on 127.0.0.1 only and refuses requests from other websites; started by its window, from anyone else at all.

## Its folder

All that is this computer's own is in `~/Library/Application Support/Pen Printer` (for `python a1-pen/app`: `a1-pen/app/local`,
which git ignores; `--folder` picks another). Installing never touches it.

| file | what |
|---|---|
| `printers.json` | the printers to choose from, see below |
| `mounts.json` | what the holder of each is screwed to: `clip-on` (until told otherwise) or `flat`; under Options |
| `pens.json` | the pens, with all that was measured of them |
| `run.json`, `run.pickle` | the page under way, to find it again after a restart |
| `pages/films/` | the time-lapses, by day, time and page |
| `pages/lapse/` | the pictures of the page under way, until its film is made |
| `no-time-lapse` | there while the switch under Options is off |
| `pages/`, `pen-test.json`, `printer-chosen.json`, `window.json`, `app.log` | the page's file, the last pen test, the printer chosen, the window's place, what went wrong last |

## The real printer

A full-size A1 with LAN Only and Developer Mode on. `printers.json` lists them, readable by its owner only:

```json
[{ "name": "...", "serial": "039...", "host": "192.0.2.10", "access_code": "..." }]
```

The app offers them by name under Options, and practices until one is chosen. An entry without a code is asked for it once;
the codes are never logged and never reach the window. The first time, macOS asks whether Pen Printer may "find devices on
local networks", with Don't Allow as the marked button. It has to be Allow; after a No the switch is in System Settings,
Privacy & Security, Local Network. A No held when the app was built again; an Allow should too, which nobody has tried.

**Without the network**: "Save file" writes the page for a card. Nobody is asked anything then: the waits run out by themselves.

## Pens

A pen is its kind, color, barrel and three numbers for where its tip is. Its kind says how wide, how fast and how small it
writes until a pen test was read, and how far it is pressed unless it has a press of its own: a line that skips needs more. "Test pens" writes a strip for each of one to six pens and then asks about one thing at a
time, with that piece of the page on the screen; the engine turns the answers into numbers (`readings()`, `measured()`), and
plans, times and previews use them from then on. Two colors of a drawing given to the same pen are drawn in one go. The words
"Lines too fine" and "Letters too small" beside a pen are the engine's `notes()`.

## The next page with the same pen

Homing needs the pen out. But the motors stay on after a page and hold the place, so a page that begins with the pen that is
in can go on from there: "Same pen, next page". New sheet in, hands clear, and it writes.

The app offers it only while there is no doubt. The run that is done goes on watching the printer, and any of these ends the
offer for good: the page was stopped or paused, the printer showed a fault, any other job ran (the same page started at the
printer's own screen too), an axis is no longer homed (`home_flag`), the link was lost at any time since the page began (a
printer switched off and on looks like that), the app was closed, the printer was linked anew, or its holder went onto
another plate. It looks again right before it sends the page, and once more before it starts it.

What no printer can tell is whether somebody pushed the head or the bed. So the person is asked, and "Not sure" homes, with
the pen out. Such a page is taken off the card when it is over, and "Save file" never writes one: started later from the
printer's own screen it would drive blind.

## The time-lapse

Every page is filmed by the printer's own camera, unless the switch under Options is off. The camera sends a picture about
every 2.5 seconds, but from the moving beam, over the moving bed. So the page is planned with stops (`photos` in the engine),
and `lapse.py` keeps the pictures that come while the printer's newest mark is that of a stop. Some of those are still from
the way there or back: `film.py` keeps the ones that look like each other across the stops, takes the stripes of the
room's lamps out of them, and lets each come in over the one before, all in about 5 seconds, the last one held for 2 more (H.264, by PyAV, which brings its own encoder).
Then the single pictures are deleted. A page that was stopped has a film up to there.

The camera is only a guest. If it does not answer before the page is sent, the page is planned again without the stops. If it is
lost later the page is written as planned, and the app tries the camera again every 2 seconds. Either way it says so in one
line when the page is done. A page for a card and a rehearsal have no stops.

## How it is laid out

| where | what |
|---|---|
| `__main__.py` | the command |
| `penapp/server.py` | the local web server: passes words between the window and the app |
| `penapp/app.py` | one page, one printer, at most one run |
| `penapp/page.py`, `pens.py`, `picture.py` | the page being set up, the pens and what was measured of them, the numbers the browser draws from |
| `penapp/printers.py` | the printers by name, and which one is chosen |
| `penapp/run.py` | the steps, in their only order; stopping; what the printer's words mean for them |
| `penapp/lapse.py`, `film.py` | the pictures of a page; the film from them |
| `penapp/timeline.py`, `follow.py` | what second of the program each mark stands for, and where the machine is now |
| `penapp/printer/` | the real protocol: `link.py` (MQTT), `files.py` (FTP in TLS), `camera.py` (pictures in TLS), `report.py` (its state, folded from partial messages) |
| `penapp/practice/` | the printer that is not there: a broker, a card, a camera, and a machine that runs the file line by line and notes what would have broken |
| `penapp/engine.py` | the one place that imports `a1-pen/software` |
| `web/` | the window: plain modules, no build. `ink.js` draws every piece of ink on the graphics card |
| `electron/` | its own window: `main.js` starts the server, hands it a new key each time, shows it and ends it; `build.mjs` builds and installs |
| `tests/alone.py` | the practice printer in a process of its own, to close and open the app while it writes |
| `design-system.md` | how it looks, and why |

## Talking to the printer

**The whole page is one file on the printer's card.** The waits for a person are inside it. A stream of lines would stop
with the pen on the paper whenever the network does; a file does not notice. The app sends five things while it runs:
start, pause, resume, stop, and one line that lifts the pen.

**Where it is** comes from `layer_num` and `mc_percent`. The file announces both itself (`M73 L` every few seconds of
writing, the line the maker's own A1 files use to "update layer progress"), so the app knows the exact second each stands for. `mc_print_line_number` would be finer, but on the full-size A1
it is reported to stay 0; the app uses it if it moves. Between two marks the clock runs at the pace the machine has shown,
never far past a mark that has not come, never past a wait it is not known to be over. Reports come about once a second and
carry only what changed.

**Waits.** The file waits a fixed time (`G4`) and goes on by itself. Someone must answer in the app before that, or the job is
stopped six seconds before the wait ends; so the window asks before it closes while a wait is still to come. The other kind, `M400 U1` until Resume, works too, but the printer then parks its
head at the far left and warms the nozzle; the engine allows it only once the holder is known to clear the wiper there.

**Stop** sends `G90`, a lift to the height that clears everything, and a rest of some seconds, all in one command between two
lines of the file; then `stop`; then the lift again. Without the rest the next stroke could bring the pen down before the stop
arrives. The printer's own pause is not part of it, for the reason above. With no link it keeps trying until the
link is back, says to press Stop on the printer's own screen, and can be told to let go.

**Before a start** it refuses, in words: no link, wrong code, another model (by the serial), signed commands only, a job
running, a fault on show, no card, a nozzle over 50 °C. The program is checked again at that moment, and the file is read back
to see that it holds the lines that were checked.

**While it runs** it switches the heaters off whenever the printer has switched one on, and stops if the nozzle stays warm. If
a wait was ignored it stops at once. If another job appears on the printer it only says so, and never touches it.

**If the app is closed** the printer writes on. The next start of the app finds the run again from `run.json`. If the
printer lost it meanwhile (a power cut), the app says so and offers to go on from about where it was.

**After a stop** the page can go on from the stroke where it was, on the same sheet: a new file from that stroke on, through
all the steps again, because the printer has to find its height again without a pen. A slider corrects the place by eye.

## Not proven on a real machine yet

Everything above holds against the practice printer. Only the real one can show:

- That "Same pen, next page" is offered: whether `home_flag`, `gcode_state` FINISH and the link stay as they are after a page,
  and how long the motors stay on by themselves. The files themselves have run there.
- That it does not mind when the file of the page it has just finished is taken off its card.
- That `layer_num` follows `M73 L` while the page is written. If not, the app stops the job at the first wait nobody answered.
- That a line sent in the middle of a file runs between two of its lines (the lift before a stop depends on it).
- Where the head goes when a job is stopped, and whether the holder fits there.
- How early the marks arrive, seen against the pen.
- The time-lapse: that a picture falls into every stop, with marks that arrive late and a camera that sometimes takes 5 seconds;
  that the camera goes on sending beside the app's other link, for a whole page; that it is on at all (it has a switch on the
  printer's screen). The film itself was made from real pictures of a real page.
- What a printer does with one connection too many. The words for it show when it hangs up before the first word.
