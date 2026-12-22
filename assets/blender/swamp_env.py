"""Swamp world kit: a witch lives here. Crooked wood, lily pads, bubbling green brew, warm lanterns.

The ground is a calm dark moss. Standing tops are bright lily pad, pale cut wood or honey planks;
glowing brew green, witch purple and lantern gold are the accents. No gravestones, that is the Hollow planet.
"""

import math
import os
import random
import sys

import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

S = kit.Set("swamp_env")

# colour, richer second colour
GROUND = ("#38563C", "#294C42")
WOOD = ("#C08C5E", "#7A4848")
BARK = ("#96705C", "#5A3C50")
PLANK = ("#EBC185", "#C08350")
PALE = ("#FFE6B4", "#E8B676")
MOSS = ("#94CE40", "#2E9158")
PAD = ("#A2E04E", "#46B05C")
PADLINE = ("#DDF68C", "#B4E068")
BREW = ("#BEFA3E", "#4CD040")
PURPLE = ("#9C5CD6", "#5C2FA4")
IRON = ("#7472A2", "#403C74")
GOLD = ("#FFCB3E", "#F08C2A")
PINK = ("#FF9ACB", "#E44C9E")
RUST = ("#FF8A3A", "#D0403C")


# ------------------------------------------------------------------ kit workarounds (this script only)
# Open shells (no hidden undersides) save a third of the triangles, but the kit's "is it buried" test needs closed
# shapes: an open top would delete everything below it. Open parts are therefore invisible to that test.
_kit_tree, _KitPainter, LIGHT = kit._tree, kit.Painter, {}


def _tree(ob):
    if ob.data.get("open"):
        return BVHTree.FromPolygons([(0, 0, -999), (1, 0, -999), (0, 1, -999)], [(0, 1, 2)])
    return _kit_tree(ob)


class _Painter(_KitPainter):
    """The painted light gets darker towards the floor. Stacked columns need it even: LIGHT["height"] = 0.01."""

    def __init__(self, radius, height):
        super().__init__(radius, LIGHT.pop("height", height))


kit._tree, kit.Painter = _tree, _Painter


# ------------------------------------------------------------------ mesh helpers
def rad(a):
    return math.radians(a)


