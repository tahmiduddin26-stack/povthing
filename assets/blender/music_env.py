"""World kit for Boogie Boulevard: a town made of instruments in broad daylight. Ground is royal blue with record grooves,
platforms are drum heads, a gold record and a cassette, pillars are speaker stacks. Brass, cherry enamel, cream, walnut. No neon."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import math
import random

import bmesh
from mathutils import Euler, Matrix, Vector

import kit
from kit import INK, shade
from landkit import (bar, ccw, chunk, decal, drum, hoop, inset, loft, moved, ngon, octo, patch, polar, rad, rect, ribbon, rim, ringpaint, side_plate, starpoly, turned, uncool)

S = kit.Set("music_env")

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


def quaver(m, x, y, z, s, color, turn=0, **kw):
    f = lambda pts: turned([(-a * s, -b * s) for a, b in pts], turn, x, y)
    decal(m, f([(0, -0.7), (0.22, -0.7), (0.22, 0.45), (0.8, 0.0), (0.72, 0.5), (0.22, 1.0), (0, 1.0)]), z, color, **kw)
    decal(m, f(turned([(0.42 * math.cos(rad(60 * i)), 0.31 * math.sin(rad(60 * i))) for i in range(6)], 18, -0.17, -0.7)), z + 0.004, color, **kw)


def arc(m, x, y, r0, r1, a0, a1, n, z, color, **kw):
    """Painted piece of a ring."""
    pts = [polar(r1, a0 + (a1 - a0) * i / n, x, y) for i in range(n + 1)]
    q = [polar(r0, a0 + (a1 - a0) * i / n, x, y) for i in range(n + 1)]
    for i in range(n):
        decal(m, [q[i], pts[i], pts[i + 1], q[i + 1]], z, color, **kw)


def wall(az, r, z=0.0):
    """Arguments for moved(): local x = right, y = up, z = out of a wall that looks towards az."""
    return (r * math.cos(rad(az)), r * math.sin(rad(az)), z), (90, 0, az + 90)


# ---------------------------------------------------------------------- ground and walls
@S.model(tris=300, res=1024)
def MusicTile(m):
    m.piece("Body")
    blue = dict(tex="skin", c2="#2C46C2", ts=3.5)
    loft(m, [(rect(32, 32), 0), (rect(32, 32), 2.0)], "#2F4FD0", **blue)
    dark, light = dict(tex="skin", c2="#223A9E", ts=4), dict(tex="skin", c2="#3454CE", ts=4)
    ringpaint(m, 0, 0, 2.0, 13.0, 14.2, "#2944B8", n=28, lift=0.02, **dark)
    ringpaint(m, 0, 0, 2.0, 9.4, 9.9, "#3F62DE", n=24, lift=0.02, **light)
    ringpaint(m, 0, 0, 2.0, 5.2, 6.4, "#2944B8", n=20, lift=0.02, **dark)
    decal(m, ngon(12, 2.0), 2.02, "#4468E2", **light)
    for i in range(4):
        x, y = turned([(-16, -16)], 90 * i)[0]
        arc(m, x, y, 5.0, 6.2, 90 * i, 90 * i + 90, 5, 2.02, "#2944B8", **dark)
        arc(m, x, y, 0, 2.2, 90 * i, 90 * i + 90, 2, 2.02, "#4468E2", **light)


@S.model(tris=500)
def MusicWall(m):
    """Giant piano keys standing in a red enamel case."""
    m.piece("Body")
    chunk(m, rect(16, 5), 0, 1.5, "#D93A50", ch=0.25, drop=0.35, **red_)
    chunk(m, rect(16, 3.9), 1.3, 2.1, BRASS, ch=0.2, drop=0.25, **brass_)
    w = 16 / 7
    tops = (7.6, 8.3, 9.0, 8.5, 7.7, 8.2, 8.7)
    for i, h in enumerate(tops):
        x = -8 + w * (i + 0.5)
        loft(m, [(rect(w - 0.14, 2.5, x), 1.6), (rect(w - 0.14, 2.5, x), h - 0.4), (rect(w - 0.5, 2.0, x), h)], (CREAM, "#FFEFD2")[i % 2], **KEY)
    for i in (0, 1, 3, 4, 5):  # two and three black keys, on both faces and over the top
        x, h = -8 + w * (i + 1), (tops[i] + tops[i + 1]) / 2
        loft(m, [(rect(1.0, 3.5, x), 4.5), (rect(1.25, 4.0, x), 4.9), (rect(1.25, 4.0, x), h - 0.3), (rect(0.8, 3.2, x), h + 0.25)], BLACK, **black_)
    for s in (90, 270):  # brass knobs on the case
        for i in range(4):
            with moved(m, *wall(s, 2.45, 0.75)):
                drum(m, -6 + 4 * i, 0, [(0.5, -0.1), (0.34, 0.25)], BRASS, n=6, **brass_)


# ---------------------------------------------------------------------- pillars
@S.model(tris=500)
def MusicCap(m):
    """Drum: cream head, cherry hoop, brass rods with round nuts all round."""
    m.piece("Body")
    with moved(m, scale=(1.06, 1.06, 1)):
        n = 16
        T = 180 / n
        drum(m, 0, 0, [(5.0, 0.4), (5.0, 2.2)], RED, n=n, turn=T, **red_)
        drum(m, 0, 0, [(5.45, 0.0), (5.45, 0.5)], BRASS, n=n, turn=T, **brass_)
        R = lambda r: ngon(n, r, turn=T)
        rim(m, R(5.65), R(4.8), 2.0, 3.0, RED, ch=0.16, **red_)
        decal(m, R(4.82), 2.97, CREAM, tex="skin", c2="#F6DDB6", ts=1.0)
        ringpaint(m, 0, 0, 2.97, 4.05, 4.35, BRASS, n=n, turn=T, lift=0.02, **brass_)
        notes(m, 0, 0.1, 3.0, 2.0)
        for i in range(8):
            a = 45 * i + 22.5
            x, y = polar(5.52, a)
            drum(m, x, y, [(0.4, 0.2), (0.62, 3.0)], BRASS, n=6, turn=a, **brass_)
            q = turned([(-1.0, -0.2), (0.5, -0.36), (0.5, 0.36), (-1.0, 0.2)], a, *polar(5.35, a))
            decal(m, q, 3.02, BRASS, **brass_)


@S.model(tris=250)
def MusicColumn(m):
    """Speaker stack: big cones front and back, woven cloth and a handle on the sides."""
    m.piece("Body")
    O = lambda w: octo(w, 1.5 - (9 - w) / 2 * 0.4)
    loft(m, [(O(8.5), 0.5), (O(8.5), 7.5)], "#5A4A7C", **{**black_, "c2": "#3C3058"})
    loft(m, [(O(9), 0), (O(9), 0.45), (O(8.4), 0.75)], uncool(BRASS, 0.5), **brass_)
    loft(m, [(O(8.4), 7.25), (O(9), 7.55), (O(9), 8)], BRASS, **brass_)
    for az in (90, 270):
        with moved(m, *wall(az, 4.25, 3.35)):
            speaker(m, 2.35, 0.45, ring=CREAM, cone=RED, cap=BRASS, n=8, rk=cream_)
        with moved(m, *wall(az, 4.25, 6.4)):
            for x in (-1.5, 1.5):
                sheet(m, [(0.66, 0), (0.5, 0.35), (0, 0.05)], BRASS, 5, loc=(x, 0, 0), smooth=False, **brass_)
    for az in (0, 180):
        with moved(m, *wall(az, 4.27, 4)):
            patch(m, [(*p, 0.02) for p in rect(5.2, 5.6)], CREAM, up=(0, 0, 1), **cream_)
            patch(m, [(*p, 0.05) for p in rect(4.5, 4.9)], RED, up=(0, 0, 1), tex="cloth", c2="#B41E58", ts=1)
            patch(m, [(*p, 0.09) for p in [(0, -1.9), (1.7, 0), (0, 1.9), (-1.7, 0)]], CREAM, up=(0, 0, 1), **cream_)


@S.model(tris=800)
def MusicTower(m):
    """Gramophone cabinet with a gold record on top and a flower horn at every corner."""
    m.piece("Body")
    O = lambda w, c=2.2: octo(w, c)
    loft(m, [(O(9), 0), (O(10.0), 1.3), (O(11.4), 4.2)], WOOD, **wood_)
    loft(m, [(O(10.2), 1.0), (O(10.3), 1.6)], BRASS, **brass_)
    loft(m, [(O(11.2), 4.0), (O(12.9, 2.6), 4.6), (O(12.9, 2.6), 5.7), (O(12.4, 2.5), 5.97)], RED, **red_)
    for az in (0, 90, 180, 270):
        with moved(m, *wall(az, 5.35, 2.85)):  # sound holes
            for x in (-2.4, 0, 2.4):
                patch(m, [(x + a, b, 0.13 + b * 0.22) for a, b in ((-0.7, -1.0), (0.7, -1.0), (0.7, 0.4), (0, 1.1), (-0.7, 0.4))], CREAM, **cream_)
    n = 18
    T = 10
    chunk(m, ngon(n, 5.75, turn=T), 5.7, 6.0, BRASS, ch=0.12, **brass_)
    for r in (3.6, 4.7):
        ringpaint(m, 0, 0, 6.0, r - 0.09, r + 0.09, "#D98A22", n=n, turn=T, lift=0.02, **brass_)
    decal(m, ngon(12, 2.75, turn=15), 6.03, CREAM, **cream_)
    notes(m, 0, 0.1, 6.05, 1.35)
    for i in range(4):
        a = 45 + 90 * i
        x, y = polar(6.6, a)
        m.tube([(*polar(5.6, a), 3.2), (*polar(7.0, a), 3.9), (*polar(7.05, a), 5.4)], [0.75, 0.6, 0.55], BRASS, sides=6, curve=False, **brass_)
        horn(m, (*polar(7.0, a), 5.1), (math.cos(rad(a)) * 0.45, math.sin(rad(a)) * 0.45, 1), 0.86, *((BRASS, RED) if i % 2 else (RED, CREAM)), n=12, lobe=0.13, dip=0.3,
             ok=brass_ if i % 2 else red_, ik=red_ if i % 2 else cream_)


# ---------------------------------------------------------------------- moving platforms
@S.model(tris=500)
def MusicBouncer(m):
    """Loudspeaker on its back: four bolted ears, the cone jumps."""
    m.piece("Body")
    with moved(m, scale=(1.08, 1.08, 1)):
        out = []
        for i in range(4):
            a = 90 * i + 45
            out += [polar(3.6, a - 25), polar(4.45, a - 9), polar(4.45, a + 9), polar(3.6, a + 25)]
        loft(m, [(inset(out, 0.4), 0), (out, 0.5), (inset(out, 0.12), 1.25)], BLACK, **{**black_, "c2": "#5A4A7C"})
        sheet(m, [(3.7, 0.45), (3.5, 1.55), (3.05, 1.55), (2.6, 0.8)], BRASS, 16, smooth=False, **brass_)
        for i in range(4):
            drum(m, *polar(3.98, 90 * i + 45), [(0.42, 1.2), (0.3, 1.5)], BRASS, n=6, **brass_)
        m.piece("Extra", joint=(0, 0, 0.8))
        n = 16
        sheet(m, [(2.4, 0.8), (3.0, 1.45), (2.65, 1.8), (3.15, 2.3), (2.6, 2.6)], CREAM, n, smooth=False, **cream_)
        sheet(m, [(2.6, 2.6), (1.45, 2.05)], RED, n, **red_)
        sheet(m, [(1.45, 2.05), (0.95, 2.8), (0, 3.0)], BRASS, n, **brass_)
        sheet(m, [(0, 0.8), (2.4, 0.8)], CREAM, n)


@S.model(tris=400)
def MusicMover(m):
    """Cassette with turning reels in its window."""
    m.piece("Body")
    o = octo(12, 0.7, 8)
    loft(m, [(inset(o, 0.3), 0.25), (o, 0.6), (o, 1.75), (inset(o, 0.25), 2.0)], CREAM, **cream_)
    chunk(m, [(-3.6, 1.7), (3.6, 1.7), (4.2, 4.0), (-4.2, 4.0)], 1.9, 2.05, BRASS, ch=0.08, **brass_)  # thick foot of a cassette
    f = octo(11, 0.5, 5.2, y=-0.95)
    chunk(m, f, 1.9, 2.03, RED, ch=0.05, **red_)
    decal(m, rect(10.7, 0.55, 0, -2.75), 2.05, CREAM, **cream_)
    chunk(m, octo(6.2, 0.9, 2.7, y=-0.7), 1.9, 2.05, "#5A4A7C", ch=0.06, **black_)
    for s in (-1, 1):
        x = 1.65 * s
        decal(m, ngon(10, 1.12, x, -0.7), 2.065, BRASS, **brass_)
        decal(m, starpoly(0.82, x, -0.7, n=6, k=0.6, turn=20), 2.08, CREAM, **cream_)
        for k in (3.95, 4.85):  # direction arrows
            decal(m, [(s * k, -2.05), (s * (k + 0.75), -0.7), (s * k, 0.65), (s * (k - 0.5), 0.65), (s * (k + 0.22), -0.7), (s * (k - 0.5), -2.05)], 2.05, BRASS, **brass_)
        for y in (-3.3, 3.3):
            drum(m, 5.2 * s, y, [(0.42, 1.95), (0.3, 2.08)], BRASS, n=6, **brass_)
        for y in (-3.95, 3.95):  # wheels
            with moved(m, *wall(90 if y > 0 else 270, 3.85, 0.72)):
                drum(m, 3.6 * s, 0, [(0.72, -0.3), (0.72, 0.3), (0.5, 0.42)], RED, n=8, **red_)


@S.model(tris=350)
def MusicCrumble(m):
    """Broken record, the pieces barely holding together."""
    m.piece("Body")
    rnd = random.Random(7)
    ang = [8, 62, 128, 171, 236, 298]
    drum(m, 0, 0, [(2.4, 0), (3.4, 0.6), (3.5, 1.3)], "#2C2444", n=10, tex="skin", c2="#171228")
    k = len(ang)
    jag = [(rnd.choice((-1, 1)) * rnd.uniform(6, 10), rnd.uniform(1.9, 2.6)) for _ in ang]
    P = lambda r, a: polar(r, a)
    for i in range(k):
        j = (i + 1) % k
        a0, a1 = ang[i], ang[i] + (ang[j] - ang[i]) % 360
        R = 4.05 + (0.0, 0.12, -0.05, 0.15, 0.0, 0.1)[i]
        seg = 3 if a1 - a0 > 50 else 2
        edge = [P(R, a0 + (a1 - a0) * t / seg) for t in range(seg + 1)]
        cell = [P(0.12, (a0 + a1) / 2), P(1.25, a0 - jag[i][0]), P(jag[i][1] + 0.4, a0 + jag[i][0]), *edge, P(jag[j][1] + 0.4, a1 + jag[j][0]), P(1.25, a1 - jag[j][0])]
        cell = inset(cell, 0.1)
        z = 2.0 - (0, 0.09, 0, 0.13, 0.03, 0.08)[i]
        loft(m, [(cell, 0.95), (inset(cell, 0.09), z)], (RED, "#FF6268")[i % 2], **{**red_, "ts": 1.5})
        for r, pad in ((2.75, 11), (3.4, 7)):
            arc(m, 0, 0, r - 0.1, r + 0.1, a0 + pad, a1 - pad, seg, z + 0.02, "#A81C4C", **red_)
        q = [P(0.3, (a0 + a1) / 2), P(1.2, a0 - jag[i][0] + 10), P(1.65, a0 + (a1 - a0) * 0.3), P(1.65, a0 + (a1 - a0) * 0.7), P(1.2, a1 - jag[j][0] - 10)]
        decal(m, q, z + 0.03, (CREAM, "#FFE3A8")[i % 2], **cream_)


@S.model(tris=800)
def MusicCannon(m):
    """Tuba on a snare drum: you are the next note."""
    m.piece("Body")
    n = 14
    drum(m, 0, 0, [(3.7, 0), (3.7, 1.0)], CREAM, n=n, **cream_)
    for z in (0, 0.8):
        drum(m, 0, 0, [(3.95, z), (3.85, z + 0.42)], RED, n=n, **red_)
    decal(m, ngon(14, 3.55), 1.24, CREAM, **cream_)
    for i in range(8):
        x, y = polar(3.72, 45 * i + 22.5)
        m.box((x, y, 0.62), (0.35, 0.5, 0.75), BRASS, rot=(0, 0, 45 * i + 22.5), bevel=0, **brass_)
    for s in (-1, 1):  # walnut stands shaped like metronome cases
        side_plate(m, 2.95 * s, [(-1.7, 1.0), (1.7, 1.0), (1.0, 4.3), (0.6, 4.7), (-0.6, 4.7), (-1.0, 4.3)], 0.75, WOOD, **wood_)
        with moved(m, *wall(0 if s > 0 else 180, 3.3, 3.8)):
            drum(m, 0, 0, [(0.75, -0.1), (0.75, 0.25), (0.45, 0.45)], BRASS, n=8, **brass_)
    m.piece("Head", joint=(0, 0, 3.8))
    with moved(m, (0, 0, 3.8), (-46, 0, 0)):
        k = dict(n=14)
        sheet(m, [(0, -3.0), (1.6, -2.4), (2.2, -0.6), (2.2, 1.7), (3.25, 3.35), (3.0, 3.75)], BRASS, **k, **brass_)
        sheet(m, [(3.0, 3.75), (2.1, 2.3), (1.9, 0.5)], RED, **k, **red_)
        sheet(m, [(1.9, 0.5), (0, 0.5)], CREAM, **k, tex="glow")
        for z in (-0.95, 1.2):
            sheet(m, [(2.12, z), (2.5, z + 0.05), (2.5, z + 0.45), (2.12, z + 0.5)], RED, 14, smooth=False, **red_)
        for i in range(3):  # valves on top
            z = -0.72 + 0.85 * i
            with moved(m, (-0.55, -2.0, z), (90, 0, 0)):
                drum(m, 0, 0, [(0.36, 0), (0.36, 1.0)], BRASS, n=6, **brass_)
                drum(m, 0, 0, [(0.2, 0.9), (0.44, 1.4)], CREAM, n=6, **cream_)
        m.tube([(0.75, -1.9, -1.9), (0.75, -2.9, -1.9), (0.75, -3.2, -1.2), (0.75, -3.2, 0.9), (0.75, -2.9, 1.6), (0.75, -2.2, 1.7)], 0.3, BRASS, sides=5, curve=False, **brass_)


# ---------------------------------------------------------------------- props
@S.model(tris=500)
def MusicPropGuitar(m):
    """The tall one: a cherry guitar on a drum podium."""
    m.piece("Body")
    drum(m, 0, 0, [(2.9, 0), (2.9, 0.75)], CREAM, n=12, **cream_)
    drum(m, 0, 0, [(3.1, 0.65), (3.1, 1.0), (2.95, 1.1)], BRASS, n=12, **brass_)
    with moved(m, (0, 0.3, 0.9), (7, 0, 0)):
        L = [(0, 0), (1.5, 0.15), (2.5, 0.95), (2.6, 2.1), (1.95, 3.1), (2.0, 3.8), (2.5, 4.6), (2.35, 5.5), (1.75, 5.6), (1.1, 4.9), (0.6, 4.75)]
        R = [(-0.6, 4.75), (-1.0, 4.8), (-1.4, 5.1), (-1.95, 4.9), (-2.05, 4.2), (-1.75, 3.4), (-2.0, 2.7), (-2.65, 1.9), (-2.4, 0.8), (-1.4, 0.15)]
        m.plate((0, 0, 0), L + R, 1.3, RED, bevel=0.14, **red_)
        g = [(-1.6, 0.8), (0.5, 0.7), (1.5, 1.4), (1.2, 2.5), (1.4, 4.2), (0.7, 4.4), (-0.7, 4.4), (-1.2, 4.1), (-0.9, 2.6), (-1.9, 1.6)]
        patch(m, [(a, 0.72, b) for a, b in g], CREAM, up=(0, 1, 0), **cream_)
        for z in (1.35, 2.3, 3.3):
            m.box((0, 0.8, z), (1.6, 0.35, 0.42), BLACK if z > 1.5 else BRASS, bevel=0, **(black_ if z > 1.5 else brass_))
        for x, z in ((1.6, 0.95), (1.95, 1.7)):
            with moved(m, (-x, 0.65, z), (-90, 0, 0)):
                drum(m, 0, 0, [(0.32, 0), (0.24, 0.35)], BRASS, n=6, **brass_)
        m.box((0, 0.3, 6.3), (1.0, 0.8, 5.0), WOOD, bevel=0, taper=(0.85, 1), **wood_)
        for z in (5.1, 5.9, 6.6, 7.2, 7.75, 8.25):
            patch(m, [(a, 0.73, b) for a, b in rect(0.94, 0.12, 0, z)], BRASS, up=(0, 1, 0), **brass_)
        m.plate((0, 0.2, 8.7), [(-0.45, 0), (0.45, 0), (0.85, 0.5), (0.95, 1.7), (0.4, 2.2), (-0.25, 1.95), (-0.75, 2.4), (-0.95, 1.6), (-0.8, 0.5)], 0.65, RED, **red_)
        for s in (-1, 1):
            for z in (9.35, 9.95, 10.5):
                m.box((s * 1.12, 0.2, z), (0.62, 0.42, 0.36), BRASS, bevel=0, **brass_)
        for x in (-0.24, 0, 0.24):
            patch(m, [(x - 0.035, 0.99, 1.35), (x + 0.035, 0.99, 1.35), (x + 0.03, 0.8, 9.0), (x - 0.03, 0.8, 9.0)], "#FFFFFF", up=(0, 1, 0))


@S.model(tris=500)
def MusicPropGramophone(m):
    """Wooden box, black record, flower horn."""
    m.piece("Body")
    loft(m, [(octo(5.8, 0.5, 5.2), 0), (octo(5.8, 0.5, 5.2), 0.45), (octo(5.2, 0.5, 4.6), 0.75), (octo(5.0, 0.5, 4.4), 2.1), (octo(5.6, 0.5, 5.0), 2.4), (octo(5.5, 0.5, 4.9), 2.75)], WOOD, **wood_)
    drum(m, 0, 0.2, [(2.2, 2.7), (2.2, 2.95), (2.1, 3.0)], BLACK, n=14, **{**black_, "c2": "#6A5A94"})
    ringpaint(m, 0, 0.2, 3.0, 1.45, 1.55, "#7E6CA8", n=12, lift=0.02)
    decal(m, ngon(8, 0.85, 0, 0.2), 3.03, RED, **red_)
    with moved(m, *wall(90, 2.25, 1.4)):
        patch(m, [(*p, 0.05) for p in octo(3.4, 0.4, 1.0)], BRASS, **brass_)
        patch(m, [(*p, 0.08) for p in octo(2.9, 0.3, 0.6)], CREAM, **cream_)
    m.tube([(2.4, 0.5, 1.5), (3.3, 0.5, 1.5), (3.3, 0.5, 0.8)], [0.18, 0.18, 0.18], BRASS, sides=5, curve=False, **brass_)
    m.ball((3.3, 0.5, 0.7), 0.34, RED, detail=1, **red_)
    m.tube([(-1.6, -1.7, 2.6), (-1.6, -2.0, 3.6), (-1.0, -1.9, 4.4), (-0.2, -1.2, 4.6)], [0.42, 0.4, 0.42, 0.5], BRASS, sides=7, **brass_)
    m.tube([(-0.9, -1.6, 4.3), (-0.9, -0.5, 3.5), (-0.6, 0.6, 3.15)], [0.2, 0.18, 0.24], BRASS, sides=5, curve=False, **brass_)
    horn(m, (-0.7, -1.5, 4.3), (0.3, 0.8, 0.75), 1.25, RED, CREAM, n=18, lobe=0.09, dip=0.25, ok=red_, ik=cream_)


@S.model(tris=500)
def MusicPropBrassbush(m):
    """Three trumpets growing out of a snare drum like flowers."""
    m.piece("Body")
    drum(m, 0, 0, [(2.0, 0.2), (2.0, 1.9)], RED, n=12, **red_)
    for z in (0, 1.6):
        drum(m, 0, 0, [(2.2, z), (2.12, z + 0.5)], BRASS, n=12, **brass_)
    decal(m, ngon(12, 1.95), 2.13, CREAM, **cream_)
    for i in range(6):
        x, y = polar(2.05, 60 * i + 30)
        m.box((x, y, 1.05), (0.28, 0.4, 1.2), CREAM, rot=(0, 0, 60 * i + 30), bevel=0, **cream_)
    for (x, y, z), d, s, c in (((0.4, -0.7, 5.0), (0.25, 0.35, 1), 0.95, RED), ((-1.7, 0.4, 3.2), (-0.95, 0.65, 1), 0.78, "#FFF5E0"), ((1.7, 0.6, 2.9), (0.9, 0.75, 0.9), 0.72, RED)):
        q = Vector(d).normalized()
        p = Vector((x, y, z))
        m.tube([(x * 0.3, y * 0.4, 1.9), tuple(Vector((x * 0.55, y * 0.6, 1.9 + (z - 1.9) * 0.5))), tuple(p + q * 0.5)], [0.34, 0.36, 0.42 * s], BRASS, sides=6, curve=False, **brass_)
        horn(m, p, q, s, BRASS, c, n=10, ik=red_ if c == RED else cream_)
    for i in range(3):  # valves of the tallest
        z = 3.1 + 0.62 * i
        with moved(m, (0.2 + 0.05 * i, -0.4, z), (-80, 0, 0)):
            drum(m, 0, 0, [(0.22, 0), (0.36, 1.05)], CREAM, n=6, **cream_)


@S.model(tris=500)
def MusicPropXylo(m):
    """Xylophone with rainbow bars and two mallets."""
    m.piece("Body")
    cols = (("#EE3F54", "#A81C4C"), ("#FF7FA8", "#D8407E"), ("#FFC93C", "#E8902A"), ("#7ED957", "#2FA05A"), ("#4CC3F5", "#2A7ADF"), ("#9A78F5", "#5E3ED0"), ("#EE3F54", "#A81C4C"))
    H = lambda x: 2.6 - 0.32 * (x + 4) / 8 * 4 + 1.0
    for s in (-1, 1):
        a, b = Vector((-4.6, s * 2.1, 2.05)), Vector((4.6, s * 1.15, 2.05))
        m.tube([a, b], [0.42, 0.42], WOOD, sides=4, curve=False, smooth=False, **wood_)
        for x in (-4.0, 4.0):
            y = s * (2.1 - (x + 4.6) / 9.2 * 0.95)
            m.box((x, y, 1.0), (0.7, 0.7, 2.0), WOOD, bevel=0, **wood_)
    for i, (c, c2) in enumerate(cols):
        x = -3.9 + 1.3 * i
        L = 6.4 - 0.52 * i
        chunk(m, octo(1.08, 0.3, L, x), 2.3, 2.85, c, ch=0.13, tex="skin", c2=c2, ts=1.2)
        for s in (-1, 1):
            decal(m, ngon(6, 0.2, x, s * (L / 2 - 0.65)), 2.87, BRASS, **brass_)
        m.tube([(x, 0, 2.3), (x, 0, 0.35 + 0.17 * i)], 0.4, BRASS, sides=6, curve=False, **brass_)
    for a, b, c in (((-2.9, 1.7, 3.35), (2.2, -1.2, 3.35), CREAM), ((3.1, 1.9, 3.75), (-1.0, -1.6, 3.45), RED)):
        m.tube([a, b], [0.13, 0.13], WOOD, sides=5, curve=False, **wood_)
        m.ball(b, 0.58, c, detail=1, c2=shade(c, 0.75), tex="skin")


@S.model(tris=500)
def MusicPropBongos(m):
    """Bongos, a leaning tambourine and a maraca."""
    m.piece("Body")
    for x, y, r, h, c, k in ((-1.75, 0, 1.75, 2.9, RED, red_), (1.55, -0.2, 1.45, 2.6, WOOD, wood_)):
        drum(m, x, y, [(r * 0.72, 0), (r * 0.95, h - 0.5)], c, n=12, **k)
        drum(m, x, y, [(r * 1.0, h - 0.65), (r * 1.04, h)], BRASS, n=12, **brass_)
        decal(m, ngon(12, r * 0.92, x, y), h + 0.02, CREAM, **cream_)
        decal(m, ngon(10, r * 0.4, x, y), h + 0.04, "#F2CFA0", **cream_)
        for i in range(4):
            a = 90 * i + 45
            m.box((*polar(r * 0.98, a, x, y), h - 1.0), (0.24, 0.34, 1.0), BRASS, rot=(0, 0, a), bevel=0, **brass_)
    m.box((-0.05, 0, 1.5), (1.4, 0.9, 0.8), BLACK, bevel=0, **black_)
    with moved(m, (0.2, -2.3, 2.44), (68, 0, 180)):  # tambourine
        hoop(m, [(ngon(12, r), z) for r, z in ((2.1, -0.4), (2.1, 0.4), (1.8, 0.4), (1.8, -0.4))], "#F7C860", **{**wood_, "c2": "#D88A3A"})
        sheet(m, [(1.85, 0.25), (0, 0.25)], CREAM, 12, **cream_)
        sheet(m, [(0, -0.25), (1.85, -0.25)], CREAM, 12, **cream_)
        for i in range(7):
            a = 360 / 7 * i
            with moved(m, (*polar(2.1, a), 0), (0, 0, a)):
                drum(m, 0.1, 0, [(0.42, -0.14), (0.42, 0.14)], BRASS, n=5, **brass_)
    with moved(m, (2.0, 2.0, 0.75), (0, 78, 28)):  # maraca lying in front
        m.lathe((0, 0, 0), [(0, -0.95), (0.62, -0.6), (0.78, 0), (0.5, 0.6), (0, 0.8)], RED, sides=8, tex="stripes", c2=CREAM, ts=0.8)
        m.lathe((0, 0, 0), [(0.2, 0.6), (0.17, 2.3), (0.27, 2.6)], WOOD, sides=6, **wood_)


S.run()
