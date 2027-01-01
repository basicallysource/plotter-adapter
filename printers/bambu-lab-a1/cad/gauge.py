"""The height stand: stands on the table with the same dock as the holder, its two feet forward, under the pen. The pen's tip goes down to the table, then its screw is tightened."""
import cadquery as cq
from dock import FACE, groove, magnet_holes
from kit import P, box

G = P["gauge"]


def gauge(hold="click"):
    x, table, top = P["dock"]["x"], P["pen"]["tip_z"], P["holder"]["carriage"]["z"][1]
    w, t, f = G["width"] / 2, G["thick"], G["foot"]
    back = FACE + t
    p = box((x - w, x + w), (FACE, back), (table, top)).edges("|Y and >Z").fillet(3.75)
    side = [(back, table), (f["to_y"], table), (f["to_y"], table + 3.0), (f["to_y"] + 5.0, table + f["high"]), (FACE - 2.0, table + f["high"]), (FACE + 0.5, table + f["high"] + f["brace"]), (back, table + f["high"] + f["brace"])]
    for a in (x - w, x + w - f["wide"]):
        p = p.union(cq.Workplane("YZ", origin=(a, 0, 0)).polyline(side).close().extrude(f["wide"]))
    p = p.cut(box((x - w + f["wide"], x + w - f["wide"]), (FACE - 1, back + 1), G["opening"]).edges("|Y").fillet(3))
    if hold == "magnet":
        return p.cut(magnet_holes(back))
    return p.cut(groove(top))