def place(loc=(0, 0, 0), rot=(0, 0, 0)):
    return Matrix.Translation(Vector(loc)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4()


def look(loc, normal, spin=0):
    """Matrix whose Z axis is the surface normal."""
    k = Vector(normal).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(rad(spin), 4, "Z")
    k.translation = Vector(loc)
    return k


def mesh(m, verts, faces, col, M=None, smooth=False, solid=False, **kw):
    """Part from raw verts and faces, keeping my own face directions (outside = counter-clockwise)."""
    verts = [tuple(M @ Vector(v)) if M else tuple(v) for v in verts]
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    kw.setdefault("c2", col[1])
    m._add(bm, (0, 0, 0), (0, 0, 0), col[0], smooth=smooth, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    me.clear_geometry()
    me.from_pydata(verts, [], faces)
    me.update()
    for f in me.polygons:
        f.use_smooth = smooth
    if not solid:
        me["open"] = 1
    return m


def bridge(ia, ib):
    """Faces between ring ia (outer or lower) and ring ib (inner or upper); counts may differ."""
    na, nb = len(ia), len(ib)
    if nb == 1:
        return [(ia[i], ia[(i + 1) % na], ib[0]) for i in range(na)]
    if na == 1:
        return [(ia[0], ib[(i + 1) % nb], ib[i]) for i in range(nb)]
    if na == nb:
        return [(ia[i], ia[(i + 1) % na], ib[(i + 1) % nb], ib[i]) for i in range(na)]
    out, i, j = [], 0, 0
    while i < na or j < nb:
        if j >= nb or (i < na and (i + 1) / na <= (j + 1) / nb):
            out.append((ia[i % na], ia[(i + 1) % na], ib[j % nb]))
            i += 1
        else:
            out.append((ia[i % na], ib[(j + 1) % nb], ib[j % nb]))
            j += 1
    return out


def loft(m, rings, col, top=False, bottom=False, M=None, **kw):
    """Skin over rings listed from low/outside to high/inside, each counter-clockwise seen from above."""
    verts, idx, faces = [], [], []
    for r in rings:
        idx.append(list(range(len(verts), len(verts) + len(r))))
        verts += r
    for a, b in zip(idx, idx[1:]):
        faces += bridge(a, b)
    if top and len(idx[-1]) > 2:
        faces.append(tuple(idx[-1]))
    if bottom and len(idx[0]) > 2:
        faces.append(tuple(reversed(idx[0])))
    return mesh(m, verts, faces, col, M, **kw)


def ring(r, z, n, start=0.0):
    """n = number of even points, or a list of positions 0..1 round the circle."""
    ts = n if hasattr(n, "__len__") else [i / n for i in range(n)]
    return [(r * math.cos(rad(start) + 2 * math.pi * t), r * math.sin(rad(start) + 2 * math.pi * t), z) for t in ts]


def drips(n, seed, short=0.6, long=(1.0, 1.9)):
    """n drips as (positions 0..1, lengths): each one is a steep-sided tongue, then a flat gap."""
    rnd, ts, lens = random.Random(seed), [], []
    for i in range(n):
        w, k = rnd.uniform(0.4, 0.56), rnd.uniform(*long)
        for t, x in ((0.0, short), (0.13, k), (0.13 + w, k * rnd.uniform(0.84, 1.0)), (0.26 + w, short + rnd.uniform(0, 0.08))):
            ts.append((i + t) / n)
            lens.append(x)
    return ts, lens


def pearls(m, items, r, n=6, **kw):
    """items = (matrix, colour): half balls sitting on a surface, 3 * n triangles each, one part per colour."""
    by = {}
    for M, col in items:
        by.setdefault(col, []).append(M)
    for col, ms in by.items():
        verts, faces = [], []
        for M in ms:
            b = len(verts)
            verts += [tuple(M @ Vector(p)) for p in ring(r, 0, n) + ring(r * 0.72, r * 0.68, n, start=180 / n) + [(0, 0, r)]]
            for i in range(n):
                j = (i + 1) % n
                faces += [(b + i, b + j, b + n + i), (b + j, b + n + j, b + n + i), (b + n + i, b + n + j, b + 2 * n)]
        mesh(m, verts, faces, col, smooth=True, **kw)
    return m


def glint(m, M, w, h, col=("#FFFFFF", "#FFFFFF"), up=0.05):
    """Painted shine: a small white lozenge just above a glossy surface."""
    return mesh(m, [(-w, 0, up), (-w * 0.5, -h, up), (w * 0.5, -h, up), (w, 0, up), (w * 0.5, h, up), (-w * 0.5, h, up)], [(0, 1, 2, 3, 4, 5)], col, M, tex="glow")


def rope(m, levels, lobes, cols, per=3, groove=0.12, turn=1, M=None, texes=("skin", "skin"), **kw):
    """Twisted barley-sugar column: levels = (radius, z) from low to high, one step of twist per level."""
    n = lobes * per
    step = 360 / n * turn
    for c in range(len(cols)):
        verts, faces = [], []
        for l in range(c, lobes, len(cols)):
            for j, (r, z) in enumerate(levels):
                for i in range(per + 1):
                    a = rad((l * per + i) * 360 / n + j * step)
                    k = r * (1 - groove) if i in (0, per) else r
                    verts.append((k * math.cos(a), k * math.sin(a), z))
            base = len(verts) - len(levels) * (per + 1)
            for j in range(len(levels) - 1):
                for i in range(per):
                    p = base + j * (per + 1) + i
                    faces.append((p, p + 1, p + per + 2, p + per + 1))
        mesh(m, verts, faces, cols[c], M, smooth=True, tex=texes[c % len(texes)], **kw)
    return m


def ccw(pts):
    a = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
    return pts if a > 0 else pts[::-1]


def offset(pts, d):
    """Grow (d > 0) or shrink a counter-clockwise outline, corners stay mitred."""
    out, n = [], len(pts)
    for i in range(n):
        a, b, c = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        e, f = (b - a).normalized(), (c - b).normalized()
        n1, n2 = Vector((e.y, -e.x)), Vector((f.y, -f.x))
        k = (n1 + n2) / max(0.45, 1 + n1.dot(n2))
        out.append((b.x + k.x * d, b.y + k.y * d))
    return out


def square(w, d=None, cut=0.0, x=0.0, y=0.0):
    """Rectangle outline with cut-off corners."""
    a, b, c = w / 2, (d or w) / 2, cut
    p = [(a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c), (-a + c, -b), (a - c, -b), (a, -b + c)] if c else [(a, b), (-a, b), (-a, -b), (a, -b)]
    return [(x + u, y + v) for u, v in p]


def star(r, n=5, k=0.45, turn=90):
    return [((r if i % 2 == 0 else r * k) * math.cos(rad(turn + 180 * i / n)), (r if i % 2 == 0 else r * k) * math.sin(rad(turn + 180 * i / n))) for i in range(2 * n)]


def loop(n, r, wob=0.0, seed=1, x=0.0, y=0.0, sq=1.0, turn=0.0):
    """Uneven round blob outline."""
    g = random.Random(seed)
    return [(x + r * (1 + g.uniform(-wob, wob)) * math.cos(rad(turn + 360 * i / n)), y + sq * r * (1 + g.uniform(-wob, wob)) * math.sin(rad(turn + 360 * i / n))) for i in range(n)]


def turned(pts):
    """Drawing with y up, laid on a top so that it reads from the front (+Y)."""
    return ccw([(-p[0], -p[1]) for p in pts])


def flat(m, polys, z, col, M=None, **kw):
    """Outlines (x, y) painted on a level top at height z (or in the plane of M)."""
    verts, faces = [], []
    for p in polys:
        p = ccw(list(p))
        faces.append(tuple(range(len(verts), len(verts) + len(p))))
        verts += [(q[0], q[1], z) for q in p]
    return mesh(m, verts, faces, col, M, **kw)


def strip(pts, w, closed=False):
    """Quads along a line: grooves, cracks, chevrons. w = half width, one number or one per point."""
    n, out, rows = len(pts), [], []
    for i in range(n):
        a = Vector(pts[i - 1] if closed or i else pts[0])
        b = Vector(pts[(i + 1) % n] if closed or i < n - 1 else pts[-1])
        c, k = Vector(pts[i]), w[i] if hasattr(w, "__len__") else w
        u, v = (c - a), (b - c)
        u = u.normalized() if u.length else v.normalized()
        v = v.normalized() if v.length else u
        t = (u + v).normalized()
        k /= max(0.5, t.dot(u))
        rows.append(((c.x - t.y * k, c.y + t.x * k), (c.x + t.y * k, c.y - t.x * k)))
    for i in range(n if closed else n - 1):
        a, b = rows[i], rows[(i + 1) % n]
        out.append([a[1], b[1], b[0], a[0]])
    return out


def oval(a, b, n=12, x=0.0, y=0.0, turn=0.0):
    c, s = math.cos(rad(turn)), math.sin(rad(turn))
    p = [(a * math.cos(2 * math.pi * i / n), b * math.sin(2 * math.pi * i / n)) for i in range(n)]
    return [(x + u * c - v * s, y + u * s + v * c) for u, v in p]


def turnery(m, prof, n, col, M=None, start=0.0, **kw):
    """Lathe from (radius, z) points listed low/outside to high/inside; radius 0 closes it to a point."""
    kw.setdefault("smooth", True)
    return loft(m, [ring(r, z, n, start) if r else [(0, 0, z)] for r, z in prof], col, M=M, **kw)


def frond(m, base, tip, w, col, sag=0.25, up=(0, 0, 1), **kw):
    """Simple closed leaf from base to tip, folded along its middle, 12 triangles."""
    a, b = Vector(base), Vector(tip)
    d = b - a
    side = d.cross(Vector(up)).normalized()
    n = side.cross(d).normalized()
    at = lambda t, s, h: a + d * t + side * w * s + n * h
    v = [a, at(0.3, 0.8, -0.1 * w), at(0.62, 1, -0.2 * w), b - n * sag, at(0.62, -1, -0.2 * w), at(0.3, -0.8, -0.1 * w), at(0.48, 0, 0.28 * w), at(0.48, 0, -0.45 * w)]
    f = [(i, (i + 1) % 6, 6) for i in range(6)] + [((i + 1) % 6, i, 7) for i in range(6)]
    kw.setdefault("tex", "leaf")
    return mesh(m, v, f, col, solid=True, **kw)


# ------------------------------------------------------------------ swamp bits
def lantern(m, hook, r, n=6):
    """Iron lantern hanging from hook, r = half width, 2.3 r tall."""
    M = place(hook)
    turnery(m, [(0.5 * r, -2.3 * r), (0.95 * r, -2.2 * r), (0.95 * r, -1.95 * r), (0.7 * r, -1.9 * r)], n, IRON, M, smooth=False, bottom=True, tex="metal")
    turnery(m, [(0.78 * r, -1.95 * r), (1.0 * r, -0.85 * r)], n, GOLD, M, smooth=False, tex="glow")
    return turnery(m, [(0.7 * r, -0.9 * r), (1.12 * r, -0.85 * r), (0.35 * r, -0.2 * r), (0, 0.05 * r)], n, PURPLE, M, smooth=False, tex="metal")


def toadstool(m, loc, r, h, col, rot=(0, 0, 0), n=8):
    M = place(loc, rot)
    turnery(m, [(r * 0.42, 0), (r * 0.3, h * 0.72)], 6, PALE, M, tex="skin")
    return turnery(m, [(r * 0.3, h * 0.7), (r, h * 0.6), (r * 0.8, h * 0.9), (0, h * 1.06)], n, col, M, tex="spots", ts=1.6)


def padline(r, n, turn, gap=16, deep=0.22, wob=0.0):
    """Lily pad outline with its notch at angle turn."""
    out = [(deep * r * math.cos(rad(turn)), deep * r * math.sin(rad(turn)))]
    for i in range(n):
        a = rad(turn + gap + (360 - 2 * gap) * i / (n - 1))
        q = r * (1 + wob * (1 if i % 2 else -1))
        out.append((q * math.cos(a), q * math.sin(a)))
    return out


def veins(r, n, turn, x=0.0, y=0.0, inner=0.24, w=0.13):
    """Pale lines fanning out over a lily pad."""
    out = []
    for i in range(n):
        a = rad(turn + 360 * (i + 1) / (n + 1))
        c, s = math.cos(a), math.sin(a)
        out += strip([(x + c * r * inner * 0.4, y + s * r * inner * 0.4), (x + c * r * 0.62, y + s * r * 0.62), (x + c * r * 0.9, y + s * r * 0.9)], [w, w * 0.8, w * 0.25])
    return out


def lotus(m, loc, r, rings=((6, 1.0, 0.35, 0), (5, 0.72, 0.75, 30))):
    """Water lily: rings = (petals, reach, rise, turn)."""
    c = Vector(loc)
    for k, (n, reach, rise, t) in enumerate(rings):
        for i in range(n):
            a = rad(t + 360 * i / n)
            d = Vector((math.cos(a), math.sin(a), 0))
            frond(m, c + d * r * 0.12, c + d * r * reach + Vector((0, 0, r * rise)), r * 0.32, PINK if k == 0 else ("#FFC4E2", "#FF7CBC"), sag=-0.1 * r, tex="skin", ts=1.4)
    return turnery(m, [(r * 0.26, 0.05 * r), (r * 0.3, r * 0.3), (0, r * 0.42)], 6, GOLD, place(loc), tex="glow")


def mosscap(m, M, r, z, low, n=8, seed=1, top=0.25):
    """Tuft of moss sitting over a rounded end, with uneven drips."""
    g = random.Random(seed)
    rim = [(x, y, z - low * (1.0 if i % 2 else 0.35) * g.uniform(0.75, 1.15)) for i, (x, y, _) in enumerate(ring(r, 0, n))]
    return loft(m, [rim, ring(r * 0.92, z + top * 0.4, n), [(0, 0, z + top)]], MOSS, M=M, tex="fur", ts=1.5)


def beam(m, a, b, w, h, col, tex="wood", taper=1.0, **kw):
    """Square beam from a to b, w wide and h thick."""
    a, b = Vector(a), Vector(b)
    M = look(a, b - a)
    q = ccw(square(w, h))
    l = (b - a).length
    return loft(m, [[(*p, 0) for p in q], [(p[0] * taper, p[1] * taper, l) for p in q]], col, M=M, top=True, bottom=True, tex=tex, **kw)


UP = ((-1.0, -0.25), (0, 0.65), (1.0, -0.25), (1.0, -0.8), (0, 0.1), (-1.0, -0.8))  # chevron that says "this way"


# ------------------------------------------------------------------ ground, wall, platforms
@S.model(tris=300, res=1024)
def SwampTile(m):
    m.piece("Body")
    h = 16.0
    sq = [(-h, -h), (h, -h), (h, h), (-h, h)]
    mesh(m, [(x, y, 2.0) for x, y in sq], [(0, 1, 2, 3)], GROUND, smooth=True, tex="fur", ts=4.5)
    loft(m, [[(x, y, 1.3) for x, y in sq], [(x, y, 2.0) for x, y in sq]], GROUND, smooth=True, tex="fur", ts=4.5)
    loft(m, [[(x, y, 0.0) for x, y in sq], [(x, y, 1.3) for x, y in sq]], ("#5E4A44", "#42343E"), smooth=True, tex="skin", ts=6)
    # black pools with a muddy bank and small pads
    pools = ((5.6, 5.2, 4.6, 0.7, 3), (-7.4, -6.0, 3.9, 0.75, 8), (-9.6, 9.4, 2.2, 0.85, 5))
    for x, y, r, s, seed in pools:
        p = loop(13 if r > 3 else 9, r, 0.13, seed, x, y, s, 20 * seed)
        flat(m, [offset(ccw(p), 0.55)], 2.012, ("#2F4A40", "#2A4244"), smooth=True, tex="fur", ts=4.5)
        flat(m, [p], 2.025, ("#2B6464", "#215068"), smooth=True, tex="skin", ts=4)
        flat(m, [offset(ccw(p), -r * 0.34)], 2.035, ("#255662", "#1E4660"), smooth=True, tex="skin", ts=4)
    lots = []
    for x, y, r, t in ((4.0, 5.9, 1.15, 200), (7.6, 4.3, 0.85, 60), (-8.6, -6.7, 1.05, 310), (-5.9, -4.9, 0.7, 120)):
        lots.append([(x + a, y + b) for a, b in padline(r, 7, t, 22, 0.1)])
    flat(m, lots, 2.05, ("#64984A", "#478058"), smooth=True, tex="skin", ts=4)
    # tufts of reed grass
    blades = []
    for x, y, t in ((-1.2, 11.5, 0), (12.6, -3.2, 12), (-12.9, 1.6, -8), (1.0, -1.6, 6), (10.4, -11.4, -5), (0.6, -12.2, 10), (13.0, 12.8, -10), (-13.0, -13.2, 4)):
        for a, l in ((-46, 1.1), (-15, 1.75), (14, 1.6), (44, 1.0)):
            d = Vector((math.sin(rad(a + t)), math.cos(rad(a + t))))
            e, o = Vector((d.y, -d.x)) * 0.26, Vector((x + a * 0.012, y))
            blades.append([o - e, o + e, o + d * l])
    flat(m, blades, 2.03, ("#5B8248", "#46704E"), smooth=True, tex="fur", ts=3)


@S.model(tris=500)
def SwampWall(m):
    m.piece("Body")
    bank = [(2.5, 0), (2.4, 0.9), (1.5, 1.7), (-1.5, 1.7), (-2.4, 0.9), (-2.5, 0)]
    k = len(bank)
    mesh(m, [(x, y, z) for x in (-8, 8) for y, z in bank], [(i, i + 1, i + 1 + k, i + k) for i in range(k - 1)] + [tuple(reversed(range(k))), tuple(range(k, 2 * k))], ("#78B03E", "#2C7E52"), tex="fur", ts=1.6)
    # palisade of crooked logs
    for i in range(8):
        x = -7 + 2 * i
        hh, lean = (7.6, 8.7, 6.7, 8.1, 7.2, 8.9, 6.9, 8.2)[i], (0, 1.5, -2, 1, 2, -1, -1.5, 0)[i]
        M = place((x, (0.12, -0.12)[i % 2], 1.2), ((-2, 3)[i % 2], lean, 24 * i))
        turnery(m, [(1.0, 0), (0.98, hh - 2.5), (0, hh - 1.1)], 7, (WOOD, BARK, WOOD, ("#D29C64", "#8A5048"))[i % 4], M, smooth=False, tex="wood", ts=1.3)
        if i in (0, 2, 4, 6):
            mosscap(m, M, 1.07, hh - 2.45, 1.1, n=7, seed=i + 2, top=1.55)
    # rope lashing and a hanging lantern
    for s in (1, -1):
        for z, t in ((2.9, 1.2), (5.0, -1.0)):
            v = [(x, s * y, z + dz + (t * 0.1 if x > 0 else -t * 0.1)) for x in (-7.98, 7.98) for y, dz in ((0.75, -0.3), (1.22, -0.3), (1.22, 0.3), (0.75, 0.3))]
            f = [(j, (j + 1) % 4, (j + 1) % 4 + 4, j + 4) for j in range(4)] + [(3, 2, 1, 0), (4, 5, 6, 7)]
            mesh(m, v, f if s > 0 else [q[::-1] for q in f], PALE, tex="cloth", ts=1.2)
    beam(m, (-1.0, 0.4, 6.5), (-1.0, 2.2, 7.0), 0.4, 0.4, BARK)
    lantern(m, (-1.0, 1.95, 6.75), 0.8)
    toadstool(m, (-4.7, 1.65, 1.3), 0.85, 1.5, RUST, (-8, 0, 0), n=7)
    toadstool(m, (-3.5, 1.75, 1.2), 0.6, 1.0, RUST, (-10, 8, 0), n=7)


@S.model(tris=500)
def SwampCap(m):
    m.piece("Body")
    # roots holding a giant lily pad
    rope(m, [(4.0, 0), (4.0, 1.0), (4.9, 2.3)], 8, (WOOD, BARK), per=2, groove=0.14, turn=0.9, texes=("wood", "wood"), ts=1.3)
    flat(m, [oval(4.75, 4.75, 12)], 2.2, BARK, tex="wood")
    turn = 128
    p = ccw(padline(5.9, 19, turn, 13, 0.3))
    up = lambda d, z: [(*q, z) for q in offset(p, d)]
    loft(m, [up(-1.4, 2.0), up(-0.1, 2.35)], PINK, tex="skin", ts=1.3)
    loft(m, [up(-0.1, 2.35), up(0.05, 2.7), up(-0.22, 3.0)], MOSS, smooth=True, tex="skin")
    loft(m, [up(-0.22, 3.0)], PAD, top=True, smooth=True, tex="skin", ts=1.2)
    flat(m, strip(offset(p, -0.62)[1:], 0.13), 3.012, PADLINE)
    flat(m, veins(5.0, 8, turn, w=0.17), 3.015, PADLINE)
    a = rad(turn + 165)
    lotus(m, (4.55 * math.cos(a), 4.55 * math.sin(a), 2.98), 1.25, rings=((6, 1.0, 0.45, 0), (4, 0.62, 0.8, 20)))


@S.model(tris=250)
def SwampColumn(m):
    LIGHT["height"] = 0.01  # even light from top to bottom: columns stack
    m.piece("Body")
    rope(m, [(4.45, 2.0 * j) for j in range(5)], 6, (WOOD, BARK), per=3, groove=0.15, turn=1.5, texes=("wood", "wood"), ts=1.1)
    loft(m, [[(4.45 * (1 if i % 3 else 0.85) * math.cos(rad(i * 20)), 4.45 * (1 if i % 3 else 0.85) * math.sin(rad(i * 20)), 8.0) for i in range(18)]], WOOD, top=True, tex="wood")
    # shelf fungus climbing round
    for a, z, r in ((105, 5.7, 2.0), (55, 3.4, 1.6), (285, 5.2, 1.9), (190, 2.9, 1.8)):
        M = place((3.75 * math.cos(rad(a)), 3.75 * math.sin(rad(a)), z), (0, 0, a - 90))
        half = lambda q, h: [(q * math.cos(rad(t)), max(-0.3, 0.62 * q * math.sin(rad(t))), h) for t in (-10, 50, 90, 130, 190)]
        loft(m, [half(r * 0.7, -0.45), half(r, -0.05), half(r * 0.82, 0.25)], RUST, top=True, M=M, tex="shell", ts=1.6)


@S.model(tris=800)
def SwampTower(m):
    m.piece("Body")
    n = 27
    root = lambda i: max(0.0, math.cos(2 * math.pi * (i / n * 9))) ** 1.5
    wall = lambda r, k, z: [((r + k * root(i)) * math.cos(2 * math.pi * i / n), (r + k * root(i)) * math.sin(2 * math.pi * i / n), z) for i in range(n)]
    loft(m, [wall(5.2, 1.75, 0), wall(5.35, 0.9, 1.0), wall(5.45, 0.45, 2.6), wall(5.8, 0.35, 5.5)], WOOD, tex="wood", ts=1.2)
    loft(m, [wall(5.8, 0.35, 5.5), wall(5.95, 0.4, 5.75), wall(5.6, 0.35, 6.0)], MOSS, smooth=True, tex="fur", ts=1.6)
    loft(m, [wall(5.6, 0.35, 6.0)], PALE, top=True, smooth=True, tex="skin", ts=1.2)
    for r, w in ((4.75, 0.14), (3.6, 0.12), (2.4, 0.11), (1.2, 0.1)):
        flat(m, strip([(q[0], q[1]) for q in loop(16 if r > 3 else 10, r, 0.03, int(r * 10))], w, closed=True), 6.012, PLANK, tex="skin")
    flat(m, strip([(0.3, 0.2), (1.5, 1.3), (2.3, 3.0), (3.3, 4.4)], [0.04, 0.12, 0.16, 0.34]), 6.02, WOOD)
    # the witch left her hat
    M = place((-3.35, -3.6, 6.0), (6, -6, 20))
    k = 12
    turnery(m, [(2.1, 0.0), (2.2, 0.16), (1.35, 0.42)], k, PURPLE, M, tex="cloth")
    turnery(m, [(1.35, 0.4), (1.2, 0.95)], k, GOLD, M, tex="cloth")
    tip = [ring(1.2, 0.95, 8), [(x + 0.12, y, z) for x, y, z in ring(0.8, 1.9, 8)], [(x + 0.45, y - 0.1, z + 0.12 * x) for x, y, z in ring(0.42, 2.9, 8)], [(1.15, -0.2, 3.35)]]
    loft(m, tip, PURPLE, M=M, smooth=True, tex="cloth")
    # toadstools and a lantern stuck in the rim
    toadstool(m, (4.7, -2.7, 5.9), 1.1, 1.9, RUST, (6, 6, 0))
    toadstool(m, (4.0, -3.9, 5.9), 0.75, 1.2, RUST, (8, 4, 0))
    beam(m, (-4.6, 3.1, 5.8), (-4.9, 3.5, 8.5), 0.36, 0.36, BARK, taper=0.8)
    beam(m, (-4.95, 3.4, 8.3), (-4.0, 3.9, 8.7), 0.28, 0.28, BARK)
    lantern(m, (-4.15, 3.85, 8.6), 0.66)


@S.model(tris=500)
def SwampBouncer(m):
    m.piece("Body")
    n = 16
    turnery(m, [(2.5, 0), (3.35, 0.5), (3.65, 1.2), (3.4, 1.7), (3.92, 1.85), (3.92, 2.1), (3.45, 2.2), (3.35, 1.4)], n, IRON, tex="metal", smooth=False)
    turnery(m, [(3.4, 1.45), (0, 1.45)], n, BREW, tex="glow")
    for a in (45, 135, 225, 315):
        d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0))
        pearls(m, [(look(d * 3.55 + Vector((0, 0, 1.1)), d), GOLD)], 0.42, n=5, tex="metal")
    m.piece("Extra", joint=(0, 0, 1.0))
    k = 16
    turnery(m, [(2.9, 1.0), (3.22, 1.8), (3.15, 2.35), (2.8, 2.78), (2.3, 3.0)], k, BREW, tex="goo")
    turnery(m, [(2.3, 3.0)], k, PALE, top=True, tex="skin")
    flat(m, [turned([(x * 1.35, y * 1.35 + d) for x, y in UP]) for d in (0.75, -0.55)], 3.02, PURPLE, tex="cloth")
    for a, r in ((20, 0.42), (75, 0.28), (150, 0.36), (215, 0.3), (290, 0.4)):
        d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0))
        pearls(m, [(look(d * 2.95 + Vector((0, 0, 2.55)), d + Vector((0, 0, 0.8))), ("#E4FF8C", "#9CF04A"))], r, n=5, tex="glow")


