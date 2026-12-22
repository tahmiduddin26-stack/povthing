"""Junk Food Junction world kit: a giant diner kitchen. Teal and cream floor kept muted so the red, yellow and brown food monsters pop."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from kit import shade
from mathutils import Euler, Matrix, Vector

S = kit.Set("diner_env")

RED, RED2 = "#E8362B", "#A3103F"
CREAM, CREAM2 = "#FFF0CC", "#F8D3A0"
TEAL, TEAL2 = "#2FB8AA", "#17789A"
CHROME, CHROME2 = "#D6DFEC", "#7F93C4"
MUST, MUST2 = "#FFC726", "#F0801C"
TOAST, TOAST2 = "#DE8F3C", "#A2481C"


# ---------------------------------------------------------------------- helpers
def rad(a):
    return math.radians(a)


def circ(r, n, ph=0.0):
    return [(r * math.cos(2 * math.pi * i / n + rad(ph)), r * math.sin(2 * math.pi * i / n + rad(ph))) for i in range(n)]


def star(n, r1, r2, ph=0.0):
    return [((r1 if i % 2 == 0 else r2) * math.cos(math.pi * i / n + rad(ph)), (r1 if i % 2 == 0 else r2) * math.sin(math.pi * i / n + rad(ph))) for i in range(2 * n)]


def rect(hx, hy, c=0.0, seg=1):
    """Rectangle outline with cut (seg 1) or rounded (seg 2+) corners, counter-clockwise."""
    if c <= 0:
        return [(hx, -hy), (hx, hy), (-hx, hy), (-hx, -hy)]
    out = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(seg + 1):
            a = rad(a0 + 90 * i / seg)
            out.append((sx * (hx - c) + c * math.cos(a), sy * (hy - c) + c * math.sin(a)))
    return out


def grow(pts, d):
    """Offset a counter-clockwise outline outwards by d (inwards when negative)."""
    out, n = [], len(pts)
    for i in range(n):
        a, b, c = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        u, v = (b - a).normalized(), (c - b).normalized()
        n1, n2 = Vector((u.y, -u.x)), Vector((v.y, -v.x))
        k = n1 + n2
        k = k / max(0.35, 1 + n1.dot(n2))
        out.append((b.x + k.x * d, b.y + k.y * d))
    return out


def move(pts, x, y, rot=0.0, s=1.0):
    c, k = math.cos(rad(rot)) * s, math.sin(rad(rot)) * s
    return [(x + px * c - py * k, y + px * k + py * c) for px, py in pts]


def last(m):
    return m.pieces[m.current]["parts"][-1]["ob"].data


def face_up(m, d=(0, 0, 1)):
    """Open shells can come out inside out: make the last part face direction d."""
    me, d = last(m), Vector(d)
    if sum((p.normal.dot(d) * p.area for p in me.polygons), 0.0) < 0:
        me.flip_normals()
    return m


def crisp(m, deg=38):
    """Smooth shading, but hard at every edge sharper than deg."""
    me = last(m)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    for e in bm.edges:
        e.smooth = e.calc_face_angle(0) < rad(deg)
    bm.to_mesh(me)
    bm.free()
    return m


def loft(m, rings, color, cap0=False, cap1=True, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Skin over outlines stacked in Z: rings = [(outline, z), ...], same number of points each."""
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for x, y in o] for o, z in rings]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    caps = []
    if cap1:
        caps.append(bm.faces.new(rows[-1]))
    if cap0:
        caps.append(bm.faces.new(rows[0][::-1]))
    bm.normal_update()  # concave caps triangulate wrongly without a normal
    bmesh.ops.triangulate(bm, faces=caps)
    kw.setdefault("smooth", False)
    m._add(bm, loc, rot, color, **kw)
    if not cap0 and rot == (0, 0, 0):
        face_up(m)
    return m


def slab(m, outline, z0, z1, color, bev=0.0, closed=True, **kw):
    """Upright extrusion of an outline with a bevelled top. Sink its base into what it lies on: the kit then drops the hidden bottom."""
    rings = [(outline, z0), (outline, z1 - bev)] + ([(grow(outline, -bev), z1)] if bev else [])
    return loft(m, rings, color, cap0=closed, **kw)


def flats(m, polys, color, **kw):
    """Paper-thin faces looking up: polys = lists of (x, y, z)."""
    bm = bmesh.new()
    for p in polys:
        bm.faces.new([bm.verts.new(v) for v in p])
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    me = last(m)
    bm = bmesh.new()
    bm.from_mesh(me)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()
    bm.to_mesh(me)
    bm.free()
    return m


def sheet(m, grid, color, d, **kw):
    """Open surface from rows of points, facing direction d."""
    bm = bmesh.new()
    rows = [[bm.verts.new(p) for p in r] for r in grid]
    for a, b in zip(rows, rows[1:]):
        for i in range(len(a) - 1):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    return face_up(m, d)


def lined(m, rows):
    """Give the last open sheet a coarse inner wall. The kit counts walls along a ray to find buried faces,
    so a lone open sheet makes it drop good faces that lie behind the sheet."""
    me = last(m)
    bm = bmesh.new()
    bm.from_mesh(me)
    vs = [[bm.verts.new(p) for p in r] for r in rows]
    for a, b in zip(vs, vs[1:]):
        for i in range(len(a) - 1):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bm.to_mesh(me)
    bm.free()
    return m


