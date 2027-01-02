"""The height stand: stands on the table with the same dock as the holder. Its foot lies under the pen, where the weight is, with a short heel behind.
The pen stands between the foot's two halves with its tip on the table; then its adapter's screw is tightened."""
import cadquery as cq
from dock import FACE, groove, magnet_holes
from kit import P, box

G = P["gauge"]


def gauge(hold="click"):
    x, table, top = P["dock"]["x"], P["pen"]["tip_z"], P["holder"]["carriage"]["z"][1]
    w, t, F, R, W = G["width"] / 2, G["thick"], G["foot"], G["rib"], G["window"]
    back, (y0, y1), half, h = FACE + t, F["y"], F["width"] / 2, table + F["high"]
    p = box((x - half, x + half), (y0, y1), (table, h)).edges("|Z").fillet(F["round"])
    p = p.cut(box((x - F["between"] / 2, x + F["between"] / 2), (y0 - 1, FACE - F["front"]), (table - 1, h + 1)).edges("|Z and >Y").fillet(4.0))
    p = p.faces(">Z").edges().chamfer(0.6)
    p = p.union(box((x - w, x + w), (FACE, back), (table, top)).edges("|Y and >Z").fillet(3.75))
    for a in (x - w, x + w - R["thick"]):     # a rib on each side, before and behind
        side = [(FACE - R["front"], h - 1), (FACE - R["front"], h), (FACE, h + R["front"]), (back, h + R["behind"]), (back + R["behind"], h), (back + R["behind"], h - 1)]
        p = p.union(cq.Workplane("YZ", origin=(a, 0, 0)).polyline(side).close().extrude(R["thick"]))
    a, (z0, z1) = W["half"], W["z"]
    p = p.cut(cq.Workplane("XZ", origin=(x, back + 1, 0)).polyline([(-a, z0), (a, z0), (a, z1 - a + 3), (3, z1), (-3, z1), (-a, z1 - a + 3)]).close().extrude(t + 2))     # its top at 45 degrees, for printing
    return p.cut(magnet_holes(back) if hold == "magnet" else groove(top, standing=True))