@S.model(tris=400)
def SwampMover(m):
    m.piece("Body")
    for y in (-2.55, 0, 2.55):
        M = look((-5.6, y, 0.72), (1, 0, 0))
        loft(m, [ring(0.72, 0, 8, 22.5), ring(0.72, 11.2, 8, 22.5)], BARK, top=True, bottom=True, M=M, tex="wood", ts=1.3)
    for i in range(5):
        y, x0, x1 = -3.12 + 1.56 * i, (-5.95, -5.7, -6.0, -5.75, -5.9)[i], (5.75, 5.95, 5.7, 6.0, 5.8)[i]
        q = ccw([(x0, y - 0.72), (x1, y - 0.72), (x1, y + 0.72), (x0, y + 0.72)])
        up = lambda d, z: [(*p, z) for p in offset(q, d)]
        loft(m, [up(0, 1.2), up(0, 1.86), up(-0.13, 2.0)], (PLANK, ("#DFAE70", "#B0744A"))[i % 2], top=True, bottom=True, tex="wood", ts=1.2)
    for x in (-4.55, 4.55):
        v = [(x + dx, y, z) for y, z in ((-3.98, 1.1), (-3.98, 1.98), (-3.8, 2.06), (3.8, 2.06), (3.98, 1.98), (3.98, 1.1)) for dx in (-0.28, 0.28)]
        mesh(m, v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(5)], PALE, tex="cloth", ts=1.4)
    for s in (-1, 1):
        marks = [[(s * (kk + dx), y) for dx, y in ((0, -2.1), (0.85, -2.1), (2.05, 0), (0.85, 2.1), (0, 2.1), (1.2, 0))] for kk in (0.35, 1.95)]
        flat(m, marks, 2.02, PURPLE, tex="cloth")
    for i in (0, 4):
        y = -3.12 + 1.56 * i
        pearls(m, [(place((x, y, 1.88)), IRON) for x in (-5.35, 5.3)], 0.2, n=4, tex="metal")


