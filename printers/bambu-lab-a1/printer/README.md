# The printer

Our own model of the Bambu Lab A1, drawn to fit parts to it. It is true where a part of ours touches the printer or passes close by, and simple everywhere else: no belts, no wiring, no insides.

**Nothing in it has been measured on a real A1 yet.** Most sizes were read off a hobbyist's model of a real one, which is not in this repository. Measure before you trust a fit to a tenth of a millimeter.

| File | What it is |
| --- | --- |
| `sizes.json` | every size in mm, where it comes from and by how much it may be off |
| `a1.py` | the 16 parts, drawn from those sizes |
| `stl/` | each part, in the frame it moves with |
| `a1.step`, `a1.json` | the whole printer as STEP and as a [SolidCraft](https://solidcraft.io) design, nozzle at X 128, Y 128, 100 mm over the plate |

`../simulation/clearance.py` runs on `stl/`.

## How far a size may be off

| What | From | Expected error |
| --- | --- | --- |
| Whole printer, 385 x 410 x 430 mm | published by the maker | 2 mm |
| Where the nozzle can go | published by the maker, and the printer's own start program | 0.5 mm |
| Head: front, sides, top edge, window in each side, fan cover, knob | reference model; front view checked against the maker's photo | 0.5 mm |
| Pockets in the head's top edge | reference model; the printed tabs hang well in them | 0.3 mm |
| Filament cutter's lever, and the post on the beam that presses it | reference model | 1 mm |
| Front cover | reference model, checked against the maker's photo | 0.5 mm |
| Air ducts | reference model | 0.7 mm |
| Hotend, filament hub, cable plug | reference model | 1 mm |
| Beam and its rail | reference model | 0.5 mm, rail 0.3 mm |
| Motor's housing, wiper | reference model | 1 mm |
| Bed, its edges and corners, and the two stoppers behind it | reference model | 0.5 mm |
| Steel plate, its front lip and its tab | reference model | 0.5 mm |
| Shelves behind the bed | reference model | 1 mm |
| Uprights, base | reference model | 1 mm, 1.5 mm |
| Screen | reference model; it turns and tilts | 3 mm |

As drawn, the printer is 383 mm wide over its feet, 410 mm deep and 429 mm high with its rubber feet. The maker says 385 x 410 x 430.

## Compared with the reference model

`compare.py` cuts both models at the same places and measures from outline to outline. The largest distance on each cut, in mm:

| Where parts of ours touch or pass | Largest difference |
| --- | --- |
| Head's front face, sides, top edge and its pockets | 0.1 |
| Window in the head's sides: edges, inside | 0.2 |
| Cutter's lever | 0.2 |
| Post that presses the lever | 0.3 |
| Fan cover on the left side | 0.4 |
| Front cover: outline, dome over the knob | 0.1, 0.6 |
| Bed's corners, edges and underside | 0.2 |
| Bed's stoppers | 0.3 |
| Steel plate: outline, front lip and its two openings, tab | 0.4 |
| Shelves behind the bed | 0.4 |
| Beam, front of the rail | 0.1, 0.4 |
| Motor's housing | 0.5 |
| Base under the bed | 0.5 |
| Uprights | 0.8 |
| Air ducts (some rounded corners left out) | 1.1 |
| Wiper | 1.9 |

Simpler than the real thing on purpose, so further off: the knob (2.3), the ribs on the hotend's sock (2.7) and the hinge behind the screen (2.9, and it moves).

That is how well our drawing follows the reference, not how well either follows your printer.

The clearance study gives the same answers with both. Wherever there are less than 10 mm of air they agree to 0.1 mm, but for one place where ours says 0.4 mm less. Nowhere does ours say more than 0.1 mm too much.

## Frames

x points right, y back, z up.

| Moves with | Parts | Counted from |
| --- | --- | --- |
| the head | `head` `cover` `lever` `knob` `hotend` `ducts` `hub` `plug` | the nozzle's tip |
| the beam | `beam` `left-end` `right-end` | x as the printer counts X; y and z from the nozzle's tip |
| the bed | `bed` `plate` | x and y as the printer counts them; z from the top of the steel plate |
| nothing | `uprights` `base` `screen` | x as the printer counts X; y from the nozzle's tip; z from the top of the steel plate |

`a1.offset(frame, nozzle)` says how far to move a part for a given place of the nozzle.

## Changing a size

Measured something? Put it in `sizes.json`, with `"from": "measured"` and the error of your calipers, and build again:

```sh
uv run --no-project --python 3.11 --with cadquery python build.py out
uv run --no-project --python 3.11 --with solidcraft python ../cad/solidcraft_designs.py out .
```

The first writes `stl/` and `a1.step`, the second makes `a1.json` from it. Keep CadQuery, SolidCraft and trimesh in separate Python runs, as here: they can bring different versions of the same library, which crashes.

Some sizes of the head stand in `../params.json` as well, because the back plate is drawn from them. `build.py` stops when the two disagree.

The printer with our parts on it, as one STEP:

```sh
cd ../cad && uv run --no-project --python 3.11 --with cadquery python export.py ../printer/out/parts
cd ../printer && uv run --no-project --python 3.11 --with cadquery python with_parts.py out/parts out/whole.step
```
