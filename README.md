# Plotter Adapter

Turn a 3D printer into a pen plotter. Made for the Bambu Lab A1.

> [!NOTE]
> **Have a Bambu Lab A1?** There is a new version of the parts that nobody has printed yet. [Print it and show us how it goes](https://github.com/basicallysource/plotter-adapter/pull/3).

![Left: a sunset drawn by a Bambu Lab A1 with a pen in the printed holder. Right: a rendering of the holder and the paper board](https://assets.basically.website/web/plotter-adapter-cover-side-by-side-full-e2872b057ccf.jpg)

A printed holder puts your pen on the print head, with spring loaded suspension printed right into it. A printed board holds the paper on the bed. The app, Plotter Slicer, turns a letter, a form or a drawing into pen strokes, checks that nothing gets hit, and sends them to the printer.

| The file | On paper |
| --- | --- |
| ![A line drawing with labels](https://assets.basically.website/web/plotter-adapter-drawing-file-full-99dcf95fb199.jpg) | ![The same drawing, on paper](https://assets.basically.website/web/plotter-adapter-finished-sheet-full-d67ccd75bd3b.jpg) |

## Build one

**[Download the parts](https://github.com/basicallysource/plotter-adapter/releases/download/bambu-lab-a1-v1/plotter-adapter-bambu-lab-a1-v1.zip)** (STL, STEP and SolidCraft), print them, then follow the **[assembly, step by step](printers/bambu-lab-a1/assembly/README.md)**.

![Every printed part, side by side, with its name](https://assets.basically.website/web/plotter-adapter-parts-full-7b0f20c01b7f.jpg)

![The holder on the printer, with a pen in it and paper on the board](https://assets.basically.website/web/plotter-adapter-hero-full-a31d7af62aae.jpg)

The pen hangs on two thin printed blades that bend, so it presses on the paper like on a spring:

![The pen in the air, and on the paper with the blades bent](https://assets.basically.website/web/plotter-adapter-suspension-full-7e3dd1b9add9.jpg)

It holds pens from 7 to 18.5 mm thick. Every part with its picture, as STL or STEP: [the parts](printers/bambu-lab-a1/cad/exports). They are [drawn in Python](printers/bambu-lab-a1/cad/source), with every size in one file.

## Draw something

<img src="https://assets.basically.website/web/plotter-adapter-sunset-timelapse-ab29482d2ce7.webp" alt="Time-lapse of a sunset being drawn" width="420">

![Plotter Slicer, halfway through drawing a wave](https://assets.basically.website/web/plotter-adapter-app-writing-full-1b43dcfd87e3.jpg)

[Set up Plotter Slicer](software/README.md), or point your AI agent at [docs/for-agents.md](docs/for-agents.md) and tell it what to draw.

## Where it stands

It drew its first pages on December 31, 2026. Two things need work: [the holder does not mount well to the head](https://github.com/basicallysource/plotter-adapter/issues/1), and [the paper board drifts on the bed](https://github.com/basicallysource/plotter-adapter/issues/2).
