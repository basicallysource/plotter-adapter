"""python -m a1pen write letter.txt --speed normal --out letter.gcode.3mf"""
import argparse
import json
import time
from dataclasses import replace

from . import MOUNTS, PENS, SPEEDS, check, fit, load, notes, package, params, plan
from .params import MOUNT


def main():
    p = argparse.ArgumentParser(prog="a1pen")
    p.add_argument("what", choices=["write", "time"], help="write: make the file. time: only say how long it takes at each speed")
    p.add_argument("source", help="a .txt, .pdf or .svg file, or one of the test pages: corners, heights, cross, pens")
    p.add_argument("--speed", default="normal", choices=list(SPEEDS))
    p.add_argument("--pen", choices=list(PENS), help="the kind of pen, when there is only one")
    p.add_argument("--out", help="the file to write, ending in .gcode.3mf")
    p.add_argument("--start-at", type=int, default=0, help="go on from this stroke, after a stop")
    p.add_argument("--waits", default="timed", choices=["timed", "button"])
    p.add_argument("--air", type=float, default=0.0, help="write this many mm above the paper: a first try")
    p.add_argument("--homed", action="store_true", help="the page before this one is done, nothing has moved since, and its pen is still in: write without homing")
    p.add_argument("--photos", type=lambda n: n if n == "auto" else int(n), help="stop this many times for a picture by the printer's camera, or auto")
    p.add_argument("--mount", default=MOUNT, choices=list(MOUNTS), help="what the holder is screwed to: the plate that clips on (the default), or the flat one taped to the cover")
    p.add_argument("--params", help="another params.json")
    p.add_argument("--set", action="append", default=[], metavar="NAME=VALUE", help="an option of the source, such as hand=print or size_mm=2.6")
    a = p.parse_args()
    options = {}
    for item in a.set:
        name, value = item.split("=", 1)
        try:
            options[name] = json.loads(value)
        except ValueError:
            options[name] = value
    setup, began = params(a.params, a.mount), time.time()
    job = load(a.source, **options)
    if a.pen and len(job.pens) == 1:
        job.pens = [replace(PENS[a.pen], color=job.pens[0].color)]
    before = job
    job, scale = fit(job, setup)
    if job is not before:
        print(f"the page goes closer to the edge than the pen can: moved, at {100 * scale:.1f} % of its size")
    print(f"{job.name}: {len(job.strokes)} strokes, {job.ink / 1000:.1f} m of ink (places from {setup.source})")
    for note in notes(job):
        print("note:", note["text"])
    for name in SPEEDS if a.what == "time" else [a.speed]:
        program = plan(job, setup, name, start_at=a.start_at, waits=a.waits, air=a.air, homed=a.homed, photos=a.photos)
        print(f"{name}: {check(program)}")
        if a.what == "write":
            print(f"wrote {package(program, a.out or job.name + '.gcode.3mf')} in {time.time() - began:.1f} s")


main()
