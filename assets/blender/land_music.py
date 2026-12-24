"""Landmark for Boogie Boulevard: a giant drum kit on a record, with piano key stairs, a conga and a trumpet as tall as a house."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landkit import *
from kit import shade

BRASS, brass_ = "#FFC23C", dict(tex="metal", c2="#D8811E")
RED, red_ = "#EE3F54", dict(tex="skin", c2="#B41E58", ts=1.2)
CREAM, cream_ = "#FFF5E0", dict(tex="skin", c2="#F2CFA0", ts=1.2)
BLACK, black_ = "#40385C", dict(tex="skin", c2="#28213E", ts=1.5)
WOOD, wood_ = "#C4743E", dict(tex="wood", c2="#7E3A24", ts=1.2)
KEY = dict(tex="skin", c2="#EED9C0", ts=1.0)


# ---------------------------------------------------------------------- helpers
def aimed(d):
    return tuple(math.degrees(x) for x in Vector(d).to_track_quat("Z", "Y").to_euler())


def sheet(m, prof, color, n=12, lobe=0.0, loc=(0, 0, 0), rot=(0, 0, 0), dip=0.0, **kw):
    """Open skin spun round Z. prof = [(radius, z, lobe share), ...]; it faces the right-hand side of the way it runs:
    up = outwards, then over the lip and down = into the cup. lobe makes every second point stick out (flower horns)."""
    bm = bmesh.new()
    rows = []
    for p in prof:
        r, z, k = (*p, 0)[:3] if len(p) == 2 else p
        if r < 1e-3:
            rows.append([bm.verts.new((0, 0, z))])
            continue
        rows.append([bm.verts.new((r * (1 + lobe * k * (1 if i % 2 else -1)) * math.cos(2 * math.pi * i / n), r * (1 + lobe * k * (1 if i % 2 else -1)) * math.sin(2 * math.pi * i / n), z - (dip * k if i % 2 else 0))) for i in range(n)])
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            j = (i + 1) % n
            q = list(dict.fromkeys([a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]))
            bm.faces.new(q)
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    want = Euler([rad(a) for a in rot]).to_matrix() @ bm.faces[0].normal
    kw.setdefault("smooth", True)
    m._add(bm, loc, rot, color, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    if me.polygons[0].normal.dot(want) < 0:
        me.flip_normals()
    return m


def speaker(m, r, h=0.5, ring=BRASS, cone=RED, cap=BLACK, n=10, rk=None, ck=None):
    """Loudspeaker lying on z = 0, looking up."""
    sheet(m, [(r, -0.05), (r * 0.94, h), (r * 0.76, h)], ring, n, smooth=False, **(rk or brass_))
    sheet(m, [(r * 0.76, h), (r * 0.34, 0.06)], cone, n, **(ck or red_))
    sheet(m, [(r * 0.34, 0.06), (0, h * 0.85)], cap, n, **black_)


def horn(m, p, d, s, out=BRASS, inn=RED, n=16, lobe=0.0, dip=0.0, ok=None, ik=None):
    """Flared bell: narrow end at p, opening towards d. 3 long and 2.9 in radius at s = 1."""
    kw = dict(n=n, lobe=lobe, dip=dip * s, loc=p, rot=aimed(d))
    f = lambda pr: [(a * s, b * s, c) for a, b, c in pr]
    sheet(m, f([(0.45, 0, 0), (0.95, 1.8, 0.3), (2.7, 3.0, 1), (2.5, 3.16, 1)]), out, **kw, **(ok or brass_))
    sheet(m, f([(2.5, 3.16, 1), (0.95, 2.3, 0.3), (0, 1.2, 0)]), inn, **kw, **(ik or red_))


def notes(m, x, y, z, s, color=RED, **kw):
    """Two notes joined by a beam, upright for a viewer in front."""
    kw = kw or red_
    f = lambda pts: [(x - a * s, y - b * s) for a, b in pts]
    decal(m, f([(-0.42, -0.72), (-0.42, 0.42), (0.62, 0.66), (0.62, -0.46), (0.86, -0.46), (0.86, 1.06), (-0.66, 0.78), (-0.66, -0.72)]), z, color, **kw)
    for a, b in ((-0.82, -0.72), (0.5, -0.46)):
        decal(m, f(turned([(0.42 * math.cos(rad(45 * i)), 0.31 * math.sin(rad(45 * i))) for i in range(8)], 18, a, b)), z + 0.006, color, **kw)


def wall(az, r, z=0.0):
    """Arguments for moved(): local x = right, y = up, z = out of a wall that looks towards az."""
    return (r * math.cos(rad(az)), r * math.sin(rad(az)), z), (90, 0, az + 90)


def pat(kw, ts):
    """Same material with a finer pattern: the landmark is four times as big as a prop."""
    return {**kw, "ts": ts}


@landmark
def LandmarkMusic(m):
    BR, RD, CR, BK, WD = pat(brass_, 3), pat(red_, 4), pat(cream_, 4), pat(black_, 4), pat(wood_, 3)

    def deco(x, y, z, r, kind):
        if kind == "note":
            notes(m, x, y + 0.1, z, r * 0.42, RED, **RD)
        elif kind == "star":
            decal(m, starpoly(r * 0.5, x, y, turn=-90), z, RED, **RD)
        elif kind == "sun":
            decal(m, starpoly(r * 0.52, x, y, n=8, k=0.62), z, BRASS, **BR)
            decal(m, ngon(10, r * 0.22, x, y), z + 0.02, RED, **RD)
        else:
            decal(m, ngon(14, r * 0.42, x, y), z, "#F4D3A2", **CR)

    def kitdrum(x, y, z0, z, r, shell, kw, kind, n=18, lugs=8, trim=RED, tk=None, body=None):
        """Drum with a flat head at z: hoop, lugs with wing bolts, painted skin."""
        tk = tk or RD
        T = 180 / n
        R = lambda q: ngon(n, q, x, y, T)
        if body:
            drum(m, x, y, body, shell, n=n, turn=T, **kw)
        else:
            drum(m, x, y, [(r - 0.45, z0 + 0.3), (r - 0.45, z - 0.8)], shell, n=n, turn=T, **kw)
            loft(m, [(R(r), z0), (R(r - 0.05), z0 + 1.0)], trim, **tk)
        rim(m, R(r), R(r - 0.95), z - 1.3, z, trim, ch=0.22, **tk)
        decal(m, R(r - 0.93), z - 0.03, CREAM, **CR)
        ringpaint(m, x, y, z, r * 0.68, r * 0.73, BRASS, n=n, turn=T, lift=0.0, **BR)
        deco(x, y, z + 0.01, r, kind)
        for i in range(lugs):
            a = 360 * i / lugs + 180 / lugs
            p = polar(r - 0.05, a, x, y)
            lo = max(z0 + 0.5, z - 5.0)
            drum(m, *p, [(0.4, lo), (0.66, z - 0.1)], BRASS, n=6, turn=a, **BR)
            decal(m, turned([(-1.2, -0.24), (0.3, -0.44), (0.3, 0.44), (-1.2, 0.24)], a, *polar(r - 0.25, a, x, y)), z + 0.03, BRASS, **BR)

    # ------------------------------------------------ the record everything stands on
    n = 28
    loft(m, [(ngon(n, 21.7), 0), (ngon(n, 21.7), 0.4), (ngon(n, 21.3), 0.7)], "#4A4070", **BK)
    for r, w in ((20.2, 0.18), (18.8, 0.18), (17.2, 0.3), (12.0, 0.18), (10.4, 0.18)):
        ringpaint(m, 0, 0, 0.7, r - w, r + w, "#7666A6", n=n, lift=0.03, **BK)

    # ------------------------------------------------ bass drum lying on its side
    by, bz = -7.0, 8.7
    n = 22
    with moved(m, *wall(90, by, bz)):
        drum(m, 0, 0, [(7.45, -5.2), (7.45, 5.2)], RED, n=n, **RD)
        for s in (-1, 1):
            o, i = ngon(n, 8.2), ngon(n, 6.9)
            z0, z1 = (4.5, 5.9) if s > 0 else (-5.9, -4.5)
            hoop(m, [(o, z0), (o, z1), (i, z1), (i, z0)], CREAM, **CR)
            patch(m, [(*p, 5.35 * s) for p in ngon(n, 7.0)], "#FFFAEC", up=(0, 0, s), **CR)
        for q0, q1, c, kw in ((6.1, 6.5, BRASS, BR), (4.7, 5.6, RED, RD)):
            for i in range(n):
                a, b = 360 * i / n, 360 * (i + 1) / n
                patch(m, [(*polar(q0, a), 5.4), (*polar(q1, a), 5.4), (*polar(q1, b), 5.4), (*polar(q0, b), 5.4)], c, **kw)
        # the big note on the skin
        N = lambda pts: [(a * 2.9, b * 2.9 - 0.4, 5.43) for a, b in pts]
        patch(m, N([(-0.42, -0.72), (-0.42, 0.42), (0.62, 0.66), (0.62, -0.46), (0.86, -0.46), (0.86, 1.06), (-0.66, 0.78), (-0.66, -0.72)]), BLACK, **BK)
        for a, b in ((-0.82, -0.72), (0.5, -0.46)):
            patch(m, [(x, y, 5.45) for x, y, _ in N(turned([(0.42 * math.cos(rad(36 * i)), 0.31 * math.sin(rad(36 * i))) for i in range(10)], 18, a, b))], BLACK, **BK)
        for i in range(10):  # tension rods from hoop to hoop
            a = 36 * i + 18
            x, y = polar(7.75, a)
            m.box((x, y, 0), (0.5, 0.55, 9.2), BRASS, rot=(0, 0, a), bevel=0, **BR)
            m.box((*polar(8.1, a), 5.2), (0.7, 1.0, 1.7), BRASS, rot=(0, 0, a), bevel=0, **BR)
    for s in (-1, 1):  # spurs
        bar(m, (6.4 * s, -3.4, 5.4), (9.4 * s, -1.6, 0.8), 0.7, BRASS, sides=6, **BR)
        m.ball((9.4 * s, -1.6, 1.1), 0.7, BLACK, detail=1, **BK)
    # pedal
    chunk(m, [(-1.2, 0.2), (1.2, 0.2), (1.5, 5.4), (-1.5, 5.4)], 0.6, 1.3, BRASS, ch=0.2, **BR)
    for y in (1.5, 2.7, 3.9):
        decal(m, rect(1.7, 0.45, 0, y), 1.33, RED, **RD)
    bar(m, (0, 0.6, 1.2), (0, -0.4, 4.4), 0.45, BRASS, sides=6, **BR)
    m.lathe((0, -0.55, 4.7), [(0, -1.1), (0.95, -0.5), (0.95, 0.5), (0, 1.1)], CREAM, rot=(90, 0, 0), sides=8, **CR)

    # ------------------------------------------------ way up on the left: snare, floor tom, conga
    kitdrum(1.7, 13.2, 0.5, 3.6, 5.3, BRASS, BR, "plain")
    step(m, 1.7, 13.2, 3.6, 3.65)
    x, y = -10.6, 13.6
    kitdrum(x, y, 1.6, 7.4, 5.7, CREAM, CR, "star")
    drum(m, x, y, [(5.0, 0.6), (5.0, 1.8)], BLACK, n=12, **BK)
    for i in range(9):  # harlequin shell
        a = 40 * i + 10
        with moved(m, *(lambda w: ((w[0][0] + x, w[0][1] + y, 4.5), w[1]))(wall(a, 5.24))):
            patch(m, [(0, -1.7, 0.06), (1.35, 0, 0.06), (0, 1.7, 0.06), (-1.35, 0, 0.06)], RED, **RD)
    step(m, x, y, 7.4, 3.9)
    x, y = -14.6, 2.0
    kitdrum(x, y, 0.6, 13.2, 5.3, WOOD, WD, "sun", n=16, body=[(4.8, 0.5), (5.5, 3.5), (5.9, 7.0), (5.5, 10.2), (4.9, 12.4)], trim=BRASS, tk=BR, lugs=6)
    for z, r in ((1.0, 5.05), (4.2, 5.75), (9.0, 5.75)):
        loft(m, [(ngon(16, r, x, y, 11.25), z), (ngon(16, r + 0.05, x, y, 11.25), z + 0.9)], RED, **RD)
    step(m, x, y, 13.2, 3.6)

    # ------------------------------------------------ way up on the right: piano key stairs
    def keys(x, y, top, sp):
        w, d = 8.6, 7.8
        chunk(m, rect(w, d, x, y), 0, 1.4, BRASS, ch=0.2, drop=0.25, **BR)
        loft(m, [(rect(w - 0.5, d - 0.5, x, y), 1.2), (rect(w - 0.5, d - 0.5, x, y), top - 1.2)], RED, **RD)
        for i in range(3):
            chunk(m, rect(w / 3 - 0.12, d, x + (i - 1) * w / 3, y), top - 1.5, top, ("#FFF8E6", "#FFEFD0")[i % 2], ch=0.16, drop=0.25, **CR)
        for s in (-1, 1):
            chunk(m, rect(1.35, 4.6, x + s * w / 6, y - 1.6), top - 1.6, top + 0.24, BLACK, ch=0.14, **BK)
        for z in sp:  # loudspeakers in the outer side
            with moved(m, (x + w / 2 - 0.27, y, z), wall(0, 0)[1]):
                speaker(m, 2.0, 0.5, ring=BRASS, cone=CREAM, cap=BLACK, n=12, rk=BR, ck=CR)
        step(m, x, y, top, 3.9, 3.6)

    keys(12.4, 13.6, 4.4, ())
    keys(15.4, 5.2, 8.8, (4.3,))
    keys(14.7, -3.2, 13.2, (4.0, 8.7))
    for x, y, z0, z1, k in ((12.4, 17.27, 1.5, 2.9, 3), (15.4, 8.87, 4.7, 7.3, 3), (14.7, 0.47, 9.1, 11.7, 3)):  # cream sound holes in the risers
        for i in range(k):
            cx = x + (i - 1) * 2.4
            front(m, [(-0.75, z0), (0.75, z0), (0.75, z1 - 0.5), (0, z1), (-0.75, z1 - 0.5)], y + 0.03, CREAM, x=cx, **CR)

    # ------------------------------------------------ the top: tom on the bass drum
    for s in (-1, 1):
        bar(m, (2.4 * s, by, 15.6), (2.4 * s, by, 18.0), 1.6, BRASS, sides=8, **BR)
    kitdrum(0, by, 17.4, 21.8, 6.2, RED, RD, "note", n=20, lugs=10, trim=BRASS, tk=BR)
    step(m, 0, by, 21.8, 4.2)

    # ------------------------------------------------ trumpet standing on its bend
    ty = -13.4
    m.tube([(-14.6, ty, 18.2), (-14.6, ty, 4.6), (-14.0, ty, 2.9), (-12.5, ty, 2.2), (-11.0, ty, 2.9), (-10.4, ty, 4.6), (-10.4, ty, 13.0), (-10.9, ty, 14.5), (-12.3, ty, 15.1)], [1.05, 1.0, 1.0, 1.0, 1.0, 0.95, 0.9, 0.9, 0.9], BRASS, sides=9, curve=False, **BR)
    drum(m, -12.5, ty, [(3.2, 0.6), (3.0, 1.3), (1.6, 2.2)], RED, n=12, **RD)
    horn(m, (-14.6, ty, 17.7), (0.02, 0.24, 1), 1.98, n=18, ok=BR, ik=RD)
    for z in (5.6, 12.4):
        for x in (-14.6, -10.4):
            drum(m, x, ty, [(1.3, z), (1.3, z + 0.8)], CREAM, n=9, **CR)
    for i in range(3):
        z = 5.9 + 2.5 * i
        with moved(m, (-12.5, ty, z), wall(90, 0)[1]):
            drum(m, 0, 0, [(0.95, -1.9), (0.95, 2.0)], BRASS, n=10, **BR)
            drum(m, 0, 0, [(0.45, 1.9), (0.45, 2.9)], BRASS, n=6, **BR)
            drum(m, 0, 0, [(0.9, 2.8), (0.8, 3.3)], RED, n=10, **RD)
    bar(m, (-14.6, ty, 9.6), (-10.4, ty, 9.6), 0.6, BRASS, sides=6, **BR)

    # ------------------------------------------------ cymbals
    for cx, cy, cz, r, rot in ((9.6, -14.6, 22.6, 5.6, (-14, -10, 0)), (3.2, -17.4, 16.6, 3.8, (12, 6, 0))):
        bar(m, (cx, cy, 0.6), (cx, cy, cz + 1.0), 0.6, BRASS, sides=6, **BR)
        for i in range(3):
            q = polar(2.6, 120 * i + 30, cx, cy)
            bar(m, (cx, cy, 4.2), (*q, 0.7), 0.5, BRASS, sides=5, **BR)
        with moved(m, (cx, cy, cz), rot):
            m.lathe((0, 0, 0), [(0, -0.05), (r, -0.35), (r * 0.26, 0.4), (r * 0.18, 1.0), (0, 1.15)], "#FFCB48", sides=16, smooth=True, **BR)
            for q in (0.5, 0.8):  # hammered rings
                h = 0.4 - 0.75 * (q - 0.26) / 0.74 + 0.05
                ringpaint(m, 0, 0, h, r * q - 0.12, r * q + 0.12, "#D98A22", n=16, lift=0.03, **BR)
            m.ball((0, 0, 1.3), 0.5, RED, detail=1, **RD)

    # ------------------------------------------------ sticks and a maraca dropped in front
    for a, b in (((-3.6, 20.0, 1.15), (6.0, 18.9, 1.15)), ((-2.4, 18.4, 1.75), (5.0, 20.6, 1.2))):
        A, B = Vector(a), Vector(b)
        m.tube([A, A.lerp(B, 0.86), A.lerp(B, 0.92), B], [0.42, 0.34, 0.5, 0.3], WOOD, sides=7, curve=False, **WD)
    with moved(m, (19.4, -9.6, 2.2), (0, 70, -40)):
        m.lathe((0, 0, 0), [(0, -2.0), (1.4, -1.2), (1.75, 0), (1.1, 1.3), (0, 1.8)], RED, sides=10, tex="stripes", c2=CREAM, ts=3)
        m.lathe((0, 0, 0), [(0.45, 1.2), (0.36, 5.0), (0.6, 5.6)], WOOD, sides=7, **WD)


S.run()
