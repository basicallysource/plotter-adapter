"""Every part where it sits on the head: for pictures, checks and the STEP of the whole."""
import cadquery as cq

import adapter
import board
import holder
import plate
from kit import P, rod


def shoe_at(d):
    s, x = P["adapter"], P["dock"]["x"]
    y = adapter.axis_y(d) - d / 2
    return adapter.shoe().rotate((0, 0, 0), (1, 0, 0), 90).translate((x, y, s["screw"]["z"])), y - s["shoe"]["thick"] + s["shoe"]["pocket_deep"]


def screw_m5(tip_y, length=20):
    x, z = P["dock"]["x"], P["adapter"]["screw"]["z"]
    return rod(4.9, (x, tip_y, z), (x, tip_y - length, z)).union(rod(8.5, (x, tip_y - length, z), (x, tip_y - length - 5, z))).cut(rod(4.6, (x, tip_y - length - 2.5, z), (x, tip_y - length - 6, z)))


def pen(d, length=145, tip=2.0, cone=22):
    """A plain pen: a barrel and a cone down to its tip."""
    x, y, z = P["dock"]["x"], adapter.axis_y(d), P["pen"]["tip_z"]
    prof = [(0, 0), (0.4, 0), (tip, 5), (d / 2, cone), (d / 2, length - 2), (d / 2 - 1, length), (0, length)]
    return cq.Workplane("XZ").polyline(prof).close().revolve(360, (0, 0, 0), (0, 1, 0)).translate((x, y, z))


def head(size="thin", d=8.0):
    """The parts as (name, shape), pen in and hanging on its stop, seen from the nozzle's tip."""
    s, tip = shoe_at(d)
    parts = [("plate", plate.plate()), ("holder", holder.holder()), (f"adapter-{size}", adapter.adapter(size)), ("shoe", s), ("m5", screw_m5(tip)), ("pen", pen(d))]
    return [(n, p.translate((0, -P["plate"]["forward"], 0))) for n, p in parts]


def bed():
    """The board on the bed, bed coordinates: (name, shape)."""
    parts = [("board-middle", board.middle_in_place()), ("board-front", board.front()), ("rail-left", board.side_rail("left")), ("rail-right", board.side_rail("right")), ("rail-back", board.back_rail())]
    parts += [("hook-left", board.hook(0)), ("hook-right", board.hook(1))]
    return parts + [(f"clip-{i}", board.clip(x, 1.2)) for i, x in enumerate(P["board"]["clip"]["at_x"], 1)]