def decal(m, outline, loc, rot, color, d, **kw):
    """One flat face with any outline, turned by rot and facing direction d."""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((x, y, 0)) for x, y in outline])
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    kw.setdefault("smooth", False)
    m._add(bm, loc, rot, color, **kw)
    return face_up(m, d)


def mark(m):
    return len(m.pieces[m.current]["parts"])


def pose(m, start, rot=(0, 0, 0), pivot=(0, 0, 0), shift=(0, 0, 0)):
    """Rotate / move everything added to the current piece since mark()."""
    R = Euler([rad(a) for a in rot]).to_matrix()
    M = Matrix.Translation(Vector(pivot) + Vector(shift)) @ R.to_4x4() @ Matrix.Translation(-Vector(pivot))
    for p in m.pieces[m.current]["parts"][start:]:
        p["ob"].data.transform(M)


def orb(m, loc, r, color, u=8, v=6, squash=1.0, **kw):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bmesh.ops.scale(bm, vec=(1, 1, squash), verts=bm.verts)
    return m._add(bm, loc, (0, 0, 0), color, **kw)


def ruffle(m, inner, outer, z, wave, color, **kw):
    """Wavy skirt between two outlines (lettuce, melted rims)."""
    bm = bmesh.new()
    n = len(outer)
    top = [bm.verts.new((*p, z + 0.12)) for p in inner]
    bot = [bm.verts.new((*p, z - 0.12)) for p in inner]
    out = [bm.verts.new((*p, z + (wave if i % 2 else -wave))) for i, p in enumerate(outer)]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((top[i], out[i], out[j], top[j]))
        bm.faces.new((bot[i], bot[j], out[j], out[i]))
        bm.faces.new((top[i], top[j], bot[j], bot[i]))
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


# ---------------------------------------------------------------------- ground
@S.model(tris=300, res=1024)
def DinerTile(m):
    # 8 stud checks, half checks on all four edges: the pattern runs on unbroken however a tile is turned
    m.piece("Body", joint=(0, 0, 0))
    m.box((0, 0, 0.91), (32, 32, 1.82), "#40586A", bevel=0, tex="stone", c2="#2C4257", ts=4)
    e = [-16, -12, -4, 4, 12, 16]
    tones = {"cream": ("#B9AE90", "#9A8A78"), "cream2": ("#B1A588", "#938472"), "teal": ("#3C8886", "#2A6A7E"), "teal2": ("#367F83", "#266277")}
    cells = {k: [] for k in tones}
    for i in range(5):
        for j in range(5):
            edge = i in (0, 4) or j in (0, 4)
            k = "cream" if (i + j) % 2 == 0 else "teal"
            cells[k if edge or (i * 2 + j) % 4 < 2 else k + "2"].append((i, j))
    for k, (c, c2) in tones.items():
        bm = bmesh.new()
        for i, j in cells[k]:
            g, b = 0.13, 0.15
            open_ = [i == 0, j == 0, i == 4, j == 4]
            lo = [e[i] + (0 if open_[0] else g), e[j] + (0 if open_[1] else g), e[i + 1] - (0 if open_[2] else g), e[j + 1] - (0 if open_[3] else g)]
            hi = [lo[0] + (0 if open_[0] else b), lo[1] + (0 if open_[1] else b), lo[2] - (0 if open_[2] else b), lo[3] - (0 if open_[3] else b)]
            ring = [[bm.verts.new((x, y, z)) for x, y in ((q[0], q[1]), (q[2], q[1]), (q[2], q[3]), (q[0], q[3]))] for q, z in ((lo, 1.8), (hi, 2.0))]
            bm.faces.new(ring[1])
            for s, n in enumerate((1, 2, 3, 0)):  # south, east, north, west walls; none on the outer edge
                if not open_[(1, 2, 3, 0)[s]]:
                    bm.faces.new((ring[0][s], ring[0][n], ring[1][n], ring[1][s]))
        m._add(bm, (0, 0, 0), (0, 0, 0), c, tex="skin", c2=c2, ts=3.6, smooth=False)
        face_up(m)
    flats(m, [[(x + 1.0 * a, y + 1.0 * b, 2.03) for a, b in ((1, 0), (0, 1), (-1, 0), (0, -1))] for x in e[1:5] for y in e[1:5]], "#2A5A6B", tex="skin", c2="#1E4660", ts=5)
    ring = [[(1.5 + r * math.cos(rad(a)), -1.2 + r * math.sin(rad(a)), 2.02) for a in range(0, 361, 30)] for r in (1.35, 1.05)]
    sheet(m, ring, "#978469", (0, 0, 1), tex="skin", c2="#8A7560", ts=5, smooth=False)


