# How the app looks

<!-- human -->
A sheet of paper on a desk, and one column of words beside it. White, black and the blue of a ballpoint. The drawing is the only thing that is allowed to be beautiful; everything else keeps still.
<!-- /human -->

Every color and size is a token in `web/css/tokens.css`, light and dark. Add one there before using a new one.

- **Two places.** The stage (the sheet, or the machine from above) and the panel. The stage never changes its size or place
  while a page is written; the panel's foot always holds the time, one line of note, and the buttons, at fixed heights.
- **Nothing shifts.** Numbers have fixed-width digits and their own box. A note that is not there keeps its place.
- **One accent**, `--accent`: the one thing to press, the current step, what is lit on the machine. Red (`--bad`) only for
  what is wrong, and for ink that lies out of reach.
- **One primary button** at a time, always at the bottom right. What it does is on it: "Pen is in", never "OK". Beside it the
  way out: Cancel, Stop, No.
- **A pen is always shown by its stroke**, in its color and width, with its name beside it: in lists, in the steps, in "Out" and
  "In" of a swap. A color of the page is a dot with its number. What a pen will not do well is said beside it in red, in three
  words.
- **A sheet asks one thing.** The question on top, the piece of the page it is about, the choices under it, one line on what the
  choice means. Its way out is at the bottom left, the next step at the bottom right.
- **In its own window** the stage keeps 44 at the top for the Mac's three buttons, and can be moved by that strip and by the row
  with the printer's name.
- **The stage is the picture.** A step lights its own thing on the machine instead of describing it. The words are a title
  of a few words and at most two short lines.
- **Ink is true to size and color.** Width and color are the chosen pen's. Ink out of reach is red. Fresh ink is a little
  darker for a second. What is not written yet is pale gray.
- **Sizes**: text 13, small 12, titles 15 and 20, the time 30. Rows 30 high, 8 between things, 20 at the edges, corners 7.
  The system's own font.
- **Focus** shows a ring for the keyboard only. Nothing looks chosen unless it is: a drawing shows its handles after a click.
- **Every overlay has a visible way out**, and Escape.
- **Movement** only when it shows something: the way from one view of the sheet to another (0.7 s), and the machine itself.

Look at every change in the app's own window (`PLOTTER_SLICER_HIDDEN=1` draws it without showing it) at 1440 x 900 and at its
smallest, 860 x 640, light and dark, with a long letter, a page out of reach, three colors, no link, and a stop.