@S.model(tris=350)
def SwampCrumble(m):
    m.piece("Body")
    # rotten boards over a pit of brew
    o = ccw(square(6.9, 6.9, 0.8))
    loft(m, [[(*p, 0) for p in offset(o, -0.3)], [(*p, 1.0) for p in o], [(*p, 1.0) for p in offset(o, -0.35)]], BARK, tex="wood")
    flat(m, [offset(o, -0.3)], 0.98, BREW, tex="glow")
    cut = ((0.9, 0.35, 1.3), (-0.2, 0.7, 0.1), (0.8, -0.5, 0.3), (-1.0, -0.2, -1.2), (0.2, 0.9, 0.0))
    for i in range(5):
        x0, x1 = -4.0 + 1.6 * i + 0.09, -4.0 + 1.6 * i + 1.51
        ya, yb = (-3.7, -4.0, -3.85, -3.95, -3.6)[i], (3.95, 3.6, 4.0, 3.75, 3.95)[i]
        c, xm = cut[i], (x0 + x1) / 2 + (0.2, -0.2)[i % 2]
        gap = (0.28, 0.5, 0.42, 0.36, 0.3)[i]
        near = ccw([(x0, ya), (x1, ya), (x1, c[0] - gap), (xm, c[1] - gap), (x0, c[2] - gap)])
        far = ccw([(x0, yb), (x1, yb), (x1, c[0] + gap * 0.4), (xm, c[1] + gap * 0.4), (x0, c[2] + gap * 0.4)])
        for j, p in enumerate((near, far)):
            cy = sum(q[1] for q in p) / len(p)
            tilt = {(1, 1): (-6, 0, 0), (3, 0): (7, 3, 0)}.get((i, j))
            M = place((xm, cy, -0.22), tilt) @ place((-xm, -cy, 0)) if tilt else None
            up = lambda d, z: [(*q, z) for q in offset(p, d)]
            loft(m, [up(0, 1.3), up(0, 1.88), up(-0.11, 2.0)], (PLANK, WOOD, ("#D9A468", "#9C6048"))[(i + j) % 3], top=True, bottom=True, M=M, tex="wood", ts=1.3)
    lines = strip([(-3.1, 3.6), (-3.3, 2.6), (-3.0, 1.9)], [0.12, 0.08, 0.02]) + strip([(0.2, -3.6), (-0.1, -2.7), (0.15, -1.9)], [0.12, 0.08, 0.02]) + strip([(3.3, 3.6), (3.0, 2.7), (3.3, 1.8)], [0.12, 0.08, 0.02])
    flat(m, lines, 2.012, ("#5C3A48", "#4A2C40"))
    for x, y, r, s in ((-3.15, -2.9, 0.75, 3), (3.1, -2.7, 0.62, 5)):
        p = ccw(loop(7, r, 0.2, s, x, y))
        loft(m, [[(*q, 1.95) for q in p], [(*q, 2.09) for q in offset(p, -0.16)]], MOSS, top=True, tex="fur", ts=2)


