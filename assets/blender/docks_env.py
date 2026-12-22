"""Frostbite Docks world kit: cracked teal ice, piers on frozen pillars, containers, buoys and a ship cannon.

Ground stays mid teal and quiet; everything players stand on is warm wood, bright paint or snow white.
"""

import math
import os
import random
import sys

import bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import INK, shade

S = kit.Set("docks_env")

SNOW, SNOW2 = "#EEF7FF", "#BBD8F4"
ICE, ICE2 = "#8ADCEC", "#2B7FC4"
WOODS = ("#C98A4C", "#B67440", "#D59C5E", "#A9663A", "#C27E46")
WOOD2 = "#6B2F1C"
RUST, RUST2 = "#E06A2A", "#9A2E1E"
NAVY, NAVY2 = "#35589E", "#1E2C66"
RED, RED2 = "#DB3A34", "#8C1638"
YEL, YEL2 = "#F7C330", "#DE7A1C"
ROPE, ROPE2 = "#E2BE78", "#97602E"
STEEL, STEEL2 = "#93A7BE", "#4B5F8C"
LAMP = "#FFEC94"

# The kit darkens everything towards the floor. Models that stack (Column) must not show that ramp at every joint,
# so a model may tell the painter to treat it as shorter than it is.
LIGHT = {"h": None}


class FlatPainter(kit.Painter):
    def __init__(self, radius, height):
        super().__init__(radius, LIGHT["h"] or height)
        LIGHT["h"] = None


kit.Painter = FlatPainter

# The kit judges a face by its corners and centre only, which deletes long rails whose ends sit in a post. This version
# looks at more points. Shapes must also be closed for that test, though nobody ever sees some of their ends: those
# faces carry drop = 1 and go away afterwards, so they cost nothing.
def _cull(ob, trees, height):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    lay = bm.faces.layers.int.get("drop")
    buried = {v: any(kit._inside(t, v.co) for t in trees) for v in bm.verts}
    dead = []
    for f in bm.faces:
        c = f.calc_center_median()
        mids = [(e.verts[0].co + e.verts[1].co) / 2 for e in f.edges]
        spots = [c, *mids, *((p + c) / 2 for p in mids), *((v.co + c) / 2 for v in f.verts)]
        sole = f.normal.z < -0.96 and max(v.co.z for v in f.verts) < height * 0.03
        if (lay and f[lay]) or sole or (all(buried[v] for v in f.verts) and all(any(kit._inside(t, p) for t in trees) for p in spots)):
            dead.append(f)
    if len(dead) < len(bm.faces):
        bmesh.ops.delete(bm, geom=dead, context="FACES")
    if lay:
        bm.faces.layers.int.remove(lay)
    bm.to_mesh(me)
    bm.free()


kit._cull = _cull

# Open sheets (a boat's hull, seen from both sides) would make everything above them count as buried.
_kit_tree = kit._tree
kit._tree = lambda ob: kit.BVHTree.FromPolygons([(0, 0, 0)], []) if ob.data.get("open") else _kit_tree(ob)


# ------------------------------------------------------------------ helpers
def rad(a):
    return math.radians(a)


