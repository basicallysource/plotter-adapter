# Putting it together

Everything for the Bambu Lab A1, from printed parts to the first page. You need no glue and no soldering. The colors are only for the pictures: blue is always a screw.

![Every part with its name](https://assets.basically.website/web/plotter-adapter-parts-full-7b0f20c01b7f.jpg)

## What to print

**[Download the parts](https://github.com/basicallysource/plotter-adapter/releases/download/bambu-lab-a1-v1/plotter-adapter-bambu-lab-a1-v1.zip)**, or take the [STL files](../cad/stl). Each file already lies the way it prints.

PLA, 0.4 mm nozzle, 0.2 mm layers, 3 walls, 25% infill, no supports. The middle needs only 15% infill. The two hooks get 4 walls, 40% infill and a 3 mm brim.

| Part | File | How many | |
| --- | --- | --- | --- |
| Middle | `board-middle.stl` | 1 | 250 x 218 mm, nearly the whole bed |
| Front piece | `board-front.stl` | 1 | |
| Left rail, right rail, back rail | `rail-left.stl`, `rail-right.stl`, `rail-back.stl` | 1 each | |
| Left hook, right hook | `hook-left.stl`, `hook-right.stl` | 1 each | |
| Front clip | `clip.stl` | 3 | |
| Holder | `holder.stl` | 1 | the two thin blades are printed right into it |
| Clip-on back plate | `clip-on-plate.stl` | 1 | |
| Small clip | `latch.stl` | 2 | |
| Pen adapter | `adapter-thin.stl` | 1 per pen | pens 7 to 10.5 mm thick |
| | `adapter-medium.stl` | | pens 10 to 14.5 mm thick |
| | `adapter-thick.stl` | | pens 14 to 18.5 mm thick |
| Pad | `shoe.stl` | 1 per adapter | |
| Height stand | `gauge.stl` | 1 | sets how far the pen sticks out |
| Flat back plate | `plate.stl` | 0 | only for the [other mount](#the-other-mount-not-tried-yet) |

## What to get

- **21 M3 x 8 mm** socket head screws: 17 for the board, 4 for the holder
- **1 M5 socket head screw, 16 to 20 mm long**, for each pen adapter
- Hex keys: **2.5 mm** for M3, its long arm at least 40 mm, and **4 mm** for M5
- **Letter paper** (8.5 x 11 in), and **one sheet of thin card** cut to the same size, about 0.35 mm thick and never over 0.7 mm. A cereal box is about right.
- A pen, 7 to 18.5 mm thick where it is held

The screws cut their own thread in the plastic. Stop when they are snug.

## The board

### 1. Front piece onto the middle

![The front piece and the middle, face down, with five screws](https://assets.basically.website/web/plotter-adapter-step-01-front-piece-full-ffe1c5d446f3.jpg)

- Lay both on a flat table with the side that lay on the print bed facing **up**.
- Push the front piece against a short edge of the middle. Its two tongues reach over the middle.
- 5 M3 screws. They sit deep in the holes, so use the long arm of the key.

### 2. Rails

![The three rails around the board, with ten screws](https://assets.basically.website/web/plotter-adapter-step-02-rails-full-ebbe72303401.jpg)

- Turn the board over and let the front piece hang over the table's edge.
- The thin lips point inward, over the board. On the side rails, the end with a screw hole right at its tip goes to the back.
- 4 M3 screws in each side rail, 2 in the back rail.

### 3. Hooks

![Both hooks in place, and the three moves to get one on](https://assets.basically.website/web/plotter-adapter-step-03-hooks-full-a206c633eee2.jpg)

- Let the back edge hang over the table. Turn a screw in and leave 3.5 mm between its head and the board.
- Slide the hook up from below until the screw sits in its slot. The two toes point at each other.
- Tighten through the hole in the bend. The hole in the middle of the back edge stays empty.

## The holder

### 4. Holder onto its back plate

![Two small clips into the back plate, then four screws from behind](https://assets.basically.website/web/plotter-adapter-step-04-holder-full-d9ed7cb88dfc.jpg)

- Push the two small clips into the back plate from its smooth side.
- Lay the smooth side against the back of the holder.
- 4 M3 screws from behind.

### 5. The printer's front cover comes off

<img src="https://assets.basically.website/web/plotter-adapter-step-05-cover-full-a96af060120e.jpg" alt="The front cover of the print head, pulled off by its bottom edge" width="560">

- On the printer's screen, raise the head to about 10 cm above the bed. Let the nozzle get cold, then switch the printer off.
- Grab the front cover of the head by its bottom edge and pull it gently toward you. It is only clipped on.
- Keep it. For the next 3D print the holder and the board come off and the cover goes back on.

### 6. Hang the holder on the head

![The back plate hooks over the top of the head and swings in](https://assets.basically.website/web/plotter-adapter-step-06-hang-full-6af05e275278.jpg)

- Tilt it and hook the two tabs over the top edge of the head.
- Let the bottom swing in and press it gently. No pen in it yet.
- Look from above: both tabs must be hooked.

> **Known problem: the lower clips do not snap in.** One of them lands on a screw of the printer, and the plate stands about 2 mm off the head at the bottom. It hangs from the two tabs, and every page so far was written that way. Do not force it. See [issue 1](https://github.com/basicallysource/plotter-adapter/issues/1).

## On the printer

### 7. Board onto the bed

![The hooks go over the back edge of the bed, then the front comes down](https://assets.basically.website/web/plotter-adapter-step-07-board-on-bed-full-c100ce70aa1c.jpg)

- Leave the steel plate on the bed, with nothing on it.
- Hook the board over the back edge of the bed. The tab at the back of the steel plate sits between the two hooks.
- Lower the front until the board lies flat, with its front piece just in front of the steel plate.

> **Known problem: the board can drift.** The hooks hold it down, but it can shift by a few mm, mostly while you change the paper. The drawing then lands off center by as much. Push it back into place before each page. See [issue 2](https://github.com/basicallysource/plotter-adapter/issues/2).

### 8. Card and paper

![Card, then paper, slide in from the front, then three clips](https://assets.basically.website/web/plotter-adapter-step-08-paper-full-3363fa382dc4.jpg)

- Slide the card in from the front, then the paper on top of it, all the way to the back rail.
- Both long edges go **under the lips of the side rails**. Once, without that, a sheet slid 8 mm in the middle of a page.
- Push the three clips over the front edge, one at each end and one in the middle.

## The pen

### 9. Pad and screw

![The pad drops into the adapter with its hole toward the screw](https://assets.basically.website/web/plotter-adapter-step-09-pad-full-35b2bc52d0f3.jpg)

- Take the adapter that fits your pen. Turn the M5 screw in from the front until its tip just shows inside.
- Drop the pad in from the top and set it on the tip, its hole toward the screw.
- Slide the pen in between the pad and the V at the back. Tighten just enough that it still slides.

### 10. Set the height

![The adapter in the height stand, the pen's tip on the table](https://assets.basically.website/web/plotter-adapter-step-10-height-full-f9e30ea3414d.jpg)

- Put the stand on a flat table and slide the adapter down into it until its shoulder rests on top.
- Take the cap off and let the tip touch the table.
- Tighten the M5 screw. The pen stays in its adapter from now on.

### 11. Try the pen in the holder

![The adapter goes in 1 cm above its seat and slides down until it clicks](https://assets.basically.website/web/plotter-adapter-step-11-pen-full-86f531a63fea.jpg)

- Hold the adapter against the holder about 1 cm above its seat, then slide it down until it clicks.
- Push the pen up with a finger. It should rise about 4 mm and come back down by itself.
- **Now take it out again:** push it up past the click and pull it toward you.

> **The holder must be empty whenever the printer homes.** The pen hangs 10 mm below the nozzle and would be driven into the board.

### 12. The first page

<img src="https://assets.basically.website/web/plotter-adapter-photo-writing-full-fb55c9b66dd7.jpg" alt="The finished holder drawing with a felt tip pen" width="380">

- Set up the software and make a page: **[Plotter Slicer](../../../software/README.md)**.
- Start with nothing in the holder. It tells you when to put the pen in.
- Make the first page the test page `corners`, and keep a hand near the power switch.

## The other mount, not tried yet

![The flat plate with tape on its back, stuck onto the printer's own cover](https://assets.basically.website/web/plotter-adapter-other-mount-full-a4cea6664fc6.jpg)

A flat plate that sticks to the printer's own front cover, so nothing has to clip. It is drawn and printed, but **it has not been tried on a real printer**.

- In step 4, screw `plate.stl` to the holder instead of the clip-on plate, with the countersunk side away from the holder. Use M3 x 8 mm screws: 10 mm is too long here. The small clips are not needed.
- Skip step 5 and leave the printer's cover on. Clean it, then stick the plate to its face, the round window over the round bulge, with double-sided foam tape 1 mm thick, clear of the screw heads. The software counts on that thickness.
- The pen now stands 5.5 mm further forward, and the software has to know: choose "Flat plate, taped" under Options, Holder on, in the app, or add `--mount flat` on the command line.
