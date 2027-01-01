# Putting it together

Everything for the Bambu Lab A1, from printed parts to the first page. You need no glue and no soldering. The colors are only for the pictures: blue is always a screw.

![Every part with its name](https://assets.basically.website/web/plotter-adapter-parts-full-7b0f20c01b7f.jpg)

## What to print

**[Download the parts](https://github.com/basicallysource/plotter-adapter/releases/download/bambu-lab-a1-v1/plotter-adapter-bambu-lab-a1-v1.zip)**, or take [single parts](../cad/exports). Each file already lies the way it prints.

PLA, 0.4 mm nozzle, 0.2 mm layers, 3 walls, 25% infill, no supports. The four jaws get 4 walls and 40% infill. The back piece and the front shelf lie from corner to corner of the print bed and fit no other way, so do not let your slicer turn them. By the slicer's count the board takes about 91 g and 3 h 40 in all.

| Part | File | How many | |
| --- | --- | --- | --- |
| Back piece | `board-back.stl` | 1 | 220 x 218 mm, from corner to corner |
| Front shelf | `board-front.stl` | 1 | 207 x 207 mm, from corner to corner |
| Left front corner, right front corner | `front-corner-left.stl`, `front-corner-right.stl` | 1 each | |
| Jaw | `bed-jaw.stl` | 4 | all the same, 4 walls, 40% infill |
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

- **12 M3 x 8 mm** socket head screws: 8 for the board, 4 for the holder
- **1 M5 socket head screw, 16 to 20 mm long**, for each pen adapter
- Hex keys: **2.5 mm** for M3, its long arm at least 40 mm, and **4 mm** for M5
- **Letter paper** (8.5 x 11 in), and **one sheet of thin card** cut to the same size, about 0.35 mm thick and never over 0.7 mm. A cereal box is about right.
- A pen, 7 to 18.5 mm thick where it is held
- **A rubber band** that sits tight around the print head
- Only for the [other mount](#the-other-mount-not-tried-yet): double-sided foam tape, 1 mm thick

The screws cut their own thread in the plastic. Stop when they are snug.

## The board

Your printer's own steel plate is the board. A back piece and a front shelf clasp the bed's corners, and four tongues hold the sheet by its corners.

![The steel plate on its bed, with the back piece, the front shelf, two front corners, four jaws and eight screws around it](https://assets.basically.website/web/plotter-adapter-v2-board-names-full-c81f11964bb4.jpg)

> **New, and not tried on a real printer yet.** It fits our model of the printer, and its numbers are computed. Yours may be the first: tell us how it goes, good or bad, in [an issue](https://github.com/basicallysource/plotter-adapter/issues/new).

### 1. Jaws on the back piece

![Two jaws go up into the back piece, one screw each from above](https://assets.basically.website/web/plotter-adapter-v2-step-01-back-piece-full-c2df1aa3ff3a.jpg)

- Lay the back piece with its smooth side up.
- Push a jaw up between the two walls at each end, its long arm on the side of the tongues.
- 1 M3 screw into each from above, **4 turns and no more**. The jaws must hang loose, so that they fit around the bed later.

### 2. Front corners on the shelf

![The left and the right front corner on the front shelf, with four screws](https://assets.basically.website/web/plotter-adapter-v2-step-02-front-shelf-full-e92d5e64654b.jpg)

- Lay the front shelf with its smooth side up and its wider end to the left.
- Put the left and the right front corner on its two ends.
- 2 M3 screws into each, from above, snug.

### 3. Jaws on the front corners

![Two jaws go up into the front corners, one screw each from above](https://assets.basically.website/web/plotter-adapter-v2-step-03-front-jaws-full-35ea169a32e9.jpg)

- Push a jaw up from below at each end, its long arm pointing away from the shelf.
- 1 M3 screw into each from above, again only **4 turns**.

## The holder

### 4. Holder onto its back plate

![Two small clips into the back plate, then four screws from behind](https://assets.basically.website/web/plotter-adapter-step-04-holder-full-0dfbc709b6b0.jpg)

- Push the two small clips into the back plate from its smooth side, the barb at the tip pointing up. They are meant to hold the bottom to the head, and do not do that well yet: see step 6.
- Lay the smooth side against the back of the holder.
- 4 M3 screws from behind.

### 5. The printer's front cover comes off

<img src="https://assets.basically.website/web/plotter-adapter-step-05-cover-full-a96af060120e.jpg" alt="The front cover of the print head, pulled off by its bottom edge" width="560">

- On the printer's screen, raise the head to about 10 cm above the bed. Let the nozzle and the bed get cold, then switch the printer off.
- Grab the front cover of the head by its bottom edge and pull it gently toward you. It is only clipped on.
- Keep it. For the next 3D print the holder and the board come off and the cover goes back on.

### 6. Hang the holder on the head

![The back plate hooks over the top of the head and swings in](https://assets.basically.website/web/plotter-adapter-step-06-hang-full-6af05e275278.jpg)

- Tilt it and hook the two tabs over the top edge of the head.
- Let the bottom swing in and press it gently. No pen in it yet.
- Look from above: both tabs must be hooked.
- Wrap the rubber band around the head, right at the back plate's rim. The lever on the head's right side must stay free.

> **Known problem: the two small clips do not snap in.** One of them lands on a screw of the printer, and the plate stands about 2 mm off the head at the bottom. It hangs from the two tabs. A rubber band helps hold it on: every page so far was drawn that way. Do not force the clips. See [issue 1](https://github.com/basicallysource/plotter-adapter/issues/1).

## On the printer

### 7. Back piece onto the bed

![The back piece slides onto the bed from behind, then two screws are tightened](https://assets.basically.website/web/plotter-adapter-v2-step-07-back-on-the-bed-full-99d7e1534330.jpg)

- The printer is **off**. Leave the steel plate on the bed, with nothing on it. Push the bed all the way back by hand and work from behind the printer.
- Slide the back piece on from behind, its back edge a little higher, the jaws under the bed.
- Push until it stops. A printed spring on its right side keeps it against the left side of the bed.
- Tighten both screws until they are snug. More does not hold better.

### 8. Front onto the bed

![The front shelf slides onto the bed from the front, then two screws are tightened](https://assets.basically.website/web/plotter-adapter-v2-step-08-front-on-the-bed-full-a1892b67efe2.jpg)

- Push the bed all the way to the front. Hold the shelf flat and slide it on, the jaws under the bed.
- Push until it stops in front of the steel plate, then tighten both screws.
- To take the board off again, for a 3D print: loosen the four jaw screws by two turns. The front comes off forward. The back piece comes off backward, its back edge lifted a little.

### 9. Check by hand, before anything moves by itself

![Push the bed and the head by hand, and look at the right front corner and at the back bar](https://assets.basically.website/web/plotter-adapter-v2-step-09-check-by-hand-full-908fc4064623.jpg)

**With the printer still off**, and again every time the board was off:

- Push the bed slowly all the way to the front and to the back, then the head all the way left and right. Nothing may touch, rub or catch.
- Stop where the right front corner passes the screen and look from above. Leave **more than 2 mm** between them. If there is less, turn the screen away.
- Bring the nozzle over the back bar and look from the side. The bar lies flat on the steel, and nothing on the head hangs lower than the nozzle.
- The first time the printer homes, the nozzle comes down on the bare steel about 2 cm behind that bar. Watch it, with a hand at the power switch.

> **If anything touches: stop, and leave the printer off.** Take a photo of the spot and send it to us in [an issue](https://github.com/basicallysource/plotter-adapter/issues/new). Do not force it, and do not start a page.

### 10. Card and paper

![Card, then the sheet: back corners under their tongues, then the front corners, and out again through the finger hole](https://assets.basically.website/web/plotter-adapter-v2-step-10-paper-full-d234c6b2800f.jpg)

- The card goes in first and stays. Then the sheet, the same way.
- Push the two back corners under their tongues until the sheet stops.
- Bow the front a little and slide the front corners under their tongues, one at a time. A fingernail lifts a tongue.
- **All four corners are under their tongues** before a page starts. A loose sheet slides under the pen.
- Out again: push the edge up with a finger in the hole beside a front corner, and pull that corner out. Then the other one, then the whole sheet, while you hold the card down.

## The pen

### 11. Pad and screw

![The pad drops into the adapter with its hole toward the screw](https://assets.basically.website/web/plotter-adapter-step-09-pad-full-35b2bc52d0f3.jpg)

- Take the adapter that fits your pen. Turn the M5 screw in from the front until its tip just shows inside.
- Drop the pad in from the top and set it on the tip, its hole toward the screw.
- Slide the pen in between the pad and the V at the back. Tighten only lightly: the pen stays put, but slides when you push it.

### 12. Set the height

![The adapter in the height stand, the pen's tip on the table](https://assets.basically.website/web/plotter-adapter-step-10-height-full-f9e30ea3414d.jpg)

- Put the stand on a flat table and slide the adapter down into it until its shoulder rests on top.
- Take the cap off and let the tip touch the table.
- Tighten the M5 screw. The pen stays in its adapter from now on.

### 13. Try the pen in the holder

![The adapter goes in 1 cm above its seat and slides down until it clicks](https://assets.basically.website/web/plotter-adapter-step-11-pen-full-86f531a63fea.jpg)

- With the printer still off, hold the adapter against the holder about 1 cm above its seat, then slide it down until it clicks.
- Push the pen up with a finger. It should rise about 4 mm and come back down by itself.
- **Now take it out again:** push it up past the click and pull it toward you.

> **The holder must be empty whenever the printer homes**, which it does at the start of a page. The pen hangs 10 mm below the nozzle and would be driven into the board.

### 14. The first page

<img src="https://assets.basically.website/web/plotter-adapter-photo-writing-full-fb55c9b66dd7.jpg" alt="The finished holder drawing with a felt tip pen" width="380">

- Set up the software and make a page: **[Plotter Slicer](../../../software/README.md)**.
- With nothing in the holder, switch the printer on and start the page. The printer homes, then the head comes to the front and waits there for the pen.
- Make the first page the test page `corners`, and keep a hand near the power switch.

## The other mount, not tried yet

![The flat plate with tape on its back, stuck onto the printer's own cover](https://assets.basically.website/web/plotter-adapter-other-mount-full-a4cea6664fc6.jpg)

A flat plate that sticks to the printer's own front cover, so nothing has to clip. It is drawn and printed, but **it has not been tried on a real printer**.

- In step 4, screw `plate.stl` to the holder instead of the clip-on plate, with the recessed screw holes facing away from the holder. Use M3 x 8 mm screws: 10 mm is too long here. The small clips are not needed.
- Skip step 5 and leave the printer's cover on. Clean it, then stick the plate to its face, the round window over the round bulge, with double-sided foam tape 1 mm thick, clear of the screw heads. The software counts on that thickness.
- The pen now stands 5.5 mm further forward, and the software has to know: choose "Flat plate, taped" under Options, Holder on, in the app, or add `--mount flat` on the command line.
