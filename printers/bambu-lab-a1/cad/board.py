"""What holds a letter sheet on the bed. The printer's steel plate is the board; a back piece and a front shelf clasp the bed's corners and hold the sheet's.

Everything is drawn for the left side. The right side is its mirror image about the bed's middle, x 128, but for a spring, a thinner wall and the room for a sheet that is a little too wide.
Heights count from the steel plate's top, where the card and the sheet lie.
"""
import math

import cadquery as cq
from kit import P, box, rod

B = P["board"]
K, C, H, F = B["paper_corner"], B["clasp"], B["back"], B["shelf"]
T = B["plate"]
MID = 128.0
LIP = P["machine"]["plate"]["front_lip"]
ENDS = {"back": (K["back_stop_y"], 1), "front": (K["front_stop_y"], -1)}     # the stop for the sheet's edge, and which way is out


def mirrored(p):
    return p.mirror("YZ").translate((2 * MID, 0, 0))


def seat(p, x, y):
    """A hole for a screw from above, its head sunk a little. Printed top down, the ring under the head is bridged: a slot first, then a square, then round."""
    z, w, d = C["seat_z"], B["through"], B["head_d"]
    p = p.cut(rod(d, (x, y, z), (x, y, T + 1))).cut(rod(w, (x, y, -1), (x, y, T)))
    slot = box((x - w / 2, x + w / 2), (y - d / 2, y + d / 2), (z - 0.2, z)).intersect(rod(d, (x, y, 0), (x, y, T)))
    return p.cut(slot).cut(box((x - w / 2, x + w / 2), (y - w / 2, y + w / 2), (z - 0.4, z)))


def round_up(p, r, where):
    """Rounds the upright edges of p that pass through these (x, y)."""
    for x, y in where:
        p = p.edges(cq.selectors.BoxSelector((x - 0.05, y - 0.05, -99), (x + 0.05, y + 0.05, 99))).edges("|Z").fillet(r)
    return p


def soften(p, by):
    """Breaks the outer edge of the top face, which lies on the plate in the print."""
    return p.newObject(p.faces(">Z").val().outerWire().Edges()).chamfer(by)


# --- the sheet's corner, the same four times -------------------------------------------------------------------------

def leaf(end):
    """The thin tongue over the sheet's corner. Its nose stands `low` under the steel plate's top when nothing lies there, so it presses on a single sheet and on ten."""
    stop, out = ENDS[end]
    L, N = K["leaf"], K["nose"]
    a, b = sorted((stop - out * K["slot"], stop - out * (K["slot"] + L["width"])))
    y, low = (a + b) / 2, T - L["thick"]
    along = lambda z0, z1: box((L["root_x"] - 3, L["nose_x"]), (a, b), (z0, z1)).union(rod(L["width"], (L["nose_x"], y, z0), (L["nose_x"], y, z1)))
    high = low - N["low"]
    wide = N["tip_d"] / 2 + high / math.tan(math.radians(N["slope_deg"]))
    nose = cq.Workplane(obj=cq.Solid.makeCone(N["tip_d"] / 2, wide, high, cq.Vector(L["nose_x"], y, N["low"])))
    return along(low, T).union(nose.intersect(along(-5, T)))


def leaf_room(end, wider=0.0):
    """What is taken out of the plate around the leaf, and the sheet's own corner."""
    stop, out = ENDS[end]
    far = stop - out * (2 * K["slot"] + K["leaf"]["width"])
    x = K["leaf"]["root_x"]
    room = box((x, 99), sorted((stop, far)), (-1, T + 1))
    return room.union(box((K["stop_x"] - wider, 99), sorted((stop, stop - out * 99)), (-1, T + 1)))


# --- the bed's corner ------------------------------------------------------------------------------------------------

def jaw():
    """Hooks under the bed: one shape for all four corners, drawn for the back left one as it touches a bed of the usual thickness, before the screw bends anything."""
    y, z, t = C["back_face_y"], C["touch"], C["arm_thick"]
    arm, tip, heel = z - 1.2, y - C["arm"], y + C["post"]
    lean = math.tan(math.radians(C["lean_deg"]))
    pts = [(y, -lean * (C["post"] - 1)), (heel - 1, 0), (heel, -1), (heel, arm - t + 6), (heel - 6, arm - t), (tip + 1.5, arm - t), (tip, arm - t + 1.5), (tip, z - 2), (tip + 1.2, z - 0.2), (tip + 2.2, z),
           (tip + C["toe"], z), (tip + C["toe"] + z - arm, arm), (y - 3, arm), (y - 0.88, arm + 0.88), (y, arm + 3)]
    x0, x1 = C["jaw_x"]
    p = cq.Workplane("YZ", origin=(x0, 0, 0)).polyline(pts).close().extrude(x1 - x0)
    x, s = (x0 + x1) / 2, y + C["screw_in"]
    return p.cut(rod(B["hole"], (x, s, 1), (x, s, -9)))