@S.model(tris=500)
def DinerWall(m):
    # a giant booth: two-tone channel-tufted back, plump seats, chrome kick rail
    m.piece("Body", joint=(0, 0, 0))
    m.box((0, -0.1, 0.4), (16, 4.4, 0.8), CHROME, bevel=0, tex="metal", c2=CHROME2, ts=2)
    m.box((0, -0.1, 1.65), (16, 4.0, 1.7), CREAM, bevel=0, tex="bone", c2="#F6CF98", ts=1.5)
    m.box((0, 1.95, 1.65), (16, 0.24, 0.6), TEAL, bevel=0, tex="skin", c2=TEAL2, ts=2)
    m.box((0, 0, 2.55), (16, 4.7, 0.3), CHROME, bevel=0, tex="metal", c2=CHROME2, ts=2)
    for i in range(4):
        m.box((-6 + 4 * i, 1.05, 3.45), (4.0, 2.9, 1.6), RED, bevel=0.42, tex="cloth", c2=RED2, ts=1.4)
    path = [(-0.1, 3.75, 1, 0), (0.0, 6.7, 1, 0.1), (-0.05, 7.6, 1, 0.3), (-0.6, 8.55, 0.5, 0.8), (-1.5, 8.8, 0, 1), (-1.5, 8.4, 0, 0)]  # the last row curls down into the rear slab

    def rows(lo, hi):
        out = []
        for y, z, ny, nz in path[lo:hi]:
            r = []
            for i in range(8):  # cut through the middle of a roll, so the shading runs on into the next wall
                for t, d in ((0.24, 0.42), (0.5, 0), (0.76, 0.42)):
                    r.append((-8 + 2 * (i + t), y + ny * d, z + nz * d * 0.6))
            r = [(-8, y + ny * 0.42, z + nz * 0.25)] + r + [(8, y + ny * 0.42, z + nz * 0.25)]
            out.append(r)
        return out

    inner = lambda lo, hi: [[(x, y + ny * d, z + nz * d * 0.55) for x, d in ((-8, 0.38), (-7.1, -0.06), (8, -0.06))] for y, z, ny, nz in path[lo:hi]]
    sheet(m, rows(0, 2), RED, (0, 1, 0.2), tex="cloth", c2=RED2, ts=1.4)
    lined(m, inner(0, 2))
    sheet(m, rows(1, 6), CREAM, (0, 1, 0.5), tex="cloth", c2="#F6CF98", ts=1.4)
    lined(m, inner(1, 5))
    # close the hollow ends for arena corners: follows the back's outline, meets the seat's bevel, the shelf and the rear slab without sharing a plane
    side = [(0.02, 2.7), (0.02, 3.75)] + [(y + ny * 0.42, z + nz * 0.25) for y, z, ny, nz in path[:5]] + [(-1.5, 8.7), (-1.3, 8.7), (-1.3, 2.7)]
    for x in (-8, 8):
        decal(m, side, (x, 0, 0), (90, 0, 90), TEAL, (x, 0, 0), tex="cloth", c2=TEAL2, ts=2)
    for i in range(8):  # chrome studs where the two colours meet
        m.lathe((-7 + 2 * i, 0.0, 6.72), [(0.36, 0), (0, 0.42)], CHROME, rot=(-85, 0, 0), sides=5, tex="metal", c2=CHROME2)
    m.box((0, -1.8, 5.7), (16, 1.0, 6.0), TEAL, bevel=0, tex="cloth", c2=TEAL2, ts=2)


# ---------------------------------------------------------------------- pillars
@S.model(tris=500)
def DinerCap(m):
    # three fat pancakes, syrup running over the edge, a flat square of melting butter
    m.piece("Body", joint=(0, 0, 0))
    PALE, PALE2 = "#FFDC9C", "#F0A04C"
    m.lathe((0, 0, 0), [(5.4, 0), (5.4, 2.15)], TOAST2, sides=12, tex="skin", c2="#7A3014")
    for x, y, z, r, b, n in ((0.12, -0.08, 0.12, 5.85, 0.78, 12), (-0.12, 0.08, 1.08, 5.7, 0.78, 13)):
        m.lathe((x, y, z), [(r - 0.1, 0), (r, b)], PALE, sides=n, tex="skin", c2=PALE2, ts=1.0)
    m.lathe((0, 0, 1.98), [(5.5, 0), (5.8, 0.45), (5.45, 1.02)], TOAST, sides=14, tex="skin", c2=TOAST2, ts=1.3)
    m.lathe((0, 0, 2.02), [(5.85, 0.1), (5.9, 0.62)], PALE, sides=14, tex="skin", c2=PALE2, ts=1.0)
    slab(m, circ(4.95, 14), 2.9, 3.02, "#FFC063", tex="skin", c2="#E47A30", ts=0.9)
    lobes = [(8, 3.0), (28, 3.3), (35, 4.6), (39, 5.3), (49, 5.3), (53, 4.6), (60, 3.3), (78, 3.4), (95, 2.9), (112, 3.2), (119, 4.6), (123, 5.3), (133, 5.3), (137, 4.6), (144, 3.3), (170, 3.5), (200, 2.9), (222, 3.1), (236, 3.3), (243, 4.6), (247, 5.3), (257, 5.3), (261, 4.6), (268, 3.2), (290, 3.5), (318, 2.9), (345, 3.4)]
    slab(m, [(r * math.cos(rad(a)), r * math.sin(rad(a))) for a, r in lobes], 2.95, 3.06, "#C8661A", tex="goo", c2="#8E3212", ts=1.3)
    for a, end in ((44, 1.6), (128, 0.9), (252, 1.7)):
        c, s = math.cos(rad(a)), math.sin(rad(a))
        m.tube([(c * 5.05, s * 5.05, 2.76), (c * 5.65, s * 5.65, 2.68), (c * 6.0, s * 6.0, 2.2), (c * 6.0, s * 6.0, end)], [0.33, 0.42, 0.4, 0.5], "#C8661A", sides=6, curve=False, tex="goo", c2="#8E3212", ts=1.3)
    slab(m, move(rect(1.15, 1.15), 0.0, 0.0, 18), 2.95, 3.08, "#FFEB8C", tex="plain", c2="#FFD34A")


