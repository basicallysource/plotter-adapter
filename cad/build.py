"""Write the print files: python build.py [part ...]. Each part is drawn where it sits on the head and turned here to lie as it prints."""
import sys

import adapter
import board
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


PARTS = {
    "board-middle": board.middle,
    "plate": lambda: front_down(plate.plate()),
    "holder": lambda: front_down(holder.holder()),
    "adapter-thin": lambda: top_down(adapter.adapter("thin")),
    "adapter-medium": lambda: top_down(adapter.adapter("medium")),
    "adapter-thick": lambda: top_down(adapter.adapter("thick")),
    "shoe": adapter.shoe,
    "gauge": lambda: front_down(gauge.gauge()),
    "board-front": board.front,
    "rail-left": lambda: top_down(board.side_rail("left")),
    "rail-right": lambda: top_down(board.side_rail("right")),
    "rail-back": lambda: top_down(board.back_rail()),
    "hook-left": lambda: on_side(board.hook(0)).rotate((0, 0, 0), (0, 1, 0), 180),
    "hook-right": lambda: on_side(board.hook(1)),
    "clip": lambda: on_side(board.clip(0.0)),
}

if __name__ == "__main__":
    for name in sys.argv[1:] or PARTS:
        write(name, PARTS[name]())