def jaw_at(end, side):
    p = jaw()
    if end == "front":
        y = C["back_face_y"]
        p = p.mirror("XZ").translate((0, y + C["front_face_y"], 0))
    return p if side == "left" else mirrored(p)


def jaw_screw(end):
    """(x, y) of the jaw's screw, on the left."""
    y = C["back_face_y"] + C["screw_in"] if end == "back" else C["front_face_y"] - C["screw_in"]
    return sum(C["jaw_x"]) / 2, y


def cheeks(ys, inner_to, z):
    """Two ribs beside the jaw's foot: they keep it from turning."""
    a, b = C["jaw_x"]
    return box((a - 2.1, a - 0.2), ys, (-z, T)).union(box((b + 0.2, inner_to), ys, (-z, T)))


# --- the back piece --------------------------------------------------------------------------------------------------

def ring(at, r0, r1, z):
    """The quarter of a round wall that goes around the bed's back left corner."""
    x, y = at
    r = rod(2 * r1, (x, y, z), (x, y, T)).cut(rod(2 * r0, (x, y, z - 1), (x, y, 0)))
    return r.intersect(box((x - 20, C["jaw_x"][0] - 0.2), (y, y + 20), (z, T)))


def back_side(side):
    left = side == "left"
    stop, x = K["back_stop_y"], K["stop_x"]
    low_y = stop - 2 * K["slot"] - K["leaf"]["width"] - K["side_stop"]["back"]
    end_y = C["back_face_y"] + C["post"] + 0.5
    (sx0, sx1), wall, S, R = H["stop_x"], H["side_wall"], H["spring"], H["corner"]
    cx, cy = R["at"]
    deep = C["wall_deep"]
    x0 = wall[0] if left else wall[1] + 1.2                                # on the right the spring stands beside the plate
    p = box((x0, sx1), (low_y, cy), (0, T)).union(box((cx, sx1), (cy - 1, end_y), (0, T))).union(ring(R["at"], R["r"] + R["air"], cx - wall[0], -deep))
    p = p.union(box((sx1 - 1, K["stop_reach_x"]), (stop, H["bar_y"][1]), (0, T)))
    ys = (H["stop_y"] + 1.4, end_y)
    p = p.union(cheeks(ys, sx1, C["cheek_deep"])).union(box((C["jaw_x"][0] - 2.1, cx + 1), (cy, end_y), (0, T)))
    p = p.union(box((sx0, sx1), (H["stop_y"], ys[1]), (-C["cheek_deep"], 0)))
    p = round_up(p, 4.0, [(x0, low_y)])
    if left:
        p = p.union(box(wall, (225.0, cy), (-deep, 0)).edges("|X and <Y and <Z").chamfer(3.0))
    else:
        f0, f1 = S["x"]
        bump, y = -1.5 + S["press"], S["bump_y"]
        fin = box((f0, f1), (S["from_y"], cy), (-deep, T)).union(box((f0, x0 + 0.1), (S["root_y"], cy), (0, T)))
        lead = [(f1 - 0.5, S["from_y"]), (f1, S["from_y"]), (bump, y - 1.5), (bump, y + 1.5), (f1, y + 4.5), (f1 - 0.5, y + 4.5)]
        nub = cq.Workplane("XY", origin=(0, 0, -deep)).polyline(lead).close().extrude(deep - 1.6)
        p = p.union(fin).union(nub.faces(">Z").edges(">X").chamfer(1.1))
    R = H["tab_relief"]
    p = p.cut(leaf_room("back", 0 if left else K["right_play"])).union(leaf("back")).cut(box(R["x"], R["y"], (-1, R["z"])))
    return seat(p, *jaw_screw("back"))


def back():
    """One piece from corner to corner. It lies against the bed's left side and its back edge, so it lands in the same place every time."""
    bar = box((K["stop_reach_x"] - 1, 2 * MID - K["stop_reach_x"] + 1), H["bar_y"], (H["bar_z"], T))
    return soften(back_side("left").union(mirrored(back_side("right"))).union(bar), 0.5)


# --- the front: a shelf, and a corner on each side of it ---------------------------------------------------------------

def front_corner(side):
    """Lies on the steel plate and on the shelf, so that both are at one height; carries the shelf, the jaw and the sheet's corner.
    Its deep outer wall takes the bending: the jaw pulls the plate's middle, and the shelf must not follow."""
    left = side == "left"
    wall = H["side_wall"] if left else F["wall_right"]                   # the printer's screen stands 5 mm beside the bed on the right: a thin wall
    x0, y0, inner = wall[0], F["front_y"], K["stop_x"] - K["right_play"] - 0.35
    w0, w1 = F["window_y"]
    root = w1 + 0.3
    p = box((x0, inner), (root, F["plate_to_y"]), (0, T)).union(box((x0, F["strip_x"]), (y0, root), (0, T)))
    p = p.union(box((x0, K["stop_x"]), (y0, w0), (0, T))).union(box((x0, K["stop_reach_x"]), (y0, K["front_stop_y"]), (0, T)))
    p = round_up(p, 4.0, [(x0, y0), (inner, F["plate_to_y"])])
    p = p.union(box(wall, (root, F["plate_to_y"]), (F["low"], 0)).edges("|X and >Y and <Z").chamfer(4.0))
    p = p.union(cheeks((root, LIP["y"] - 0.15), inner, C["cheek_deep"]))
    if left:        # on the right the steel plate's lip is in front of the bed, and the cheeks meet that
        p = p.union(box((7.0, inner), (-2.6, -0.1), (-C["cheek_deep"], 0)))
    G = F["tongue"]
    g, gx = G["slot"], G["x"]
    p = p.cut(box((gx - g, gx), (root - g, G["root_y"]), (-20, T + 1))).cut(box((gx - g, F["strip_x"] + 0.1), (root - g, root), (-20, T + 1)))
    p = soften(p.cut(leaf_room("front", 0 if left else K["right_play"])).union(leaf("front")), 0.5)
    for x, y in F["screws"] + [jaw_screw("front")]:
        p = seat(p, x, y)
    return p if left else mirrored(p)