@S.model(tris=800)
def SwampCannon(m):
    m.piece("Body")
    for i in range(3):
        x = -1.62 + 1.62 * i
        q = ccw(square(1.52, (7.2, 6.8, 7.3)[i], x=x))
        loft(m, [[(*p, 0.1) for p in q], [(*p, 0.65) for p in q], [(*p, 0.78) for p in offset(q, -0.12)]], (PLANK, WOOD, PLANK)[i], top=True, tex="wood", ts=1.2)
    for y in (-2.7, 2.7):
        beam(m, (-2.55, y, 0.85), (2.55, y, 0.85), 0.5, 0.36, BARK)
    for s in (-1, 1):
        side = [(-2.6, 0.7), (2.2, 0.7), (0.95, 3.5), (0.3, 4.0), (-0.6, 4.0), (-1.2, 3.4)]
        verts, k = [(s * x, y, z) for x in (2.05, 2.55) for y, z in side], len(side)
        faces = [tuple(range(k, 2 * k)), tuple(reversed(range(k)))] + [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)]
        mesh(m, verts, [f if s > 0 else tuple(reversed(f)) for f in faces], WOOD, tex="wood", ts=1.1)
        # wheels are slices of a log
        W = look((s * 3.35, -0.2, 1.85), (s, 0, 0))
        turnery(m, [(1.85, -0.75), (1.85, -0.05), (1.62, 0.0)], 13, BARK, W, bottom=True, smooth=False, tex="wood", ts=1.5)
        turnery(m, [(1.62, 0.0)], 13, PALE, W, top=True, tex="skin")
        for r in (1.2, 0.72):
            flat(m, strip(oval(r, r, 10), 0.08, closed=True), 0.02, WOOD, W)
        pearls(m, [(look((s * 2.55, -0.15, 3.35), (s, 0, 0)), GOLD)], 0.48, n=6, tex="metal")
    piv = (0, -0.15, 3.3)
    m.piece("Head", joint=piv)
    # hollow log
    M, n = place(piv, (-42, 0, 0)), 14
    bark = lambda r, z: [(x * (1 if i % 2 else 0.93), y * (1 if i % 2 else 0.93), z) for i, (x, y, _) in enumerate(ring(r, z, n))]
    loft(m, [ring(1.3, -2.75, n), bark(1.75, -2.4), bark(1.98, 0), bark(2.1, 3.4)], BARK, bottom=True, M=M, tex="wood", ts=1.3)
    for z in (-1.5, 1.7):
        turnery(m, [(1.88, z), (2.12, z + 0.08), (2.14, z + 0.52), (1.95, z + 0.6)], n, IRON, M, smooth=False, tex="metal")
    turnery(m, [(2.05, 3.25), (2.4, 3.45), (2.42, 4.0), (2.2, 4.2), (1.72, 4.15)], n, PLANK, M, smooth=False, tex="wood", ts=1.5)
    turnery(m, [(1.72, 4.15), (1.58, 2.1)], n, ("#7A4A54", "#46304E"), M, tex="wood")
    turnery(m, [(1.6, 2.1), (0, 2.35)], n, BREW, M, tex="goo")
    flat(m, [[(x * 0.85, y * 0.85 + d) for x, y in UP] for d in (0.45, -0.4)], 2.42, PURPLE, M @ place((0, 0, 0), (0, 0, 180)))
    # a twig still grows on it, brew drips over the lip
    a, b = M @ Vector((-1.5, -1.2, 1.0)), M @ Vector((-2.3, -2.1, 1.7))
    m.tube([a, b], [0.3, 0.2], BARK[0], c2=BARK[1], sides=5, curve=False, tex="wood")
    for t in ((-2.5, -2.4, 3.0), (-3.4, -2.3, 1.5)):
        frond(m, b, M @ Vector(t), 0.5, MOSS, sag=0.2, ts=1.6)


