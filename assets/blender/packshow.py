"""The starter pack show (client/PackShow.luau): the LootSkyCrate broken into pieces that fly apart.
Same size, colours and place as the whole crate in loot.py, so the game can swap them on the frame it bursts.
Pieces: Body = floor, Extra = front, Tail = back, ArmL and ArmR = sides, LegL LegR LegBL LegBR = corner posts."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

S = kit.Set("packshow")
A, H = 3.5, 2.2
CREAM, WOOD, RED, GOLD, AMBER = "#FFF1D2", "#FF8A2A", "#C8321E", "#FFC81E", "#F0581A"


def star(r, r2, n=5):
    out = []
    for i in range(n):
        a = math.radians(90 + 360 * i / n)
        b = a + math.pi / n
        out += [(r * math.cos(a), r * math.sin(a)), (r2 * math.cos(b), r2 * math.sin(b))]
    return out


def jagged(x0, x1, z0, tops):
    """Outline of a broken board, seen from the front: flat below, torn above."""
    n = len(tops) - 1
    return [(x0, z0), (x1, z0)] + [(x1 + (x0 - x1) * i / n, z) for i, z in enumerate(tops)]


def wall(m, turn, tops, badge):
    """One side of the crate with its middle at the outside face, turned about the crate's axis."""
    from mathutils import Euler, Matrix, Vector

    parts = m.pieces[m.current]["parts"]
    start = len(parts)
    y = A / 2 - 0.22
    w = (A - 0.7) / 3
    for i in range(3):
        x0 = -(A - 0.7) / 2 + i * w
        m.plate((0, y + 0.05 * (i % 2), 0), jagged(x0 + 0.02, x0 + w - 0.02, 0.1, tops[i]), 0.26, WOOD if i % 2 else "#FF9C3A", tex="wood", c2=RED)
    m.box((0, y + 0.03, 0.3), (A - 0.66, 0.4, 0.36), CREAM, bevel=0.05, tex="metal", c2="#B8A8D8")
    if badge:
        m.plate((0, y + 0.2, H / 2 + 0.1), star(0.62, 0.31), 0.2, "#FFE9A8", tex="glow", c2=GOLD)
    q = Euler((0, 0, math.radians(turn))).to_matrix().to_4x4()
    for p in parts[start:]:
        p["ob"].data.transform(q)


@S.model(tris=1200, res=512)
def PackCrate(m):
    m.piece("Body", joint=(0, 0, 0))
    m.box((0, 0, 0.16), (A - 0.5, A - 0.5, 0.3), "#E8702A", bevel=0.05, tex="wood", c2="#8E2A1E")
    for x in (-0.95, 0.1, 1.0):
        m.box((x, 0.05 * x, 0.36), (0.7, A - 0.9, 0.16), CREAM, bevel=0.04, tex="wood", c2="#D8905A")
    m.piece("Extra", joint=(0, A / 2, H / 2))
    wall(m, 0, [(1.9, 1.45, 2.05), (2.1, 1.7, 1.95, 1.5), (1.4, 2.0, 1.75)], True)
    m.piece("Tail", joint=(0, -A / 2, H / 2))
    wall(m, 180, [(1.5, 2.05, 1.6), (1.9, 1.3, 2.0), (2.05, 1.6, 1.9)], False)
    m.piece("ArmL", joint=(-A / 2, 0, H / 2))
    wall(m, 90, [(2.05, 1.6, 1.9), (1.5, 2.0, 1.4), (1.9, 1.5, 2.1)], True)
    m.piece("ArmR", joint=(A / 2, 0, H / 2))
    wall(m, -90, [(1.6, 2.1, 1.7), (2.0, 1.5, 1.9), (1.4, 1.9, 2.05)], True)
    for name, sx, sy in (("LegL", -1, 1), ("LegR", 1, 1), ("LegBL", -1, -1), ("LegBR", 1, -1)):
        x, y = sx * (A / 2 - 0.18), sy * (A / 2 - 0.18)
        m.piece(name, joint=(x, y, H / 2))
        m.box((x, y, H / 2), (0.58, 0.58, H), GOLD, bevel=0.08, tex="metal", c2=AMBER)
        for z in (0.24, H - 0.24):
            m.box((x, y, z), (0.7, 0.7, 0.28), CREAM, bevel=0.06, tex="metal", c2="#B8A8D8")


S.run()
