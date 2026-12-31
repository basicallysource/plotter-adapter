"""The plate between the printer and the holder: flat, taped onto the face of the A1's own front cover, which clips on the head as it always does.

Nothing of ours reaches behind the cover: there the hotend's fins, the fan's housing and the printer's own screws leave no room."""
import cadquery as cq
from kit import P, rod

F = P["plate"]
CX, CZ = P["head"]["cover_center"]
FACE = P["head"]["cover_front_y"]           # the holder's back; the plate lies behind it


def plate():
    (w, h), t, (wx, wz) = F["size"], F["thick"], F["window"]["at"]
    p = cq.Workplane("XZ", origin=(CX, FACE, CZ)).rect(w, h).extrude(-t).edges("|Y").fillet(F["corner"])
    p = p.cut(rod(F["window"]["d"], (CX + wx, FACE - 1, CZ + wz), (CX + wx, FACE + t + 1, CZ + wz)))
    for x, z in F["screws"]:
        p = p.cut(rod(F["screw_hole"], (x, FACE - 1, z), (x, FACE + t + 1, z))).cut(rod(F["head_d"], (x, FACE + t - F["head_deep"], z), (x, FACE + t + 1, z)))
    return p.faces("<Y").edges("%LINE").chamfer(0.5)