# ------------------------------------------------------------------ decorations
@S.model(tris=500)
def SwampPropHut(m):
    m.piece("Body")
    p = ccw(loop(11, 3.3, 0.12, 6))
    loft(m, [[(*q, 0) for q in p], [(*q, 0.45) for q in offset(p, -0.5)], ring(1.6, 0.75, 11)], MOSS, top=True, tex="fur", ts=1.5)
    for x, y, a, b in ((-1.5, 1.3, -0.5, 0.4), (1.5, 1.3, 0.55, 0.3), (-1.5, -1.3, -0.4, -0.4), (1.5, -1.3, 0.5, -0.4)):
        beam(m, (x + a, y + b, 0.2), (x, y, 3.3), 0.55, 0.55, BARK, taper=0.9)
    q = ccw(square(5.0, 4.8, 0.4))
    loft(m, [[(*k, 3.1) for k in q], [(*k, 3.55) for k in q]], PLANK, top=True, bottom=True, tex="wood", ts=1.3)
    # crooked house: the walls lean out, the roof bends over
    w0, w1 = ccw(square(3.3, 3.1, y=-0.25)), ccw(square(3.8, 3.5, x=0.12, y=-0.25))
    loft(m, [[(*k, 3.5) for k in w0], [(*k, 6.18) for k in w1]], WOOD, tex="wood", ts=1.2)
    F = look((0.05, 1.32, 3.55), (0, 1, -0.1))
    flat(m, [[(-1.45, 0), (-0.25, 0), (-0.25, 1.6), (-0.85, 2.1), (-1.45, 1.6)]], 0.08, PURPLE, F, tex="wood")
    flat(m, [square(1.15, 1.25, 0.2, x=0.95, y=1.45)], 0.08, PALE, F, tex="wood")
    flat(m, [square(0.85, 0.95, 0.15, x=0.95, y=1.45)], 0.12, GOLD, F, tex="glow")
    flat(m, [square(0.12, 0.95, x=0.95, y=1.45), square(0.85, 0.12, x=0.95, y=1.45)], 0.16, BARK, F)
    pearls(m, [(F @ place((-0.5, 0.95, 0.08)), GOLD)], 0.13, n=4)
    n = 8
    lay = lambda r, z, dx, dy, t=0.0: [(x + dx, y * 0.95 + dy, z + t * x) for x, y, _ in ring(r, 0, n, 22.5)]
    loft(m, [lay(2.4, 6.35, 0.15, -0.25), lay(3.15, 6.0, 0.15, -0.25), lay(1.75, 7.7, 0.1, -0.25), lay(0.95, 9.3, -0.15, -0.25, 0.1), lay(0.45, 10.6, -0.75, -0.2, 0.3), [(-1.9, -0.1, 11.1)]], PURPLE, smooth=False, tex="scales", ts=1.5)
    loft(m, [lay(1.88, 7.45, 0.1, -0.25), lay(1.74, 7.92, 0.08, -0.25), lay(1.45, 7.95, 0.08, -0.25)], GOLD, tex="cloth")
    beam(m, (1.5, -0.9, 6.9), (1.75, -0.9, 9.0), 0.75, 0.75, IRON, tex="brick", ts=2)
    beam(m, (2.0, 1.5, 6.4), (2.75, 2.35, 6.35), 0.22, 0.22, BARK)
    lantern(m, (2.6, 2.2, 6.3), 0.62)
    # ladder up to the door
    for x in (-1.55, -0.45):
        beam(m, (x, 3.75, 0.1), (x, 2.45, 3.6), 0.2, 0.2, WOOD)
    for i in range(4):
        z = 0.8 + 0.75 * i
        y = 3.75 - 1.3 * (z - 0.1) / 3.5
        beam(m, (-1.6, y, z), (-0.4, y, z), 0.2, 0.2, PLANK)


