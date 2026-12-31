"""The height gauge: stands on the table with the same dock as the holder. The pen's tip goes down to the table, then its screw is tightened."""
from dock import FACE, groove
from kit import P, box

G = P["gauge"]


def gauge():
    x, table, top = P["dock"]["x"], P["pen"]["tip_z"], G["top"]
    w, t = G["width"] / 2, G["thick"]
    p = box((x - w, x + w), (FACE, FACE + t), (table, top)).edges("|Y and >Z").fillet(3.75)
    for s in (-1, 1):
        a, b = sorted((x + s * w, x + s * (w - G["leg_thick"])))
        foot = box((a, b), (FACE + t - 1, FACE + t + G["leg"]), (table, table + G["leg_high"]))
        p = p.union(foot.edges("|X and >Y and >Z").chamfer(G["leg_high"] - 4))
    lo, hi = G["opening"]
    p = p.cut(box((x - w + 7, x + w - 7), (FACE - 1, FACE + t + 1), (lo, hi)).edges("|Y").fillet(3))
    return p.cut(groove(*P["holder"]["carriage"]["z"]).intersect(box((x - 60, x + 60), (FACE - 1, 0), (P["adapter"]["z"][0], top + 1))))