@S.model(tris=250)
def DinerColumn(m):
    # pantry tin: same rolled chrome rim top and bottom, so tins stack cleanly
    m.piece("Body", joint=(0, 0, 0))
    m.lathe((0, 0, 0), [(4.5, 0), (4.5, 0.4), (4.1, 0.75)], CHROME, sides=12, tex="metal", c2=CHROME2)
    crisp(m)
    m.lathe((0, 0, 0), [(4.1, 7.25), (4.5, 7.6), (4.5, 8.0)], CHROME, sides=12, tex="metal", c2=CHROME2)
    crisp(m)
    m.lathe((0, 0, 0), [(4.15, 0.6), (4.15, 7.4)], RED, sides=12, tex="metal", c2=RED2)
    crisp(m)
    m.lathe((0, 0, 0), [(4.27, 2.2), (4.27, 5.8)], CREAM, sides=12, tex="skin", c2=CREAM2)
    crisp(m)
    for s in (0, 180):
        i = mark(m)
        loft(m, [(circ(1.5, 10, 18), 0), (circ(1.35, 10, 18), 0.4)], RED, loc=(0, 3.95, 3.85), rot=(-90, 0, 0), tex="skin", c2=RED2)
        decal(m, star(5, 1.05, 0.45, 90), (0, 4.39, 4.75), (-90, 0, 0), "#5FCB3A", (0, 1, 0), tex="plain", c2="#1F9A4A")
        pose(m, i, rot=(0, 0, s + 15))


@S.model(tris=800)
def DinerTower(m):
    # a closed burger box bursting at the seam; cocktail picks mark the corners, the lid is a clear star stage
    m.piece("Body", joint=(0, 0, 0))
    loft(m, [(rect(5.3, 5.3, 1.3), 0), (rect(6.35, 6.35, 1.5), 2.2)], CREAM, cap0=True, tex="bone", c2=CREAM2)
    loft(m, [(rect(6.85, 6.85, 1.6), 1.95), (rect(6.85, 6.85, 1.6), 2.4)], RED, cap0=True, tex="skin", c2=RED2)
    loft(m, [(rect(6.0, 6.0, 1.6), 2.3), (rect(6.0, 6.0, 1.6), 3.5)], "#8A3E1E", cap0=True, tex="skin", c2="#5A1F14")
    n = 28
    ruffle(m, circ(5.6, n), [(max(-7.3, min(7.3, x * 1.22)), max(-7.3, min(7.3, y * 1.22))) for x, y in circ(6.9, n)], 2.85, 0.24, "#7FD838", tex="leaf", c2="#1FA35A")
    loft(m, [(rect(6.85, 6.85, 1.6), 3.3), (rect(6.85, 6.85, 1.6), 3.75)], RED, cap0=True, tex="skin", c2=RED2)
    loft(m, [(rect(6.4, 6.4, 1.5), 3.6), (rect(5.8, 5.8, 1.35), 5.8), (rect(5.6, 5.6, 1.3), 6.0)], CREAM, cap0=True, tex="bone", c2=CREAM2)
    slab(m, circ(4.7, 20), 5.9, 6.04, TEAL, tex="skin", c2=TEAL2)
    slab(m, star(8, 4.2, 1.9, 22.5), 5.95, 6.08, MUST, tex="skin", c2=MUST2)
    slab(m, circ(1.3, 10), 6.0, 6.11, RED, tex="skin", c2=RED2)
    for a in range(4):
        i = mark(m)
        m.plate((0, 6.2, 4.35), [(-1.35, -1.2), (1.35, -1.2), (1.35, 0.35), (0.85, 0.8), (-0.85, 0.8), (-1.35, 0.35)], 0.6, TEAL, rot=(15, 0, 0), tex="skin", c2=TEAL2)
        m.plate((3.2, 6.95, 2.12), [(-1.5, 0.4), (0, -1.15), (1.5, 0.4)], 0.34, MUST, rot=(14, 0, 0), tex="goo", c2=MUST2)
        m.cyl((4.75, 4.75, 7.25), 0.17, 3.2, "#F2C07A", sides=5, bevel=0, tex="wood", c2="#B8702E")
        orb(m, (4.75, 4.75, 6.6), 0.75, RED, u=8, v=5, tex="skin", c2=RED2)
        m.plate((4.75, 4.75, 8.2), [(-0.1, -0.55), (1.7, 0.0), (-0.1, 0.55)], 0.16, TEAL, rot=(0, 0, 225 - 90 * a - 60), tex="cloth", c2=TEAL2)
        pose(m, i, rot=(0, 0, 90 * a))