@S.model(tris=500)
def SwampPropCauldron(m):
    m.piece("Body")
    n = 13
    for a in (20, 80, 140, 200, 260, 320):
        d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0))
        beam(m, d * 0.8 + Vector((0, 0, 0.75)), d * 2.9 + Vector((0, 0, 0.3)), 0.62, 0.62, (WOOD, BARK)[(a // 60) % 2])
    for a in (50, 110, 170, 290, 350):
        d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0)) * 1.95
        turnery(m, [(0.48, 0.2), (0.42, 0.8), (0, 1.75)], 5, (GOLD, RUST)[(a // 60) % 2], place(d), tex="glow")
    turnery(m, [(1.3, 0.9), (2.35, 1.6), (2.65, 2.7), (2.3, 3.75), (2.75, 3.95), (2.75, 4.25), (2.25, 4.3), (2.2, 4.0)], n, IRON, tex="metal", smooth=False)
    turnery(m, [(2.25, 4.08), (0, 4.2)], n, BREW, tex="goo", ts=1.4)
    for x, y, r in ((0.75, 0.7, 0.62), (-0.7, 0.95, 0.45), (-0.2, -0.3, 0.75), (1.0, -0.75, 0.4)):
        pearls(m, [(place((x, y, 4.05)), ("#E4FF8C", "#8CF04A"))], r, n=6, tex="glow")
    # brew boiling over the front
    rows, k = [], []
    for i, (a, l) in enumerate(((62, 0.2), (72, 1.0), (84, 0.6), (96, 1.7), (108, 0.7), (120, 1.2), (130, 0.2))):
        d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0))
        rows += [d * 2.0 + Vector((0, 0, 4.18)), d * 2.35 + Vector((0, 0, 4.48)), d * 2.98 + Vector((0, 0, 4.32)), d * 3.02 + Vector((0, 0, 3.8 - l)), d * 2.6 + Vector((0, 0, 3.8 - l))]
    mesh(m, rows, [(5 * i + j + 5, 5 * i + j, 5 * i + j + 1, 5 * i + j + 6) for i in range(6) for j in range(4)] + [(0, 4, 3, 2, 1), (30, 31, 32, 33, 34)], BREW, smooth=True, tex="goo", ts=1.4)
    beam(m, (-0.9, -0.5, 3.9), (-2.3, -1.5, 6.6), 0.34, 0.34, PLANK)
    for s in (-1, 1):
        pearls(m, [(look((s * 2.6, 0, 2.9), (s, 0, 0)), GOLD)], 0.42, n=6, tex="metal")


@S.model(tris=500)
def SwampPropLanterns(m):
    m.piece("Body")
    p = ccw(loop(10, 2.5, 0.12, 2))
    loft(m, [[(*q, 0) for q in p], [(*q, 0.4) for q in offset(p, -0.45)], ring(1.1, 0.75, 10)], MOSS, top=True, tex="fur", ts=1.5)
    kw = dict(c2=WOOD[1], tex="wood", curve=False, ts=1.3)
    m.tube([(0, 0, 0.3), (0.3, 0, 2.2), (-0.25, 0, 4.4), (0.15, 0, 6.3), (-0.45, 0.05, 8.2)], [0.85, 0.55, 0.48, 0.4, 0.2], WOOD[0], sides=6, **kw)
    m.tube([(0.05, 0, 5.9), (1.3, 0.2, 7.0), (2.4, 0.4, 6.9)], [0.36, 0.28, 0.2], WOOD[0], sides=5, **kw)
    m.tube([(-0.15, 0, 4.4), (-1.3, 0.3, 5.3), (-2.2, 0.5, 5.2)], [0.34, 0.27, 0.2], WOOD[0], sides=5, **kw)
    for x, y, z, r in ((2.25, 0.4, 6.3, 0.95), (-2.05, 0.5, 4.7, 0.82)):
        m.tube([(x, y, z + 0.6), (x, y, z - 0.1)], 0.1, IRON[0], sides=4, curve=False, tex="metal")
        lantern(m, (x, y, z), r)
    # cattails and toadstools at the foot
    for x, y, h, l in ((-1.35, -0.75, 4.2, -5), (1.35, -0.8, 3.7, 8)):
        M = place((x, y, 0.3), (0, l, 0))
        m.tube([M @ Vector((0, 0, 0)), M @ Vector((0, 0, h))], [0.12, 0.09], MOSS[0], c2=MOSS[1], sides=4, curve=False)
        turnery(m, [(0.14, h - 1.3), (0.3, h - 1.15), (0.3, h - 0.25), (0, h)], 6, ("#A8603C", "#6A3040"), M, tex="fur", ts=2)
    toadstool(m, (1.35, 1.0, 0.35), 0.85, 1.4, RUST, (-8, 8, 0))
    toadstool(m, (0.35, 1.65, 0.3), 0.6, 0.95, RUST, (-10, 0, 0), n=7)


@S.model(tris=500)
def SwampPropLotus(m):
    m.piece("Body")
    p = ccw(loop(13, 3.8, 0.08, 7, sq=0.85))
    loft(m, [[(*q, 0) for q in offset(p, 0.25)], [(*q, 0.3) for q in p], [(*q, 0.3) for q in offset(p, -0.35)]], ("#6A8C4C", "#3C6A50"), tex="fur", ts=1.6)
    flat(m, [offset(p, -0.3)], 0.26, ("#3AA6A0", "#236E94"), tex="goo", ts=1.3)
    for x, y, r, t, z in ((-0.5, -0.4, 2.45, 215, 0.55), (2.25, 1.0, 1.35, 330, 0.42), (-1.9, 1.95, 1.15, 80, 0.42)):
        q = ccw([(x + a, y + b) for a, b in padline(r, 11 if r > 2 else 8, t, 16, 0.25)])
        up = lambda d, h: [(*k, h) for k in offset(q, d)]
        loft(m, [up(-0.15, z - 0.25), up(0, z - 0.05), up(-0.12, z + 0.08)], PAD, top=True, tex="skin")
        flat(m, veins(r, 6 if r > 2 else 4, t, x, y, w=0.05 * r), z + 0.1, PADLINE)
    lotus(m, (-0.35, -0.3, 0.6), 1.95, rings=((7, 1.0, 0.3, 0), (6, 0.72, 0.72, 20), (3, 0.4, 0.95, 45)))
    # bud
    m.tube([(2.5, -0.9, 0.2), (2.35, -1.0, 1.6)], [0.15, 0.12], MOSS[0], c2=MOSS[1], sides=5, curve=False)
    turnery(m, [(0.15, 0), (0.55, 0.45), (0.42, 1.0), (0, 1.6)], 6, PINK, place((2.35, -1.0, 1.5), (4, 6, 0)), smooth=False, tex="skin")


@S.model(tris=500)
def SwampPropPotions(m):
    m.piece("Body")
    n = 11
    p = [ring(3.3, 0, n), ring(3.1, 1.05, n)]
    loft(m, p, BARK, tex="wood", ts=1.3)
    loft(m, [ring(3.1, 1.05, n), ring(2.85, 1.2, n)], PALE, top=True, tex="skin", ts=1.2)
    flat(m, strip(oval(2.2, 2.2, 12), 0.1, closed=True) + strip(oval(1.3, 1.3, 10), 0.09, closed=True), 1.215, WOOD)

    def bottle(loc, rot, prof, col, neck, cork, k=9):
        """prof = body (radius, z); neck = (radius, z0, z1)."""
        M = place(loc, rot)
        turnery(m, prof, k, col, M, tex="goo", ts=1.2)
        r, z0, z1 = neck
        turnery(m, [(r, z0), (r, z1 - 0.2), (r * 1.4, z1 - 0.15), (r * 1.4, z1 + 0.08), (r * 0.9, z1 + 0.1)], 7, ("#D8F4F0", "#8CCCE4"), M, tex="skin")
        turnery(m, [(r * 0.9, z1), (r * 1.0, z1 + cork)], 6, PLANK, M, top=True, tex="skin")
        return M

    A = bottle((-0.7, -0.3, 1.15), (0, 0, 0), [(0.9, 0), (1.55, 0.6), (1.65, 1.3), (1.2, 2.1), (0.5, 2.55)], BREW, (0.5, 2.5, 3.5), 0.5, k=10)
    B = bottle((1.6, 0.0, 1.15), (0, 6, 15), [(0.8, 0), (0.85, 0.15), (0.85, 1.9), (0.35, 2.35)], PURPLE, (0.35, 2.3, 2.9), 0.4, k=8)
    bottle((0.75, 1.65, 1.15), (-4, -5, 0), [(0.45, 0), (0.75, 0.35), (0.7, 0.8), (0.28, 1.2)], RUST, (0.28, 1.15, 1.55), 0.32, k=8)
    # labels
    T = A @ look((0.1, 1.55, 1.35), (0.05, 1, 0.12))
    loft(m, [[(*q, -0.2) for q in oval(0.72, 0.52, 8)], [(*q, 0.13) for q in oval(0.68, 0.48, 8)]], PALE, top=True, M=T, tex="skin")
    flat(m, [star(0.36, 5, 0.46)], 0.15, PURPLE, T)
    toadstool(m, (-2.35, 1.6, 1.1), 0.7, 1.15, RUST, (-8, -8, 0), n=7)
    glint(m, A @ look((-0.75, 0.95, 1.95), (-0.5, 0.65, 0.6), 30), 0.26, 0.14, up=0.16)


S.run()