def shelf_outline():
    """Seen from above: round the steel plate's front lip, and with a window at each side for a finger under the sheet."""
    x0, x1, y0, (w0, w1), xs, xw = H["side_wall"][0], F["wall_right"][0], F["front_y"], F["window_y"], F["strip_x"], F["window_x"]
    m, g, lg = 2 * MID, F["gap"], F["lip_gap"]
    a = K["stop_x"] + 0.3
    (lx, _), ly = LIP["slope_from"], LIP["y"]
    d = g * math.sqrt(2)
    slope = lambda y: lx + 0.5 - d - y                                    # the lip's 45 degree side, `gap` away from it
    right = [(m - x1, y0), (m - x1, w1), (m - xs, w1), (m - xs, w0), (m - xw, w0), (m - xw, w1), (m - a, w1), (m - a, ly - lg)]
    left = [(slope(ly - lg), ly - lg), (slope(-1.9), -1.9), (69.0, -g), (a, -g), (a, w1), (xw, w1), (xw, w0), (xs, w0), (xs, w1), (x0, w1), (x0, y0)]
    return right + left


def front():
    """The shelf: carries the sheet's last 48 mm in front of the bed, level with the steel plate. A thin skin on ribs."""
    low, w = F["low"], F["wall"]
    whole = cq.Workplane("XY", origin=(0, 0, low)).polyline(shelf_outline()).close()
    p = soften(whole.extrude(-low).edges("|Z and <Y").fillet(4.0), 0.4)
    hollow = cq.Workplane("XY", origin=(0, 0, low)).polyline(shelf_outline()).close().offset2D(-w, "intersection").extrude(-low - F["skin"])
    n, x0 = F["ribs"], F["window_x"]
    at = lambda i: x0 + i * (2 * MID - 2 * x0) / n
    back_y = lambda x: -F["gap"] if x < LIP["slope_from"][0] else LIP["y"] - F["lip_gap"]
    nodes = [(at(i), F["front_y"] if i % 2 else back_y(at(i))) for i in range(n + 1)]
    for (xa, ya), (xb, yb) in zip(nodes, nodes[1:]):                      # a zigzag between the front and the back wall, against twisting
        far = math.hypot(xb - xa, yb - ya)
        rib = box((0, far), (-w / 2, w / 2), (low - 1, 1)).rotate((0, 0, 0), (0, 0, 1), math.degrees(math.atan2(yb - ya, xb - xa)))
        hollow = hollow.cut(rib.translate((xa, ya, 0)))
    for side in (lambda q: q, mirrored):
        for x, y in F["screws"]:
            hollow = hollow.cut(side(box((-9, F["strip_x"] + 0.6), (y - 4.2, y + 4.2), (low - 1, 1))))
    x, y = F["window_x"] + w, F["window_y"][0]
    for side in (lambda q: q, mirrored):                                  # closed below where it hangs from the corners: a box does not twist
        hollow = hollow.cut(side(box((-9, x), (-99, y), (low - 1, low + F["skin"]))))
    p = p.cut(hollow)
    for side in (lambda q: q, mirrored):
        for x, y in F["screws"]:
            p = p.cut(side(rod(B["hole"], (x, y, 1), (x, y, low + 1.5))))
    return p


def front_corner_left():
    return front_corner("left")


def front_corner_right():
    return front_corner("right")


# --- screws -----------------------------------------------------------------------------------------------------------

def seats():
    """Every screw goes straight down: {name: (seat, way out, mm it clamps, mm of hole behind that)}."""
    z, out = C["seat_z"], {}
    for side in ("left", "right"):
        turn = (lambda x: x) if side == "left" else (lambda x: 2 * MID - x)
        for end in ENDS:
            x, y = jaw_screw(end)
            out[f"jaw-{end}-{side}"] = ((turn(x), y, z), (0, 0, 1), z, 9.0)
        for i, (x, y) in enumerate(F["screws"], 1):
            out[f"shelf-{side}-{i}"] = ((turn(x), y, z), (0, 0, 1), z, -F["low"] - 1.5)
    return out