# ---------------------------------------------------------------------- moving platforms
@S.model(tris=500)
def DinerBouncer(m):
    # wobbly strawberry jelly on a china plate
    m.piece("Body", joint=(0, 0, 0))
    m.lathe((0, 0, 0), [(2.5, 0), (2.7, 0.3), (4.0, 0.62), (4.0, 0.82), (3.2, 0.6)], CREAM, sides=16, tex="skin", c2=CREAM2)
    sheet(m, [[(r * math.cos(rad(a)), r * math.sin(rad(a)), z) for a in [22.5 * k for k in range(17)]] for r, z in ((3.98, 0.84), (3.5, 0.71))], TEAL, (0, 0, 1), tex="skin", c2=TEAL2)
    for k in range(6):
        a = rad(60 * k + 30)
        m.lathe((math.cos(a) * 3.35, math.sin(a) * 3.35, 0.62), [(0.58, 0), (0.5, 0.36), (0, 0.95)], "#FFF4EA", sides=6, tex="glow", c2="#F7C9DD")
    m.piece("Extra", joint=(0, 0, 0.6))
    lob = lambda r, d: [(q * math.cos(math.pi * i / 10), q * math.sin(math.pi * i / 10)) for i in range(20) for q in [r - (d if i % 2 else 0)]]
    loft(m, [(lob(3.05, 0.42), 0.6), (lob(3.0, 0.42), 1.5), (lob(2.55, 0.32), 2.6), (lob(2.2, 0.2), 2.95)], "#FF4488", tex="goo", c2="#B8127A", smooth=True)
    slab(m, circ(1.85, 14), 2.9, 3.02, "#FFB3D0", tex="goo", c2="#FF77AE")
    for y in (-0.55, 0.45):
        slab(m, [(x, yy + y) for x, yy in ((1.1, 0.35), (0, -0.65), (-1.1, 0.35), (-1.1, 0.85), (0, -0.1), (1.1, 0.85))][::-1], 2.95, 3.08, "#FFFDF2", tex="plain", c2="#FFD9E8")


@S.model(tris=400)
def DinerMover(m):
    # a serving tray on casters, paper liner with arrows pointing both ways
    m.piece("Body", joint=(0, 0, 0))
    o = lambda hx, hy, c: rect(hx, hy, c, 2)
    loft(m, [(o(5.0, 3.1, 1.0), 1.05), (o(5.75, 3.85, 1.3), 1.75), (o(5.75, 3.85, 1.3), 2.2), (o(5.4, 3.5, 1.0), 2.2), (o(5.25, 3.35, 0.95), 1.96)], RED, cap0=True, tex="metal", c2=RED2)
    slab(m, rect(4.85, 2.95, 0.7), 1.9, 2.02, CREAM, tex="cloth", c2=CREAM2)
    for s in (-1, 1):
        for k, x in enumerate((1.1, 2.7)):
            pts = [(0, -1.7), (1.5, 0), (0, 1.7), (-0.9, 1.7), (0.6, 0), (-0.9, -1.7)]
            slab(m, [(s * (px + x), s * py) for px, py in pts], 1.95, 2.06, TEAL if k else MUST, tex="skin", c2=TEAL2 if k else MUST2)
        m.tube([(s * 5.5, -1.5, 1.7), (s * 6.15, -1.2, 1.95), (s * 6.15, 1.2, 1.95), (s * 5.5, 1.5, 1.7)], 0.24, CHROME, sides=6, curve=False, tex="metal", c2=CHROME2)
        for y in (-2.3, 2.3):
            m.cyl((s * 3.9, y, 0.52), 0.52, 0.7, "#6F7FB0", rot=(90, 0, 0), sides=8, bevel=0, tex="skin", c2="#4A5490")
            m.box((s * 3.9, y, 1.07), (1.15, 1.0, 0.26), CHROME, bevel=0, tex="metal", c2=CHROME2)  # mount, only above the wheel


@S.model(tris=350)
def DinerCrumble(m):
    # cheese cracker sandwich, top cracker already in pieces
    m.piece("Body", joint=(0, 0, 0))
    CR, CR2 = "#FFCE7E", "#E2822F"
    slab(m, rect(3.85, 3.85, 0.5), 0.0, 0.75, CR, bev=0.12, tex="bone", c2=CR2)
    cheese = [(3.9, -2.0), (3.6, 0), (4.05, 1.8), (3.6, 3.6), (1.5, 4.05), (0, 3.6), (-2.2, 4.0), (-3.7, 3.6), (-4.0, 1.0), (-3.6, -1.0), (-4.0, -3.4), (-1.0, -3.7), (1.2, -4.05), (3.5, -3.6)]
    loft(m, [(grow(cheese, -0.2), 0.55), (cheese, 0.85), (grow(cheese, -0.25), 1.2)], "#FF9A1F", cap1=True, tex="goo", c2="#E2560F")
    slab(m, rect(3.3, 3.3, 0.3), 1.0, 1.42, "#7A3414", tex="skin", c2="#4A1A10")
    # scalloped square edge, split into shards from an off-centre hit point
    per = []
    for sx, sy, dx, dy in ((1, -1, 0, 1), (1, 1, -1, 0), (-1, 1, 0, -1), (-1, -1, 1, 0)):
        for k in range(4):
            for t, r in ((k, 0.0), (k + 0.5, 0.28)):
                x, y = sx * 3.72 + dx * 7.44 * t / 4, sy * 3.72 + dy * 7.44 * t / 4
                per.append((x + dy * r, y - dx * r))
    hit = (0.55, 0.35)
    cracks = [(3, [(2.0, -0.6)]), (9, [(1.3, 1.8), (2.2, 2.4)]), (15, [(-0.9, 1.5), (-1.7, 2.6)]), (21, [(-1.2, 0.0), (-2.4, 0.5)]), (27, [(-0.4, -1.2), (-0.2, -2.6)])]
    for i, (k, path) in enumerate(cracks):
        k2, path2 = cracks[(i + 1) % len(cracks)]
        run = [per[j % 32] for j in range(k, (k2 if k2 > k else k2 + 32) + 1)]
        poly = [hit] + path + run + path2[::-1]
        poly = grow(poly, -0.17)
        slab(m, poly, 1.15, 2.0, CR if i % 2 else "#FFD892", tex="bone", c2=CR2)
    holes = [(2.6, 0.9), (2.7, -2.4), (0.9, -2.3), (0.4, 2.9), (-0.9, 2.95), (-2.7, 2.2), (-2.75, -0.7), (-1.6, -2.4), (3.0, 2.9), (-2.9, -2.8)]
    flats(m, [[(x + a * 0.24, y + b * 0.24, 2.02) for a, b in ((1, 0), (0, 1), (-1, 0), (0, -1))] for x, y in holes], "#9A4E1E", tex="plain", c2="#6A2A12")


