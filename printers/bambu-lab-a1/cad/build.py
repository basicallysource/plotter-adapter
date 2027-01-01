"""Write the print files: python build.py [part ...]. Each part is drawn where it sits on the head or the bed, and turned here to lie as it prints."""
import functools
import sys

import adapter
import board
import clip_on_plate
import cover
import gauge
import holder
import plate
from kit import write


def front_down(p):
    return p.rotate((0, 0, 0), (1, 0, 0), 90)


def back_down(p):
    return p.rotate((0, 0, 0), (1, 0, 0), -90)


def top_down(p):
    return p.rotate((0, 0, 0), (0, 1, 0), 180)


def top_down_across(p):
    """From corner to corner of the plate: longer than the plate is wide."""
    return top_down(p).rotate((0, 0, 0), (0, 0, 1), 45)


def on_side(p):
    return p.rotate((0, 0, 0), (0, 1, 0), 90)


# {print file: (the part where it sits, how it is turned to print)}
PARTS = {
    "holder": (holder.holder, front_down),
    "holder-magnet": (lambda: holder.holder("magnet"), front_down),
    "cover": (cover.cover, front_down),
    "clip-on-plate": (clip_on_plate.clip_on_plate, front_down),
    "plate": (plate.plate, front_down),
    **{"-".join(filter(None, ("adapter", size, kind))): (functools.partial(adapter.adapter, size, *how), top_down) for kind, how in adapter.KINDS.items() for size in adapter.A["sizes"]},
    "gauge": (gauge.gauge, back_down),
    "gauge-magnet": (lambda: gauge.gauge("magnet"), back_down),
    "board-back": (board.back, top_down_across),
    "board-front": (board.front, top_down_across),
    "front-corner-left": (lambda: board.front_corner("left"), top_down),
    "front-corner-right": (lambda: board.front_corner("right"), top_down),
    "bed-jaw": (board.jaw, on_side),
}


def printed(name):
    """The part, turned the way it prints."""
    make, turn = PARTS[name]
    return turn(make()) if turn else make()


if __name__ == "__main__":
    for name in sys.argv[1:] or PARTS:
        write(name, printed(name))
