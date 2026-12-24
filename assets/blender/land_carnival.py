"""Landmark for Wild Carnival: a striped big top with a crown to stand on, a chair swing, a high striker and circus podiums."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landkit import *  # noqa: F403
from carnival_env import (BLUE, BULB, CREAM, GOLD, ORANGE, PINK, PLUM, RED, SECOND, balloon, bead, bulb, bunting, canopy, circus_ball, gold_, gores, harlequin, lip, look, pennant, pin, pole, prism, ring3, sheet, shell, slab, valance)

VIOLET = "#9A5AF0"


def star(m, x, y, z, r, color, k=0.5, turn=90, **kw):
    return decal(m, starpoly(r, x, y, k=k, turn=turn), z, color, **{**look(color), **kw})


def top_deck(m, x, y, z, r, n, field, mid, turn=0.0, lift=0.0):
    """Bright standing top with a gold rim and a star."""
    P = ngon(n, r, x, y, turn)
    slab(m, P, z - 0.7, z, GOLD, ch=0.2)
    decal(m, ngon(n, r - 0.75, x, y, turn), z + 0.03, field, **look(field, "cloth", ts=2))
    decal(m, ngon(n, r - 1.35, x, y, turn), z + 0.05, CREAM, **look(CREAM, "cloth", ts=2))
    star(m, x, y, z + 0.07, r * 0.52, mid)
    star(m, x, y, z + 0.09, r * 0.33, GOLD if mid != GOLD else RED)


def target_deck(m, x, y, z, r, n):
    """Standing top painted as a bullseye."""
    slab(m, ngon(n, r, x, y), z - 0.7, z, GOLD, ch=0.2)
    for i, (k, c) in enumerate(((0.88, RED), (0.68, CREAM), (0.48, BLUE), (0.26, GOLD))):
        decal(m, ngon(n if i < 2 else 8, r * k, x, y), z + 0.02 + 0.02 * i, c, **look(c, "cloth" if i < 3 else "metal", ts=2))


def wedge_deck(m, x, y, z, r, n, cols, turn=0.0):
    """Standing top like a carousel roof: striped wedges round a medallion."""
    slab(m, ngon(2 * n, r, x, y, turn), z - 0.7, z, GOLD, ch=0.2)
    a, b = ngon(2 * n, r - 0.75, x, y, turn), ngon(n, r * 0.36, x, y, turn)
    for c in dict.fromkeys(cols):
        sheet(m, [[(*q, z + 0.03) for q in (b[i], a[2 * i], a[2 * i + 1], a[(2 * i + 2) % (2 * n)], b[(i + 1) % n])] for i in range(n) if cols[i % len(cols)] == c], c, tex="cloth", ts=2)
    decal(m, ngon(n, r * 0.36, x, y, turn), z + 0.03, BLUE, **look(BLUE))
    star(m, x, y, z + 0.06, r * 0.28, GOLD, tex="metal")


def tub(m, x, y, z0, z1, r, waist, kind, n=12, foot=True):
    """One circus podium: gold lips, painted flank."""
    if foot:
        lip(m, r, z0, z0 + 0.7, GOLD, n=n, x=x, y=y)
    if kind == "stripes":
        gores(m, [(r - 0.4, z0 + 0.6), (waist, z1 - 0.7)], (RED, CREAM), n, x, y)
    else:
        a, b = kind
        harlequin(m, [(r - 0.4, z0 + 0.6), ((r - 0.4 + waist) / 2 + 0.05, (z0 + z1) / 2), (waist, z1 - 0.7)], n, (a,), (b,), (b,), x, y)
    gores(m, [(waist - 0.05, z1 - 1.1), (r, z1 - 0.7), (r, z1 - 0.2), (r - 0.2, z1)], (GOLD,), n, x, y, lid=GOLD)


@landmark
def LandmarkCarnival(m):
    # carpet
    fl = octo(43.4, 9.5)
    chunk(m, fl, 0, 0.7, "#A83A5C", ch=0.4, drop=0.25, **look("#A83A5C", "cloth", ts=4))
    q = inset(fl, 1.1)
    for a, b in zip(q, q[1:] + q[:1]):
        ribbon(m, [a, b], [0.5, 0.5], 0.75, GOLD, **look(GOLD))
    for i, (x, y) in enumerate(((-6.5, 18.6), (9.0, 18.8), (19.2, 3.8), (-19.4, 6.4), (-6.0, 7.4), (6.6, 8.2), (19.3, -13.6), (-19.6, -7.4))):
        star(m, x, y, 0.75, 1.0, GOLD, turn=20 * i)

    # ------------------------------------------------ big top
    tx, ty = -1.5, -6.0
    T = 11.25
    lip(m, 10.9, 0.5, 1.7, BLUE, n=16, x=tx, y=ty, turn=T)
    gores(m, [(10.4, 1.5), (10.2, 9.2)], (RED, CREAM), 16, tx, ty, T, tex="cloth", ts=2)
    C = lambda r, s=0.05: canopy(r, 8, s, tx, ty, 22.5)
    prof = ((11.7, 8.6), (9.1, 11.0), (7.2, 14.2), (6.0, 17.2), (5.5, 19.4))
    shell(m, [ring3(C(r), z) for r, z in prof], lambda i, k: (RED, CREAM)[(i // 2) % 2], base=PLUM, tex="cloth", ts=2)
    valance(m, C(11.7), 8.9, 1.9, (GOLD, BLUE), flare=0.45, th=0.25)
    for i in range(8):  # lamps on the eaves
        a = 22.5 + 45 * i
        x, y = polar(11.7, a, tx, ty)
        bead(m, (x, y, 9.0), 0.75, GOLD)
        bulb(m, (x, y, 9.5), 0.6, sides=5)
    # crown
    harlequin(m, [(5.4, 19.0), (5.5, 20.2), (5.6, 21.4)], 16, (CREAM,), (BLUE,), (BLUE,), tx, ty, T)
    lip(m, 5.9, 18.9, 19.5, GOLD, n=16, x=tx, y=ty, turn=T)
    top_deck(m, tx, ty, 22.0, 6.25, 16, RED, BLUE, T)
    for i in range(16):
        x, y = polar(6.12, T + 22.5 * i, tx, ty)
        bulb(m, (x, y, 21.45), 0.42, (x - tx, y - ty, 1.5))
    for i, c in enumerate((RED, BLUE, RED, BLUE)):
        x, y = polar(5.85, 90 * i, tx, ty)
        bar(m, (x, y, 21.6), (x, y, 25.9), 0.32, GOLD, **gold_)
        bead(m, (x, y, 25.8), 0.4, GOLD, sides=5)
        u = Vector((0.9, -0.44, 0)).normalized()
        o = Vector((x, y, 0))
        pennant(m, o + Vector((0, 0, 25.5)), o + Vector((0, 0, 23.5)), o + u * 2.7 + Vector((0, 0, 24.5)), (0.09, 0.18, 0), c)
    step(m, tx, ty, 22.0, 4.1)

    # entrance: marquee arch with curtains
    arch = [(-4.4, 0), (4.4, 0), (4.4, 5.6), (3.2, 7.9), (0, 8.9), (-3.2, 7.9), (-4.4, 5.6)]
    hole = [(a * 0.74, b * 0.82) for a, b in arch]
    with moved(m, (tx, ty + 11.0, 0.6), (90, 0, 180)):
        loft(m, [(arch, -2.0), (arch, 0.9)], RED, **look(RED))
        rows = [[(x, y, z) for x, y in p] for p, z in ((arch, 0.9), (hole, 0.9), (hole, 0.3))]
        shell(m, rows, lambda i, k: None if i == 0 else GOLD if k == 0 else ORANGE)
        sheet(m, [[(x, y, 0.92) for x, y in hole]], PLUM, ts=2)
        for s in (-1, 1):  # curtains drawn aside
            c = [(3.25 * s, 0.05), (1.7 * s, 0.05), (2.75 * s, 2.7), (1.6 * s, 5.4), (0.35 * s, 7.2), (2.3 * s, 6.4), (3.25 * s, 4.6)]
            patch(m, [(x, y, 1.0) for x, y in c], CREAM, up=(0, 0, 1), **look(CREAM, "cloth", ts=3))
            c = [(2.9 * s, 2.45), (2.5 * s, 2.45), (2.4 * s, 3.0), (3.2 * s, 3.0)]
            patch(m, [(x, y, 1.06) for x, y in c], GOLD, up=(0, 0, 1))
        for a, b in zip(arch[1:], arch[2:] + arch[:1]):
            for t in (0.0, 0.5):
                p = Vector(a).lerp(Vector(b), t)
                bulb(m, (p.x * 0.88, 0.1 + p.y * 0.925, 0.92), 0.42)
        loft(m, [(ngon(10, 1.7, 0, 8.6), 0.2), (ngon(10, 1.7, 0, 8.6), 1.35)], BLUE, **look(BLUE))
        patch(m, [(x, y, 1.42) for x, y in starpoly(1.35, 0, 8.6, k=0.5)], GOLD, up=(0, 0, 1), **gold_)

    # ------------------------------------------------ podiums: the way up on the right
    x, y = 3.0, 15.2
    tub(m, x, y, 0.6, 4.5, 5.45, 4.8, (CREAM, RED), n=12)
    wedge_deck(m, x, y, 4.9, 5.5, 6, (RED, CREAM))
    step(m, x, y, 4.9, 3.5)
    x, y = 14.4, 11.0
    tub(m, x, y, 0.6, 3.9, 6.3, 5.5, "stripes", n=12)
    tub(m, x, y, 3.8, 6.7, 6.0, 5.3, (CREAM, BLUE), n=12, foot=False)
    tub(m, x, y, 6.6, 9.3, 5.8, 5.2, "stripes", n=12, foot=False)
    top_deck(m, x, y, 9.7, 5.9, 12, RED, BLUE)
    step(m, x, y, 9.7, 3.8)

    # ------------------------------------------------ chair swing
    x, y = 13.6, -3.5
    lip(m, 4.0, 0.6, 1.6, GOLD, n=10, x=x, y=y)
    harlequin(m, [(3.3, 1.6), (2.7, 2.9), (2.2, 4.2)], 10, (CREAM,), (RED,), (RED,), x, y)
    pole(m, x, y, 4.0, 12.4, 1.75, 5, (BLUE, CREAM), sides=8)
    lip(m, 2.4, 3.9, 4.7, GOLD, n=10, x=x, y=y)
    gores(m, [(1.7, 11.2), (3.4, 12.4), (6.9, 13.7)], (CREAM, RED), 16, x, y)
    P = ngon(16, 7.1, x, y)
    shell(m, [ring3(P, 13.6), ring3(P, 15.3)], lambda i, k: (BLUE, GOLD)[i % 2])
    sheet(m, [ring3(P, 13.6)[::-1]], PLUM)
    valance(m, P, 13.8, 1.2, (RED, CREAM), flare=0.25, th=0.2)
    wedge_deck(m, x, y, 16.0, 7.1, 8, (RED, CREAM))
    step(m, x, y, 16.0, 4.4)
    for i in range(8):
        a, b = polar(7.0, 45 * i + 11.25, x, y)
        bulb(m, (a, b, 14.5), 0.55, (a - x, b - y, 0))
    for i, c in zip((-3, -2, -1, 0, 1, 2, 3), (RED, GOLD, BLUE, PINK, GOLD, RED, BLUE)):  # not on the side of the tent
        d = 36 * i
        with moved(m, (x, y, 0), (0, 0, d)):
            r, z = 6.55, 7.6 + 0.5 * (i % 2)
            for t in (-0.7, 0.7):
                m.tube([(r - 0.35, t, 13.7), (r, t, z)], [0.12, 0.12], GOLD, sides=3, curve=False, **look(GOLD))
            m.box((r - 0.05, 0, z), (1.5, 1.8, 0.45), c, bevel=0, **look(c))
            m.box((r - 0.7, 0, z + 0.7), (0.4, 1.8, 1.4), c, bevel=0, **look(c))

    # ------------------------------------------------ high striker on the left
    x, y = -13.5, 13.0
    tub(m, x, y, 0.6, 6.6, 5.8, 5.0, "stripes", n=12)
    target_deck(m, x, y, 7.0, 5.8, 12)
    step(m, x, y, 7.0, 3.7)
    by = 7.0
    m.box((x, by, 1.6), (5.2, 2.6, 2.2), BLUE, bevel=0.25, **look(BLUE))
    m.box((x, by, 12.2), (3.6, 1.0, 21.6), RED, bevel=0.2, **look(RED))
    cols = (BLUE, VIOLET, PINK, RED, ORANGE, GOLD, "#FFE66A")
    for i, c in enumerate(cols):
        for f in (1, -1):
            z0, z1, w = 7.6 + 1.95 * i, 9.35 + 1.95 * i, 0.55 + 0.09 * i
            face = [(-w, z0), (w, z0), (w + 0.07, z1), (-w - 0.07, z1)]
            sheet(m, [[(x - f * a, by + 0.54 * f, b) for a, b in face]], c)
        for s in (-1, 1):
            bulb(m, (x + 1.35 * s, by + 0.5, 8.4 + 1.95 * i), 0.38, (0, 1, 0))
    m.box((x, by + 0.75, 17.1), (2.0, 0.6, 0.9), CREAM, bevel=0.15, **look(CREAM))
    with moved(m, (x, by, 23.35), (90, 0, 180)):  # the bell
        loft(m, [(ngon(12, 2.3), -0.7), (ngon(12, 2.3), 0.5), (ngon(12, 1.9), 0.95)], GOLD, **gold_)
        loft(m, [(ngon(12, 1.0), 0.9), (ngon(12, 0.7), 1.3)], RED, **look(RED))
        for i in range(8):
            bulb(m, (*polar(2.25, 45 * i), -0.05), 0.42, (*polar(1, 45 * i), 0))
    with moved(m, (-7.0, 13.6, 1.75), (0, 78, 62)):  # mallet leaning on the carpet
        m.cyl((0, 0, 0), 1.15, 2.9, RED, rot=(90, 0, 0), sides=8, bevel=0.2, smooth=False, **look(RED))
        bar(m, (0, 0, 0), (0, 0, 5.4), 0.55, CREAM, sides=5, tex="wood", c2=SECOND[GOLD])

    # ------------------------------------------------ acrobat platform
    x, y = -16.0, 0.0
    lip(m, 3.0, 0.6, 1.5, GOLD, n=10, x=x, y=y)
    gores(m, [(2.5, 1.5), (1.3, 3.0)], (BLUE,), 10, x, y)
    pole(m, x, y, 2.8, 12.6, 1.15, 8, (RED, CREAM), sides=8)
    gores(m, [(1.1, 11.0), (2.4, 12.4), (5.4, 13.4), (5.4, 14.1)], (BLUE, CREAM), 12, x, y)
    top_deck(m, x, y, 14.6, 5.45, 12, BLUE, RED)
    valance(m, ngon(12, 5.4, x, y), 13.7, 1.1, (RED, GOLD), flare=0.2, th=0.2)
    step(m, x, y, 14.6, 3.5)
    for s in (-1, 1):  # ladder
        bar(m, (x + 0.85 * s, y + 1.5, 0.7), (x + 0.85 * s, y + 1.5, 12.6), 0.3, GOLD, **gold_)
    for i in range(7):
        bar(m, (x - 0.85, y + 1.5, 2.2 + 1.5 * i), (x + 0.85, y + 1.5, 2.2 + 1.5 * i), 0.26, GOLD, sides=3, **gold_)

    # ------------------------------------------------ bunting, balloons, toys
    P1, P2 = Vector((-12.0, 7.0, 18.5)), Vector((*polar(6.2, 112.5, tx, ty), 18.0))
    bunting(m, P1, P2, 1.6, 6, 1.5, 1.7, (GOLD, PINK, CREAM, BLUE), seg=6, rope=0.13)
    bx, by = 7.4, 8.0
    lip(m, 1.5, 0.6, 1.5, GOLD, n=8, x=bx, y=by)
    for (a, b, z, r), c in zip(((0, 0, 9.6, 1.5), (-1.7, 0.4, 7.9, 1.3), (0.6, 1.7, 7.0, 1.2), (0.9, -1.3, 7.4, 1.2)), (RED, GOLD, BLUE, PINK, VIOLET)):
        balloon(m, (bx + a, by + b, z), r, c)
        m.tube([(bx, by, 1.4), (bx + a, by + b, z - 1.3 * r)], [0.12] * 2, CREAM, sides=3, curve=False)
    circus_ball(m, (18.6, -12.6, 2.6), 2.05, (RED, CREAM))
    pin(m, 15.6, -14.6, 0.6, BLUE)
    pin(m, 13.4, -15.2, 0.6, RED)
    # popcorn box in the back corner
    with moved(m, (-15.6, -13.4, 0.6), (0, 0, 25)):
        side = [q for t in range(4) for q in turned([(-1.9 + 3.8 * i / 5, -1.9) for i in range(5)], 90 * t)]
        shell(m, [ring3(side, 0), ring3([(a * 1.3, b * 1.3) for a, b in side], 4.8)], lambda i, k: (RED, CREAM)[(i % 5) % 2], lid=CREAM)
        r = random.Random(4)
        for i in range(9):
            a, b = polar(1.75 if i < 7 else 0.75, 360 / 7 * i if i < 7 else 180 * i)
            m.lathe((a, b, 5.0 if i < 7 else 6.1), [(0, -1.1), (1.15, -0.3), (0.85, 0.7), (0, 1.1)], "#FFECD2", (r.uniform(-30, 30), r.uniform(-30, 30), 40 * i), 6, tex="skin", c2="#FFC45A", ts=3)


if __name__ == "__main__":
    S.run()