@S.model(tris=800)
def DinerCannon(m):
    # a fat ketchup squeeze bottle rolling on pickle slices, nozzle cut wide enough to climb into
    m.piece("Body", joint=(0, 0, 0))
    m.box((0, 0.5, 0.35), (4.6, 3.6, 0.5), TEAL, bevel=0.15, tex="metal", c2=TEAL2)
    for s in (-1, 1):
        m.plate((s * 2.5, 0, 0.9), [(-2.3, -0.75), (2.3, -0.75), (2.3, 0), (0.85, 4.1), (-0.85, 4.1), (-2.3, 0)], 0.5, TEAL, rot=(0, 0, 90), tex="metal", c2=TEAL2)
        i = mark(m)
        m.lathe((0, 0, 4.2), [(0.66, 2.6), (0.5, 3.05)], CHROME, sides=8, tex="metal", c2=CHROME2)
        crisp(m)
        m.lathe((0, 0, 1.85), [(1.85, 2.7), (1.85, 3.2), (1.6, 3.4)], "#3FA33C", sides=12, tex="skin", c2="#187050")
        crisp(m)
        slab(m, circ(1.45, 12), 5.1, 5.31, "#DDF77E", tex="spots", c2="#8FCB3E", ts=1.5)
        slab(m, circ(0.5, 6), 5.2, 5.5, CHROME, tex="metal", c2=CHROME2)
        for q in m.pieces["Body"]["parts"][i:]:  # spun around Z above, now lay the axle along X
            z = 4.2 if q is m.pieces["Body"]["parts"][i] else 1.85
            q["ob"].data.transform(Matrix.Translation((0, 0, z)) @ Euler((0, rad(90 * s), 0)).to_matrix().to_4x4() @ Matrix.Translation((0, 0, -z)))
    P = (0, 0, 4.2)
    m.piece("Head", joint=P)
    i = mark(m)
    m.lathe(P, [(1.7, -3.1), (2.15, -2.75), (2.2, 0.7), (1.8, 1.45)], RED, sides=12, tex="skin", c2=RED2)
    m.lathe(P, [(2.29, -2.0), (2.29, 0.1)], CREAM, sides=12, tex="bone", c2=CREAM2)
    crisp(m)
    m.lathe(P, [(1.75, 1.2), (2.12, 1.45), (2.12, 2.05), (1.8, 2.3)], RED, sides=12, tex="skin", c2=RED2)
    crisp(m)
    m.lathe(P, [(1.98, 2.1), (1.78, 3.6), (1.52, 3.6), (1.45, 2.3)], "#FFF6E2", sides=12, tex="skin", c2="#F6CFA4")
    crisp(m, 50)
    m.torus((0, 0, P[2] + 3.62), 1.66, 0.24, "#FF4030", rot=(0, 0, 0), sides=12, ring=3, tex="goo", c2="#C0143C")
    for a, end in ((66, 2.2), (110, 2.75), (12, 2.45)):  # ketchup oozing over the lip
        c, k = math.cos(rad(a)), math.sin(rad(a))
        w = lambda z: (c * (2.27 - 0.133 * z), k * (2.27 - 0.133 * z), P[2] + z)
        m.tube([(c * 1.86, k * 1.86, P[2] + 3.66), w(end + 0.1), w(end - 0.3)], [0.27, 0.38, 0.13], "#FF4030", sides=5, curve=False, tex="goo", c2="#C0143C")
    m.cyl((0, 0, P[2] + 2.45), 1.5, 0.5, "#F0402E", sides=10, bevel=0, tex="goo", c2="#A81238", ts=1.2)
    for a in (0, 180):
        k = mark(m)
        loft(m, [(circ(1.05, 10, 18), 0), (circ(0.9, 10, 18), 0.3)], RED, loc=(0, 2.1, P[2] - 1.05), rot=(-90, 0, 0), tex="skin", c2=RED2)
        decal(m, star(5, 0.72, 0.3, 90), (0, 2.44, P[2] - 0.5), (-90, 0, 0), "#5FCB3A", (0, 1, 0), tex="plain", c2="#1F9A4A")
        pose(m, k, rot=(0, 0, a))
    pose(m, i, rot=(-45, 0, 0), pivot=P)


