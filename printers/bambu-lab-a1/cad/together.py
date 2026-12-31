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
    """The M3 screws of the board, all into the edges of its middle piece but two, which go into the front piece's sides."""
    J, B, H = P["board"]["joint"], P["board"], P["board"]["hook"]
    (x0, x1), (y0, y1), z = B["middle"]["lies_x"], B["middle"]["lies_y"], J["z"]
    leg, web, deep, low = B["rail"]["leg"], B["front"]["web"], J["depth"], B["front"]["side_screw"]
    out = {f"front-{i}": ((x0 + a, y0 - web, z), (0, -1, 0), web, deep) for i, a in enumerate(J["short_edges_at"], 1)}
    along = [(low["y"], low["deep"])] + sorted((y1 - a, deep) for a in J["long_edges_at"])
    for i, (y, far) in enumerate(along, 1):
        out |= {f"left-{i}": ((x0 - leg, y, z), (-1, 0, 0), leg, far), f"right-{i}": ((x1 + leg, y, z), (1, 0, 0), leg, far)}
    out |= {f"back-{i}": ((x, y1 + leg, z), (0, 1, 0), leg, deep) for i, x in enumerate(B["back_rail"]["screws_at_x"], 1)}
    return out | {f"hook-{side}": ((x, y1 + leg, z), (0, 1, 0), H["leg"], deep) for side, x in zip(("left", "right"), H["hole_x"])}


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
    """The board on the bed, bed coordinates: (name, shape)."""
    parts = [("board-middle", board.middle_in_place()), ("board-front", board.front()), ("rail-left", board.side_rail("left")), ("rail-right", board.side_rail("right")), ("rail-back", board.back_rail())]
    parts += [("hook-left", board.hook(0)), ("hook-right", board.hook(1))]
    parts += [(f"clip-{i}", board.clip(x, 1.2)) for i, x in enumerate(P["board"]["clip"]["at_x"], 1)]
    return parts + (m3(bed_seats()) if screws else [])
