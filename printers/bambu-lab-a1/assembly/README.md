# Putting it together

Everything for the Bambu Lab A1, from printed parts to the first page. You need no glue and no soldering. The colors are only for the pictures: blue is always a screw.

> **These parts are for pages from our own program only.** A normal 3D print would run into them: take the board and the holder off and put the printer's own front cover back first.

![Every part with its name](https://assets.basically.website/web/plotter-adapter-v2-parts-full-14c958069b77.jpg)

## What to print

**[Download the parts](https://github.com/basicallysource/plotter-adapter/releases/download/bambu-lab-a1-v2-beta1/plotter-adapter-bambu-lab-a1-v2-beta1.zip)**, or take [single parts](../cad/exports). Each file already lies the way it prints.

PLA, 0.4 mm nozzle, 0.2 mm layers, 3 walls, 25% infill, no supports. The four jaws get 4 walls and 40% infill. The back piece and the front shelf lie from corner to corner of the print bed and fit no other way, so do not let your slicer turn them. By the slicer's count the board takes about 91 g and 3 h 40 in all.

| Part | File | How many | |
| --- | --- | --- | --- |
| Back piece | `board-back.stl` | 1 | 220 x 218 mm, from corner to corner |
| Front shelf | `board-front.stl` | 1 | 207 x 207 mm, from corner to corner |
| Left front corner, right front corner | `front-corner-left.stl`, `front-corner-right.stl` | 1 each | |
| Jaw | `bed-jaw.stl` | 4 | all the same, 4 walls, 40% infill |
| Holder | `holder.stl` | 1 | the two thin blades are printed right into it |
| Front cover | `cover.stl` | 1 | |
| Clip-on back plate | `clip-on-plate.stl` | 1 | one plate for every A1 we expect |
| Pen adapter | `adapter-thin.stl` | 1 per pen | pens 7 to 10.5 mm thick |
| | `adapter-medium.stl` | | pens 10 to 14.5 mm thick |
| | `adapter-thick.stl` | | pens 14 to 18.5 mm thick |
| Height stand | `gauge.stl` | 1 | sets how far the pen sticks out |
| Flat back plate | `plate.stl` | 0 | only for the [other mount](#the-other-mount-not-tried-yet) |

## What to get

- **14 M3 x 8 mm** socket head screws: 8 for the board, 5 for the holder, 1 for the pen adapter. One more for every further adapter.
- Hex key: **2.5 mm**
- Calipers, if you have them
- **Letter paper** (8.5 x 11 in), and **one sheet of thin card** cut to the same size, about 0.35 mm thick and never over 0.7 mm. A cereal box is about right.
- A pen, 7 to 18.5 mm thick where it is held
- Only for the [other mount](#the-other-mount-not-tried-yet): double-sided foam tape, 1 mm thick

The screws cut their own thread in the plastic. Stop when they are snug.

## The board

Your printer's own steel plate is the board. A back piece and a front shelf clasp the bed's corners, and four tongues hold the sheet by its corners.

![The steel plate on its bed, with the back piece, the front shelf, two front corners, four jaws and eight screws around it](https://assets.basically.website/web/plotter-adapter-v2-board-names-full-c81f11964bb4.jpg)

> **New, and not tried on a real printer yet.** It fits our model of the printer, and its numbers are computed. Yours may be the first: tell us how it goes, good or bad, in [the pull request](https://github.com/basicallysource/plotter-adapter/pull/3).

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

> **New, and not tried on a real print head yet.** The back plate that clicks on is drawn from photos and a model of the head.

### Before step 4: free the slot in the back plate

<img src="https://assets.basically.website/web/plotter-adapter-v2-step-04-strip-full-a0ea72ed46f2.jpg" alt="The back plate's right side piece: a thin post in the middle of its slot to push out, a thin strip at its end, and an arrow: bend it outward" width="560">

Both are there only so that the slot prints without support.

- **Push the thin post out** of the slot, in the middle of the right side piece. A lever of the print head moves in that slot, so nothing may stay in it.
- **Bend that side outward once** by hand. The thin strip at the end of the slot comes loose with a small crack. That is meant to happen.

### 4. Holder, back plate and front cover

![The holder between its back plate and its front cover, three screws from behind and two from the front](https://assets.basically.website/web/plotter-adapter-v2-step-04-holder-full-4929f03f81d1.jpg)

- Push the part in the middle of the holder up with a finger. It moves about 4 mm and comes back down by itself.
- Lay the back plate against the back of the holder, its two side pieces pointing away from it. 3 M3 screws from behind.
- Lay the front cover on the front. 2 M3 screws, one at the top left and one at the bottom right.

### 5. The printer's front cover comes off

<img src="https://assets.basically.website/web/plotter-adapter-step-05-cover-full-a96af060120e.jpg" alt="The front cover of the print head, pulled off by its bottom edge" width="560">

- On the printer's screen, raise the head to about 10 cm above the bed. Let the nozzle and the bed get cold, then switch the printer off.
- Grab the front cover of the head by its bottom edge and pull it gently toward you. It is only clipped on.
- Keep it. For the next 3D print the holder and the board come off and the cover goes back on.

### Measure this for us

![Where A, B and C are on the print head, seen from the left, from the front and from the right](https://assets.basically.website/web/plotter-adapter-v2-measure-a-b-c-full-a165f17d5fa0.jpg)

You do not need this to go on: one plate clicks on every A1 we expect. But we know these three sizes only from photos and a model, and real ones help us. If you have calipers, now is the moment, with the cover off:

| | What | We think |
| --- | --- | --- |
| **A** | Width of the head, side to side | 53.0 mm |
| **B** | Front face back to the front edge of the window, on the left and on the right | 28.5 mm |
| **C** | Top edge down to the bottom edge of the window | 29.0 mm |

**B decides how tight it clicks.** The plate is made for 28.0 to 29.5 mm. A shorter B makes the click looser. From about 29.9 mm it does not click at all, and you notice that at once. Please send us all three, even if they are the same, in [the pull request](https://github.com/basicallysource/plotter-adapter/pull/3).

### 6. Hang the holder on the head

![Tilted, both tabs over the top edge, pushed in until both sides click, and off again with the two grips](https://assets.basically.website/web/plotter-adapter-v2-step-06-hang-full-bd22c1656f7e.jpg)

- No pen in it yet. Tilt it and hook the two tabs over the top edge of the head.
- Swing the bottom in and push until **both side pieces click**. Pull at it gently: it must not rock.
- Off again: pull the two grips outward with thumb and finger, about 2 mm, swing the bottom toward you and lift it off.
- **Take it off** when you go back to 3D printing, or when you will not draw for weeks. Plastic that stays bent eases off, and the click gets weaker.

> **It goes on by hand.** The round knob on the front of the head and the hotend below it are the places where it could touch. If it does not go on, stop, do not press harder, and send us a photo in [the pull request](https://github.com/basicallysource/plotter-adapter/pull/3).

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

![Push the bed and the head by hand, and look at the right front corner, at the back bar and at the lever in its slot](https://assets.basically.website/web/plotter-adapter-v2-step-09-check-by-hand-full-45902caa5f42.jpg)

**With the printer still off**, and again every time the board was off:

- Push the bed slowly all the way to the front and to the back, then the head all the way left and right. Nothing may touch, rub or catch.
- Stop where the right front corner passes the screen and look from above. Leave **more than 2 mm** between them. If there is less, turn the screen away.
- Push the head all the way right and look at the slot in the holder's right side piece. The head's small lever, the filament cutter's, must move freely in it. This is the tightest place of all.
- Bring the nozzle over the back bar and look from the side. The bar lies flat on the steel, and nothing on the head hangs lower than the nozzle.
- The first time the printer homes, the nozzle comes down on the bare steel about 2 cm behind that bar. Watch it, with a hand at the power switch.

> **If anything touches: stop, and leave the printer off.** Take a photo of the spot and send it to us in [the pull request](https://github.com/basicallysource/plotter-adapter/pull/3). Do not force it, and do not start a page.

### 10. Card and paper

![Card, then the sheet: back corners under their tongues, then the front corners, and out again through the finger hole](https://assets.basically.website/web/plotter-adapter-v2-step-10-paper-full-d234c6b2800f.jpg)

- The card goes in first and stays. Then the sheet, the same way.
- Push the two back corners under their tongues until the sheet stops.
- Bow the front a little and slide the front corners under their tongues, one at a time. A fingernail lifts a tongue.
- **All four corners are under their tongues** before a page starts. A loose sheet slides under the pen.
- Out again: push the edge up with a finger in the hole beside a front corner, and pull that corner out. Then the other one, then the whole sheet, while you hold the card down.

## The pen

### 11. Pen into its adapter

![The screw goes in from the front, the pen from above, and the clamp inside presses the pen back](https://assets.basically.website/web/plotter-adapter-v2-step-11-pen-into-adapter-full-e3cb7f1cb5c5.jpg)

- Take the adapter that fits your pen. The clamp inside is printed in place.
- 1 M3 screw from the front, only a few turns. The first turn frees the clamp.
- Take the cap off and slide the pen in from above, tip first. Tighten only lightly: the pen stays put, but slides when you push it.

### 12. Set the height

![The adapter in the height stand, the tip on the table, and the cap back on](https://assets.basically.website/web/plotter-adapter-v2-step-12-height-full-b24267533a1e.jpg)

- Put the stand on a flat table, its long side toward you. Put the adapter in about 5 mm above its seat, then slide it down until it clicks.
- With the cap off, let the tip touch the table. Then tighten the screw. The pen stays in its adapter from now on.
- The cap goes back on with the adapter on the pen. There is room for a cap that reaches 63 mm up from the tip.

### 13. Try the pen in the holder

![The adapter goes in just above its seat, slides down until it clicks, and comes out again upward](https://assets.basically.website/web/plotter-adapter-v2-step-13-try-the-pen-full-33a9d5b2bcde.jpg)

- With the printer still off, put the adapter into the opening of the front cover about 5 mm above its seat, then slide it down until it clicks.
- Push the pen up with a finger. It should rise about 4 mm and come back down by itself.
- **Now take it out again:** push it up past the click and pull it toward you.

> **The holder must be empty whenever the printer homes**, which it does at the start of a page. The pen hangs 10 mm below the nozzle and would be driven into the bed.

### 14. The first page

<img src="https://assets.basically.website/web/plotter-adapter-photo-writing-full-fb55c9b66dd7.jpg" alt="The finished holder drawing with a felt tip pen" width="380">

*Drawn with the first version of these parts.*

- Set up the software and make a page: **[Plotter Slicer](../../../software/README.md)**.
- With nothing in the holder, switch the printer on and start the page. The printer homes, then the head comes to the front and waits there for the pen.
- Make the first page the test page `corners`, and keep a hand near the power switch.

## Other kinds of adapter

![The plain adapter, the one for a heat insert and the one with magnets](https://assets.basically.website/web/plotter-adapter-v2-adapter-kinds-full-260daa7e8c6b.jpg)

The steps show the plain one. Its screw cuts its own thread, and it is all you need. The other two are only drawn, not tried:

- **Heat insert**: `adapter-insert-thin.stl`, `adapter-insert-medium.stl` or `adapter-insert-thick.stl`. The screw runs in a brass insert, Ruthex M3 x 5.7 mm, melted in from the front with a soldering iron.
- **Magnets**: `adapter-magnet-thin.stl`, `adapter-magnet-medium.stl` or `adapter-magnet-thick.stl`, always with `holder-magnet.stl` and `gauge-magnet.stl`. Magnets hold the pen instead of the click: 12 round ones, 5 x 3 mm, four in each part. Check which way each one pulls before you push it in.

## The other mount, not tried yet

![The flat plate with tape on its back, stuck onto the printer's own cover](https://assets.basically.website/web/plotter-adapter-other-mount-full-a4cea6664fc6.jpg)

A flat plate that sticks to the printer's own front cover, so nothing has to clip. It is drawn and printed, but **it has not been tried on a real printer**.

- In step 4, screw `plate.stl` to the holder instead of the clip-on plate, with the recessed screw holes facing away from the holder. Use M3 x 8 mm screws: 10 mm is too long here.
- Skip steps 5 and 6 and leave the printer's cover on. Clean it, then stick the plate to its face, the round window over the round bulge, with double-sided foam tape 1 mm thick, clear of the screw heads. The software counts on that thickness.
- The pen now stands 5.5 mm further forward, and the software has to know: choose "Flat plate, taped" under Options, Holder on, in the app, or add `--mount flat` on the command line.
