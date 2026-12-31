# A pen for the Bambu Lab A1

<!-- human -->
A holder on the A1's own front cover (a flat plate taped to its face, the holder screwed to that), a board for a sheet of letter paper, and software that writes letters, forms and drawings with any pen.

## Writing a page

1. Plate on the printer, board on the plate, card and paper on the board, clips on. Holder on the head, **no pen in it**.
2. Turn a page into a file: `python -m a1pen write letter.txt --out letter.gcode.3mf` in `software/`. It says how long it takes, and refuses if anything could be hit.
3. Run the file on the printer like any print, with the filament unit, timelapse and bed leveling off, at standard speed.
4. The head lifts and waits 20 seconds. If a pen is still in, take it out now. Then the printer finds its corners.
5. The head comes to the front right and waits two minutes. Slot the pen in until it stops, and take your hands away.
6. It draws a small zigzag in the margin and waits 45 seconds. If the line is solid, do nothing. If not, stop the print.
7. It writes. At the end the bed comes forward: take the pen out first, then the page.

**Another page with the same pen:** leave the pen in and change the sheet without pushing the head or the bed. The motors stay on and hold the place, so the next page starts at once, without homing. The app offers it ("Same pen, next page") as long as nothing else happened to the printer; if you are not sure, let it home with the pen out.

**A time-lapse:** the app makes one of every page with the printer's own camera. The pen stops now and then for a picture, which makes a page up to a quarter longer. A switch under Options turns it off.

**If you stop it or the power goes:** lift the head on the printer's screen, take the pen out, and answer No if it offers to go on. The page can go on from any stroke with `--start-at`, as long as the paper has not moved.

**Several colors:** each color in the drawing is a pen. When one is done the head comes to the front right and waits two minutes: swap the pen, and it goes on. Try `software/examples/hills.svg` with an orange, a blue and a green felt tip.

**What a pen can do:** write the page `pens` with up to six of them. Its lines show how wide each one writes, how fast it stays clean, how small its letters can be and whether it blots.

**The first time with a new pen:** write the test page `corners`, measure how far the frame is from the paper's edges (it should be 25 mm), and write the page `heights` to find how low the pen hangs. If its line skips, give it more press, 0.2 mm at a time: a felt tip needed 2.6 to 2.8 mm.
<!-- /human -->

- `params.json`: every size, shared by the parts and the software.
- `software/`: pages to files. `simulation/`: a pretend printer that runs them. `app/`: the same with a screen. `cad/`, `print/`: the parts.
