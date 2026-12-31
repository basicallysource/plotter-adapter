"""Write the print files: python build.py [part ...]. Each part is drawn where it sits on the head or the bed, and turned here to lie as it prints."""
import sys

import adapter
import board
import clip_on_plate
import gauge
import holder
import plate
from kit import write


def front_down(p):
    return p.rotate((0, 0, 0), (1, 0, 0), 90)


def top_down(p):
    return p.rotate((0, 0, 0), (0, 1, 0), 180)


def on_side(p):
    return p.rotate((0, 0, 0), (0, 1, 0), 90)


# {print file: (the part where it sits, how it is turned to print)}
PARTS = {
    "holder": (holder.holder, front_down),
    "clip-on-plate": (clip_on_plate.clip_on_plate, front_down),
    "latch": (clip_on_plate.latch, on_side),
    "plate": (plate.plate, front_down),
    "adapter-thin": (lambda: adapter.adapter("thin"), top_down),
    "adapter-medium": (lambda: adapter.adapter("medium"), top_down),
    "adapter-thick": (lambda: adapter.adapter("thick"), top_down),
    "shoe": (adapter.shoe, None),
    "gauge": (gauge.gauge, front_down),
    "board-middle": (board.middle, None),
    "board-front": (board.front, None),
    "rail-left": (lambda: board.side_rail("left"), top_down),
    "rail-right": (lambda: board.side_rail("right"), top_down),
    "rail-back": (board.back_rail, top_down),
    "hook-left": (lambda: board.hook(0), lambda p: on_side(p).rotate((0, 0, 0), (0, 1, 0), 180)),
    "hook-right": (lambda: board.hook(1), on_side),
    "clip": (lambda: board.clip(0.0), on_side),
}


def printed(name):
    """The part, turned the way it prints."""
    make, turn = PARTS[name]
    return turn(make()) if turn else make()


if __name__ == "__main__":
    for name in sys.argv[1:] or PARTS:
        write(name, printed(name))
