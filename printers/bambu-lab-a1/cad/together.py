"""Every part where it sits on the head and on the bed: for pictures, checks and the STEP of the whole."""
import cadquery as cq

import adapter
import board
import clip_on_plate
import holder
import plate
from kit import P, rod

MOUNTS = {"clip-on": "clip_on_plate", "flat": "plate"}     # what the holder is screwed to, and where params.json has it; clip-on wrote the real pages, flat is untried
M3, M5 = P["screws"]["m3"], P["screws"]["m5"]


def shoe_at(d):
    s, x = P["adapter"], P["dock"]["x"]
    y = adapter.axis_y(d) - d / 2
    return adapter.shoe().rotate((0, 0, 0), (1, 0, 0), 90).translate((x, y, s["screw"]["z"])), y - s["shoe"]["thick"] + s["shoe"]["pocket_deep"]


def screw(seat, way, size, length):
    """A socket head screw; `seat` is where its head's underside lies, `way` points from there to the head."""
    at = lambda far: [p + w * far for p, w in zip(seat, way)]
    return rod(size["d"], at(-length), at(0)).union(rod(size["head_d"], at(0), at(size["head_high"]))).cut(rod(size["key"], at(size["head_high"] / 2), at(size["head_high"] + 1)))


def screw_m5(tip_y, length=M5["length"][-1]):
    return screw((P["dock"]["x"], tip_y - length, P["adapter"]["screw"]["z"]), (0, -1, 0), M5, length)


def pen(d, length=145, tip=2.0, cone=22):
    """A plain pen: a barrel and a cone down to its tip."""
    x, y, z = P["dock"]["x"], adapter.axis_y(d), P["pen"]["tip_z"]
    prof = [(0, 0), (0.4, 0), (tip, 5), (d / 2, cone), (d / 2, length - 2), (d / 2 - 1, length), (0, length)]
    return cq.Workplane("XZ").polyline(prof).close().revolve(360, (0, 0, 0), (0, 1, 0)).translate((x, y, z))


def forward(mount):
    return P[MOUNTS[mount]]["forward"]


def head_seats(mount="clip-on"):
    """The M3 screws that hold the holder to its plate, from behind: {name: (seat, way out, mm it clamps, mm of hole behind that)}."""
    p, face = P[MOUNTS[mount]], P["head"]["cover_front_y"]
    clamps = p.get("thick", p.get("floor")) - p["head_deep"]
    return {f"holder-{i}": ((x, face + clamps, z), (0, 1, 0), clamps, P["holder"]["screw_deep"]) for i, (x, z) in enumerate(P["plate"]["screws"], 1)}


def bed_seats():
    """The M3 screws on the bed, all straight down: one for each jaw, two for each front corner on its shelf."""
    return board.seats()


def m3(seats, length=M3["length"][0]):
    return [(f"m3-{name}", screw(seat, way, M3, length)) for name, (seat, way, _, _) in seats.items()]


def mount_parts(mount):
    if mount == "flat":
        return [("plate", plate.plate())]
    return [("clip-on-plate", clip_on_plate.clip_on_plate())] + [(f"latch-{i}", clip_on_plate.latch(x)) for i, x in enumerate(P["clip_on_plate"]["latch"]["at_x"], 1)]


def head(size="thin", d=8.0, mount="clip-on", screws=False):
    """The parts as (name, shape), pen in and hanging on its stop, seen from the nozzle's tip. screws: with the M3 screws too."""
    s, tip = shoe_at(d)
    parts = mount_parts(mount) + [("holder", holder.holder()), (f"adapter-{size}", adapter.adapter(size)), ("shoe", s), ("m5", screw_m5(tip)), ("pen", pen(d))]
    parts += m3(head_seats(mount)) if screws else []
    return [(n, p.translate((0, -forward(mount), 0))) for n, p in parts]


def bed(screws=False):
    """What holds the sheet, on the bed, in bed coordinates: (name, shape). The jaws are drawn flush, as if the bed were not there: their toes stand inside it by what their arms bend."""
    parts = [("board-back", board.back()), ("board-front", board.front()), ("front-corner-left", board.front_corner("left")), ("front-corner-right", board.front_corner("right"))]
    parts += [(f"bed-jaw-{end}-{side}", board.jaw_at(end, side)) for end in board.ENDS for side in ("left", "right")]
    return parts + (m3(bed_seats()) if screws else [])