def mesh(m, vs, fs, color, loc=(0, 0, 0), rot=(0, 0, 0), up=False, edge=True, hidden=(), **kw):
    """Raw mesh. up = make it face the sky (for flat decals), edge=False = no painted edge highlight."""
    kw.setdefault("smooth", False)
    bm = bmesh.new()
    vv = [bm.verts.new(v) for v in vs]
    lay = bm.faces.layers.int.new("drop")
    for k, f in enumerate(fs):
        f = list(dict.fromkeys(f))
        if len(f) >= 3:
            bm.faces.new([vv[i] for i in f])[lay] = int(k in hidden)
    m._add(bm, loc, rot, color, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    if up and sum(p.normal.z * p.area for p in me.polygons) < 0:
        me.flip_normals()
    if not edge:
        me.polygons[0].use_smooth = True
    return m


def loft(m, rings, color, caps=(True, True), closed=True, **kw):
    """Skin over rings of points (all the same length, or one point = a tip)."""
    vs, start, fs = [], [], []
    for r in rings:
        start.append(len(vs))
        vs += [tuple(p) for p in r]
    n = max(len(r) for r in rings)
    for k in range(len(rings) - 1):
        a, b, na, nb = start[k], start[k + 1], len(rings[k]), len(rings[k + 1])
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            fs.append([a + i % na, a + j % na, b + j % nb, b + i % nb])
    hidden = []
    for end, show in ((0, caps[0]), (-1, caps[1])):
        if len(rings[end]) > 2:
            if not show:
                hidden.append(len(fs))
            f = [start[end] + i for i in range(len(rings[end]))]
            fs.append(f[::-1] if end == 0 else f)
    return mesh(m, vs, fs, color, hidden=hidden, **kw)


def sheet(m, rows, color, ref, inward=False, **kw):
    """Open strip of quads between rows of points. Its faces look away from the point ref (or towards it)."""
    loc, rot = Vector(kw.get("loc", (0, 0, 0))), kit.Euler([rad(a) for a in kw.get("rot", (0, 0, 0))]).to_matrix()
    n = len(rows[0])
    vs = [tuple(p) for r in rows for p in r]
    fs = [[k * n + i, k * n + i + 1, (k + 1) * n + i + 1, (k + 1) * n + i] for k in range(len(rows) - 1) for i in range(n - 1)]
    mesh(m, vs, fs, color, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    o = loc + rot @ Vector(ref)
    if (sum(f.normal.dot(f.center - o) * f.area for f in me.polygons) < 0) != inward:
        me.flip_normals()
    me["open"] = 1
    return m


def inset(poly, d):
    """Move every side of a counter-clockwise outline inwards by d (one number, or one per side)."""
    n = len(poly)
    d = d if hasattr(d, "__len__") else [d] * n
    lines = []
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        l = math.hypot(x1 - x0, y1 - y0) or 1e-6
        nx, ny = -(y1 - y0) / l, (x1 - x0) / l
        lines.append((nx, ny, nx * x0 + ny * y0 + d[i]))
    out = []
    for i in range(n):
        a, b = lines[i - 1], lines[i]
        det = a[0] * b[1] - a[1] * b[0]
        if abs(det) < 0.05:
            out.append((poly[i][0] + b[0] * d[i], poly[i][1] + b[1] * d[i]))
        else:
            out.append(((a[2] * b[1] - a[1] * b[2]) / det, (a[0] * b[2] - a[2] * b[0]) / det))
    return out


def at(poly, z):
    return [(x, y, z) for x, y in poly]


def ngon(n, r, spin=0.0, cx=0.0, cy=0.0, ry=None):
    return [(cx + r * math.cos(2 * math.pi * i / n + rad(spin)), cy + (ry or r) * math.sin(2 * math.pi * i / n + rad(spin))) for i in range(n)]


def blob(cx, cy, rx, ry, n=8, seed=1, jit=0.22, spin=0.0):
    r = random.Random(seed)
    out = []
    for i in range(n):
        a = 2 * math.pi * (i + r.uniform(-0.2, 0.2)) / n
        k = 1 + r.uniform(-jit, jit)
        x, y = rx * k * math.cos(a), ry * k * math.sin(a)
        c, s = math.cos(rad(spin)), math.sin(rad(spin))
        out.append((cx + x * c - y * s, cy + x * s + y * c))
    return out


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def prism(m, poly, z0, z1, color, ch=0.0, foot=0.0, bottom=True, **kw):
    """Upright slab with this outline. ch = chamfer around the top, foot = how far the bottom is pulled in."""
    rings = [at(inset(poly, foot) if foot else poly, z0)]
    if ch:
        rings += [at(poly, z1 - ch), at(inset(poly, ch), z1)]
    else:
        rings += [at(poly, z1)]
    return loft(m, rings, color, caps=(bottom, True), **kw)


def block(m, c, s, color, ch=0.09, rot=(0, 0, 0), **kw):
    """Box with only its top edges chamfered (20 triangles). ch=0 = plain box (12)."""
    x, y, z = s[0] / 2, s[1] / 2, s[2] / 2
    return prism(m, rect(-x, x, -y, y), -z, z, color, ch=ch, loc=c, rot=rot, **kw)


def snow(m, poly, z, h, droop=0.0, seed=0, color=SNOW, c2=SNOW2, flat=0.42, **kw):
    """Soft snow pillow lying on height z. droop = how far its lip hangs over the edge."""
    r = random.Random(seed)
    cx, cy = sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)

    def pull(k):
        return [(x + (cx - x) * k, y + (cy - y) * k) for x, y in poly]

    low = [(x, y, z - (droop * r.uniform(0.25, 1.0) if droop else 0.0)) for x, y in pull(0.0)]
    kw.setdefault("tex", "skin")
    kw.setdefault("ts", 1.3)
    kw.setdefault("smooth", True)
    return loft(m, [low, at(pull(0.05), z + h * 0.55), at(pull(flat), z + h)], color, caps=(False, True), c2=c2, **kw)


def icicle(m, x, y, z, r, h, color="#C4F1FA", sides=4, **kw):
    kw.setdefault("tex", "crystal")
    kw.setdefault("c2", "#5DB4E4")
    ring = [(x + r * math.cos(2 * math.pi * i / sides + 0.4), y + r * math.sin(2 * math.pi * i / sides + 0.4), z) for i in range(sides)]
    return loft(m, [ring, [(x, y, z - h)]], color, caps=(False, False), **kw)


def icicles(m, a, b, z, n, r=0.2, h=0.9, seed=3, **kw):
    q = random.Random(seed)
    for i in range(n):
        t = (i + 0.5 + q.uniform(-0.3, 0.3)) / n
        icicle(m, a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, z, r * q.uniform(0.75, 1.2), h * q.uniform(0.5, 1.2), **kw)


def decal(m, poly, z, color, loc=(0, 0, 0), **kw):
    """Flat paint on a deck."""
    return mesh(m, at(poly, z), [list(range(len(poly)))], color, loc=loc, up=True, **kw)


def crack(m, pts, w, z, color, **kw):
    """Thin dark sliver along pts, pointed at the far end."""
    L, R = [], []
    for i, p in enumerate(pts[:-1]):
        q = pts[i + 1]
        l = math.hypot(q[0] - p[0], q[1] - p[1])
        nx, ny, k = -(q[1] - p[1]) / l, (q[0] - p[0]) / l, w / 2 * (1 - i / (len(pts) - 1))
        L.append((p[0] + nx * k, p[1] + ny * k))
        R.append((p[0] - nx * k, p[1] - ny * k))
    return decal(m, R + [pts[-1]] + L[::-1], z, color, **kw)


def star(n, r0, r1, spin=90.0, cx=0.0, cy=0.0):
    return [(cx + (r0 if i % 2 == 0 else r1) * math.cos(math.pi * i / n + rad(spin)), cy + (r0 if i % 2 == 0 else r1) * math.sin(math.pi * i / n + rad(spin))) for i in range(2 * n)]


def chevron(x, y, w, h, t, d=1):
    """Arrow head pointing along d * X."""
    p = [(x + d * h / 2, y), (x - d * h / 2, y + w / 2), (x - d * (h / 2 + t), y + w / 2), (x + d * (h / 2 - t), y), (x - d * (h / 2 + t), y - w / 2), (x - d * h / 2, y - w / 2)]
    return p if d < 0 else p


def container(m, x0, x1, y0, y1, z0, z1, color, c2, n=8, depth=0.22, back=0, sides=0, trim=None, rail=0.42, post=0.5, ts=1.0):
    """Shipping container: corrugated walls between chunky rails and corner posts. n / back / sides = ribs per face."""
    trim = trim or shade(color, 0.86)

    def zig(a, b, k, out):
        """Points from a to b with k outward ribs."""
        pts = [a]
        for i in range(k):
            for t, o in ((0.12, 0), (0.28, 1), (0.72, 1), (0.88, 0)):
                f = (i + t) / k
                pts.append((a[0] + (b[0] - a[0]) * f + out[0] * depth * o, a[1] + (b[1] - a[1]) * f + out[1] * depth * o))
        return pts

    g = depth + 0.06
    X0, X1, Y0, Y1 = x0 + g, x1 - g, y0 + g, y1 - g
    wall = zig((X0, Y0), (X1, Y0), back, (0, -1)) + zig((X1, Y0), (X1, Y1), sides, (1, 0)) + zig((X1, Y1), (X0, Y1), n, (0, 1)) + zig((X0, Y1), (X0, Y0), sides, (-1, 0))
    loft(m, [at(wall, z0 + rail * 0.5), at(wall, z1 - rail * 0.5)], color, caps=(False, False), tex="metal", c2=c2, ts=ts)
    foot = rect(x0 + 0.05, x1 - 0.05, y0 + 0.05, y1 - 0.05)  # its top is a ledge around the walls, open in the middle
    loft(m, [at(foot, z0), at(foot, z0 + rail), at(inset(foot, g + 0.1), z0 + rail)], trim, caps=(False, False), tex="metal", c2=c2, ts=ts)
    prism(m, rect(x0 + 0.05, x1 - 0.05, y0 + 0.05, y1 - 0.05), z1 - rail, z1, trim, tex="metal", c2=c2, ts=ts)
    for x in (x0, x1 - post):
        for y in (y0, y1 - post):
            prism(m, rect(x, x + post, y, y + post), z0 + 0.02, z1 + 0.03, shade(color, 1.12), tex="metal", c2=c2, ts=ts)
    return m


def ringarc(m, R, r, a0, a1, segs, z, color, ring=6, squash=1.0, **kw):
    """Open piece of a torus, for striped lifebuoys."""
    rings = []
    for i in range(segs + 1):
        a = rad(a0 + (a1 - a0) * i / segs)
        rings.append([((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), z + r * squash * math.sin(b)) for b in (2 * math.pi * (j + 0.5) / ring for j in range(ring))])
    return loft(m, rings, color, caps=(False, False), **kw)


def fish(m, loc, s, color, c2, rot=(0, 0, 0)):
    """Chunky fish, nose along +Z, flat sides facing Y."""
    ring = lambda w, d, z: [(w * s, 0, z * s), (0, d * s, z * s), (-w * s, 0, z * s), (0, -d * s, z * s)]
    loft(m, [[(0, 0, 1.05 * s)], ring(0.32, 0.2, 0.7), ring(0.44, 0.27, 0.15), ring(0.13, 0.1, -0.7), ring(0.5, 0.05, -1.2)], color, loc=loc, rot=rot, tex="scales", c2=c2, ts=1.5)
    for d in (-1, 1):
        for r, y, c in ((0.15, 0.2, "#FFFFFF"), (0.08, 0.22, INK)):
            mesh(m, [((0.08 + r * math.cos(i * math.pi / 3 + 0.5)) * s, d * y * s, (0.6 + r * math.sin(i * math.pi / 3 + 0.5)) * s) for i in range(6)], [list(range(6))[::d]], c, loc=loc, rot=rot, edge=False, tex="glow")
            me = m.pieces[m.current]["parts"][-1]["ob"].data
            n = kit.Euler([rad(a) for a in rot]).to_matrix() @ Vector((0, d, 0))
            if me.polygons[0].normal.dot(n) < 0:
                me.flip_normals()
    return m


# ------------------------------------------------------------------ ground and border
@S.model(tris=300, res=1024)
def DocksTile(m):
    """Cracks meet every edge 7 studs from its middle, so they carry on into the next tile whichever way it is turned."""
    m.piece("Body")
    N = {"e1": (16, -7), "e2": (16, 7), "n1": (7, 16), "n2": (-7, 16), "w1": (-16, 7), "w2": (-16, -7), "s1": (-7, -16), "s2": (7, -16),
         "ne": (16, 16), "nw": (-16, 16), "sw": (-16, -16), "se": (16, -16),
         "a1": (10.6, 5.2), "a2": (5.2, 9.4), "b1": (-5.0, 11.0), "b2": (-9.0, 5.8), "c1": (-11.2, -4.4), "c2": (-6.6, -10.4), "d1": (4.2, -9.0), "d2": (9.6, -5.6),
         "k": (0.8, 0.6), "p": (-1.0, 8.2), "q": (-8.4, -3.8), "r": (7.2, -1.8)}
    base = "#5896AC"
    floes = [("e2 ne n1 a2 a1", base, ""), ("n2 nw w1 b2 b1", base, ""), ("w2 sw s1 c2 c1", base, ""), ("s2 se e1 d2 d1", base, ""),
             ("e1 e2 a1 r d2", base, ""), ("n1 n2 b1 p a2", base, ""), ("w1 w2 c1 q b2", base, ""), ("s1 s2 d1 c2", base, ""),
             ("k r a1 a2 p", "#609FB3", "stone"), ("k p b1 b2 q", "#4F8BA3", "goo"), ("k q c1 c2 d1 d2 r", "#5D9BB0", "stone")]
    looks = {"": {"tex": "metal", "c2": "#4887A2", "ts": 3}, "stone": {"tex": "stone", "c2": "#4F8CA6", "ts": 2.6}, "goo": {"tex": "goo", "c2": "#437F9C", "ts": 2.2}}
    block(m, (0, 0, 0.9), (32, 32, 1.8), "#2E6B7E", ch=0, tex="plain", edge=False)
    border = lambda p, q: any(abs(abs(p[i]) - 16) < 1e-6 and p[i] == q[i] for i in (0, 1))
    for names, col, tex in floes:
        poly = [N[u] for u in names.split()]
        gap = [0.0 if border(p, q) else 0.26 for p, q in zip(poly, poly[1:] + poly[:1])]
        low = [0.0 if g == 0 else 0.06 for g in gap]
        top = [0.0 if g == 0 else g + 0.14 for g in gap]
        loft(m, [at(inset(poly, low), 1.8), at(inset(poly, top), 2.0)], col, caps=(False, True), **looks[tex])
    for pts, w in (([(10.5, -0.6), (12.6, 0.7), (14.2, 0.2)], 0.3), ([(-0.8, 10.0), (0.4, 12.2), (-0.4, 14.0)], 0.3), ([(-2, -9.9), (-1.2, -12), (-2.6, -13.8)], 0.3), ([(-10.2, 1.2), (-12.4, 0.2), (-13.6, 1.4)], 0.3)):
        crack(m, pts, w, 2.02, "#38788A")
    for cx, cy, k, sp in ((-7.4, 8.6, 1.0, 38), (9.8, -8.0, 0.86, 200)):  # drifts: thin frost, a lobed pillow, a small one beside it
        c, d = math.cos(rad(sp)) * k, math.sin(rad(sp)) * k
        put = lambda pts, g=1.0: [(cx + (x * c - y * d) * g, cy + (x * d + y * c) * g) for x, y in pts]
        lobes = [(5.6, 0.7), (3.9, 2.3), (1.5, 1.7), (-1.0, 2.9), (-3.9, 2.2), (-5.2, 0.2), (-3.4, -1.7), (-0.6, -1.1), (2.0, -2.2), (4.7, -1.2)]
        decal(m, put(lobes, 1.2), 2.03, "#72AABD", tex="skin", c2="#5F9CB2", ts=3, edge=False)
        snow(m, put(lobes), 2.0, 0.26, color="#9AC7D6", c2="#84B6C8", ts=3, flat=0.36)
        snow(m, put([(7.9, 1.7), (7.0, 2.7), (5.7, 2.5), (5.6, 1.6), (6.8, 1.0)]), 2.0, 0.17, color="#9AC7D6", c2="#84B6C8", ts=3, flat=0.45)


@S.model(tris=500, res=1024)
def DocksWall(m):
    m.piece("Body")
    container(m, -8, 8, -2.4, 2.4, 0, 4.3, NAVY, NAVY2, n=8, ts=2)
    container(m, -7.9, 0.5, -2.2, 2.3, 4.3, 8.4, RUST, RUST2, n=4, ts=2)
    container(m, 0.9, 7.9, -2.4, 2.1, 4.3, 8.1, "#4FA7A8", "#1F6C86", n=0, ts=2)
    # doors of the third box face the arena
    for x in (2.6, 6.2):
        block(m, (x, 2.0, 6.2), (2.7, 0.3, 2.7), "#5DB8B4", ch=0, tex="metal", c2="#1F6C86", ts=2)
    for x in (3.55, 5.25):
        block(m, (x, 2.24, 6.2), (0.22, 0.24, 3.1), "#F1F4F2", ch=0, tex="metal", c2=STEEL)
    block(m, (4.4, 2.3, 5.9), (2.1, 0.22, 0.34), YEL, ch=0, tex="metal", c2=YEL2)
    snow(m, [(-8.15, -2.45), (-3, -2.5), (0.58, -2.3), (0.66, 0.4), (0.58, 2.45), (-3.2, 2.8), (-6, 2.6), (-8.15, 2.55)], 8.38, 0.6, droop=0.9, seed=5, ts=2)
    for x in (2.1, 3.7, 5.3, 6.9):
        block(m, (x, -0.15, 8.16), (0.7, 3.9, 0.2), "#66C2BC", ch=0, tex="metal", c2="#1F6C86", ts=2)
    snow(m, [(3.0, -2.75), (8.15, -2.75), (8.15, 2.35), (6.3, 2.5), (5.6, 0.9), (4.2, 0.1), (3.6, -1.2)], 8.2, 0.5, droop=0.8, seed=8, ts=2)
    bank = [(-8.0, 0.8, 2.75), (-5.4, 1.7, 3.0), (-3.0, 0.9, 2.7), (-0.4, 0.55, 2.65), (2.4, 1.0, 2.8), (4.6, 2.0, 3.05), (6.6, 1.2, 2.85), (8.0, 0.8, 2.75)]
    loft(m, [[(x, 1.9, 0), (x, 1.95, h), (x, 2.35, h * 0.8), (x, d, 0)] for x, h, d in bank], SNOW, caps=(False, False), tex="skin", c2=SNOW2, ts=2, smooth=True)
    icicles(m, (-7.2, 2.42), (0, 2.42), 8.1, 5, r=0.2, h=1.5, seed=4)


# ------------------------------------------------------------------ platforms
@S.model(tris=500, res=1024)
def DocksCap(m):
    m.piece("Body")
    loft(m, [at(ngon(8, 4.75, 22.5), 0), at(ngon(8, 5.9, 22.5), 1.5)], "#A7E6F2", tex="crystal", c2=ICE2, ts=1.5)
    for y in (-4.1, 4.1):
        block(m, (0, y, 1.85), (12.0, 1.2, 1.0), "#8E5330", ch=0, tex="wood", c2="#56241C")
    q = random.Random(11)
    w, x = 12 / 7, -6.0
    for i in range(7):
        l = 11.3 + q.uniform(0, 0.7)
        block(m, (x + w / 2, q.uniform(-0.1, 0.1), 2.65), (w - 0.14, l, 0.7), WOODS[(i * 2) % 5], ch=0.12, tex="wood", c2=WOOD2)
        for y in (-4.1, 4.1):
            decal(m, ngon(4, 0.2, 45, x + w / 2 - 0.4, y), 3.02, "#4A2A2A")
            decal(m, ngon(4, 0.2, 45, x + w / 2 + 0.4, y), 3.02, "#4A2A2A")
        x += w
    for sx, sy in ((-1, 1), (1, -1), (1, 1), (-1, -1)):
        block(m, (sx * 4.9, sy * 4.1, 1.8), (0.9, 1.45, 1.16), ROPE, ch=0, tex="cloth", c2=ROPE2, ts=0.5)
    snow(m, [(-6.2, 2.2), (-4.7, 2.7), (-3.2, 4.3), (-2.3, 6.25), (-4.4, 6.35), (-6.2, 6.25)], 2.98, 0.1, droop=0.8, seed=3)
    snow(m, [(6.2, -6.25), (6.2, -1.4), (5.0, -2.1), (3.9, -3.9), (2.0, -4.5), (1.2, -6.3), (3.8, -6.4)], 2.98, 0.1, droop=0.8, seed=4)
    icicles(m, (-5.4, 5.3), (5.4, 5.3), 2.3, 6, r=0.2, h=1.1, seed=5)
    icicles(m, (5.75, -4.8), (5.75, 4.4), 2.3, 4, r=0.2, h=1.1, seed=6)


@S.model(tris=250, res=512)
def DocksColumn(m):
    LIGHT["h"] = 0.01  # no dark foot: these stack
    m.piece("Body")
    q = random.Random(5)
    ends = ngon(10, 4.15, 9)
    mid = []
    for z in (2.2, 4.0, 6.1):
        mid.append([(x * k, y * k, z + q.uniform(-0.5, 0.5)) for (x, y), k in ((p, q.uniform(0.93, 1.07)) for p in ends)])
    loft(m, [at(ends, 0), *mid, at(ends, 8)], "#8CD3E6", tex="crystal", c2="#2C7CC0")
    for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        prism(m, ngon(6, 0.95, 15, x * 3.35, y * 3.35), 0, 8, "#AE7142", tex="wood", c2=WOOD2)
    ring = [(-4.5, -3.9), (-3.9, -4.5), (3.9, -4.5), (4.5, -3.9), (4.5, 3.9), (3.9, 4.5), (-3.9, 4.5), (-4.5, 3.9)]
    loft(m, [at(inset(ring, 0.9), 3.5), at(ring, 3.5), at(ring, 4.5), at(inset(ring, 0.9), 4.5)], RUST, caps=(False, False), tex="metal", c2=RUST2)
    icicles(m, (-2.6, 4.35), (2.6, 4.35), 3.6, 3, r=0.22, h=1.2, seed=2)
    icicles(m, (4.35, -2.6), (4.35, 2.6), 3.6, 3, r=0.22, h=1.2, seed=7)
    snow(m, [(-1.8, 3.7), (1.6, 3.6), (2.4, 4.65), (-2.6, 4.65)], 4.48, 0.4, droop=0.3, seed=2)


@S.model(tris=800, res=1024)
def DocksTower(m):
    m.piece("Body")
    container(m, -6.8, -0.1, -6.7, 6.7, 0, 4.9, RED, RED2, n=3, sides=0, ts=1.3)
    container(m, 0.1, 6.8, -6.7, 6.7, 0, 4.9, NAVY, NAVY2, n=3, sides=0, ts=1.3)
    for s, c, c2 in ((-1, RED, RED2), (1, NAVY, NAVY2)):  # ribs only on the outer long sides
        for y in (-4.5, -1.5, 1.5, 4.5):
            loft(m, [[(s * 6.4, y - 0.9, z), (s * 6.72, y - 0.6, z), (s * 6.72, y + 0.6, z), (s * 6.4, y + 0.9, z)] for z in (0.4, 4.6)], c, caps=(False, False), tex="metal", c2=c2, ts=1.3)
    q = random.Random(4)
    w, x = 14 / 8, -7.0
    for i in range(8):
        block(m, (x + w / 2, 0, 5.5), (w - 0.13, 13.5 + q.uniform(0, 0.5), 1.0), WOODS[(i * 3) % 5], ch=0.13, tex="wood", c2=WOOD2, ts=1.2)
        x += w
    decal(m, ngon(16, 3.9), 6.03, "#F4F1E6", tex="skin", c2="#D9CDB0")
    decal(m, ngon(16, 3.3), 6.06, NAVY, tex="metal", c2=NAVY2)
    decal(m, star(4, 3.1, 0.8, 45), 6.09, YEL, tex="metal", c2=YEL2)
    decal(m, star(4, 3.1, 0.7), 6.12, "#FFFFFF", tex="skin", c2="#C7D9EA")
    for sx, sy in ((-1, 1), (1, -1), (1, 1), (-1, -1)):
        beacon(m, sx * 6.0, sy * 6.0, 5.9)
    snow(m, [(-7.15, -4.6), (-6.1, -4.1), (-5.2, -2.2), (-5.6, -0.2), (-6.4, 1.4), (-7.2, 1.8)][::-1], 5.98, 0.12, droop=1.0, seed=3)
    snow(m, [(7.15, -0.4), (7.15, 4.4), (6.2, 4.3), (5.5, 2.8), (5.7, 0.6)], 5.98, 0.12, droop=1.0, seed=6)
    icicles(m, (-4.4, 6.75), (4.4, 6.75), 5.1, 6, r=0.22, h=1.4, seed=5)


def beacon(m, x, y, z):
    """Corner lamp like a tiny lighthouse."""
    for k, (c, c2) in enumerate(((RED, RED2), ("#FFF6EA", "#C9B8B8"), (RED, RED2))):
        r0, r1 = 0.85 - k * 0.09, 0.85 - (k + 1) * 0.09
        loft(m, [at(ngon(8, r0, 0, x, y), z + k * 0.5), at(ngon(8, r1, 0, x, y), z + (k + 1) * 0.5)], c, caps=(False, k == 2), tex="metal", c2=c2)
    loft(m, [at(ngon(6, 0.42, 0, x, y), z + 1.4), at(ngon(6, 0.42, 0, x, y), z + 2.2)], LAMP, caps=(False, False), tex="glow")
    loft(m, [at(ngon(8, 0.75, 0, x, y), z + 2.1), [(x, y, z + 2.8)]], NAVY, tex="metal", c2=NAVY2)


@S.model(tris=500, res=512)
def DocksBouncer(m):
    m.piece("Body")
    prism(m, blob(0, 0, 3.95, 3.95, 11, 7, 0.07), 0, 0.75, "#BDEBF5", ch=0.2, tex="crystal", c2=ICE2)
    for i in range(8):
        c, c2 = (RED, RED2) if i % 2 == 0 else ("#FFF8EE", "#C8BFD0")
        ringarc(m, 3.05, 0.88, i * 45, i * 45 + 45, 2, 1.25, c, ring=6, squash=0.9, tex="skin", c2=c2, smooth=False)
    m.piece("Extra", joint=(0, 0, 0.7))
    m.lathe((0, 0, 0), [(1.7, 0.6), (2.0, 1.0), (1.65, 1.4), (2.0, 1.8), (1.65, 2.2)], NAVY, sides=12, tex="metal", c2=NAVY2, smooth=False)
    m.lathe((0, 0, 0), [(1.9, 2.15), (2.3, 2.4), (2.25, 2.7), (1.75, 2.95), (0, 2.95)], YEL, sides=12, tex="skin", c2=YEL2, smooth=False)
    decal(m, star(5, 1.35, 0.6), 2.99, "#FFFFFF", tex="skin", c2="#FFE9A8")


@S.model(tris=400, res=1024)
def DocksMover(m):
    m.piece("Body")
    for y in (-3.0, 3.0):
        ski = [(-4.7, 0), (4.7, 0), (5.75, 1.2), (5.3, 1.4), (4.9, 0.8), (4.2, 0.5), (-4.2, 0.5), (-4.9, 0.8), (-5.3, 1.4), (-5.75, 1.2)]
        m.plate((0, y, 0), ski, 0.8, RED, tex="metal", c2=RED2)
        for x in (-3.4, 3.4):
            block(m, (x, y, 0.8), (0.9, 0.6, 0.9), STEEL, ch=0, bottom=False, tex="metal", c2=STEEL2)
    decal(m, rect(-3.9, 3.9, -3.75, 3.75), 1.3, "#5A2C22", tex="wood", c2="#2E1420")  # nothing shines through the gaps
    w, x = 7.6 / 5, -3.8
    for i in range(5):
        block(m, (x + w / 2, 0, 1.6), (w - 0.1, 7.7, 0.8), WOODS[(i * 2 + 1) % 5], ch=0.1, tex="wood", c2=WOOD2)
        x += w
    for s in (-1, 1):
        block(m, (s * 4.85, 0, 1.55), (2.1, 8.0, 0.9), YEL, ch=0.14, tex="metal", c2=YEL2)
        for y in (-2.7, 0, 2.7):
            decal(m, chevron(s * 4.85, y, 2.1, 0.7, 0.5, s), 2.03, NAVY2)
        for y in (-3.45, 3.45):  # corner lights
            loft(m, [at(ngon(6, 0.42, 0, s * 5.4, y), 1.98), at(ngon(6, 0.3, 0, s * 5.4, y), 2.3)], "#6CF0C0", caps=(False, True), tex="glow")
        tyre(m, 0, s * 3.85, 1.0, 1.0, s)
    arrow = [(3.5, 0), (1.7, 1.9), (1.7, 0.75), (-1.7, 0.75), (-1.7, 1.9), (-3.5, 0), (-1.7, -1.9), (-1.7, -0.75), (1.7, -0.75), (1.7, -1.9)]
    decal(m, arrow, 2.04, "#FFFFFF", tex="skin", c2="#D8E6F2")


def tyre(m, x, y, z, r, s):
    """Dock fender hanging on a side that faces s * Y."""
    ring = lambda rr, dy: [(x + rr * math.cos(2 * math.pi * (i + 0.5) / 8), y + s * dy, z + rr * math.sin(2 * math.pi * (i + 0.5) / 8)) for i in range(8)]
    loft(m, [ring(r, 0), ring(r, 0.4), ring(r - 0.22, 0.55), ring(0.45, 0.45)], "#46507A", caps=(False, False), tex="skin", c2="#272B52")
    mesh(m, ring(0.66, 0.41), [list(range(8))], YEL, tex="metal", c2=YEL2)
    me = m.pieces["Body"]["parts"][-1]["ob"].data
    if me.polygons[0].normal.y * s < 0:
        me.flip_normals()


def clip(poly, a, b):
    """Keep the part of poly that is closer to a than to b."""
    nx, ny = b[0] - a[0], b[1] - a[1]
    k = (nx * (a[0] + b[0]) + ny * (a[1] + b[1])) / 2
    f = lambda p: nx * p[0] + ny * p[1] - k
    out = []
    for p, q in zip(poly, poly[1:] + poly[:1]):
        fp, fq = f(p), f(q)
        if fp <= 0:
            out.append(p)
        if fp * fq < 0:
            t = fp / (fp - fq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


@S.model(tris=350, res=512)
def DocksCrumble(m):
    m.piece("Body")
    edge = [(-4.0, -1.6), (-3.2, -3.4), (-0.6, -4.0), (2.4, -3.8), (3.9, -2.2), (4.0, 1.4), (2.9, 3.5), (0.2, 4.0), (-2.6, 3.7), (-3.9, 1.8)]
    seeds = [(-2.4, -2.4), (0.4, -2.7), (2.9, -1.8), (-0.9, -0.2), (-3.0, 0.6), (1.5, 0.2), (-1.9, 2.7), (0.7, 2.8), (3.0, 2.0)]
    prism(m, inset(edge, 0.6), 0.2, 1.1, "#2A78C8", foot=0.8, tex="crystal", c2="#173F8A")
    q = random.Random(8)
    for i, s in enumerate(seeds):
        cell = edge
        for o in seeds:
            if o != s:
                cell = clip(cell, s, o)
        cell = [p for p, r in zip(cell, cell[-1:] + cell[:-1]) if math.dist(p, r) > 0.35]
        top = inset(cell, q.uniform(0.12, 0.2))
        mx, my = sum(p[0] for p in cell) / len(cell), sum(p[1] for p in cell) / len(cell)
        loft(m, [at([(x + (mx - x) * 0.24, y + (my - y) * 0.24) for x, y in cell], 0.0 if i in (0, 2, 6, 8) else 0.35), at(top, 1.72), at(inset(top, 0.2), 2.0)], ("#E4F9FE", "#C6EEF8", "#F2FCFF")[i % 3], tex="stone", c2="#5CB9E2", ts=0.8)


@S.model(tris=800, res=1024)
def DocksCannon(m):
    P = Vector((0, -0.6, 3.6))
    m.piece("Body", joint=(0, 0, 0))
    prism(m, rect(-2.5, 2.5, -3.7, 3.2), 0.9, 1.5, WOODS[1], ch=0.12, tex="wood", c2=WOOD2)
    side = [(-4.0, 0.8), (3.5, 0.8), (3.5, 1.9), (2.4, 2.2), (1.4, 3.9), (-1.8, 4.3), (-2.6, 3.2), (-3.5, 3.0), (-4.0, 2.1)]
    for s in (-1, 1):
        a, b = s * 2.45, s * 3.05
        loft(m, [[(a, y, z) for y, z in side], [(b, y, z) for y, z in side]], RED, tex="metal", c2=RED2)
        for y in (-2.7, 2.3):
            wheel(m, s * 3.4, y, 0.95, 0.95, s)
        st = [(s * 3.09, y - 0.1, z + 2.9 - 0.4) for y, z in star(5, 0.62, 0.27)]
        mesh(m, st, [list(range(10))][::s], "#FFFFFF", edge=False, tex="skin", c2="#D8E6F2")
        me = m.pieces["Body"]["parts"][-1]["ob"].data
        if me.polygons[0].normal.x * s < 0:
            me.flip_normals()
        m.lathe((s * 2.95, P.y, P.z), [(0.62, -0.5), (0.62, 0.35)], YEL, rot=(0, 90, 0), sides=8, tex="metal", c2=YEL2, smooth=False)
    snow(m, [(-2.4, 1.0), (-0.6, 1.3), (1.0, 1.0), (2.4, 1.4), (2.45, 3.35), (0, 3.45), (-2.45, 3.35)], 1.48, 0.45, droop=0.5, seed=6)
    m.piece("Head", joint=tuple(P))
    r = (-50, 0, 0)
    m.lathe(P, [(0, -2.75), (1.3, -2.7), (2.05, -2.1), (2.12, 0.2), (1.95, 3.4), (2.35, 4.0), (2.45, 4.7), (2.2, 4.9), (1.75, 4.8), (1.7, 1.2), (0, 1.2)], "#3E68B4", rot=r, sides=12, tex="metal", c2=NAVY2, smooth=False)
    for z0, z1, rr, c, c2 in ((-1.9, -1.2, 2.3, YEL, YEL2), (1.5, 2.2, 2.24, YEL, YEL2), (3.9, 4.45, 2.6, RED, RED2)):
        loft(m, [at(ngon(12, k), z) for k, z in ((rr - 0.35, z0), (rr, z0 + 0.08), (rr, z1 - 0.08), (rr - 0.35, z1))], c, caps=(False, False), loc=P, rot=r, tex="metal", c2=c2)
    decal(m, ngon(12, 1.68), 1.26, "#FF9A2E", loc=P, rot=r, tex="glow")  # spring seat at the bottom of the barrel
    M = Matrix.Rotation(rad(-50), 4, "X")
    k = Vector(P) + M @ Vector((0, 0, -3.1))
    m.lathe(k, [(0.35, 0.5), (0.6, 0.1), (0.35, -0.4), (0, -0.5)], YEL, rot=r, sides=8, tex="metal", c2=YEL2, smooth=False)


def wheel(m, x, y, z, r, s):
    """Fat wooden truck wheel with a painted hub, facing s * X."""
    ring = lambda rr, dx, n=9: [(x + s * dx, y + rr * math.cos(2 * math.pi * i / n), z + rr * math.sin(2 * math.pi * i / n)) for i in range(n)]
    loft(m, [ring(r, -0.32), ring(r, 0.2), ring(r - 0.16, 0.32)], WOODS[2], caps=(True, True), tex="wood", c2=WOOD2)
    loft(m, [ring(0.42, 0.3, 6), ring(0.3, 0.52, 6)], YEL, caps=(False, True), tex="metal", c2=YEL2)


# ------------------------------------------------------------------ props
@S.model(tris=500, res=1024)
def DocksPropLighthouse(m):
    m.piece("Body")
    rock = blob(0, 0, 3.3, 3.2, 9, 3, 0.12)
    loft(m, [at(rock, 0), at(inset(rock, 0.35), 0.9), at(inset(rock, 1.0), 1.5)], "#A5E2F0", tex="crystal", c2=ICE2)
    snow(m, blob(-0.4, -0.3, 2.5, 2.4, 9, 6, 0.1), 1.45, 0.5, droop=0.3, seed=2)
    z, n = 1.4, 10
    for i in range(5):
        r0, r1 = 1.75 - i * 0.14, 1.75 - (i + 1) * 0.14
        c, c2 = (RED, RED2) if i % 2 == 0 else ("#FFF6EA", "#B9C4DE")
        loft(m, [at(ngon(n, r0), z), at(ngon(n, r1), z + 1.35)], c, caps=(False, False), tex="brick", c2=c2, ts=1.6)
        z += 1.35
    loft(m, [at(ngon(n, 1.0), z - 0.3), at(ngon(n, 1.75), z + 0.1), at(ngon(n, 1.75), z + 0.42)], NAVY, caps=(False, True), tex="metal", c2=NAVY2)
    z += 0.42
    m.torus((0, 0, z + 0.62), 1.6, 0.1, YEL, sides=n, ring=4, tex="metal", c2=YEL2)
    for i in range(5):
        x, y = ngon(5, 1.6, 18)[i]
        block(m, (x, y, z + 0.3), (0.14, 0.14, 0.7), YEL, ch=0, tex="metal", c2=YEL2)
    loft(m, [at(ngon(8, 0.85), z), at(ngon(8, 0.85), z + 1.5)], LAMP, caps=(False, False), tex="glow")
    for x, y in ngon(4, 0.88, 45):
        block(m, (x, y, z + 0.75), (0.2, 0.2, 1.5), NAVY, ch=0, rot=(0, 0, 45), tex="metal", c2=NAVY2)
    z += 1.45
    loft(m, [at(ngon(8, 1.3), z), at(ngon(8, 1.2), z + 0.25), at(ngon(8, 0.5), z + 1.0), [(0, 0, z + 1.35)]], RED, tex="metal", c2=RED2)
    snow(m, ngon(7, 0.72, 10, 0.1, -0.1), z + 0.8, 0.55, droop=0.25, seed=4, flat=0.6)
    block(m, (0, 1.72, 2.6), (1.15, 0.5, 1.9), WOODS[3], ch=0.2, tex="wood", c2=WOOD2)
    for (x, y, zz) in ((0, 1.48, 5.2), (1.4, 0.4, 4.2)):
        a = math.degrees(math.atan2(y, x)) - 90
        block(m, (x, y, zz), (0.62, 0.36, 0.9), "#5A3A2C", ch=0, rot=(0, 0, a), tex="wood", c2=WOOD2)
        block(m, (x * 1.08, y * 1.08, zz), (0.4, 0.3, 0.64), LAMP, ch=0, rot=(0, 0, a), tex="glow")


@S.model(tris=500, res=512)
def DocksPropBuoy(m):
    """Navigation buoy frozen in at a tilt."""
    m.piece("Body")
    ice = blob(0, 0, 3.0, 2.8, 10, 12, 0.14)
    loft(m, [at(ice, 0), at(inset(ice, 0.25), 0.5), at(inset(ice, 0.6), 0.7)], "#B4E8F4", tex="crystal", c2=ICE2)
    snow(m, [(-2.6, -0.4), (-2.3, -1.6), (-0.9, -2.4), (0.9, -2.4), (1.9, -1.7), (0.6, -1.0), (-0.8, -0.6), (-1.6, 0.6), (-2.3, 0.7)], 0.62, 0.75, seed=3, flat=0.4)
    r = (-9, 11, 0)
    o = (0, 0, 0.75)
    M = Matrix.Translation(o) @ kit.Euler([rad(a) for a in r]).to_matrix().to_4x4()
    hull = lambda prof, c, c2, caps=(False, False), tex="metal": loft(m, [at(ngon(10, k), z) for k, z in prof], c, caps=caps, loc=o, rot=r, tex=tex, c2=c2)
    hull([(1.7, -0.8), (2.05, -0.1), (2.05, 0.55)], RED, RED2)
    hull([(2.0, 0.5), (2.24, 0.58), (2.24, 0.98), (2.0, 1.06)], "#FFF6EA", "#B9C4DE")
    hull([(2.0, 1.0), (1.85, 1.45), (1.2, 1.75)], RED, RED2)
    hull([(1.25, 1.7), (1.25, 1.95), (1.0, 2.0)], YEL, YEL2, caps=(False, True))
    P = lambda x, y, z: tuple(M @ Vector((x, y, z)))
    for x, y in ngon(4, 1, 45):
        m.tube([P(x * 1.0, y * 1.0, 1.8), P(x * 0.45, y * 0.45, 4.5)], [0.16, 0.14], YEL, sides=4, tex="metal", c2=YEL2, smooth=False)
    m.lathe(o, [(0.72, 2.85), (0.9, 2.95), (0.86, 3.25), (0.6, 3.3)], "#FFF6EA", rot=r, sides=4, tex="metal", c2="#B9C4DE", smooth=False)
    m.lathe(o, [(0.4, 4.3), (0.95, 4.4), (0.95, 4.7), (0.6, 4.75)], NAVY, rot=r, sides=8, tex="metal", c2=NAVY2, smooth=False)
    m.lathe(o, [(0.52, 4.7), (0.58, 5.2), (0.36, 5.6), (0, 5.7)], LAMP, rot=r, sides=8, tex="glow", smooth=False)


def crate(m, c, s, h, rot, color, c2=WOOD2, lid=False):
    """Wooden crate: a chunky frame around sunken panels, with a diagonal brace on the two sides the camera sees (+Y, -X)."""
    M = Matrix.Translation(Vector(c)) @ Matrix.Rotation(rad(rot), 4, "Z")
    w, t = s / 2, s * 0.13
    vs, fs, seen = [], [], {}

    def v(p):  # shared corners, so the shell is closed
        p = tuple(M @ Vector(p))
        k = tuple(round(x, 3) for x in p)
        if k not in seen:
            seen[k] = len(vs)
            vs.append(p)
        return seen[k]

    for i in range(4):
        F = Matrix.Rotation(rad(90 * i), 4, "Z")
        k = [v(F @ Vector((a, w - d, b))) for u, d in ((0, 0), (t, 0), (t, t * 0.55)) for a, b in ((-w + u, u), (w - u, u), (w - u, h - u), (-w + u, h - u))]
        for p in (0, 4):
            fs += [[k[p + j], k[p + (j + 1) % 4], k[p + 4 + (j + 1) % 4], k[p + 4 + j]] for j in range(4)]
        fs.append(k[8:])
    sq = lambda k, z: [v((x * k, y * k, z)) for x, y in ((-w, -w), (w, -w), (w, w), (-w, w))]
    k = sq(1, h)
    if lid:
        k2, k3 = sq(1 - 2 * t / s, h), sq(1 - 2 * t / s, h - t * 0.45)
        for a, b in ((k, k2), (k2, k3)):
            fs += [[a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]] for j in range(4)]
        k = k3
    fs.append(k)
    fs.append([v((x, y, 0)) for x, y in ((-w, -w), (-w, w), (w, w), (w, -w))])
    mesh(m, vs, fs, color, tex="wood", c2=c2)
    L = math.hypot(s - 2 * t, h - 2 * t)
    for i in range(2):
        q = M @ Matrix.Rotation(rad(90 * i), 4, "Z") @ Vector((0, w - t * 0.35, h / 2))
        block(m, tuple(q), (L, t * 0.5, t * 0.9), shade(color, 1.15), ch=0, rot=(0, math.degrees(math.atan2(h - 2 * t, s - 2 * t)) * (1 if i else -1), rot + 90 * i), tex="wood", c2=c2)


@S.model(tris=500, res=1024)
def DocksPropCrates(m):
    m.piece("Body")

    def cap(c, s, h, rot, thick, seed, flat=0.42):
        w, k = s / 2 + 0.1, random.Random(seed)
        out = [(w * a, w * b) for a, b in ((-1, -1), (0.1, -1.05), (1, -1), (1.05, 0.2), (1, 1), (0.25, 1.05), (-0.4, 1.0), (-1, 1), (-1.04, -0.1))]
        z, si, co = c[2] + h, math.sin(rad(rot)), math.cos(rad(rot))
        snow(m, [(c[0] + x * co - y * si, c[1] + x * si + y * co) for x, y in out], z - 0.02, thick, droop=0.65, seed=seed, flat=flat)

    crate(m, (-0.9, -0.3, 0), 3.5, 3.3, 7, WOODS[2])
    cap((-0.9, -0.3, 0), 3.5, 3.3, 7, 0.35, 3, flat=0.1)  # level under the whole red crate
    crate(m, (-0.9, -0.3, 3.57), 2.5, 2.2, -18, "#EE5A3A", RED2, lid=True)
    a, b = math.cos(rad(-18)), math.sin(rad(-18))
    block(m, (-0.9, -0.3, 5.71), (0.42, 2.0, 0.16), "#F4714A", ch=0, rot=(0, 0, -18), tex="wood", c2=RED2)
    snow(m, [(-0.9 + x * a - y * b, -0.3 + x * b + y * a) for x, y in ((-1.36, -1.36), (0.7, -1.36), (0.1, -0.6), (-0.5, -0.2), (-0.7, 0.8), (-1.36, 0.9))], 5.77, 0.3, droop=0.5, seed=9)
    x, y, n = 2.05, 1.1, 10
    loft(m, [at(ngon(n, r, 0, x, y), z) for r, z in ((1.0, 0), (1.3, 0.9), (1.3, 1.6), (1.08, 2.5), (0.88, 2.5), (0.85, 2.2))], "#3F6DB8", tex="wood", c2=NAVY2)
    for z, r0, r1 in ((0.4, 1.17, 1.28), (1.72, 1.32, 1.23)):
        loft(m, [at(ngon(n, r0, 0, x, y), z), at(ngon(n, r1, 0, x, y), z + 0.36)], YEL, caps=(False, False), tex="metal", c2=YEL2)
    fish(m, (x + 0.1, y + 0.25, 2.75), 1.15, "#FF9A3C", "#D9482B", rot=(62, 0, 160))
    fish(m, (x - 0.35, y - 0.35, 2.7), 0.95, "#5CC8D6", "#2A6FB0", rot=(158, 10, 30))
    snow(m, blob(1.9, -1.3, 1.3, 0.95, 8, 4, 0.12), 0.02, 0.75, seed=1)


@S.model(tris=500, res=1024)
def DocksPropRowboat(m):
    """Rowing boat frozen in at an angle, half full of snow."""
    m.piece("Body")
    ice = blob(0, 0, 3.5, 5.0, 11, 21, 0.06)
    loft(m, [at(ice, 0), at(inset(ice, 0.2), 0.35), at(inset(ice, 0.55), 0.5)], "#B4E8F4", tex="crystal", c2=ICE2)
    G = {"loc": (0, 0, 0.5), "rot": (0, 8, 0)}  # keel and stem end inside the ice (its top is z 0.5)
    #        y     half width  rim z  floor half width  keel z
    ribs = [(-3.8, 1.35, 1.75, 0.8, -0.1), (-2.2, 1.75, 1.5, 1.05, -0.4), (0, 1.9, 1.4, 1.15, -0.5), (1.9, 1.6, 1.55, 0.85, -0.4), (3.3, 0.85, 1.9, 0.35, -0.25), (4.1, 0.0, 2.3, 0.0, -0.15)]
    floor = 0.28  # inside, in the boat's own axes: stays above the ice even on the low side
    mid = lambda w, f, z, k, t: (w + (f - w) * t, z + (k - z) * t)
    for s in (-1, 1):
        rows = []
        for y, w, z, f, k in ribs:
            a, b = mid(w, f, z, k + 0.2, 0.38), (f, k + 0.2)
            rows.append(((s * w, y, z), (s * a[0], y, a[1]), (s * b[0], y, b[1]), (0, y, k)))
        sheet(m, [[r[0], r[1]] for r in rows], "#FFF6EA", (0, 0, 1), tex="wood", c2="#B9C4DE", **G)
        sheet(m, [[r[1], r[2], r[3]] for r in rows], RED, (0, 0, 1), tex="wood", c2=RED2, **G)
        sheet(m, [[(s * (w + 0.16), y, z - 0.1), (s * (w + 0.12), y, z + 0.14), (s * max(w - 0.2, 0.0), y, z + 0.14)] for y, w, z, f, k in ribs], YEL, (0, 0, 0), tex="wood", c2=YEL2, **G)
    y, w, z, f, k = ribs[0]
    mesh(m, [(-w, y, z), (-f, y, k + 0.2), (0, y, k), (f, y, k + 0.2), (w, y, z)], [[0, 1, 2, 3, 4]], RED, tex="wood", c2=RED2, **G)
    st = m.pieces["Body"]["parts"][-1]["ob"].data
    if st.polygons[0].normal.y > 0:
        st.flip_normals()
    st["open"] = 1
    sheet(m, [[(-max(w - 0.1, 0), y + (0.15 if y < -3 else -0.13 if y > 4 else 0), z + 0.135), (-f * 0.85, y + (0.15 if y < -3 else -0.13 if y > 4 else 0), floor), (f * 0.85, y + (0.15 if y < -3 else -0.13 if y > 4 else 0), floor), (max(w - 0.1, 0), y + (0.15 if y < -3 else -0.13 if y > 4 else 0), z + 0.135)] for y, w, z, f, k in ribs], WOODS[0], (0, 0, 2.5), inward=True, tex="wood", c2=WOOD2, **G)
    mesh(m, [(-1.2, -3.62, 1.8), (-0.75, -3.62, 0.2), (0.75, -3.62, 0.2), (1.2, -3.62, 1.8)], [[0, 1, 2, 3]], WOODS[1], tex="wood", c2=WOOD2, **G)
    st = m.pieces["Body"]["parts"][-1]["ob"].data
    if st.polygons[0].normal.y < 0:
        st.flip_normals()
    st["open"] = 1
    R = kit.Euler([rad(a) for a in G["rot"]]).to_matrix()
    T = lambda x, y, z: tuple(R @ Vector((x, y, z)) + Vector(G["loc"]))
    block(m, T(0, 4.1, 1.25), (0.5, 0.5, 2.9), YEL, rot=(G["rot"][0] - 6, G["rot"][1], 0), tex="wood", c2=YEL2)  # stem post closes the bow
    block(m, T(0, -3.7, 1.78), (3.04, 0.42, 0.34), YEL, ch=0, rot=G["rot"], tex="wood", c2=YEL2)  # stern rail over the double transom
    for y, w in ((-1.5, 2.8), (1.0, 2.7)):
        block(m, T(0, y, 1.0), (w, 0.7, 0.24), WOODS[2], ch=0, rot=G["rot"], tex="wood", c2=WOOD2)
    for x0, y0, z0, a, rise, col, c2 in ((0.35, -2.3, 1.3, 22, 0.14, "#FFF6EA", "#B9C4DE"), (-0.55, -2.4, 1.25, -2, 0.02, NAVY, NAVY2)):  # one oar over the side, one stowed
        p, d = Vector(T(x0, y0, z0)), R @ Vector((math.sin(rad(a)), math.cos(rad(a)), rise)).normalized()
        m.tube([p, p + d * 3.7], [0.12, 0.12], WOODS[2], sides=4, tex="wood", c2=WOOD2, smooth=False)
        block(m, tuple(p + d * 4.2), (0.66, 1.5, 0.14), col, ch=0, rot=(G["rot"][0] + math.degrees(rise), G["rot"][1], -a), tex="metal", c2=c2)
    snow(m, [T(x, y, 0)[:2] for x, y in ((-0.9, -3.3), (0.9, -3.3), (1.1, -2.2), (0.7, -1.2), (-0.4, -1.5), (-1.1, -1.9))], T(0, -2.5, 0.3)[2], 1.4, seed=2, flat=0.5)
    def half(y):  # half width of the hull near the ice
        for p, q in zip(ribs, ribs[1:]):
            if y <= q[0]:
                t = max(0.0, (y - p[0]) / (q[0] - p[0]))
                return (p[1] + p[3]) / 2 * (1 - t) + (q[1] + q[3]) / 2 * t
        return 0.0

    for sx, cx, cy, ry, h, seed in ((-1, 1.85, 1.0, 2.3, 0.85, 6), (1, 1.85, -0.9, 2.1, 0.75, 7)):  # drifts: a slope from the ice up to a ridge sunk in the hull
        rings = []
        for k, lean, z in ((1.0, 0.0, 0.42), (0.76, 0.14, 0.5 + h * 0.55), (0.4, 0.4, 0.5 + h)):
            rings.append([(sx * max(cx - lean + x * k, half(cy + y * k) + (0.15 if sx > 0 else -0.2)), cy + y * k, z) for x, y in blob(0, 0, 1.05, ry, 9, seed, 0.1)][::sx])
        loft(m, rings, SNOW, caps=(False, True), c2=SNOW2, tex="skin", ts=1.3, smooth=True)


@S.model(tris=500, res=1024)
def DocksPropFishingHole(m):
    m.piece("Body")
    n = 11
    rim, hole = blob(0, 0, 3.3, 3.1, n, 31, 0.08), blob(0.5, 0.7, 1.45, 1.35, n, 32, 0.06)
    loft(m, [at(rim, 0), at(inset(rim, 0.15), 0.5), at(inset(rim, 0.45), 0.7), at(hole, 0.7), at(inset(hole, 0.1), 0.12)], "#BFEDF7", caps=(True, False), tex="crystal", c2=ICE2)
    decal(m, inset(hole, 0.05), 0.2, "#1D5FC0", tex="goo", c2="#123A8A")
    snow(m, [(-2.9, -1.3), (-2.2, -2.3), (-0.4, -2.75), (1.6, -2.4), (2.4, -1.5), (1.2, -1.1), (-0.6, -0.9), (-1.6, 0.1), (-2.5, 0.2)], 0.66, 0.5, seed=5, flat=0.4)
    # stool, bucket of fish, rod on a forked stick, flag
    x, y = -1.7, 1.6
    block(m, (x, y, 1.62), (1.5, 1.2, 0.3), WOODS[2], ch=0.08, rot=(0, 0, 25), tex="wood", c2=WOOD2)
    for i in range(4):
        px, py = ngon(4, 0.62, 65, x, y)[i]
        block(m, (px, py, 1.05), (0.26, 0.26, 0.9), WOODS[3], ch=0, rot=(0, 0, 25), tex="wood", c2=WOOD2)
    bx, by = 2.35, -0.7
    loft(m, [at(ngon(9, r, 0, bx, by), z) for r, z in ((0.62, 0.65), (0.85, 1.75), (0.7, 1.75), (0.62, 1.35))], RED, tex="metal", c2=RED2)
    loft(m, [at(ngon(9, 0.83, 0, bx, by), 1.62), at(ngon(9, 0.92, 0, bx, by), 1.68), at(ngon(9, 0.92, 0, bx, by), 1.84), at(ngon(9, 0.74, 0, bx, by), 1.84), at(ngon(9, 0.74, 0, bx, by), 1.7)], "#FFF6EA", caps=(False, False), tex="metal", c2="#B9C4DE")
    fish(m, (bx, by, 2.0), 1.05, "#FF9A3C", "#D9482B", rot=(86, 0, 150))  # lies across the rim, belly in the opening
    a, b, c = (-1.9, -1.4, 1.2), (-0.8, -0.35, 2.4), (0.5, 0.75, 3.5)
    m.tube([a, b, c], [0.15, 0.1, 0.05], WOODS[4], sides=4, curve=False, tex="wood", c2=WOOD2, smooth=False)
    m.tube([(-1.1, -0.62, 0.7), (-1.1, -0.62, 2.05)], [0.13, 0.1], WOODS[3], sides=4, tex="wood", c2=WOOD2, smooth=False)
    m.tube([c, (0.5, 0.75, 0.5)], [0.05, 0.05], "#FFFFFF", sides=3, tex="glow")
    loft(m, [at(ngon(7, r, 0, 0.5, 0.75), z) for r, z in ((0.12, 0.2), (0.36, 0.42), (0.36, 0.5))], "#FFF6EA", caps=(False, False), tex="metal")
    loft(m, [at(ngon(7, 0.36, 0, 0.5, 0.75), 0.5), at(ngon(7, 0.3, 0, 0.5, 0.75), 0.72), [(0.5, 0.75, 0.9)]], RED, caps=(False, False), tex="metal", c2=RED2)
    m.tube([(1.5, 2.35, 0.5), (1.5, 2.35, 3.9)], [0.12, 0.1], WOODS[2], sides=4, tex="wood", c2=WOOD2, smooth=False)
    m.plate((1.5, 2.35, 3.2), [(0.05, -0.55), (1.0, -0.35), (1.75, 0.0), (1.0, 0.32), (0.05, 0.6)], 0.14, "#FF7A2E", rot=(48, 0, 0), tex="cloth", c2="#C93A2A")


S.run()