# ---------------------------------------------------------------------- props
def arch(w, z0, z1, n=8):
    """Door-shaped (x, z) outline with a half-round top."""
    return [(w, z0)] + [(w * math.cos(math.pi * i / n), z1 + w * math.sin(math.pi * i / n)) for i in range(n + 1)] + [(-w, z0)]


@S.model(tris=500)
def DinerPropJukebox(m):
    m.piece("Body", joint=(0, 0, 0))
    m.box((0, 0, 0.6), (7.8, 5.2, 1.2), CHROME, bevel=0.15, tex="metal", c2=CHROME2)
    m.plate((0, -0.1, 0), arch(3.4, 1.0, 7.0), 3.3, RED, tex="wood", c2=RED2, smooth=False)
    for y, c, c2 in ((2.02, MUST, MUST2), (-2.22, TEAL, TEAL2)):
        m.tube([(x, y, z) for x, z in arch(3.3, 1.1, 7.0, 8)], 0.44, c, sides=6, curve=False, tex="glow", c2=c2)
    m.plate((0, 1.65, 0), arch(2.6, 1.1, 7.0, 6), 0.5, CREAM, tex="skin", c2=CREAM2)
    m.plate((0, 1.9, 0), arch(2.05, 6.0, 7.1, 6), 0.3, "#2B4F9E", tex="skin", c2="#1B2A6E")
    m.cyl((0, 2.05, 7.35), 1.35, 0.25, "#4A3F7E", rot=(-90, 0, 0), sides=12, bevel=0, tex="shell", c2="#1E1A3C", ts=1.6)
    m.cyl((0, 2.15, 7.35), 0.5, 0.25, MUST, rot=(-90, 0, 0), sides=8, bevel=0, tex="glow")
    m.box((0, 2.05, 5.35), (4.4, 0.8, 0.6), CHROME, bevel=0.0, rot=(30, 0, 0), tex="metal", c2=CHROME2)
    for k in range(4):
        m.box((-1.5 + k, 2.0, 3.1), (0.5, 0.4, 3.2), (TEAL, RED)[k % 2], bevel=0, tex="glow", c2=TEAL2)


@S.model(tris=500)
def DinerPropStool(m):
    m.piece("Body", joint=(0, 0, 0))
    m.lathe((0, 0, 0), [(2.2, 0), (2.2, 0.25), (1.0, 0.6), (0.5, 1.0)], CHROME, sides=14, tex="metal", c2=CHROME2)
    m.cyl((0, 0, 2.6), 0.48, 3.8, CHROME, sides=8, bevel=0, tex="metal", c2=CHROME2)
    m.torus((0, 0, 1.9), 1.45, 0.18, CHROME, sides=10, ring=4, tex="metal", c2=CHROME2)
    for r in (0, 90):
        m.box((0, 0, 1.9), (2.9, 0.22, 0.2), CHROME, bevel=0, rot=(0, 0, r), tex="metal", c2=CHROME2)
    m.lathe((0, 0, 0), [(1.6, 4.2), (2.55, 4.4), (2.65, 4.65), (2.55, 4.9)], CHROME, sides=16, tex="metal", c2=CHROME2)
    m.lathe((0, 0, 0), [(2.4, 4.8), (2.5, 5.2), (2.1, 5.55), (1.2, 5.68)], RED, sides=16, tex="cloth", c2=RED2)
    slab(m, star(8, 1.75, 0.95), 5.5, 5.74, CREAM, tex="skin", c2=CREAM2)
    m.lathe((0, 0, 5.7), [(0.42, 0), (0.3, 0.16)], CHROME, sides=8, tex="metal", c2=CHROME2)


@S.model(tris=500)
def DinerPropCondiments(m):
    m.piece("Body", joint=(0, 0, 0))
    slab(m, rect(3.5, 2.0, 0.9), 0, 0.7, CHROME, bev=0.15, tex="metal", c2=CHROME2)
    m.lathe((-1.65, 0, 0.6), [(1.3, 0), (1.45, 0.25), (1.45, 3.0), (1.1, 3.7), (0.95, 3.8)], MUST, rot=(0, 0, 15), sides=12, tex="skin", c2=MUST2)
    m.lathe((-1.65, 0, 0.6), [(1.53, 0.9), (1.53, 2.4)], CREAM, rot=(0, 0, 15), sides=12, tex="bone", c2=CREAM2)
    crisp(m)
    # the star sits on the front facet; its side tips are folded back onto the neighbouring facets
    loft(m, [(star(5, 0.62, 0.28, 90), 0), (star(5, 0.62, 0.28, 90), 0.1)], RED, cap0=True, loc=(-1.65, 1.46, 2.25), rot=(-90, 0, 0), tex="skin", c2=RED2)
    me, half = m.pieces["Body"]["parts"][-1]["ob"].data, 1.53 * math.sin(rad(15))
    bm = bmesh.new()
    bm.from_mesh(me)
    for s in (-1, 1):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(-1.65 + s * half, 0, 0), plane_no=(1, 0, 0))
    for v in bm.verts:
        v.co.y -= max(0, abs(v.co.x + 1.65) - half) * math.tan(rad(30))
    bm.to_mesh(me)
    bm.free()
    m.lathe((-1.65, 0, 4.3), [(1.08, 0), (1.08, 0.5), (0.55, 0.8), (0.28, 2.3), (0.2, 2.4)], RED, sides=10, tex="skin", c2=RED2)
    crisp(m, 50)
    m.lathe((1.75, 0, 0.6), [(1.15, 0), (1.3, 0.2), (1.0, 1.9), (1.05, 2.7)], "#BFF0EA", sides=10, tex="crystal", c2="#5FC4CF")
    m.lathe((1.75, 0, 3.2), [(1.15, 0), (1.15, 0.5), (0.8, 1.05), (0.3, 1.25)], CHROME, sides=10, tex="metal", c2=CHROME2)
    for x, y in ((0, 0.5), (0.45, -0.25), (-0.45, -0.25)):
        flats(m, [[(1.75 + x + a * 0.14, y + b * 0.14, 4.42) for a, b in ((1, 0), (0, 1), (-1, 0), (0, -1))]], "#3A3F66", tex="glow")
    m.tube([(0.2, 0, 0.6), (0.2, 0, 5.2)], 0.17, CHROME, sides=6, curve=False, tex="metal", c2=CHROME2)
    m.torus((0.2, 0, 5.7), 0.55, 0.17, CHROME, rot=(90, 0, 0), sides=8, ring=4, tex="metal", c2=CHROME2)


