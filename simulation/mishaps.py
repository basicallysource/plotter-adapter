"""What goes wrong around a page, not in it: a forgotten pen, a stop, a power cut, a hard landing, a printer that warms its nozzle.

python simulation/mishaps.py
"""
import re
from dataclasses import replace

import numpy as np
from machine import World, drive, params, tip
from what_if import EXAMPLES, error

import a1pen
from a1pen import PENS

MOVING = 0.045  # kg of pen, adapter and the moving part of the holder: a guess between a thin ballpoint and a marker


def landing(speed, setup, paper=200.0, bounce=0.35, mass=MOVING):
    """The tip comes down on the paper at so many mm/s, the holder goes on down behind it: highest hop (mm) and when it is over (ms).
    paper: N/mm of a sheet on card; bounce: share of the speed that comes back. Both estimates."""
    c = -2 * np.log(bounce) * np.sqrt(paper * 1000 * mass) / np.sqrt(np.pi**2 + np.log(bounce) ** 2)
    dt, z, v, holder, high, last, t = 2e-6, 0.0, -speed / 1000, 0.0, 0.0, 0.0, 0.0
    while t < 0.12:
        holder -= speed / 1000 * dt
        push = -(setup.stiffness * 1000 * (z - holder) + 0.05)
        paper_push = max(0.0, -paper * 1000 * z - c * v) if z < 0 else 0.0
        v += (push + paper_push) / mass * dt
        z += v * dt
        t += dt
        if z > 1e-6:
            high, last = max(high, z), t
    return high * 1000, last * 1000


def warming(wait_s, target=140.0, room=22.0, rate=4.0, tau=170.0):
    """Minutes the nozzle stays above 60 C if the printer's own pause heats it to target while a person takes wait_s; heaters off after."""
    peak = min(target, room + rate * wait_s)
    return peak, (max(0.0, (peak - 60) / rate) + tau * np.log(max((peak - room) / (60 - room), 1))) / 60


def main():
    setup, pen = params(), PENS["ballpoint"]
    letter = a1pen.load(EXAMPLES / "letter.txt")
    program = a1pen.plan(letter, setup, "normal")

    over = setup.paper_top + setup.tip_below
    print(f"PEN LEFT IN WHILE HOMING: its tip meets the paper with the nozzle still {over:.1f} mm up; it gives {setup.float_up:.1f} mm, "
          f"so the holder would be pushed {over - setup.float_up:.1f} mm further than it can go")
    bad = program.gcode.replace("G28 X ;", "G4 S120\nM73 L99\nG4 S4\nG28 X ;", 1)
    print("  a file that waits for a pen and homes after it:", "refused" if not a1pen.check(bad, setup).ok else "NOT REFUSED")
    lift = next(i for i, l in enumerate(program.lines) if l.startswith("G380 S2"))
    print(f"  first move of every file: {program.lines[lift]!r} (line {lift + 1}), then {program.steps[0].seconds} s to take a pen out")

    trace = drive(program.gcode, World(), dt=0.002)
    *_, force, _ = tip(trace, setup.for_pen(pen), World())
    print(f"STOP OR POWER CUT AT ANY MOMENT: the pen is on the paper {100 * np.mean(force > 0):.0f} % of the time; there it stays until someone lifts it")
    cut = 400
    rest = a1pen.plan(letter, setup, "normal", start_at=cut)
    print(f"  going on from stroke {cut} of {len(letter.strokes)}: {a1pen.check(rest)}")
    for miss in (0.05, 0.1, 0.2):
        moved = replace(letter, pens=[replace(pen, right=miss, down=miss)])
        e = error(a1pen.plan(replace(moved, strokes=letter.strokes), setup, "normal", start_at=0), World(), setup, pen)
        print(f"  homing lands {miss:.2f} mm off in x and y: the second part sits {e[1]:.2f} mm off the first")

    print("LANDING on paper over card (bounces are over before the pen starts to move sideways)")
    for name, v in a1pen.SPEEDS.items():
        press = setup.press_of(pen)
        still = (press + 0.1) / v.z * 1000
        high, ms = landing(v.land, setup)
        print(f"  {name:8} at {v.land:.0f} mm/s: hops {high * 1000:.0f} thousandths of a mm, over after {ms:.0f} ms; it stands still for {still:.0f} ms anyway")

    print("THE PRINTER'S OWN PAUSE (M400 U1), if it really heats to 140 C:")
    for s in (15, 60, 300):
        peak, minutes = warming(s)
        print(f"  person takes {s} s: nozzle at {peak:.0f} C, above 60 C for {minutes:.1f} min after 'heater off'")
    timed = program.gcode
    print(f"  in our files with timed waits: {len(re.findall('M400 U1', timed))} of these pauses, {len(re.findall(r'M104 S0', timed))} times 'nozzle heater off', never a target above 0")

    print("SHEET THE WRONG WAY ROUND, OR NONE, OR ANOTHER PEN: the printer cannot tell; the test zigzag shows the pen writes, and nothing gets hit:")
    for name, one in PENS.items():
        r = a1pen.check(a1pen.plan(replace(letter, pens=[one]), setup, "normal"))
        print(f"  planned for a {name}: {r}")


if __name__ == "__main__":
    main()
