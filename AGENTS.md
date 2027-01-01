# AGENTS.md

Plotter Adapter turns a 3D printer into a pen plotter: a printed pen holder for the head, a printed board that holds the paper on the bed, and software that plans a page, checks it and sends it. The first printer is the Bambu Lab A1.

Setting it up or writing pages for someone? Read `docs/for-agents.md`. This file is about changing the repo.

## Where things are

```
printers/bambu-lab-a1/      everything that belongs to one printer
  params.json               every size, shared by the parts and the software
  cad/exports/README.md     every part with its picture and its downloads, for people who only want the files
    stl/                    print files, lying as they print
    step/                   every part where it sits, and the head and the board put together
    solidcraft/             the same parts as SolidCraft designs, made from the Python
  cad/source/               the parts, drawn in Python (CadQuery)
    parts.json              each part: name, use, material, version, variants, picture
  assembly/README.md        the assembly, step by step
  printer/                  our own model of the printer, its sizes with their source and error
  simulation/README.md      what the simulation says; the scripts are in source/
  VERSIONS.md               what each released set of parts holds
software/                   the planner and checker (Python package a1pen), for every printer
  app/                      Plotter Slicer, the Mac app
docs/for-agents.md          setting it up and writing pages, for an AI agent
```

Another printer is another folder in `printers/` with the same files.

## Rules

- **Never start a printer without a person beside it who said go.** Never home the height with a pen in the holder: the pen hangs below the nozzle and would be driven into the board.
- **Sizes live in `params.json` and nowhere else**, but for the printer's own, in `printer/sizes.json`. The parts and the software read the same numbers, so a part that changes size changes both.
- **Every page goes through `check()` before it is written or sent.** A page it refuses is wrong; never loosen the check to get a page through.
- **A part, a version and a variant name one geometry.** When a part's shape changes, bump its version with a message (`cad/source/versions.py bump PART major|minor|patch "why"`): major does not fit with the old one, minor fits but differs in a way you would want to know, patch is something nobody would notice. `cad/source/versions.py check` finds a change without a bump.
- **A released set is a tag** such as `bambu-lab-a1-v1`, with the parts zip on its GitHub release and a line in `VERSIONS.md`. A tag never moves; a fix is the next version.
- **Say what was tried.** Written on a real printer, simulated, or only drawn are three different things, and each page here says which one it is.
- Pictures are linked, never committed. Generated files are not committed, except those in `cad/exports/` and the printer's `stl/`, `a1.step` and `a1.json`.
- CadQuery, SolidCraft and trimesh never go into one Python process: two versions of OpenCASCADE in it can crash it. Pass files between runs.
- **A folder a visitor opens shows what they came for:** its README and the files to take. Code goes into a `source/` folder in it.
- Docs change in the same commit as what they describe. American spelling.
- Something wrong outside your task goes in an issue: what you tried, what happened, and what would have helped.