@S.model(tris=500)
def DinerPropMug(m):
    m.piece("Body", joint=(0, 0, 0))
    m.lathe((0, 0, 0), [(1.7, 0), (1.9, 0.2), (3.2, 0.5), (3.2, 0.68), (2.0, 0.5)], MUST, sides=16, tex="skin", c2=MUST2)
    m.lathe((0, 0, 0), [(1.5, 0.4), (2.05, 0.9), (2.2, 3.5), (2.1, 3.72), (1.88, 3.7), (1.8, 3.2)], RED, sides=16, tex="skin", c2=RED2)
    m.lathe((0, 0, 0), [(2.17, 1.7), (2.23, 2.7)], CREAM, sides=16, tex="skin", c2=CREAM2)
    crisp(m)
    slab(m, circ(1.81, 16), 3.15, 3.35, "#8A4A22", tex="shell", c2="#5E2814", ts=0.8)
    heart = [(0, 1.25), (-0.9, 0.35), (-1.1, -0.35), (-0.7, -0.9), (0, -0.45), (0.7, -0.9), (1.1, -0.35), (0.9, 0.35)]
    slab(m, heart, 3.3, 3.42, "#FFE9C4", tex="plain", c2="#F2C08A")
    m.tube([(2.0, 0, 3.0), (3.0, 0, 3.1), (3.35, 0, 2.2), (2.9, 0, 1.35), (1.95, 0, 1.2)], 0.3, RED, sides=6, curve=False, tex="skin", c2=RED2)


@S.model(tris=500)
def DinerPropBell(m):
    m.piece("Body", joint=(0, 0, 0))
    m.lathe((0, 0, 0), [(2.9, 0), (2.9, 0.45), (2.5, 0.75)], RED, sides=16, tex="skin", c2=RED2)
    crisp(m)
    m.lathe((0, 0, 0), [(2.55, 0.7), (2.62, 1.0), (2.52, 1.5)], "#7E95CC", sides=16, tex="metal", c2="#4F64A8")
    m.lathe((0, 0, 0), [(2.52, 1.45), (2.35, 1.95), (1.6, 2.65), (0.6, 2.95)], CHROME, sides=16, tex="metal", c2=CHROME2)
    dome = lambda t: [(2.56, 1.45), (2.39, 1.98), (1.64, 2.69)][t]
    for a0, a1 in ((52, 82), (90, 100)):  # window glints
        sheet(m, [[(dome(t)[0] * math.cos(rad(a)), dome(t)[0] * math.sin(rad(a)), dome(t)[1] + 0.03) for a in (a0, a1)] for t in (1, 2)], "#FFFFFF", (0, 0, 1), tex="glow", c2="#FFFFFF")
    m.cyl((0, 0, 3.1), 0.32, 0.5, CHROME2, sides=8, bevel=0, tex="metal")
    m.lathe((0, 0, 3.3), [(0.3, 0), (0.7, 0.12), (0.6, 0.36), (0, 0.48)], MUST, sides=10, tex="skin", c2=MUST2)
    m.lathe((0, 0, 0), [(2.98, 0.14), (2.98, 0.34)], CREAM, sides=16, tex="bone", c2=CREAM2)
    crisp(m)
    # the order ticket, one corner curling up
    i = mark(m)
    rows = [(1.6, 0.05), (3.2, 0.08), (4.2, 0.13), (4.7, 0.2)]
    for d, dz in ((1, 0.0), (-1, -0.04)):
        sheet(m, [[(x, y, z + dz) for x in (-1.5, 1.5)] for y, z in rows], "#FFF8E4", (0, 0, d), tex="cloth", c2=CREAM2, smooth=False)
    for y, w, c in ((3.05, 1.1, TEAL), (3.45, 0.75, RED), (3.85, 0.95, TEAL)):
        z = 0.1 + max(0, y - 3.2) * 0.05
        flats(m, [[(-1.2, y, z), (-1.2 + 2 * w, y, z), (-1.2 + 2 * w, y + 0.22, z + 0.02), (-1.2, y + 0.22, z + 0.02)]], c, tex="plain")
    pose(m, i, rot=(0, 0, 24))


S.run()
