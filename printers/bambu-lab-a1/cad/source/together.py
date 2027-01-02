"""Every part where it sits on the head and on the bed: for pictures, checks and the STEP of the whole."""
import cadquery as cq

import adapter
import board
import clip_on_plate
import cover
import holder
import plate
from kit import P, rod

MOUNTS = {"clip-on": "clip_on_plate", "flat": "plate"}     # what the holder is screwed to, and where params.json has it; clip-on wrote the real pages, flat is untried
M3 = P["screws"]["m3"]


def screw(seat, way, size, length):
    """A socket head screw; `seat` is where its head's underside lies, `way` points from there to the head."""
    at = lambda far: [p + w * far for p, w in zip(seat, way)]
    return rod(size["d"], at(-length), at(0)).union(rod(size["head_d"], at(0), at(size["head_high"]))).cut(rod(size["key"], at(size["head_high"] / 2), at(size["head_high"] + 1)))


def clamp_screw(size, d, thread="plastic"):
    """The adapter's screw, its tip on the jaw, with a pen this thick."""
    long = adapter.S["length"]
    return screw((P["dock"]["x"], adapter.screw_tip(size, d, thread) - long, adapter.MID), (0, -1, 0), M3, long)


def insert(size):
    """The heat insert, flush with the bottom of the screw's pocket."""
    i, y = P["adapter"]["insert"], adapter.sizes(size, "insert")["floor"]
    x, z = P["dock"]["x"], adapter.MID
    return rod(i["head_d"], (x, y, z), (x, y + 1.5, z)).union(rod(3.9, (x, y, z), (x, y + i["long"], z))).cut(rod(2.5, (x, y - 1, z), (x, y + 9, z)))


def magnets(carriage=True):
    """The round magnets where they end up: those in the holder, or those in the adapter."""
    m, x, face = P["dock"]["magnets"], P["dock"]["x"], P["holder"]["y"][0]
    y = face + m["skin"] if carriage else face - m["face_gap"] - m["skin"] - m["thick"]
    return [rod(m["d"], (x + a, y, z), (x + a, y + m["thick"], z)) for a, z in m["at"]]


def pen(d, length=145, tip=2.0, cone=22):
    """A plain pen: a barrel and a cone down to its tip."""
    x, y, z = P["dock"]["x"], adapter.axis_y(d), P["pen"]["tip_z"]
    prof = [(0, 0), (0.4, 0), (tip, 5), (d / 2, cone), (d / 2, length - 2), (d / 2 - 1, length), (0, length)]
    return cq.Workplane("XZ").polyline(prof).close().revolve(360, (0, 0, 0), (0, 1, 0)).translate((x, y, z))


def felt_pen(cap=False):
    """A Paper Mate Flair as a shop measured it (135 mm, 11 mm thick, 139 mm with its cap) and as its pictures show it: thinner in front, where the cap goes on. cap: the cap instead of the pen."""
    d, step = 11.0, 61.5
    x, y, z = P["dock"]["x"], adapter.axis_y(d), P["pen"]["tip_z"]
    if cap:
        prof = [(0, -4), (3.6, -4), (4.4, 0), (5.5, 34), (5.5, step), (4.7, step), (4.7, 20), (3.4, -2), (0, -2)]
    else:
        prof = [(0, 0), (0.4, 0), (1.0, 3), (2.4, 5), (3.6, 17), (4.6, 18.5), (4.5, step), (5.5, step), (5.5, 122), (4.7, 135), (0, 135)]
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


def cover_seats():
    """The two M3 screws of the front cover, like head_seats."""
    c = P["cover"]
    return {f"cover-{i}": (seat, way, c["floor"], c["hole_deep"]) for i, (seat, way) in enumerate(cover.seats(), 1)}


def mount_parts(mount):
    return [("plate", plate.plate())] if mount == "flat" else [("clip-on-plate", clip_on_plate.clip_on_plate())]


def head(size="thin", d=8.0, mount="clip-on", screws=False, thread="plastic", hold="click"):
    """The parts as (name, shape), pen in and hanging on its stop, seen from the nozzle's tip. screws: with the M3 screws of the frame too."""
    body, jaw = adapter.pieces(size, d, thread, hold)
    parts = mount_parts(mount) + [("holder" if hold == "click" else "holder-magnet", holder.holder(hold)), ("cover", cover.cover()), (f"{next(k for k, how in adapter.KINDS.items() if how[1] == hold and (how[0] == thread or hold == 'magnet'))}-{size}", body), ("jaw", jaw), ("clamp-screw", clamp_screw(size, d, thread)), ("pen", pen(d))]
    parts += [("insert", insert(size))] if thread == "insert" else []
    if hold == "magnet":
        parts += [(f"magnet-{i}", m) for i, m in enumerate(magnets(True) + magnets(False), 1)]
    parts += m3({**head_seats(mount), **cover_seats()}) if screws else []
    return [(n, p.translate((0, -forward(mount), 0))) for n, p in parts]


def bed(screws=False):
    """What holds the sheet, on the bed, in bed coordinates: (name, shape). The jaws are drawn flush, as if the bed were not there: their toes stand inside it by what their arms bend."""
    parts = [("board-back", board.back()), ("board-front", board.front()), ("front-corner-left", board.front_corner("left")), ("front-corner-right", board.front_corner("right"))]
    parts += [(f"bed-jaw-{end}-{side}", board.jaw_at(end, side)) for end in board.ENDS for side in ("left", "right")]
    return parts + (m3(bed_seats()) if screws else [])
