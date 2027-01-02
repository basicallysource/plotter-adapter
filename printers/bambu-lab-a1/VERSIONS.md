# Versions

Every released set of parts for the Bambu Lab A1, newest first. Each is a tag with a zip of print files, STEP files and SolidCraft designs on its [release](https://github.com/basicallysource/plotter-adapter/releases). What changed in a single part is in [`cad/source/parts.json`](cad/source/parts.json).

## bambu-lab-a1-v2-beta1, January 1, 2027

Drawn again after the first real pages. Nobody has printed it yet: fit and forces are computed on a model of the printer.

**New**

- The clip-on back plate reaches around both sides of the head and clicks in behind it, in place of the two small clips that did not seat.
- A front cover closes the holder. Three screws hold the back plate, not four.
- The pen adapter is one smooth piece with its clamp printed inside, and the pen's cap goes on with the adapter in place.
- The height stand no longer tips over.
- The paper board is about a third of the plastic (91 g, was 278 g), prints in 3 h 40 in place of 9 h, and has a stop at the side as well as at the back.
- One kind of screw everywhere: M3 x 8.
- Two other kinds of adapter: for a heat insert, and with magnets.

**Not known yet**

- Whether the back plate clicks on a real print head. It fits if the window in the head's side starts 28.0 to 29.5 mm behind its front face.
- Everything else that only a printed set can show. [Print one and tell us](https://github.com/basicallysource/plotter-adapter/pull/3).

## bambu-lab-a1-v1, December 31, 2026

The first release: 15 parts, three sizes of pen adapter, two back plates. All parts are 1.0.0 except the two hooks, which are 2.0.0: version 1 left no room to get the screw in.

**Tried:** a printer wrote its first real pages with it on December 31, 2026, with one pen, a Paper Mate Flair, and the clip-on back plate.

**Known problems**

- The clip-on back plate hangs well on the head's two top pegs, but its two small clips do not seat: one lands on a screw head of the printer. A rubber band around the head held it on.
- The board can shift by a few mm on the bed, for example when the paper is changed. The hooks hold it down, not in place.
- The sheet must be under both side rails and held by the front clips. Once, without the rails, it slid 8 mm in the middle of a page.

**Not tried:** the flat back plate.
