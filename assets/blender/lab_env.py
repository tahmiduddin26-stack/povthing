"""World kit for GOO LAB: a mad scientist's laboratory. Everything is glassware, steel stands, rubber and goo.

COLOUR LANGUAGE  ground cool lavender steel tiles     safe tops white / pale agar with green goo     bouncer = amber rubber stopper
                 mover = conveyor belt                crumble = broken wall tiles over goo          cannon = round flask in a clamp
No hot pink here: that is the colour of the usable gear on this planet."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landkit import *  # shape helpers only

S = kit.Set("lab_env")

WHITE, NAVY = "#F4F7FF", "#2E2A62"
GREEN, VIO, AMB, SKY = "#8EF03A", "#7A4DFF", "#FFB92E", "#4FB4FF"
STEEL, GLASS = "#C3CBEA", "#D3EEFF"
white_ = dict(tex="skin", c2="#C9D0F0", ts=1.4)
steel_ = dict(tex="metal", c2="#7C84B8")
navy_ = dict(tex="skin", c2="#1D1A48")
glass_ = dict(tex="crystal", c2="#8CC4F6")
goo_ = dict(tex="goo", c2="#1FB35A")
vio_ = dict(tex="goo", c2="#4A22CC")
amb_ = dict(tex="goo", c2="#F0701E")
sky_ = dict(tex="goo", c2="#2A62E0")
yel_ = dict(tex="skin", c2="#F29A1E")
LIQ = ((GREEN, goo_), (VIO, vio_), (AMB, amb_), (SKY, sky_))


# ---------------------------------------------------------------------- lab shapes
def band(m, prof, color, sides=10, x=0.0, y=0.0, turn=0.0, **kw):
    """Open wall round the Z axis without lids (both ends must sit in or on something). prof = (radius, z) from low to high."""
    bm = bmesh.new()
    rows = [[bm.verts.new((*q, z)) for q in ngon(sides, r, x, y, turn)] for r, z in prof]
    for a, b in zip(rows, rows[1:]):
        for i in range(sides):
            bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    if sum(p.normal.x * (p.center.x - x) + p.normal.y * (p.center.y - y) for p in me.polygons) < 0:
        me.flip_normals()
    return m


def drip(m, x, y, z, az, w, L, color=GREEN, th=0.42, **kw):
    """Thick drop running down a wall that looks towards az."""
    o = [(-w / 2, 0), (w / 2, 0), (w * 0.4, -L * 0.6), (w * 0.52, -L * 0.82), (0, -L), (-w * 0.52, -L * 0.82), (-w * 0.4, -L * 0.6)]
    return m.plate((x, y, z), o, th, color, rot=(0, 0, az - 90), **{**goo_, "smooth": True, **kw})


def wall_dot(m, r, az, z, size, color, n=6, **kw):
    """Bubble painted on a cylinder of radius r."""
    c = Vector((*polar(r, az), z))
    s = Vector((-math.sin(rad(az)), math.cos(rad(az)), 0))
    return patch(m, [c + s * a + Vector((0, 0, b)) for a, b in ngon(n, size)], color, up=(c.x, c.y, 0), **kw)


def hazard(m, a, b, w, z, n, c1="#FFD02E", c2=NAVY):
    """Slanted warning stripes painted between a and b."""
    a, b = Vector(a), Vector(b)
    d, s = (b - a) / n, Vector((-(b - a).y, (b - a).x)).normalized() * w / 2
    decal(m, [a - s, b - s, b + s, a + s], z, c1, **yel_)
    for i in range(n):
        p = a + d * (i + 0.12)
        decal(m, [p - s, p + d * 0.45 - s, p + d * 0.85 + s, p + d * 0.4 + s], z + 0.03, c2, tex="plain")


def dial(m, loc, rot, r, needle=40, face=WHITE, ring=NAVY, th=0.4):
    """Round gauge that looks along its own Z."""
    with moved(m, loc, rot):
        drum(m, 0, 0, [(r, -0.2), (r * 0.92, th)], ring, n=8, **navy_)
        decal(m, ngon(8, r * 0.76), th + 0.04, face, tex="plain")
        decal(m, [(0, 0), polar(r * 0.78, 10), polar(r * 0.78, 60)], th + 0.07, GREEN, tex="plain")
        decal(m, turned([(-r * 0.2, -r * 0.13), (r * 0.7, 0), (-r * 0.2, r * 0.13)], needle), th + 0.11, VIO, tex="plain")


def coil(m, x, y, z, r, h, turns=2, sides=6, color=VIO, ball=AMB):
    """Small tesla coil: wound post with a ball on top."""
    prof = [(r * 0.62, 0)]
    for i in range(turns):
        prof += [(r, h * (i + 0.35) / turns), (r * 0.6, h * (i + 0.95) / turns)]
    m.lathe((x, y, z), prof, color, sides=sides, smooth=False, tex="skin", c2="#4A22CC")
    q = r * 1.25
    m.lathe((x, y, z + h), [(q * 0.5, -0.1), (q, q * 0.65), (0, q * 1.35)], ball, sides=sides, smooth=False, **yel_)


def bolt(m, loc, h, color="#FFE45A", th=0.4, rot=(0, 0, 0)):
    o = [(-0.1, 0), (0.42, 0.42), (0.08, 0.5), (0.4, 1.0), (-0.32, 0.46), (0.02, 0.4)]
    return m.plate(loc, [(x * h, z * h) for x, z in o], th, color, rot=rot, tex="glow")


def bubble(m, x, y, z, r, color=GREEN, sides=7, **kw):
    kw = kw or goo_
    return m.lathe((x, y, z), [(0, -r), (r * 0.9, -r * 0.45), (r * 0.8, r * 0.55), (0, r)], color, sides=sides, **kw)


# ---------------------------------------------------------------------- ground and walls
@S.model(tris=300, res=1024)
def LabTile(m):
    m.piece("Body")
    loft(m, [(rect(32, 32), 0), (rect(32, 32), 1.82)], "#5A5F86", tex="skin", c2="#4A4E78", ts=4)
    r = random.Random(3)
    tint = ("#8A90AC", "#8389A8", "#9298B4", "#8A8EB2")
    grates = {(0, 2), (3, 1)}
    for i in range(4):
        for j in range(4):
            x, y = -12 + 8 * i, -12 + 8 * j
            if i in (1, 2) and j in (1, 2):
                continue
            if (i, j) in grates:
                chunk(m, rect(7.7, 7.7, x, y), 1.8, 2.0, "#7E85A8", ch=0.12, tex="metal", c2="#646A94", ts=4)
                for k in range(5):
                    decal(m, octo(0.62, 0.2, 5.4, x - 2.2 + 1.1 * k, y), 2.02, "#4A4E78", tex="plain")
                continue
            chunk(m, rect(7.7, 7.7, x, y), 1.8, 2.0, tint[r.randrange(4)], ch=0.12, tex="skin", c2="#7A80A2", ts=5)
    # four big tiles leave room for a round floor drain
    for q in range(4):
        L = [polar(2.75, 6), polar(2.75, 45), polar(2.75, 84), (0.15, 7.85), (7.85, 7.85), (7.85, 0.15)]
        chunk(m, turned(L, 90 * q), 1.8, 2.0, tint[q % 3], ch=0.1, tex="skin", c2="#7A80A2", ts=5)
    chunk(m, ngon(12, 2.55), 1.8, 2.0, "#737AA0", ch=0.12, tex="metal", c2="#5C628C", ts=4)
    for k in range(6):
        decal(m, turned([(0.7, -0.22), (1.85, -0.42), (1.85, 0.42), (0.7, 0.22)], 60 * k + 15), 2.02, "#4A4E78", tex="plain")
    for k, (x, y, s) in enumerate(((-6.6, -11.2, 1.25), (9.6, 9.0, 1.5), (-4.4, 5.0, 0.8), (-5.7, -9.2, 0.5), (11.6, 7.4, 0.55))):
        decal(m, pool(20 + k, 8, s, 0.16, x, y), 2.05, "#78B868", tex="goo", c2="#5A9A6E", ts=5)


@S.model(tris=500)
def LabWall(m):
    """Rack of giant test tubes."""
    m.piece("Body")
    loft(m, [(rect(16, 5), 0), (rect(16, 5), 1.0), (rect(16, 4.4), 1.35)], WHITE, **white_)
    m.box((0, 0, 1.8), (16, 3.4, 1.0), NAVY, bevel=0, **navy_)
    for s in (-1, 1):
        m.box((s * 7.72, 0, 3.6), (0.56, 3.4, 5.0), STEEL, bevel=0, **steel_)
    m.box((0, 0, 5.4), (16, 3.7, 0.8), WHITE, bevel=0.14, **white_)
    fill = (6.6, 4.2, 7.2, 3.6, 5.0)
    top = (8.7, 8.2, 9.0, 8.0, 8.5)
    for i in range(5):
        x, (c, kw) = -6.4 + 3.2 * i, LIQ[(0, 1, 2, 0, 3)[i]]
        f, t = fill[i], top[i]
        f = f if f < 5 or f > 5.8 else 4.9
        band(m, [(1.28, 2.2), (1.28, f)], c, 9, x, **kw)
        band(m, [(1.28, f), (1.28, t - 0.5)], GLASS, 9, x, **glass_)
        band(m, [(1.28, t - 0.5), (1.6, t - 0.3), (1.6, t)], WHITE, 9, x, smooth=False, **white_)
        decal(m, ngon(9, 1.6, x, 0), t, WHITE, **white_)
        decal(m, ngon(7, 1.05, x, 0), t + 0.04, c, **kw)
    for s in (-1, 1):  # a spill over the front of the tray
        drip(m, s * 1.7, s * 2.42, 1.25, 90 * s, 1.5, 1.1)
        hz = 90 * s
        with moved(m, (0, s * 1.72, 1.8), (90, 0, hz + 90)):
            for k in range(5):
                x = -6.4 + 3.2 * k
                decal(m, [(x - 1.0, -0.42), (x + 0.2, -0.42), (x + 1.0, 0.42), (x - 0.2, 0.42)], 0.03, "#FFD02E", **yel_)


# ---------------------------------------------------------------------- pillars
@S.model(tris=500)
def LabCap(m):
    """Petri dish whose culture climbs over the rim."""
    m.piece("Body")
    m.lathe((0, 0, 0), [(4.5, 0), (4.4, 1.05)], STEEL, sides=16, smooth=False, **steel_)
    m.lathe((0, 0, 0), [(4.2, 0.9), (5.5, 1.25), (5.6, 2.6)], GLASS, sides=16, smooth=False, **glass_)
    band(m, [(5.56, 1.7), (5.72, 2.85), (5.6, 3.0)], WHITE, 16, smooth=False, **white_)
    ringpaint(m, 0, 0, 3.0, 5.0, 5.6, WHITE, n=16, lift=0, **white_)
    drum(m, 0, 0, [(5.05, 2.5), (5.05, 2.96)], "#F3FFC9", n=16, tex="skin", c2="#D2F59A")
    # goo lobes crawling out over the edge
    for k, (a, s, L) in enumerate(((52, 2.35, 1.9), (172, 1.9, 1.3), (268, 2.6, 2.1))):
        c = polar(4.2, a)
        p = []
        for q in pool(30 + k, 10, s, 0.12, *c):
            v = Vector(q)
            p.append(tuple(v if v.length < 5.6 else v.normalized() * 5.6))
        chunk(m, p, 2.7, 3.05, GREEN, ch=0.22, **{**goo_, "smooth": True})
        for d, w, l in ((-9, 1.4, L), (10, 1.0, L * 0.62))[: 1 + (k != 1)]:
            drip(m, *polar(5.5, a + d), 3.04, a + d, w * 1.15, l, th=0.95)
        spot(m, *polar(3.7, a), 3.05, s * 0.32, "#D6FF8A", n=7, lift=0.04, tex="plain")
    # colonies
    for k, (a, d, r) in enumerate(((110, 2.4, 1.15), (332, 2.7, 1.35), (218, 2.0, 0.85))):
        c = polar(d, a)
        decal(m, pool(7 + k, 7, r, 0.1, *c), 2.99, VIO, **vio_)
        spot(m, *c, 2.99, r * 0.5, "#C9B4FF", n=7, lift=0.04, tex="plain")
    for k, (a, d, r) in enumerate(((20, 1.0, 0.5), (85, 4.1, 0.35), (300, 1.3, 0.35), (196, 3.7, 0.4))):
        spot(m, *polar(d, a), 2.95, r, AMB, n=6, lift=0.04, tex="plain")
    for a in (112, 220, 330):  # lab clamps hold the dish
        with moved(m, (0, 0, 0), (0, 0, a)):
            m.box((5.66, 0, 2.1), (0.66, 1.5, 1.4), "#FFD02E", bevel=0, **yel_)


@S.model(tris=250)
def LabColumn(m):
    """Glass cylinder full of goo between two steel collars."""
    m.piece("Body")
    n, R = 12, 4.05
    q = [ngon(n, R)] * 2
    lv = [4.9 + 0.75 * math.sin(rad(60 * i + 20)) for i in range(n)]
    sweep(m, [[(*p, 0.5) for p in q[0]], [(*p, z) for p, z in zip(q[0], lv)]], GREEN, **goo_)
    sweep(m, [[(*p, z) for p, z in zip(q[0], lv)], [(*p, 7.5) for p in q[0]]], GLASS, **glass_)
    o = ngon(n, 4.5)
    loft(m, [(o, 0), (o, 0.8), (ngon(n, 4.1), 1.15)], uncool(STEEL, 0.6), **steel_)
    loft(m, [(ngon(n, 4.1), 6.85), (o, 7.2), (o, 8)], STEEL, **steel_)
    A = R * math.cos(rad(15)) + 0.05
    for i, (k, z, s) in enumerate(((0, 2.2, 0.62), (1, 4.0, 0.42), (2, 1.9, 0.4), (3, 3.4, 0.66), (4, 1.8, 0.4), (5, 3.0, 0.5), (6, 4.2, 0.55), (7, 2.1, 0.62), (8, 3.6, 0.4), (9, 2.4, 0.66), (10, 4.4, 0.4), (11, 2.6, 0.45))):
        wall_dot(m, A, 15 + 30 * k, z, s, "#D6FF8A" if i % 3 else VIO, tex="plain")
    for k in (1, 4, 7, 10):  # shine
        c = Vector((*polar(A, 15 + 30 * k), 0))
        s = Vector((-math.sin(rad(15 + 30 * k)), math.cos(rad(15 + 30 * k)), 0))
        patch(m, [c + s * a + Vector((0, 0, b)) for a, b in ((-0.6, 5.7), (-0.25, 5.6), (-0.25, 6.7), (-0.6, 6.6))], "#FFFFFF", up=c, tex="plain")


def atom(m, x, y, z, r):
    """Three orbits and a nucleus."""
    for i, c in enumerate((VIO, "#3FA03A", VIO)):
        bm = bmesh.new()
        e = [[bm.verts.new((*p, z + 0.012 * i)) for p in turned([(a * r * k, b * r * k * 0.42) for a, b in ngon(12, 1)], 60 * i + 90, x, y)] for k in (0.86, 1.0)]
        for j in range(12):
            bm.faces.new((e[0][j], e[1][j], e[1][(j + 1) % 12], e[0][(j + 1) % 12]))
        m._add(bm, (0, 0, 0), (0, 0, 0), c, smooth=False, tex="plain")
        face_up(m)
        spot(m, *polar(r * 0.93, 60 * i + 90, x, y), z, r * 0.14, AMB, n=6, lift=0.05, tex="plain")
    spot(m, x, y, z, r * 0.24, AMB, n=8, lift=0.05, tex="plain")


@S.model(tris=800)
def LabTower(m):
    """Four-lobed reactor lid with a tesla coil on every lobe."""
    m.piece("Body")
    P = []
    for i in range(16):
        a = 22.5 * i + 11.25
        near = abs((a % 90) - 45) < 20
        P.append(polar(8.75 if near else 6.85, a))
    k = lambda f: [(x * f, y * f) for x, y in P]
    m.lathe((0, 0, 0), [(4.5, 0), (4.4, 1.1)], STEEL, sides=16, rot=(0, 0, 11.25), smooth=False, **steel_)
    loft(m, [([polar(4.1, 22.5 * i + 11.25) for i in range(16)], 1.0), (k(0.86), 4.5)], VIO, tex="skin", c2="#4A22CC")
    hoop(m, [(P, 4.3), (k(1.0), 5.8), (k(0.975), 6.0), (k(0.89), 6.0)], WHITE, **white_)
    decal(m, k(0.9), 5.96, "#E4FFC0", tex="skin", c2="#BDF27E")
    decal(m, ngon(16, 4.5), 5.99, WHITE, **white_)
    atom(m, 0, 0, 6.03, 3.9)
    for i in range(4):
        a = 45 + 90 * i
        x, y = polar(7.6, a)
        m.lathe((x, y, 0), [(1.25, 5.9), (1.05, 6.55)], NAVY, sides=6, smooth=False, **navy_)
        coil(m, x, y, 6.5, 0.85, 1.05, color=AMB, ball=GREEN)
        b = 90 * i
        dial(m, (*polar(4.75, b), 2.7), (90 + 22, 0, b + 90), 1.45, needle=130 - 35 * i)
        drip(m, *polar(6.5, b + 14), 4.6, b + 14, 1.3, 1.6 + 0.3 * (i % 2))


# ---------------------------------------------------------------------- moving platforms
@S.model(tris=500)
def LabBouncer(m):
    """Rubber stopper on a spring, popping out of a beaker with a pouring lip."""
    m.piece("Body")
    def lipped(r, s=0.5):
        return [polar(r + (s if i == 4 else 0), 22.5 * i) for i in range(16)]
    hoop(m, [(lipped(3.3, 0), 0), (lipped(3.45, 0), 1.1), (lipped(3.8), 1.75), (lipped(3.55), 1.95), (lipped(3.1, 0.3), 1.8), (lipped(3.0, 0), 0.4)], GLASS, **glass_)
    m.lathe((0, 0, 0), [(3.2, 0.1), (3.12, 1.25)], GREEN, sides=16, **goo_)
    for a in (20, 140, 260):
        spot(m, *polar(2.75, a), 1.25, 0.24, "#D6FF8A", n=6, tex="plain")
    for i in range(4):  # rubber feet
        m.box((*polar(3.3, 45 + 90 * i), 0.4), (1.1, 1.5, 0.8), VIO, rot=(0, 0, 45 + 90 * i), bevel=0.0, tex="skin", c2="#4A22CC")
    m.piece("Extra", joint=(0, 0, 0.9))
    m.lathe((0, 0, 0), [(1.5, 0.9), (2.0, 1.15), (1.5, 1.4), (2.0, 1.65), (1.5, 1.9)], STEEL, sides=12, smooth=False, **steel_)
    m.lathe((0, 0, 0), [(2.0, 1.75), (2.95, 2.75), (2.7, 3.0)], AMB, sides=16, smooth=False, tex="skin", c2="#F0701E")
    ringpaint(m, 0, 0, 2.97, 2.0, 2.4, WHITE, n=16, tex="plain")
    for y in (-0.75, 0.55):
        decal(m, [(-1.25, y - 0.6), (0, y + 0.35), (1.25, y - 0.6), (1.25, y - 0.05), (0, y + 0.95), (-1.25, y - 0.05)], 3.04, VIO, tex="plain")


@S.model(tris=400)
def LabMover(m):
    """Conveyor belt on a trolley."""
    m.piece("Body")
    for s in (-1, 1):
        m.box((0, s * 3.62, 1.35), (10.6, 0.76, 1.3), "#FFD02E", bevel=0, **yel_)
        with moved(m, (0, 0, 0), (0, 0, 0 if s > 0 else 180)):
            hazard(m, (-5.2, 3.62), (5.2, 3.62), 0.66, 2.02, 9)
        for x in (-5, 5):  # end rollers stick out
            m.cyl((x, s * 3.6, 1.15), 0.95, 0.8, STEEL, rot=(90, 0, 0), sides=8, bevel=0, smooth=False, **steel_)
            m.cyl((x * 0.68, s * 2.6, 0.55), 0.55, 0.7, NAVY, rot=(90, 0, 0), sides=8, bevel=0, smooth=False, **navy_)
    # the belt: a flat loop with round ends, ribs on top
    end = [(5.0, 0.3), (5.75, 0.6), (6.0, 1.15), (5.75, 1.7), (5.0, 2.0)]
    prof = end + [(-x, z) for x, z in reversed(end)]
    m.plate((0, 0, 0), prof, 6.5, NAVY, **navy_)
    for i in range(8):
        x = -4.55 + 1.3 * i
        green = i in (0, 1, 2, 5, 6, 7)
        chunk(m, rect(1.08, 6.2, x, 0), 1.9, 2.04, WHITE, ch=0.05, **white_)
    for s in (-1, 1):
        for x in (2.2, 3.9):
            decal(m, [(s * (x + 1.3), 0), (s * x, 2.2), (s * (x - 0.85), 2.2), (s * (x + 0.45), 0), (s * (x - 0.85), -2.2), (s * x, -2.2)], 2.08, "#4FCB2A", tex="plain")
    spot(m, 0, 0, 2.05, 1.15, VIO, n=10, tex="skin", c2="#4A22CC")
    ringpaint(m, 0, 0, 2.06, 0.5, 0.78, WHITE, n=10, tex="plain")


@S.model(tris=350)
def LabCrumble(m):
    """Broken white wall tiles sinking into goo."""
    m.piece("Body")
    ragged = [(-3.7, -3.9), (-1.0, -3.6), (0.9, -4.0), (3.8, -3.5), (3.5, -0.8), (4.0, 1.2), (3.6, 3.8), (1.0, 3.5), (-1.2, 4.0), (-3.9, 3.5), (-3.5, 0.8), (-4.0, -1.1)]
    k = lambda f: [(x * f, y * f) for x, y in ragged]
    loft(m, [(k(0.6), 0), (k(0.92), 1.0), (k(0.86), 1.62)], GREEN, **goo_)
    for a, w, l in ((40, 1.2, 1.3), (130, 1.0, 1.0), (215, 1.3, 1.4), (310, 1.0, 1.1)):
        drip(m, *polar(3.75, a), 1.5, a, w, l)
    r = random.Random(5)
    for i in range(3):
        for j in range(3):
            x, y = -2.62 + 2.62 * i, -2.62 + 2.62 * j
            if (i, j) == (2, 0):
                continue  # this one already fell in
            t = r.uniform(-7, 7)
            p = turned(rect(2.42, 2.42), t, x + r.uniform(-0.1, 0.1), y + r.uniform(-0.1, 0.1))
            col = (WHITE, "#E4EAFF")[(i + j) % 2]
            if (i + 2 * j) % 3 == 1:
                p.insert(2, tuple(Vector(p[1]).lerp(Vector(p[2]), 0.35)))
                q = tuple(Vector(p[4]).lerp(Vector(p[0]), 0.4))
                parts = [[p[0], p[1], p[2], q], [q, p[2], p[3], p[4]]]
            else:
                parts = [p]
            for n, c in enumerate(parts):
                c = inset(ccw(c), 0.1 if len(parts) > 1 else 0.0)
                chunk(m, c, 1.1, 2.0 if n == 0 else 1.9, col, ch=0.1, **white_)
            if len(parts) == 1:  # crack lines
                e = turned([(1.1, 0.7), (0.35, 0.25), (0.1, -0.35), (-0.75, -0.6)], 90 * r.randrange(4), x, y)
                ribbon(m, e, [0.3, 0.22, 0.24, 0.02], 2.03, "#5A5EA0", tex="plain")
    bubble(m, 2.5, -2.5, 1.32, 0.75, "#B8FF6A")
    bubble(m, 1.6, -3.1, 1.6, 0.42, "#B8FF6A", sides=6)
    m.box((2.95, -1.55, 1.56), (1.9, 1.5, 0.45), "#E4EAFF", rot=(13, 8, 30), bevel=0, **white_)


@S.model(tris=800)
def LabCannon(m):
    """Round flask in a clamp stand, warmed by a burner."""
    m.piece("Body")
    chunk(m, octo(7.2, 1.2, 8.2), 0, 0.9, WHITE, ch=0.25, drop=0.3, **white_)
    for s in (-1, 1):
        with moved(m, (0, 0, 0), (0, 0, 0 if s > 0 else 180)):
            hazard(m, (-2.2, 3.35), (2.2, 3.35), 0.8, 0.94, 5)
        loft(m, [(rect(0.95, 3.0, s * 3.1, 0), 0.8), (rect(0.8, 1.5, s * 3.1, 0), 4.6), (rect(0.7, 1.1, s * 3.1, 0), 5.3)], VIO, tex="skin", c2="#4A22CC")
        m.cyl((s * 3.65, 0, 4.4), 0.85, 0.7, "#FFD02E", rot=(0, 90, 0), sides=8, bevel=0.12, smooth=False, **yel_)
    m.lathe((0, -0.9, 0.8), [(1.25, 0), (1.25, 0.35), (0.7, 0.5), (0.7, 0.9)], STEEL, sides=8, smooth=False, **steel_)
    m.piece("Head", joint=(0, 0, 4.4))
    with moved(m, (0, 0, 4.4), (-46, 0, 0)):
        n = 14
        m.lathe((0, 0, 0), [(0, -3.75), (1.4, -3.45), (2.35, -2.65), (2.72, -1.5), (2.62, -0.55)], GREEN, sides=n, **goo_)
        m.lathe((0, 0, 0), [(2.62, -0.55), (2.25, 0.45), (2.12, 0.9), (2.2, 3.0), (1.95, 3.0), (1.9, 0.9), (0, 0.8)], GLASS, sides=n, **glass_)
        m.lathe((0, 0, 0), [(1.95, 0.7), (1.93, 1.25)], GREEN, sides=n, smooth=False, tex="glow")
        hoop(m, [(ngon(n, 1.95), 2.75), (ngon(n, 2.5), 2.8), (ngon(n, 2.75), 3.15), (ngon(n, 2.6), 3.6), (ngon(n, 1.95), 3.6)], WHITE, **white_)
        hoop(m, [(ngon(n, 2.3), -0.5), (ngon(n, 2.95), -0.45), (ngon(n, 2.95), 0.4), (ngon(n, 2.2), 0.45)], "#FFD02E", **yel_)
        for i, (a, z, s) in enumerate(((250, -2.0, 0.42), (285, -1.35, 0.3), (225, -1.2, 0.28), (320, -2.1, 0.36), (60, -1.6, 0.4), (120, -2.1, 0.35))):
            wall_dot(m, 2.7 if z > -1.8 else 2.56, a, z, s, "#D6FF8A", tex="plain")
        for a in (-125, -90, -55):  # measuring marks along the neck
            for z in (1.35, 1.95, 2.5):
                c = Vector((*polar(2.21, a), z))
                s = Vector((-math.sin(rad(a)), math.cos(rad(a)), 0)) * (0.55 if z == 1.95 else 0.35)
                if a == -90:
                    patch(m, [c - s + Vector((0, 0, -0.1)), c + s + Vector((0, 0, -0.1)), c + s + Vector((0, 0, 0.12)), c - s + Vector((0, 0, 0.12))], VIO, up=c * 1.0 - Vector((0, 0, z)), tex="plain")


# ---------------------------------------------------------------------- props
@S.model(tris=500)
def LabPropTesla(m):
    """The tall one: tesla coil with a chrome doughnut and lightning."""
    m.piece("Body")
    chunk(m, octo(5.4, 1.3), 0, 1.1, WHITE, ch=0.25, **white_)
    m.lathe((0, 0, 1.0), [(2.0, 0), (1.5, 0.8)], NAVY, sides=10, smooth=False, **navy_)
    prof = [(1.0, 1.6)]
    for i in range(4):
        prof += [(1.5 - 0.06 * i, 2.1 + 1.3 * i), (0.95 - 0.04 * i, 2.85 + 1.3 * i)]
    m.lathe((0, 0, 0), prof, VIO, sides=8, smooth=False, tex="skin", c2="#4A22CC")
    m.torus((0, 0, 7.6), 2.1, 0.85, "#DDE4FF", sides=11, ring=5, **steel_)
    m.lathe((0, 0, 7.0), [(1.6, 0.5), (1.4, 1.3), (0.6, 2.3)], NAVY, sides=8, smooth=False, **navy_)
    m.lathe((0, 0, 10.2), [(0, -1.2), (1.1, -0.55), (1.0, 0.65), (0, 1.2)], AMB, sides=8, **yel_)
    for a, h in ((20, 3.2), (145, 2.8), (262, 3.0)):
        with moved(m, (*polar(2.3, a), 8.0), (0, 0, a)):
            bolt(m, (0, 0, 0), h, rot=(0, 52, 0), th=0.45)
    for s in (-1, 1):
        dial(m, (s * 1.25, 2.5, 0.75), (72, 0, 180), 0.75, needle=70 + 50 * s, th=0.3)


@S.model(tris=500)
def LabPropMicroscope(m):
    m.piece("Body")
    with moved(m, (0, 0, 0), (0, 0, 62)):
        chunk(m, [(-2.3, -2.6), (2.3, -2.6), (2.3, 2.9), (1.0, 2.9), (0.9, 0.6), (-0.9, 0.6), (-1.0, 2.9), (-2.3, 2.9)][::1], 0, 1.0, VIO, ch=0.2, tex="skin", c2="#4A22CC")
        side_plate(m, 0, [(-2.3, 0.8), (-0.7, 0.8), (-1.2, 2.6), (-1.0, 4.4), (0.4, 5.4), (0.2, 6.9), (-1.7, 6.2), (-2.8, 4.4), (-2.9, 2.6)], 1.3, WHITE, **white_)
        m.box((0, 0.6, 2.9), (3.6, 3.6, 0.5), NAVY, bevel=0.1, **navy_)  # stage and glass slide
        m.box((0, 0.9, 3.25), (2.9, 1.1, 0.25), GLASS, bevel=0, **glass_)
        spot(m, 0, 0.9, 3.38, 0.42, GREEN, n=8, tex="plain")
        with moved(m, (0, 0.35, 5.6), (22, 0, 0)):
            m.lathe((0, 0, 0), [(0.75, -1.3), (1.05, -1.0), (1.05, 0.4), (0.85, 0.6), (0.85, 2.2), (1.15, 2.35), (1.15, 3.1), (0.8, 3.1)], WHITE, sides=10, smooth=False, **white_)
            hoop(m, [(ngon(10, 0.8), 1.0), (ngon(10, 1.12), 1.0), (ngon(10, 1.12), 1.5), (ngon(10, 0.8), 1.5)], "#FFD02E", **yel_)
            spot(m, 0, 0, 3.1, 0.75, SKY, n=8, lift=0.03, tex="plain")
            for a, c in ((90, GREEN), (210, AMB), (330, SKY)):
                x, y = polar(0.5, a)
                m.lathe((x, y, 0), [(0.3, -2.2 if a == 90 else -1.9), (0.42, -1.0)], c, sides=6, smooth=False, tex="skin")
        for s in (-1, 1):
            m.cyl((s * 0.95, -2.0, 3.4), 0.85, 0.7, "#FFD02E", rot=(0, 90, 0), sides=9, bevel=0.12, smooth=False, **yel_)
            m.cyl((s * 0.85, -1.7, 1.7), 0.5, 0.6, STEEL, rot=(0, 90, 0), sides=7, bevel=0, smooth=False, **steel_)


@S.model(tris=500)
def LabPropFlask(m):
    """Cone flask boiling over."""
    m.piece("Body")
    n = 14
    m.lathe((0, 0, 0), [(2.7, 0), (3.1, 0.5), (2.35, 2.6)], GREEN, sides=n, **goo_)
    m.lathe((0, 0, 0), [(2.35, 2.6), (1.25, 5.0), (1.1, 6.3)], GLASS, sides=n, **glass_)
    m.lathe((0, 0, 0), [(1.1, 6.1), (1.6, 6.3), (1.5, 6.85)], WHITE, sides=n, smooth=False, **white_)
    for x, y, z, r in ((0, 0, 7.0, 1.15), (0.95, 0.75, 6.9, 0.75), (-0.95, 0.5, 7.0, 0.7), (0.2, -0.95, 7.2, 0.65), (0.3, 0.3, 8.3, 0.55)):
        bubble(m, x, y, z, r, "#B8FF6A")
    # foam running down the glass
    for a, L in ((60, 2.7), (118, 2.0), (240, 2.4)):
        with moved(m, (*polar(1.42, a), 6.6), (0, 0, a - 90)):
            m.plate((0, 0.1, 0), [(-0.5, 0), (0.5, 0), (0.42, -L * 0.6), (0.6, -L * 0.85), (0, -L), (-0.6, -L * 0.85), (-0.42, -L * 0.6)], 0.45, GREEN, rot=(7, 0, 0), **{**goo_, "smooth": True})
    for i, (a, z, s) in enumerate(((80, 1.2, 0.42), (105, 1.9, 0.28), (50, 1.7, 0.32), (130, 1.0, 0.3), (200, 1.4, 0.4), (300, 1.3, 0.4))):
        f = 360 / n * (round(a / (360 / n) - 0.5) + 0.5)  # middle of a face, tilted like the glass
        u = Vector((math.cos(rad(f)), math.sin(rad(f)), 0))
        v, w = Vector((-u.y, u.x, 0)), Vector((0, 0, 1)) - u * 0.357
        c = u * ((3.1 - 0.357 * (z - 0.5)) * math.cos(math.pi / n) + 0.05) + Vector((0, 0, z))
        patch(m, [c + v * p + w * q for p, q in ngon(6, s)], "#E2FFA6", up=u, tex="plain")
    p = pool(4, 10, 3.8, 0.14, 0.3, 0.2)
    chunk(m, p, 0, 0.3, "#6BDB3A", ch=0.35, **{**goo_, "smooth": True})
    # small friend
    m.lathe((3.3, 1.6, 0), [(0.95, 0.1), (1.05, 0.4), (1.05, 1.6)], VIO, sides=10, **vio_)
    m.lathe((3.3, 1.6, 0), [(1.05, 1.6), (1.05, 2.3), (1.3, 2.5)], GLASS, sides=10, smooth=False, **glass_)
    spot(m, 3.3, 1.6, 2.5, 1.0, VIO, n=9, lift=0.03, **vio_)


@S.model(tris=500)
def LabPropMolecule(m):
    """Ball-and-stick model on a stand."""
    m.piece("Body")
    chunk(m, ngon(8, 1.9, turn=22.5), 0, 0.6, WHITE, ch=0.25, **white_)
    bar(m, (0, 0, 0.4), (0, 0, 2.6), 0.7, STEEL, sides=6, **steel_)
    B = [((0, 0, 3.5), 1.5, VIO, vio_), ((2.6, 0.6, 4.8), 1.1, GREEN, goo_), ((-2.5, 0.9, 4.4), 1.15, AMB, amb_), ((0.2, -1.9, 5.7), 1.0, SKY, sky_), ((4.4, 1.2, 3.2), 0.8, WHITE, white_), ((-3.6, 1.4, 6.6), 0.85, WHITE, white_)]
    for p, r, c, kw in B:
        m.lathe(p, [(0, -r), (r * 0.72, -r * 0.7), (r, 0), (r * 0.72, r * 0.7), (0, r)], c, sides=9, **kw)
    for a, b in ((0, 1), (0, 2), (0, 3), (1, 4), (2, 5)):
        bar(m, B[a][0], B[b][0], 0.66, STEEL, sides=6, **steel_)


@S.model(tris=500)
def LabPropBarrel(m):
    """Goo drums: one upright, one tipped over and leaking."""
    m.piece("Body")
    def barrel(c, kw):
        n = 10
        m.lathe((0, 0, 0), [(1.45, 0), (1.45, 3.5)], c, sides=n, smooth=False, **kw)
        for p in ([(1.4, 0), (1.66, 0), (1.66, 0.45), (1.42, 0.5)], [(1.42, 1.45), (1.66, 1.5), (1.66, 1.95), (1.42, 2.0)], [(1.42, 3.0), (1.66, 3.05), (1.66, 3.5), (1.3, 3.54)]):
            band(m, p, STEEL, n, smooth=False, **steel_)

    with moved(m, (-1.7, -0.6, 0), (0, 0, 0), 1.25):
        with moved(m, (-1.0, -1.5, 0)):
            barrel("#FFD02E", yel_)
            decal(m, ngon(10, 1.36), 3.55, NAVY, **navy_)
            drop = [(0, 1.0), (0.45, 0.2), (0.55, -0.25), (0.3, -0.7), (-0.3, -0.7), (-0.55, -0.25), (-0.45, 0.2)]
            decal(m, turned(drop, 180), 3.59, GREEN, tex="plain")
        with moved(m, (-0.6, 1.4, 1.6), (0, 90, 18)):
            barrel(VIO, dict(tex="skin", c2="#4A22CC"))
            decal(m, ngon(10, 1.36), 3.55, GREEN, **goo_)
        chunk(m, pool(9, 11, 2.4, 0.2, 3.1, 2.4, 1.1, 0.95), 0, 0.45, GREEN, ch=0.4, **{**goo_, "smooth": True})
        drip(m, 2.8, 2.5, 1.9, 18, 1.8, 1.9, th=0.7)
        bubble(m, 4.0, 3.0, 0.55, 0.6, "#B8FF6A")
        bubble(m, 4.5, 1.8, 0.45, 0.38, "#B8FF6A", sides=6)


if __name__ == "__main__":
    S.run()
