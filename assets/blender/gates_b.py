"""Sector gates and rides, second part: Bone, Glacier, Molten, Cocoa, Arcade, Reef, Picnic, Swamp, Wreck, Sundae.

Rules and sizes: GATES.md. Every gate also writes its facts to gates/<Id>.json."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landkit import *

import kit

S = kit.Set("gates_b")
FACTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gates")


def _cull(ob, trees, height, plain=kit._cull):
    """The kit judges a face by its corners and a few samples: long bars held at both ends would vanish. keep() saves them."""
    if not ob.data.get("keep"):
        plain(ob, trees, height)


kit._cull = _cull


def keep(m):
    m.pieces[m.current]["parts"][-1]["ob"].data["keep"] = 1


def gate(facts):
    def deco(fn):
        def build(m):
            m.piece("Body")
            fn(m)
            for q in m.pieces["Body"]["parts"]:  # nothing dips below the floor
                for v in q["ob"].data.vertices:
                    v.co.z = max(v.co.z, 0.0)
            os.makedirs(FACTS, exist_ok=True)
            with open(os.path.join(FACTS, fn.__name__[4:] + ".json"), "w") as f:
                json.dump(facts, f)

        build.__name__ = fn.__name__
        return S.model(tris=1700, res=1024)(build)

    return deco


def ride(fn):
    def build(m):
        m.piece("Body")
        with moved(m, scale=(1, {"RideBone": 0.86, "RideSundae": 0.9}.get(fn.__name__, 1), 1)):
            fn(m)
        vs = [v.co for q in m.pieces["Body"]["parts"] for v in q["ob"].data.vertices]
        lo = min(v.z for v in vs)
        print(f"KIT   {fn.__name__}: x {min(v.x for v in vs):.1f}..{max(v.x for v in vs):.1f} y {min(v.y for v in vs):.1f}..{max(v.y for v in vs):.1f} z {lo:.2f}..{max(v.z for v in vs):.1f}")
        for v in vs:
            v.z -= lo
        top = max((h[0].z for h in (kit._tree(q["ob"]).ray_cast(Vector((0.05, 0.03, 50)), Vector((0, 0, -1))) for q in m.pieces["Body"]["parts"]) if h[0]), default=0)
        print(f"KIT   solid seat of {fn.__name__} at {top:.2f}")

    build.__name__ = fn.__name__
    return S.model(tris=750, res=1024)(build)


# ---------------------------------------------------------------------- helpers
def C(pair, tex="skin", ts=1.4, **kw):
    """(colour, richer colour) -> keyword arguments."""
    return dict(color=pair[0], c2=pair[1], tex=tex, ts=ts, **kw)


def sheet(m, rows, out, color, wrap=True, pick=None, **kw):
    """Open skin through rows of 3D points, seen only from the side out(centre) points to. pick(i, j) keeps a quad."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rows]
    n = len(rows[0])
    for j, (a, b) in enumerate(zip(vs, vs[1:])):
        for i in range(n if wrap else n - 1):
            if pick is None or pick(i, j):
                bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    return facing(m, out)


def facing(m, out):
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    out = out if callable(out) else (lambda c, v=out: v)
    for p in me.polygons:
        if p.normal.dot(Vector(out(p.center))) < 0:
            p.flip()
    me.update()
    return m


def solid(m, rings, color, closed=False, **kw):
    """Closed solid through 3D rings: capped at both ends, or bent round into a hoop."""
    if not closed:
        return sweep(m, rings, color, **kw)
    bm = bmesh.new()
    rows = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def ring3(n, r, z, turn=0.0, x=0.0, y=0.0):
    """Ring of 3D points round the up axis. r and z may be functions of the angle in degrees."""
    out = []
    for i in range(n):
        a = turn + 360 * i / n
        out.append((*polar(r(a) if callable(r) else r, a, x, y), z(a) if callable(z) else z))
    return out


def vessel(m, n, loop, color, turn=0.0, **kw):
    """Pot wall: loop = [(radius, z), ...] once round the cross-section."""
    return solid(m, [ring3(n, r, z, turn) for r, z in loop], color, closed=True, **kw)


def liner(m, n, prof, color, turn=0.0, **kw):
    """Inside skin of a pot."""
    return sheet(m, [ring3(n, r, z, turn) for r, z in prof], lambda c: (-c.x, -c.y, 0.2), color, **kw)


def swirl(m, r, z, depth, cols, n=12, rings=4, turn=30, core="#FFFFFF"):
    """Glowing whirlpool: spiral arms that sink towards a bright heart."""
    rows = []
    for k in range(rings + 1):
        t = k / rings
        rows.append(ring3(n, r * (1 - t) ** 0.9 + 0.16 * r * t, z - depth * t**1.4, turn * k))
    for c in range(len(cols)):
        sheet(m, rows, (0, 0, 1), cols[c], pick=lambda i, j: i % len(cols) == c, tex="glow")
    decal(m, [p[:2] for p in rows[-1]], rows[-1][0][2], core, tex="glow")


def belt(m, path, side, w, t, color, **kw):
    """Flat band lying on a path: path = [(point, outward normal), ...], side = its width direction."""
    s = Vector(side).normalized() * w / 2
    rings = []
    for p, o in path:
        p, o = Vector(p), Vector(o).normalized() * t
        rings.append([tuple(q) for q in (p - s, p + s, p + s + o, p - s + o)])
    return solid(m, rings, color, **kw)


def slab(m, quad, out, t, color, k=0.88, **kw):
    """Raised plate on a face: quad = corner points, out = outwards, k = how small its top is."""
    q = [Vector(p) for p in quad]
    c = sum(q, Vector()) / len(q)
    o = Vector(out).normalized() * t
    return solid(m, [[tuple(p - o * 0.3) for p in q], [tuple(c + (p - c) * k + o) for p in q]], color, **kw)


def aim(d):
    return tuple(math.degrees(a) for a in Vector(d).normalized().to_track_quat("Z", "Y").to_euler())


def facedisc(m, p, d, n, r, color, turn=0, sx=1.0, sy=1.0, **kw):
    """Flat painted polygon at p looking along d."""
    q = Vector(d).normalized().to_track_quat("Z", "Y")
    patch(m, [tuple(Vector(p) + q @ Vector((x * sx, y * sy, 0))) for x, y in ngon(n, r, turn=turn)], color, up=d, **kw)


def pixels(m, rows, cell, put, up, cols, **kw):
    """Pixel picture: rows of letters, cols = letter -> colour, put(x, y) -> 3D point. Runs of one colour share a face."""
    h, w = len(rows), len(rows[0])
    for ch, color in cols.items():
        bm = bmesh.new()
        for j, row in enumerate(rows):
            i = 0
            while i < w:
                k = i
                while k < w and row[k] == ch:
                    k += 1
                if k > i:
                    x0, x1 = (i - w / 2) * cell, (k - w / 2) * cell
                    y1, y0 = (h / 2 - j) * cell, (h / 2 - j - 1) * cell
                    bm.faces.new([bm.verts.new(put(x, y)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
                i = max(k, i + 1)
        m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
        facing(m, up)


def gem(m, loc, d, r, h, pair, sides=6):
    return m.crystal(loc, r, h, pair[0], rot=aim(d), sides=sides, c2=pair[1])


def wheel(m, x, y, z, r, th, pair, hub, sides=8):
    m.lathe((x, y, z), [(r, -th / 2), (r, th / 2)], pair[0], rot=(0, 90, 0), sides=sides, smooth=False, tex="wood", c2=pair[1])
    s = 1 if x > 0 else -1
    m.lathe((x, y, z), [(r * 0.45, 0), (r * 0.3, s * (th / 2 + 0.25))], hub[0], rot=(0, 90, 0), sides=6, smooth=False, tex="metal", c2=hub[1])


# ====================================================================== Bone
BONE = ("#F8EBCB", "#D9A878")
BONED = ("#D9B78C", "#A8704C")
CLAY = ("#CC6E40", "#93392F")
ROCK = ("#A84E38", "#6E2B34")
AMBER = ("#FFB02E", "#F0701E")
LIME = ("#A6DB3C", "#3F8E3E")
ROSE = ("#FF7BA8", "#C93A7C")
VOID = "#4A1F2A"


def skullring(y, w, z0, z1):
    h = z1 - z0
    q = [(0.72, 0), (1, 0.3), (0.9, 0.7), (0.45, 1)]
    return [(s * w * a, y, z0 + h * b) for s, a, b in [(1, a, b) for a, b in q] + [(-1, a, b) for a, b in q[::-1]]]


@gate({"mouth": [0, 0.2, 4.5], "radius": 3.4, "faces": "front", "mover": {"kind": "hinge", "axis": "x", "open": 72}, "seat": 1.86})
def GateBone(m):
    """Dinosaur skull half in the ground. The throat is the way in, the whole upper skull lifts."""
    loft(m, [(pool(3, 12, 8.2, 0.07, 0, 0.2), 0), (pool(3, 12, 7.0, 0.07, 0, 0.2), 0.9)], CLAY[0], tex="stone", c2=CLAY[1], ts=1.1)
    # back of the skull with the throat
    n = 14
    sq = lambda k, y: [(x * k, y, 4.5 + z * k * (0.8 if z > 0 else 1.0)) for x, z in ngon(n, 1.0)]
    solid(m, [sq(k, y) for k, y in ((5.0, 0.0), (5.3, -1.2), (5.0, -3.4), (3.6, -5.6), (3.0, -5.2), (3.1, -3.6), (4.0, -0.4))], BONE[0], closed=True, tex="bone", c2=BONE[1])
    solid(m, [sq(3.7, -4.6), sq(3.4, -6.0)], BONE[0], tex="bone", c2=BONE[1])
    sheet(m, [sq(4.0, -0.38), sq(3.5, -1.8), sq(3.2, -3.5)], lambda c: (-c.x, 0.3, 4.5 - c.z), "#E0583C", tex="glow")
    with moved(m, loc=(0, -3.2, 4.5), rot=(-90, 0, 0)):
        swirl(m, 3.5, 0, 0.9, [AMBER[0], "#FF7A2A", "#FFE07A"], core="#FFF7D8")
    # neck bones run back into the ground
    for y, z, r in ((-6.3, 3.6, 1.7), (-7.2, 1.9, 1.4)):
        m.lathe((0, y, z), [(r * 0.8, -0.6), (r, -0.3), (r, 0.3), (r * 0.8, 0.6)], BONED[0], rot=(60, 0, 0), sides=7, smooth=False, tex="bone", c2=BONED[1])
    # lower jaw: a horseshoe of bone with a tongue
    path = [(-4.6, -0.6, 3.4), (-4.5, 1.4, 2.7), (-3.9, 4.0, 2.2), (-3.0, 6.6, 2.1), (-1.4, 8.0, 2.4), (1.4, 8.0, 2.4), (3.0, 6.6, 2.1), (3.9, 4.0, 2.2), (4.5, 1.4, 2.7), (4.6, -0.6, 3.4)]
    rings = []
    for i, (x, y, h) in enumerate(path):
        a, b = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        o = Vector((-(b[1] - a[1]), b[0] - a[0])).normalized() * 0.62
        rings.append([(x - o.x, y - o.y, 0.3), (x + o.x * 1.3, y + o.y * 1.3, 0.3), (x + o.x, y + o.y, h - 0.2), (x - o.x * 0.7, y - o.y * 0.7, h)])
    solid(m, rings, BONE[0], tex="bone", c2=BONE[1])
    loft(m, [([(-2.6, -0.3), (2.6, -0.3), (2.7, 3.0), (1.9, 5.6), (-1.9, 5.6), (-2.7, 3.0)], 0.8), ([(-2.2, -0.3), (2.2, -0.3), (2.3, 2.8), (1.4, 5.0), (-1.4, 5.0), (-2.3, 2.8)], 1.35)], ROSE[0], tex="skin", c2=ROSE[1])
    for x, y, h in ((-3.9, 2.9, 1.5), (-3.3, 5.2, 1.6), (-0.95, 7.8, 1.5), (0.95, 7.8, 1.5), (3.3, 5.2, 1.6), (3.9, 2.9, 1.5)):
        m.cone((x, y, 2.0 + h / 2), 0.5, h, "#FFFBEA", sides=4, tex="bone", c2=BONE[1], smooth=False)
    # plants and amber
    for x, y, a in ((-6.6, 1.6, 20), (6.4, 3.4, -30), (6.5, -2.6, 10)):
        for k in range(3):
            m.cone((x + 0.45 * (k - 1), y, 1.7 + 0.35 * (k % 2)), 0.42, 2.2, LIME[0], rot=(0, 28 * (k - 1), a), sides=4, tex="leaf", c2=LIME[1], smooth=False)
    gem(m, (-6.3, -2.8, 0.6), (-0.3, 0.1, 1), 0.9, 3.0, AMBER)
    gem(m, (-5.5, -4.3, 0.6), (0.1, -0.3, 1), 0.6, 2.0, AMBER)

    m.piece("Extra", joint=(0, -0.2, 8.7))
    secs = [(-0.1, 4.7, 6.7, 9.9), (2.4, 4.7, 5.5, 11.4), (4.1, 3.5, 4.1, 9.9), (6.2, 3.1, 3.5, 7.8), (8.0, 2.7, 3.4, 6.9), (8.8, 1.8, 3.8, 5.9)]
    solid(m, [skullring(*s) for s in secs], BONE[0], tex="bone", c2=BONE[1])
    for s in (-1, 1):
        d = Vector((s * 0.82, 0.42, 0.5))
        p = Vector((s * 4.12, 3.1, 8.72))
        m.lathe(p, [(1.95, -1.3), (1.8, 0.45), (1.35, 0.5), (1.2, 0.3), (0.4, 0.3)], BONE[0], rot=aim(d), sides=8, smooth=False, tex="bone", c2=BONE[1])
        dn = d.normalized()
        facedisc(m, p + dn * 0.33, d, 8, 1.22, VOID, tex="skin", c2="#2A1020")
        facedisc(m, p + dn * 0.37, d, 6, 0.62, AMBER[0], tex="glow")
        facedisc(m, (s * 0.85, 7.6, 7.12), (s * 0.35, 0.6, 1), 5, 0.42, VOID, sx=0.7, tex="skin", c2="#2A1020")
        m.cone((s * 2.7, 1.2, 11.3), 0.75, 2.8, AMBER[0], rot=aim((s * 0.45, -0.35, 1)), sides=5, tex="bone", c2=AMBER[1], smooth=False)
        for y, x, z in ((3.5, 3.2, 4.8), (4.9, 2.95, 4.1), (6.4, 2.75, 3.8), (7.9, 2.1, 3.9)):
            m.cone((s * x, y, z - 0.6), 0.5, 1.9, "#FFFBEA", rot=(180, 0, 0), sides=4, tex="bone", c2=BONE[1], smooth=False)
        m.cone((s * 0.7, 8.4, 3.4), 0.42, 1.4, "#FFFBEA", rot=(180, 0, 0), sides=4, tex="bone", c2=BONE[1], smooth=False)
    m.cone((0, 7.0, 7.9), 0.75, 1.9, AMBER[0], rot=(-20, 0, 0), sides=5, tex="bone", c2=AMBER[1], smooth=False)


@ride
def RideBone(m):
    """Rib cage sled: spine in the middle, ribs curl up like a hull, two bone runners."""
    for s in (-1, 1):
        m.tube([(s * 1.75, -3.2, 0.35), (s * 1.75, 0, 0.3), (s * 1.75, 2.6, 0.35), (s * 1.6, 3.7, 1.1), (s * 1.45, 3.7, 2.0)], [0.3, 0.32, 0.32, 0.3, 0.22], BONE[0], sides=5, curve=False, tex="bone", c2=BONE[1], smooth=False)
        for y, h in ((-2.4, 3.3), (-0.95, 2.9), (0.75, 2.5), (2.2, 2.2)):
            m.tube([(s * 0.3, y, 0.95), (s * 1.7, y, 0.75), (s * 2.5, y + 0.1, 1.6), (s * 2.25, y + 0.25, h)], [0.3, 0.33, 0.28, 0.06], BONE[0], sides=4, curve=False, tex="bone", c2=BONE[1], smooth=False)
    for i in range(6):
        m.box((0, -3.1 + 1.2 * i, 0.95), (0.95, 0.85, 0.75), BONED[0], bevel=0.0, taper=0.7, tex="bone", c2=BONED[1])
    chunk(m, octo(3.0, 0.5, 2.7), 1.15, 1.6, LIME[0], ch=0.2, tex="leaf", c2=LIME[1])
    chunk(m, octo(2.6, 0.5, 2.3), 1.5, 1.85, CLAY[0], ch=0.25, tex="cloth", c2=CLAY[1])
    # little skull as figurehead
    with moved(m, loc=(0, 3.3, 1.7), scale=0.27):
        solid(m, [skullring(*s) for s in [(-1.5, 3.4, -1.5, 3.6), (0.8, 3.6, -1.6, 4.6), (2.4, 2.6, -2, 3), (4.6, 2.2, -2, 1.4), (5.4, 1.2, -1.4, 0.8)]], BONE[0], tex="bone", c2=BONE[1])
        for s in (-1, 1):
            m.lathe((s * 3.3, 1.65, 1.9), [(1.15, -1.2), (1.15, 0)], VOID, rot=aim((s, 0.5, 0.35)), sides=6, smooth=False, tex="skin")
            facedisc(m, (s * 3.34, 1.67, 1.914), (s, 0.5, 0.35), 5, 0.5, AMBER[0], tex="glow")
    m.tube([(0, -3.2, 1.1), (0, -4.1, 1.5), (0, -4.5, 2.4)], [0.4, 0.3, 0.05], BONED[0], sides=5, curve=False, tex="bone", c2=BONED[1], smooth=False)


# ====================================================================== Glacier
SNOW = ("#F8FBFF", "#B4C8F4")
PALEI = ("#D4F1FF", "#86BCEE")
ICE = ("#7FD6FF", "#2C74DC")
DEEP = ("#3B78DC", "#233A9C")
VIO = ("#B48AFF", "#6638D2")
MINTI = ("#74F7CB", "#1BA3B4")
PINKI = ("#FF94DC", "#B046DC")
WOODG = ("#E0924E", "#9A4A34")


@gate({"mouth": [0, 1.4, 5.3], "radius": 3.5, "faces": "front", "mover": {"kind": "spin", "axis": "y"}, "seat": 1.52})
def GateGlacier(m):
    """Tall mirror of ice between crystals, a snow star of loose shards turns above its peak."""
    loft(m, [(pool(8, 14, 8.0, 0.07, 0, 0, 1, 0.72), 0), (pool(8, 14, 6.6, 0.07, 0, 0, 1, 0.68), 0.95)], SNOW[0], tex="skin", c2=SNOW[1])
    hole = [(-2.0, 1.0), (2.0, 1.0), (3.45, 2.9), (3.7, 5.6), (3.0, 8.4), (1.5, 10.4), (0, 11.2), (-1.5, 10.4), (-3.0, 8.4), (-3.7, 5.6), (-3.45, 2.9)]
    at = lambda poly, y: [(x, y, max(z, 0.0)) for x, z in poly]
    big, mid = inset(hole, -1.3), inset(hole, -0.65)
    solid(m, [at(hole, -0.6), at(hole, 1.0), at(mid, 1.65), at(big, 1.0), at(big, -0.6)], PALEI[0], closed=True, tex="crystal", c2=PALEI[1])
    solid(m, [at(inset(hole, 0.06), 1.05), at(inset(hole, 0.06), 1.62), at(inset(hole, -0.5), 1.84), at(inset(hole, -0.72), 1.6)], VIO[0], closed=True, tex="crystal", c2=VIO[1])
    small = [(x * 0.9, 5.3 + (z - 5.3) * 0.86) for x, z in hole]
    out = inset(hole, -0.8)
    solid(m, [at(hole, -0.5), at(out, -0.5), at(inset(hole, -0.3), -3.0), at(small, -3.0)], DEEP[0], closed=True, tex="crystal", c2=DEEP[1])
    solid(m, [at(inset(hole, -0.3), -2.9), at(inset(hole, 0.9), -3.9)], DEEP[0], tex="crystal", c2=DEEP[1])
    sheet(m, [at(inset(hole, 0.03), 1.6), at([(x * 0.95, 5.1 + (z - 5.1) * 0.95) for x, z in hole], -1.0), at(small, -2.75)], lambda c: (-c.x, 0.2, 5.1 - c.z), "#5AA8FF", tex="glow", pick=lambda i, j: (i + j) % 2 == 0)
    sheet(m, [at(inset(hole, 0.03), 1.6), at([(x * 0.95, 5.1 + (z - 5.1) * 0.95) for x, z in hole], -1.0), at(small, -2.75)], lambda c: (-c.x, 0.2, 5.1 - c.z), "#8F7BFF", tex="glow", pick=lambda i, j: (i + j) % 2 == 1)
    front(m, small, -2.74, VIO[0], tex="glow")
    with moved(m, loc=(0, -2.3, 5.3), rot=(-90, 0, 0)):
        swirl(m, 3.25, 0, 0.35, [MINTI[0], "#FFFFFF", PINKI[0], "#7FE8FF"], n=12)
    # crystals hug the frame
    for x, y, tilt, r, h, c in ((-5.9, -0.9, -0.2, 1.35, 9.6, ICE), (5.8, -1.0, 0.18, 1.3, 8.4, VIO), (-6.5, 0.7, -0.36, 0.95, 5.2, PINKI), (6.5, 0.6, 0.36, 1.0, 5.8, MINTI),
                                (-5.0, 2.4, -0.25, 0.75, 3.0, MINTI), (4.9, 2.6, 0.2, 0.7, 2.6, PINKI), (6.1, 2.2, 0.45, 0.5, 2.0, ICE), (-2.6, -4.2, -0.15, 1.2, 7.4, VIO), (2.6, -4.3, 0.2, 1.1, 6.0, ICE)):
        gem(m, (x, y, 0.4), (tilt, 0 if y > 0 else -0.12, 1), r, h, c)
    # ice needles fan out from the frame
    for s in (-1, 1):
        for x, z, a, h, c in ((4.6, 5.6, 74, 2.3, MINTI), (4.0, 8.3, 58, 3.4, ICE), (2.7, 10.4, 36, 2.6, PINKI)):
            gem(m, (s * (x - 0.4), -0.2, z), (s * math.sin(rad(a)), -0.1, math.cos(rad(a))), 0.72, h, c, sides=5)
    m.piece("Extra", joint=(0, 0.3, 14.75))
    for k in range(6):
        a = 60 * k + 30
        d = (math.cos(rad(a)), 0, math.sin(rad(a)))
        c = (MINTI, PINKI)[k % 2]
        p = Vector((0, 0.3, 14.75)) + Vector(d) * 0.55
        m.lathe(p, [(0.1, 0), (0.55, 0.8), (0, 1.75)], c[0], rot=aim(d), sides=5, smooth=False, tex="crystal", c2=c[1])
        d2 = (math.cos(rad(a + 30)), 0, math.sin(rad(a + 30)))
        m.lathe(Vector((0, 0.3, 14.75)) + Vector(d2) * 0.45, [(0.1, 0), (0.32, 0.4), (0, 0.95)], ICE[0], rot=aim(d2), sides=4, smooth=False, tex="crystal", c2=ICE[1])
    m.lathe((0, 0.3, 14.75), [(0, -0.65), (0.8, 0), (0, 0.65)], "#FFFFFF", rot=(90, 0, 0), sides=6, smooth=False, tex="glow")


@ride
def RideGlacier(m):
    """Wooden toboggan with a curled nose."""
    side = [(-3.3, 0.75), (0, 0.65), (2.2, 0.75), (3.3, 1.3), (3.75, 2.2), (3.45, 3.0), (2.75, 3.05)]
    for i in range(5):
        x = (i - 2) * 0.84
        path = []
        for k, (y, z) in enumerate(side):
            a, b = side[max(k - 1, 0)], side[min(k + 1, len(side) - 1)]
            path.append(((x, y, z), (0, -(b[1] - a[1]), b[0] - a[0])))
        c = (WOODG, ("#F0B468", "#B8683C"))[i % 2]
        belt(m, path, (1, 0, 0), 0.78, 0.26, c[0], tex="wood", c2=c[1])
    for y in (-2.6, 2.0):
        m.box((0, y, 1.1), (4.5, 0.5, 0.35), "#B8582E", bevel=0, tex="wood", c2="#7A3030")
    for s in (-1, 1):
        belt(m, [((s * 1.9, -3.5, 0.0), (0, 0, 1)), ((s * 1.9, 2.4, 0.0), (0, 0, 1)), ((s * 1.9, 3.4, 0.6), (0, -0.5, 1))], (1, 0, 0), 0.4, 0.75, DEEP[0], tex="metal", c2=DEEP[1])
        m.tube([(s * 2.1, -2.6, 1.3), (s * 2.3, -1.2, 1.75), (s * 2.35, 0.4, 1.7), (s * 2.25, 2.0, 2.2), (s * 1.6, 3.3, 3.1)], 0.2, "#FF6F9F", sides=5, curve=False, tex="cloth", c2="#C03078")
        stud(m, (s * 1.95, 2.0, 1.27), (0, 0, 1), 0.3, 0.25, MINTI[0], c2=MINTI[1])
    chunk(m, octo(3.1, 0.6, 3.0, 0, -0.1), 0.85, 1.5, PINKI[0], ch=0.35, drop=0.3, tex="cloth", c2=PINKI[1])
    decal(m, octo(1.7, 0.35, 1.6, 0, -0.1), 1.53, SNOW[0], tex="cloth", c2=SNOW[1])


# ====================================================================== Molten
COAL = ("#666B82", "#343A58")
COAL2 = ("#7F869F", "#454D72")
IRON = ("#8296BE", "#3E5488")
GOLD = ("#FFC52E", "#D9661A")
CRIM = ("#E32A42", "#8E1048")
EMBER, YEL, RED = "#FF8420", "#FFE35A", "#F0431C"


@gate({"mouth": [0, 0, 7.3], "radius": 3.5, "faces": "up", "mover": {"kind": "hinge", "axis": "x", "open": 105}, "seat": 1.07})
def GateMolten(m):
    """Small volcano of basalt plates over glowing lava, held by iron clamps, closed by a grate."""
    n = 16
    R = lambda z: 7.6 - 3.0 * (z / 7.0) ** 0.72
    vessel(m, n, [(R(0) - 0.1, 0), (R(2.2) - 0.1, 2.2), (R(4.6) - 0.1, 4.6), (4.45, 6.9), (3.75, 6.9), (3.6, 3.0)], EMBER, tex="lava", c2=YEL, ts=1.0, turn=11.25)
    liner(m, n, [(3.72, 6.95), (3.66, 5.0), (3.6, 3.2)], RED, turn=11.25, tex="glow")
    swirl(m, 3.75, 3.7, 0.7, [YEL, EMBER, RED], core="#FFFBD0")
    # plates in three storeys, each a little different, lava in the cracks
    rnd = random.Random(5)
    for lv, (z0, z1, k) in enumerate(((0.0, 2.65, 10), (2.8, 4.95, 9), (5.1, 6.75, 8))):
        for i in range(k):
            a0 = 360 * (i + 0.04) / k + lv * 17
            a1 = 360 * (i + 0.96) / k + lv * 17
            if lv < 2 and abs(((a0 + a1) / 2 - 90 + 180) % 360 - 180) < 16:
                continue  # the lava stream runs here
            j = rnd.uniform(-0.2, 0.2)
            q = [(*polar(R(z0), a0), z0), (*polar(R(z0), a1), z0), (*polar(R(z1 + j), a1), z1 + j), (*polar(R(z1 + j), a0), z1 + j)]
            am = (a0 + a1) / 2
            c = (COAL, COAL2)[(i + lv) % 2] if rnd.random() < 0.8 else COAL2
            slab(m, q, (*polar(1, am), 0.45), rnd.uniform(0.45, 0.8), c[0], k=0.92, tex="stone", c2=c[1], ts=1.3)
    # iron collar
    vessel(m, 16, [(3.6, 6.75), (4.95, 6.75), (4.95, 7.2), (4.75, 7.4), (3.6, 7.4)], IRON[0], turn=11.25, tex="metal", c2=IRON[1])
    # clamps bite over the rim
    for a in (25, 155, 218, 322):
        d = Vector((*polar(1, a), 0))
        pts = [((d * 6.3).to_tuple()[:2] + (3.2,), (d.x, d.y, 0.5)), ((d * 5.35).to_tuple()[:2] + (5.6,), (d.x, d.y, 0.4)), ((d * 5.0).to_tuple()[:2] + (7.3,), (d.x, d.y, 0.9)), ((d * 4.1).to_tuple()[:2] + (7.4,), (0, 0, 1))]
        belt(m, pts, (-d.y, d.x, 0), 1.5, 0.75, IRON[0], tex="metal", c2=IRON[1])
        stud(m, (*polar(6.75, a), 4.1), (d.x, d.y, 0.4), 0.45, 0.35)
        stud(m, (*polar(5.95, a), 6.1), (d.x, d.y, 0.4), 0.45, 0.35)
    for s in (-1, 1):
        m.box((s * 1.5, -4.75, 7.5), (1.0, 0.9, 1.1), GOLD[0], bevel=0.12, tex="metal", c2=GOLD[1])
    # lava stream and pool in front
    path = [(4.9, 6.7, 0.9), (5.9, 5.0, 1.0), (6.85, 2.6, 1.25), (7.7, 0.5, 1.7), (8.2, 0.18, 1.2)]
    belt_l = [[(-w, y, z), (w, y, z), (w * 0.6, y + 0.35, z + 0.25), (-w * 0.6, y + 0.35, z + 0.25)] for y, z, w in path]
    solid(m, belt_l, EMBER, tex="lava", c2=YEL, ts=1.4)
    for x, y, h, r in ((-1.6, 7.3, 1.7, 0.5), (1.7, 7.2, 1.3, 0.42), (6.4, 4.2, 1.9, 0.6), (-6.6, 3.9, 1.6, 0.55), (-7.3, -1.9, 1.4, 0.5)):
        tongue(m, (x, y, 0.1), h, r, YEL if h > 1.5 else EMBER, tip=(0.15, 0), sides=5)

    m.piece("Extra", joint=(0, -4.75, 7.7))
    vessel(m, 14, [(3.15, 7.45), (4.05, 7.45), (4.05, 7.75), (3.9, 7.95), (3.15, 7.95)], IRON[0], tex="metal", c2=IRON[1])
    for x in (-1.75, 0, 1.75):
        w = math.sqrt(3.5**2 - x * x)
        m.box((x, 0, 7.72), (0.55, 2 * w, 0.4), IRON[0], bevel=0, tex="metal", c2=IRON[1])
        keep(m)
        m.box((0, x, 7.62), (2 * w, 0.5, 0.34), COAL2[0], bevel=0, tex="metal", c2=COAL2[1])
        keep(m)
        for y in (-1.75, 0, 1.75):
            if x or y:
                stud(m, (x, y, 7.92), (0, 0, 1), 0.36, 0.24, sides=4)
    m.lathe((0, 0, 7.8), [(1.25, 0), (1.25, 0.3), (0.95, 0.5)], GOLD[0], sides=8, smooth=False, tex="metal", c2=GOLD[1])
    tongue(m, (0, 0, 8.2), 1.1, 0.5, RED, sides=5)
    m.box((0, -4.2, 7.72), (1.6, 1.3, 0.55), GOLD[0], bevel=0.1, tex="metal", c2=GOLD[1])
    m.torus((0, 4.35, 7.7), 0.75, 0.2, GOLD[0], sides=8, ring=4, tex="metal", c2=GOLD[1], smooth=False)


@ride
def RideMolten(m):
    """Knight's shield lying flat: point ahead, gold rim, flame crest."""
    out = [(-2.5, -3.3), (0, -3.75), (2.5, -3.3), (2.75, -0.6), (2.35, 1.5), (1.4, 3.0), (0, 4.0), (-1.4, 3.0), (-2.35, 1.5), (-2.75, -0.6)]
    inn = inset(out, 0.5)
    loft(m, [(inset(out, 1.5), 0), (inset(out, 0.6), 0.25), (inset(out, 0.2), 0.62)], IRON[0], tex="metal", c2=IRON[1])
    hoop(m, [(out, 0.5), (out, 0.9), (inset(out, 0.15), 1.08), (inn, 1.08), (inn, 0.5)], GOLD[0], tex="metal", c2=GOLD[1])
    decal(m, inset(out, 0.45), 0.95, CRIM[0], tex="metal", c2=CRIM[1])
    decal(m, [(0, -3.25), (2.05, -2.85), (2.25, -0.6), (0, -0.6)], 0.97, "#FFF2DC", tex="metal", c2="#F0C890")
    decal(m, [(0, -0.6), (-2.25, -0.6), (-1.95, 1.3), (-1.1, 2.75), (0, 3.4)], 0.97, "#FFF2DC", tex="metal", c2="#F0C890")
    flame = [(0.25, 2.2), (-0.35, 1.25), (-0.5, 0.45), (-1.05, 1.15), (-1.35, 0.0), (-1.1, -1.0), (-0.55, -1.65), (0, -1.8), (0.55, -1.65), (1.1, -1.0), (1.35, 0.0), (1.2, 0.85), (0.72, 0.35), (0.65, 1.3)]
    flat(m, turned(flame, 0, 0, -0.3, 1.12), 0.99, GOLD[0], tex="metal", c2=GOLD[1])
    flat(m, turned(flame, 0, 0, -0.75, 0.6), 1.01, RED, tex="glow")
    for x, y in ((-2.25, -3.05), (2.25, -3.05), (-2.5, -0.6), (2.5, -0.6), (-1.75, 2.1), (1.75, 2.1), (0, 3.6), (0, -3.45)):
        stud(m, (x, y, 1.07), (0, 0, 1), 0.27, 0.2, "#FFE58A", c2=GOLD[1])
    for s in (-1, 1):  # flames lick out from under it
        for y in (-3.0, -1.6):
            m.cone((s * 2.55, y - 0.5, 0.5), 0.42, 1.5, EMBER, rot=aim((s * 0.45, -1, 0.1)), sides=4, tex="glow")
    m.cone((0, -3.85, 0.5), 0.5, 1.4, YEL, rot=aim((0, -1, 0.1)), sides=4, tex="glow")


def flat(m, poly, z, color, up=(0, 0, 1), put=None, **kw):
    """Like decal, but outlines may have notches."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new(put(x, y) if put else (x, y, z)) for x, y in poly])
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    return facing(m, up)


# ====================================================================== Cocoa
TEAL = ("#27C4CE", "#1B78BC")
CREAMC = ("#FFF1D6", "#F2C488")
CHOC = ("#8A4A2C", "#5A2428")
CARA = ("#FFAE2E", "#E8701E")
WAFER = ("#F6C77C", "#D18744")
FOIL = ("#FFD24A", "#EE8E26")
REDC = ("#EC3450", "#A81455")
MALLOW = ("#FFF8F0", "#FFD2D0")
PINKM = ("#FFB4C4", "#F27A9C")


def mallow(m, p, d, r, h, c, sides=7):
    return m.lathe(p, [(r * 0.8, 0), (r, h * 0.2), (r, h * 0.8), (r * 0.78, h)], c[0], rot=aim(d), sides=sides, tex="skin", c2=c[1], ts=1.6)


@gate({"mouth": [-0.9, 0, 7.4], "radius": 3.6, "faces": "up", "mover": {"kind": "spin", "axis": "z"}, "seat": 2.25})
def GateCocoa(m):
    """Giant mug of hot chocolate with a whirlpool; a wreath of cream and marshmallows turns on the rim."""
    n = 18
    m.lathe((0, 0, 0), [(4.0, 0), (6.6, 0.5), (7.2, 1.1), (6.7, 1.15), (4.8, 0.75)], FOIL[0], sides=16, smooth=False, tex="metal", c2=FOIL[1])
    with moved(m, loc=(-0.9, 0, 0)):
        vessel(m, n, [(3.6, 0.6), (4.7, 1.6), (5.0, 3.0), (5.0, 7.0), (4.8, 7.3), (4.0, 7.3), (3.8, 3.2)], TEAL[0], tex="skin", c2=TEAL[1], smooth=True)
        liner(m, n, [(4.0, 7.28), (3.9, 5.6), (3.8, 3.4)], CARA[0], tex="glow")
        swirl(m, 3.95, 4.1, 0.9, ["#A8552E", CREAMC[0], CARA[0]], n=12, turn=38, core="#FFF9E8")
        # cream band and a chocolate star
        sheet(m, [ring3(n, 5.04, 2.6), ring3(n, 5.04, 5.4)], lambda c: (c.x, c.y, 0), CREAMC[0], tex="skin", c2=CREAMC[1], smooth=True)
        for z in (2.45, 5.35):
            sheet(m, [ring3(n, 5.02, z - 0.02), ring3(n, 5.14, z), ring3(n, 5.14, z + 0.28), ring3(n, 5.02, z + 0.3)], lambda c: (c.x, c.y, 0), FOIL[0], tex="metal", c2=FOIL[1])
        wrap = lambda x, y: (*polar(5.16, 90 - math.degrees(x / 5.1)), 4.0 + y)
        flat(m, starpoly(1.45, k=0.5), 0, REDC[0], up=(0, 1, 0), put=lambda x, y: (x, 5.14 - x * x * 0.1, 4.0 + y), tex="skin", c2=REDC[1])
        # chocolate runs down from the rim
        low = [5.0, 6.4, 4.4, 6.6, 6.1, 6.5, 4.0, 4.7, 6.6, 6.3, 5.2, 6.6, 4.6, 6.4, 6.6, 5.5, 6.5, 6.2]
        rows = [ring3(n, 5.24, lambda a: low[round(a / 20) % n]), ring3(n, 5.3, 7.1), ring3(n, 5.1, 7.45), ring3(n, 3.95, 7.45), ring3(n, 3.95, 7.1)]
        rows.append(ring3(n, 5.0, lambda a: low[round(a / 20) % n]))
        solid(m, rows, CHOC[0], closed=True, tex="goo", c2=CHOC[1], smooth=True)
        # handle
        m.tube([(4.7, 0, 6.2), (7.2, 0, 6.5), (8.9, 0, 5.4), (8.9, 0, 3.6), (7.2, 0, 2.3), (4.7, 0, 2.4)], 0.72, TEAL[0], sides=6, curve=False, tex="skin", c2=TEAL[1])
    # treats on the saucer
    with moved(m, loc=(-5.3, 4.2, 1.1), rot=(0, 0, 40)):
        for k in range(3):
            m.box((0, 0, 0.25 + 0.42 * k), (3.0, 1.7, 0.42), (WAFER, CHOC, WAFER)[k][0], bevel=0, tex="wood", c2=(WAFER, CHOC, WAFER)[k][1])
    mallow(m, (4.6, 4.2, 0.9), (0.1, 0, 1), 1.0, 1.5, MALLOW)
    mallow(m, (5.9, 2.6, 1.5), (0.5, 1, 0.1), 0.75, 1.3, PINKM)
    m.tube([(-7.0, -1.6, 1.5), (-3.6, -6.2, 1.5)], [0.75, 0.75], "#B8622E", sides=5, curve=False, tex="wood", c2="#7A3028")

    m.piece("Extra", joint=(-0.9, 0, 7.9))
    with moved(m, loc=(-0.9, 0, 0)):
        m.torus((0, 0, 7.95), 4.6, 0.72, MALLOW[0], sides=13, ring=5, tex="skin", c2=MALLOW[1])
        for k in range(8):
            a = 45 * k
            big = k % 2 == 0
            d = (*polar(0.5 if big else 0.9, a + (0 if big else 50)), 1)
            mallow(m, (*polar(4.65, a), 8.25), d, 1.05 if big else 0.85, 1.55 if big else 1.2, MALLOW if big else PINKM, 7 if big else 6)


@ride
def RideCocoa(m):
    """Raft of three wafers with a marshmallow to sit on."""
    lay = octo(5.2, 0.7, 7.0)
    chunk(m, lay, 0, 0.45, WAFER[0], ch=0, tex="wood", c2=WAFER[1])
    chunk(m, inset(lay, 0.2), 0.45, 0.75, MALLOW[0], ch=0, tex="goo", c2=MALLOW[1])
    chunk(m, lay, 0.75, 1.2, WAFER[0], ch=0.18, drop=0.18, tex="skin", c2=WAFER[1])
    for i in (-1, 0, 1):
        ribbon(m, [(i * 1.55, -3.2), (i * 1.55, 3.2)], [0.16, 0.16], 1.225, WAFER[1], tex="skin")
    for y in (-2.2, 2.2):
        ribbon(m, [(-2.4, y), (2.4, y)], [0.16, 0.16], 1.23, WAFER[1], tex="skin")
    m.lathe((0, 0, 1.1), [(1.75, 0), (2.0, 0.25), (2.0, 0.85), (1.6, 1.15)], MALLOW[0], sides=12, tex="skin", c2=MALLOW[1], ts=1.6)
    # chocolate drips over the front, bowsprit of cinnamon, cherry on top
    low = [0.5, 0.9, 0.2, 0.8, 0.35, 0.9, 0.55]
    xs = [-1.86 + 3.72 / 6 * i for i in range(7)]
    rows = [[(x, 3.66, l) for x, l in zip(xs, low)], [(x, 3.66, 1.25) for x in xs], [(x, 3.3, 1.4) for x in xs], [(x, 2.5 + 0.5 * (i % 2), 1.21) for i, x in enumerate(xs)]]
    sheet(m, rows, (0, 1, 1), CHOC[0], wrap=False, tex="goo", c2=CHOC[1], smooth=True)
    for s in (-1, 1):
        m.tube([(s * 2.55, -3.0, 0.75), (s * 2.55, 3.2, 0.75)], 0.42, REDC[0] if s < 0 else REDC[0], sides=6, curve=False, tex="stripes", c2=CREAMC[0], ts=2.2)
        mallow(m, (s * 1.7, 2.75, 1.2), (0, 0, 1), 0.62, 0.85, PINKM if s < 0 else CARA, 6)
        mallow(m, (s * 1.7, -2.75, 1.2), (0, 0, 1), 0.62, 0.85, CARA if s < 0 else PINKM, 6)
    m.tube([(0, -2.9, 1.0), (0, -3.3, 4.2)], 0.24, "#B8622E", sides=5, curve=False, tex="wood", c2="#7A3028")
    m.plate((0, -3.2, 0), [(0.1, 4.2), (0.1, 2.7), (1.9, 3.4)], 0.2, REDC[0], tex="cloth", c2=REDC[1])


# ====================================================================== Arcade
NAVY = ("#34347A", "#25235C")
BLUEA = ("#2F7BFF", "#1B3FC4")
REDA = ("#F2364A", "#B0155A")
YELA = ("#FFC92B", "#F2852A")
CREAMA = ("#F6EACE", "#D8AE84")
STEELA = ("#C4CDEA", "#6A73B4")
GREENA = ("#2FD380", "#138A7C")
SKYA, WHITE = "#52D8FF", "#FFFFFF"
STAR = ["....a....", "....a....", "...aaa...", "aaaaaaaaa", ".aaaaaaa.", "..aaaaa..", ".aaaaaaa.", ".aaa.aaa.", ".a.....a."]


@gate({"mouth": [0, 1.4, 4.9], "radius": 3.4, "faces": "front", "mover": {"kind": "slide", "by": [0, 0, -7.6]}, "seat": 2.77})
def GateArcade(m):
    """Arcade cabinet you walk into through the screen; the control panel sinks out of the way."""
    side = [(-5.6, 0), (1.6, 0), (1.6, 8.9), (3.2, 10.0), (3.6, 13.9), (2.6, 14.9), (-4.4, 14.9), (-5.6, 13.6)]
    for s in (-1, 1):
        side_plate(m, s * 4.95, side, 0.9, BLUEA[0], tex="skin", c2=BLUEA[1])
        x = s * 5.42
        up = (s, 0, 0)
        put = lambda a, b, x=x: (x, a, b)
        flat(m, [(-5.3, 1.0), (-5.3, 4.2), (1.3, 9.0), (1.3, 5.8)], 0, REDA[0], up=up, put=put, tex="skin", c2=REDA[1])
        flat(m, [(-5.3, 4.7), (-5.3, 6.2), (1.3, 11.0 - 0.2), (1.3, 9.4)], 0, YELA[0], up=up, put=put, tex="skin", c2=YELA[1])
        pixels(m, STAR, 0.42, lambda a, b, x=x: (x + s * 0.02, a - 2.6, b + 11.6), up, {"a": WHITE}, tex="glow")
        # bright trim runs along the front edge
        belt(m, [((s * 4.95, a, b), n) for (a, b), n in (((1.55, 0), (0, 1, 0)), ((1.55, 8.9), (0, 1, -0.4)), ((3.15, 10.0), (0, 1, -0.4)), ((3.55, 13.9), (0, 1, 0.4)), ((2.6, 14.85), (0, 0.4, 1)), ((-4.4, 14.85), (0, 0, 1)))], (1, 0, 0), 1.06, 0.24, YELA[0], tex="metal", c2=YELA[1])
    box = lambda x0, x1, y0, y1, z0, z1, c, **kw: m.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), c[0], bevel=0, tex=kw.pop("tex", "skin"), c2=c[1], **kw)
    box(-4.6, 4.6, -5.4, -2.6, 0, 14.7, NAVY)
    box(-4.6, 4.6, -2.7, 1.2, 0, 1.0, NAVY)
    box(-4.6, 4.6, -2.7, 1.2, 8.8, 14.6, REDA)
    keep(m)
    # screen frame and the pixel tunnel behind it
    fr = lambda h, y, c=4.9: [(-h, y, c - h), (h, y, c - h), (h, y, c + h), (-h, y, c + h)]
    solid(m, [fr(3.5, 0.6), fr(3.5, 1.5), fr(3.9, 1.75), fr(4.6, 1.3), fr(4.6, 0.6)], STEELA[0], closed=True, tex="metal", c2=STEELA[1])
    cols = ["#2F7BFF", "#8A4BFF", "#FF4FA0", "#FFB02E", "#52E8FF"]
    k = 5
    for i in range(k):
        h0, h1 = 4.6 if i == 0 else 3.55 - 0.1 * i, 3.55 - 0.1 * (i + 1)
        y0, y1 = 0.7 - 0.62 * i, 0.7 - 0.62 * (i + 1)
        sheet(m, [fr(h0 if i else 3.55, y0), fr(h1, y1)], lambda c: (-c.x, 0, 4.9 - c.z), cols[i], tex="glow")
    tw = lambda h, a, y: [(p[0], y, 4.9 + p[1]) for p in ngon(4, h * math.sqrt(2) / 1.0, turn=45 + a)]
    front(m, [(x, z) for x, _, z in fr(3.1, 0)], -2.4, "#2A2F9A", tex="glow")
    h, a = 3.05, 0
    for i, c in enumerate((cols[4], cols[0], WHITE, cols[2], YELA[0], cols[1], cols[4], WHITE)):
        q = tw(h, a, 0)
        front(m, [(p[0], p[2]) for p in q], -2.38 + 0.02 * i, c, tex="glow")
        a += 16
        h /= math.cos(rad(16)) + math.sin(rad(16))
        h *= 0.985
    # marquee light box
    mq = lambda x, b: (x, 3.0 + (b - 10.0) * 0.1, b)
    solid(m, [[(-4.6, 1.0, z0), (4.6, 1.0, z0), (4.6, y, z0), (-4.6, y, z0)] for z0, y in ((9.3, 2.0), (10.2, 3.1), (13.8, 3.45), (14.6, 2.7))], NAVY[0], tex="skin", c2=NAVY[1])
    keep(m)
    flat(m, frame(-4.2, 4.2, 10.5, 13.6), 0, YELA[0], up=(0, 1, 0), put=lambda x, b: (x, 3.17 + (b - 10.2) * 0.097, b), tex="glow")
    pixels(m, STAR, 0.32, lambda x, b: (x, 3.21 + (b + 12.05 - 10.2) * 0.097, b + 12.05), (0, 1, 0), {"a": REDA[0]}, tex="glow")
    for s in (-1, 1):
        pixels(m, ["a..", "aa.", "aaa", "aa.", "a.."], 0.4, lambda x, b: (s * (2.9 - x), 3.21 + (b + 12.05 - 10.2) * 0.097, b + 12.05), (0, 1, 0), {"a": BLUEA[0]}, tex="glow")
    for i in range(6):  # chasing bulbs round the light box
        for z, y in ((10.0, 3.0), (14.15, 3.15)):
            m.lathe((-3.75 + 1.5 * i, y, z), [(0.34, 0), (0.3, 0.25), (0, 0.42)], (SKYA, "#FFF2B0")[(i + (z > 12)) % 2], rot=(-90, 0, 0), sides=6, smooth=False, tex="glow")
    box(-3.4, 3.4, -3.6, 1.2, 14.6, 15.2, CREAMA)
    for i in range(5):
        c = (GREENA, YELA, REDA, YELA, GREENA)[i]
        box(-2.8 + 1.2 * i, -2.0 + 1.2 * i, -2.8, 0.4, 15.1, 15.5, c)

    m.piece("Extra", joint=(0, 3.4, 3.4))
    prof = [(1.95, 2.3), (4.6, 2.3), (5.7, 3.2), (5.6, 4.1), (1.95, 5.2)]
    side_plate(m, 0, prof, 9.0, NAVY[0], tex="skin", c2=NAVY[1])
    for s in (-1, 1):
        side_plate(m, s * 4.9, [(1.9, 2.0), (4.7, 2.0), (6.0, 3.1), (5.9, 4.4), (1.9, 5.6)], 0.9, REDA[0], tex="skin", c2=REDA[1])
    slope = math.degrees(math.atan2(-1.1, 3.65))
    with moved(m, loc=(0, 3.78, 4.65), rot=(slope, 0, 0)):
        chunk(m, rect(8.6, 3.5), -0.1, 0.12, CREAMA[0], ch=0.1, tex="skin", c2=CREAMA[1])
        decal(m, octo(3.4, 0.6, 3.0, -2.4, 0), 0.14, BLUEA[0], tex="skin", c2=BLUEA[1])
        m.lathe((-2.4, 0, 0.1), [(1.0, 0), (0.75, 0.35), (0.3, 0.45), (0.28, 1.7)], STEELA[0], sides=8, smooth=False, tex="metal", c2=STEELA[1])
        m.ball((-2.4, 0, 2.3), 0.95, REDA[0], detail=2, tex="skin", c2=REDA[1])
        for i, c in enumerate((REDA, YELA, GREENA, BLUEA, YELA, REDA)):
            x, y = 0.55 + 1.35 * (i % 3), 0.75 - 1.45 * (i // 3) + 0.25 * (i % 3) - 0.25
            m.lathe((x, y, 0.1), [(0.56, 0), (0.56, 0.25), (0.4, 0.42)], c[0], sides=8, smooth=False, tex="skin", c2=c[1])


@ride
def RideArcade(m):
    """Chunky pixel rocket with a saddle. Nose = +Y."""
    b = lambda x, y, z, w, d, h, c, tex="skin": m.box((x, y, z), (w, d, h), c[0], bevel=0.1 if w * d * h > 2.2 else 0, tex=tex, c2=c[1])
    b(0, -0.2, 1.5, 2.4, 5.0, 2.0, CREAMA)
    b(0, 2.75, 1.5, 1.9, 1.1, 1.6, REDA)
    b(0, 3.6, 1.5, 1.1, 0.8, 0.95, REDA)
    b(0, 2.2, 1.5, 2.55, 0.5, 2.15, BLUEA)
    b(0, -2.8, 1.5, 1.9, 0.7, 1.5, STEELA, "metal")
    for s in (-1, 1):
        b(s * 1.65, -1.6, 1.05, 1.0, 2.3, 0.7, REDA)
        b(s * 2.4, -2.2, 1.05, 0.8, 1.7, 0.7, REDA)
        b(s * 2.4, -3.2, 1.05, 0.6, 0.7, 0.55, YELA)
        pixels(m, [".aa.", "abba", "abba", ".aa."], 0.36, lambda x, z: (s * 1.23, x + 1.0, z + 1.55), (s, 0, 0), {"a": BLUEA[0], "b": SKYA}, tex="glow")
        b(s * 1.1, 1.55, 3.15, 0.5, 0.45, 0.45, YELA)
    b(0, 1.55, 2.9, 2.6, 0.4, 0.4, STEELA, "metal")
    b(0, -2.35, 2.9, 0.7, 1.4, 1.5, BLUEA)
    b(0, -2.75, 3.75, 0.7, 0.7, 0.7, BLUEA)
    b(0, -0.1, 2.62, 2.9, 2.4, 0.5, GREENA)
    b(0, -1.2, 2.95, 2.9, 0.5, 0.6, GREENA)
    for x, z in ((-0.5, 1.9), (0.5, 1.9), (-0.5, 1.0), (0.5, 1.0)):
        m.box((x, -3.35, z), (0.8, 0.7, 0.75), YELA[0], bevel=0, tex="glow")
    m.box((0, -3.9, 1.5), (0.9, 0.7, 0.9), REDA[0], bevel=0, tex="glow")
    b(0, 0.6, 0.35, 1.7, 2.6, 0.5, BLUEA)


# ====================================================================== Reef
WHALE = ("#3E93F0", "#2A4FC8")
BELLY = ("#FFF6E6", "#BFE4EE")
PLEAT = ("#A9D6F0", "#5C9CDC")
CORAL = ("#FF7B45", "#E22C5C")
PINKR = ("#FF7FB4", "#C93A9A")
SAND = ("#FFE2A0", "#E8B25C")
MINTR = ("#6FF0D4", "#2AA6B8")
VIOR = ("#9F78FF", "#5A34C8")


@gate({"mouth": [0, 1.3, 5.2], "radius": 3.6, "faces": "front", "mover": {"kind": "hinge", "axis": "x", "open": -80}, "seat": 1.28})
def GateReef(m):
    """Friendly whale that pokes its head out of the sand. Its pleated chin folds down as a ramp."""
    loft(m, [(pool(4, 14, 8.0, 0.06, 0, -0.4, 1.02, 0.98), 0), (pool(4, 14, 6.9, 0.06, 0, -0.9, 1.02, 0.9), 0.75)], SAND[0], tex="skin", c2=SAND[1])
    n = 16
    T = dict(loc=(0, 1.3, 5.2), rot=(-78, 0, 0))
    up = lambda a: -math.sin(rad(a))  # +1 at the crown of the head

    def ring(r, z, hood=0.0, tall=1.0, turn=0):
        out = []
        for i in range(n):
            a = turn + 360 * i / n
            u = max(up(a), 0)
            x, y = polar(r, a)
            out.append((x, y * (tall if up(a) > 0 else 1.0), z + hood * u**0.8))
        return out

    with moved(m, **T):
        rows = [ring(2.2, -7.4, 0, 0.8), ring(4.2, -5.6, 0, 0.9), ring(5.4, -2.8, 0, 1.0), ring(5.7, -0.4, 0.4, 1.02), ring(5.4, 0.7, 2.0, 0.98), ring(4.9, 1.0, 2.9, 0.9), ring(4.3, 0.75, 2.4, 1.0), ring(4.1, 0.6, 0.0), ring(3.5, -3.9)]
        solid(m, rows, WHALE[0], closed=True, tex="skin", c2=WHALE[1], smooth=True)
        # lips and gullet
        sheet(m, [ring(4.12, 0.62), ring(3.8, -1.4), ring(3.5, -3.4)], lambda c: (-c.x, -c.y, 0.3), PINKR[0], tex="glow")
        swirl(m, 3.75, -2.9, 0.7, [MINTR[0], "#FFFFFF", "#38B6F2"], core="#FFFFFF")
        solid(m, [ring(3.7, -3.85), ring(2.0, -4.4)], WHALE[0], tex="skin", c2=WHALE[1])
        # pale chin all round the lower lip
        for k, c in enumerate((BELLY, PLEAT)):
            low = [[(x * 1.012, y * 1.012, z + 0.03) for x, y, z in q] for q in (ring(5.3, -2.3), ring(5.7, -0.4), ring(5.4, 0.72), ring(4.9, 1.03), ring(4.2, 0.72))]
            sheet(m, low, lambda c: (c.x, c.y, 0) if c.z < 0.4 else (0, 0, 1), c[0], pick=lambda i, j: 0 <= i < n / 2 and i % 2 == k, tex="skin", c2=c[1], smooth=True)
    for s in (-1, 1):
        m.eye((s * 4.75, 1.7, 7.7), 0.95, look=(s * 0.55, 1, 0.45), iris="#2456C8", size=0.72)
        facedisc(m, (s * 5.35, 2.35, 5.6), (s, 0.9, 0.1), 8, 0.7, PINKR[0], sx=1.0, sy=0.7, tex="skin", c2=PINKR[1])
        # side fins rest on the sand
        with moved(m, loc=(s * 5.2, -1.2, 1.4), rot=(0, s * 14, 0)):
            loft(m, [(ccw([(0, 1.3), (s * 1.6, 1.2), (s * 3.1, -0.2), (s * 3.3, -1.7), (s * 1.7, -1.6), (0, -1.3)]), -0.35), (ccw([(0, 0.9), (s * 1.6, 0.8), (s * 2.7, -0.4), (s * 2.9, -1.4), (s * 1.6, -1.2), (0, -0.9)]), 0.35)], WHALE[0], tex="skin", c2=WHALE[1])
    # blowhole with a fountain
    m.lathe((0, -2.0, 10.5), [(1.2, -0.6), (1.0, 0.25), (0.6, 0.3)], WHALE[1], sides=8, smooth=False, tex="skin", c2="#1C358C")
    z2 = lambda a, b: (lambda t: a if round(t / 36) % 2 else b)
    solid(m, [ring3(10, r, z, y=-2.0) for r, z in ((0.5, 10.5), (0.4, 11.6), (0.8, 12.5), (z2(1.7, 1.3), z2(12.5, 12.8)), (z2(2.4, 1.6), z2(11.6, 13.0)), (z2(1.9, 1.5), z2(13.0, 13.3)), (0.8, 13.9))], "#C4F6FF", tex="glow", smooth=True)
    # tail rises behind
    m.tube([(0, -5.6, 0.4), (0, -7.0, 2.4), (0, -7.3, 5.0)], [1.5, 0.95, 0.55], WHALE[0], sides=7, curve=False, tex="skin", c2=WHALE[1])
    for s in (-1, 1):
        m.plate((0, -7.3, 0), [(0, 4.2), (s * 1.6, 5.0), (s * 3.4, 5.4), (s * 4.0, 7.2), (s * 2.0, 6.9), (0, 5.9)][:: s], 0.7, WHALE[0], bevel=0, tex="skin", c2=WHALE[1])
    # coral, star, barnacles
    for x, y, h, c in ((-6.6, 2.6, 2.6, CORAL), (-7.2, 1.6, 1.8, PINKR), (6.7, 2.8, 2.0, VIOR), (6.0, 3.8, 1.4, CORAL)):
        m.lathe((x, y, 0.3), [(0.45, 0), (0.62, h * 0.85), (0.3, h)], c[0], sides=6, smooth=False, tex="spots", c2=c[1], ts=2)
    with moved(m, loc=(2.9, -0.6, 10.15), rot=(-8, 31, 0)):
        flat(m, starpoly(1.0, k=0.5), -0.08, CORAL[0], tex="skin", c2=CORAL[1])

    M = Matrix.Translation(T["loc"]) @ Euler((rad(-78), 0, 0)).to_matrix().to_4x4()
    m.piece("Extra", joint=M @ Vector((0, 4.0, 1.0)))
    with moved(m, **T):
        R, cols, v = 4.08, 9, 5

        def dish(bulge, z0):
            rows = []
            for i in range(cols + 1):
                x = -R * math.cos(math.pi * (i + 0.15) / (cols + 0.3))
                h = math.sqrt(R * R - x * x)
                rows.append([(x, h * t, z0 + bulge * math.sqrt(max(0, 1 - (x * x + h * h * t * t) / R / R)) ** 0.8) for t in [math.sin(math.pi / 2 * (2 * k / v - 1)) for k in range(v + 1)]])
            return rows

        d = dish(2.3, 1.0)
        for k, c in enumerate((BELLY, PLEAT)):
            sheet(m, d, (0, 0, 1), c[0], wrap=False, pick=lambda i, j: j % 2 == k, tex="skin", c2=c[1], smooth=True)
        sheet(m, dish(0.9, 1.0), (0, 0, -1), PINKR[0], wrap=False, tex="skin", c2=PINKR[1], smooth=True)
        # tongue inside
        loft(m, [(turned(octo(3.4, 0.9, 4.6), 0, 0, 0.5), 0.8), (turned(octo(3.8, 0.9, 5.0), 0, 0, 0.5), 1.3)], "#FF5C86", tex="skin", c2="#D0306E")
        # end faces of the thin rim
        for i in (0, cols):
            patch(m, d[i][:], BELLY[0], up=(-1 if i == 0 else 1, 0, 0), tex="skin", c2=BELLY[1])
            patch(m, dish(0.9, 1.0)[i], BELLY[0], up=(1 if i == 0 else -1, 0, 0), tex="skin", c2=BELLY[1])


@ride
def RideReef(m):
    """Bubble scooter: a shell deck on four bubbles, handle in front, propeller behind."""
    p = [(-1.4, -2.9), (1.4, -2.9), (2.1, -2.0), (2.1, 1.7), (1.3, 3.0), (-1.3, 3.0), (-2.1, 1.7), (-2.1, -2.0)]
    loft(m, [(inset(p, 0.7), 0.35), (p, 0.75), (p, 1.05), (inset(p, 0.18), 1.25)], CORAL[0], tex="skin", c2=CORAL[1])
    decal(m, inset(p, 0.38), 1.275, BELLY[0], tex="skin", c2="#BDF7E2")
    ringpaint(m, 0, -0.1, 1.29, 0.95, 1.4, MINTR[0], n=10, lift=0, tex="skin", c2=MINTR[1])
    for s in (-1, 1):
        for y in (-1.6, 1.4):
            m.ball((s * 2.35, y, 0.85), 0.85, "#8FF0FF", detail=1, tex="glow")
            m.lathe((s * 2.35 + s * 0.35, y + 0.35, 1.58), [(0.26, -0.25), (0.22, 0.02)], "#FFFFFF", rot=aim((s * 0.45, 0.45, 1)), sides=5, smooth=False, tex="glow")
        m.tube([(0, 2.75, 4.5), (s * 0.9, 2.65, 4.7), (s * 1.6, 2.3, 4.6)], [0.22, 0.24, 0.3], VIOR[0], sides=6, curve=False, tex="skin", c2=VIOR[1])
        m.box((s * 0.55, -3.1, 0.95), (0.3, 1.0, 1.3), VIOR[0], bevel=0, tex="skin", c2=VIOR[1])
    m.tube([(0, 2.5, 1.0), (0, 2.9, 2.6), (0, 2.75, 4.55)], [0.5, 0.36, 0.3], MINTR[0], sides=6, curve=False, tex="skin", c2=MINTR[1])
    # scallop shell as wind shield, a pearl lamp
    fan = [polar(1.75, a, 0, 2.35) for a in range(-10, 191, 25)]
    with moved(m, loc=(0, 3.95, 0), rot=(14, 0, 0)):
        m.plate((0, 0, 0), [(-0.5, 1.4), (0.5, 1.4)] + fan, 0.3, PINKR[0], tex="skin", c2=PINKR[1])
        for k in range(0, 8):
            a, b = fan[k], fan[k + 1]
            w = lambda p, t, q: (0.3 * (1 - t) * p[0] / 1.75 + p[0] * t, 1.5 + (p[1] - 1.5) * t)
            if k % 2 == 0:
                for sd in (1, -1):
                    patch(m, [(x, sd * 0.16, z) for x, z in (w(a, 0.12, 0), w(b, 0.12, 0), w(b, 0.93, 0), w(a, 0.93, 0))], BELLY[0], up=(0, sd, 0), tex="skin", c2="#FFC4DC")
    m.ball((0, 3.75, 1.65), 0.5, "#FFF9E0", detail=1, tex="glow")
    for k in range(3):
        with moved(m, loc=(0, -3.55, 1.05), rot=(0, 120 * k, 0)):
            m.box((0, 0, 0.75), (0.6, 0.18, 1.25), SAND[0], rot=(0, 0, 35), bevel=0, tex="metal", c2=SAND[1])
    m.lathe((0, -3.4, 1.05), [(0.38, -0.3), (0.38, 0.2), (0.1, 0.5)], CORAL[0], rot=(90, 0, 0), sides=6, smooth=False, tex="skin", c2=CORAL[1])


# ====================================================================== Picnic
REDP = ("#F03C34", "#B0184C")
ROSEP = ("#FF9C88", "#F27A78")
CREAMP = ("#FFF2DC", "#F2C8A0")
WICK = ("#F4C074", "#C07834")
WICKD = ("#D08A40", "#94532C")
BLUEP = ("#3E8CF4", "#2450C0")
SUN = ("#FFCE30", "#F0801E")
GREENP = ("#7CCB46", "#1F8458")
JAM = ("#F0284A", "#8E0C44")


def lerpring(poly, k):
    """Split every edge of an outline: k = pieces per edge."""
    out = []
    for i, (a, b) in enumerate(zip(poly, poly[1:] + poly[:1])):
        for j in range(k[i % len(k)]):
            t = j / k[i % len(k)]
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


@gate({"mouth": [0, 0, 6.8], "radius": 3.6, "faces": "up", "mover": {"kind": "hinge", "axis": "x", "open": 108}, "seat": 1.3})
def GatePicnic(m):
    """Wicker basket with a chequered cloth over the rim and a woven lid."""
    k = (4, 2, 3, 2)
    P = lambda w, c, d: lerpring(octo(w, c, d), k)
    at = lambda p, z: [(x, y, z) for x, y in p]
    n = len(P(12, 2.4, 9.6))
    out = lambda c: (c.x, c.y * 1.3, 0)
    prof = [(10.2, 2.1, 7.8, 0.3), (11.0, 2.2, 8.6, 1.7), (11.7, 2.3, 9.3, 3.1), (12.3, 2.4, 9.9, 4.5), (12.6, 2.5, 10.2, 5.6)]
    # wall with the opening
    solid(m, [at(P(*prof[0][:3]), 0.3), at(P(*prof[-1][:3]), 5.6), at(P(12.4, 2.4, 10.0), 6.5), at(P(8.6, 2.4, 8.0), 6.5), at(P(8.0, 2.3, 7.4), 2.6), at(P(8.4, 2.3, 7.0), 0.3)], WICKD[0], closed=True, tex="wood", c2=WICKD[1])
    for j, (a, b) in enumerate(zip(prof, prof[1:])):  # raised weave, every other block
        for i in range(n):
            if (i + j) % 2 == 0 and j < 3:
                r0, r1 = P(*a[:3]), P(*b[:3])
                q = [(*r0[i], a[3] + 0.06), (*r0[(i + 1) % n], a[3] + 0.06), (*r1[(i + 1) % n], b[3] - 0.06), (*r1[i], b[3] - 0.06)]
                c = sum((Vector(p) for p in q), Vector()) / 4
                slab(m, q, out(c), 0.34, WICK[0], k=0.86, tex="wood", c2=WICK[1])
    hoop(m, [(octo(9.6, 2.0, 7.2), 0), (octo(11.0, 2.3, 8.6), 0), (octo(11.0, 2.3, 8.6), 0.5), (octo(9.6, 2.0, 7.2), 0.6)], WICKD[0], tex="wood", c2=WICKD[1])
    # gingham cloth
    low = [4.0 if i % 2 else 4.9 for i in range(n)]
    e = P(13.5, 2.7, 11.1)
    rows = [at(P(8.3, 2.3, 7.7), 5.0), at(P(8.5, 2.4, 7.9), 6.62), at(P(10.6, 2.5, 9.0), 6.85), at(P(12.6, 2.5, 10.2), 6.62), at(P(13.2, 2.6, 10.8), 5.7), [(x, y, z) for (x, y), z in zip(e, low)]]
    up = lambda c: (c.x, c.y, 0.3) if c.z < 6.3 and abs(c.x) + abs(c.y) > 5.6 and max(abs(c.x) / 6.0, abs(c.y) / 4.75) > 1 else ((-c.x, -c.y, 0.1) if max(abs(c.x) / 4.3, abs(c.y) / 4.0) < 1.0 else (0, 0, 1))
    for c, f in ((REDP, lambda i, j: i % 2 == 0 and j % 2 == 0), (ROSEP, lambda i, j: (i + j) % 2 == 1), (CREAMP, lambda i, j: i % 2 == 1 and j % 2 == 1)):
        sheet(m, rows, up, c[0], pick=f, tex="cloth", c2=c[1], ts=1.2)
    liner(m, 12, [(4.6, 5.1), (4.3, 2.9)], "#FF6A5C", tex="glow")
    swirl(m, 4.4, 3.4, 0.7, [JAM[0], "#FFFFFF", SUN[0]], core="#FFFBE0")
    for s in (-1, 1):  # side handles
        m.tube([(s * 6.1, -1.7, 4.3), (s * 7.5, -1.5, 4.9), (s * 8.0, 0, 5.2), (s * 7.5, 1.5, 4.9), (s * 6.1, 1.7, 4.3)], 0.4, WICK[0], sides=5, curve=False, tex="wood", c2=WICK[1])
        m.box((s * 2.0, -5.35, 6.75), (0.9, 0.7, 0.7), SUN[0], bevel=0.1, tex="metal", c2=SUN[1])
    # food beside the basket
    m.lathe((-5.4, 6.0, 1.35), [(0.1, -1.35), (0.95, -0.4), (1.25, 0.45), (0.85, 1.1), (0, 1.2)], JAM[0], rot=(0, 14, 0), sides=8, tex="spots", c2=SUN[0], ts=2.6)
    m.cone((-5.1, 6.0, 2.75), 1.05, 0.5, GREENP[0], rot=(0, 14, 0), sides=5, tex="leaf", c2=GREENP[1], smooth=False)
    with moved(m, loc=(5.3, 6.1, 0), rot=(0, 0, 28)):
        tri = lambda z: [(-1.6, -0.9, z), (1.6, -0.9, z), (0, 1.5, z)]
        for z0, z1, c, g in ((0, 0.45, CREAMP, 0), (0.45, 0.65, GREENP, -1), (0.65, 0.95, SUN, 0), (0.95, 1.4, CREAMP, 0)):
            s = 1.08 if g else 1.0
            solid(m, [[(x * s, y * s, z) for x, y, z in tri(z0)], [(x * s, y * s, z) for x, y, z in tri(z1)]], c[0], tex="skin", c2=c[1])

    m.piece("Extra", joint=(0, -5.35, 7.05))
    L = lambda w, c, d, z: at(P(w, c, d), z)
    lid = [L(12.4, 2.4, 10.1, 6.95), L(12.8, 2.5, 10.5, 7.2), L(12.8, 2.5, 10.5, 7.65), L(9.8, 1.9, 7.7, 8.5), L(6.4, 1.2, 4.6, 9.0)]
    solid(m, lid, WICKD[0], tex="wood", c2=WICKD[1])
    for j, (a, b) in enumerate(((lid[2], lid[3]), (lid[3], lid[4]))):
        for i in range(n):
            if (i + j) % 2 == 0:
                q = [a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]]
                c = sum((Vector(p) for p in q), Vector()) / 4
                if j:
                    patch(m, [tuple(c + (Vector(p) - c) * 0.93 + Vector((0, 0, 0.05))) for p in q], WICK[0], tex="wood", c2=WICK[1])
                else:
                    slab(m, q, (c.x * 0.3, c.y * 0.3, 2.5), 0.22, WICK[0], k=0.88, tex="wood", c2=WICK[1])
    decal(m, octo(5.4, 1.0, 3.7), 9.04, REDP[0], tex="cloth", c2=REDP[1])
    m.tube([(-1.9, 0, 8.9), (-1.5, 0, 9.9), (1.5, 0, 9.9), (1.9, 0, 8.9)], 0.36, BLUEP[0], sides=6, curve=False, tex="skin", c2=BLUEP[1])
    belt(m, [((0, 2.2, 9.0), (0, 0.2, 1)), ((0, 3.85, 8.5), (0, 0.45, 1)), ((0, 5.3, 7.6), (0, 1, 0.7)), ((0, 5.7, 6.4), (0, 1, 0))], (1, 0, 0), 1.3, 0.36, BLUEP[0], tex="skin", c2=BLUEP[1])
    m.box((0, 6.0, 6.75), (1.8, 0.6, 1.0), SUN[0], bevel=0, tex="metal", c2=SUN[1])


@ride
def RidePicnic(m):
    """Slice of watermelon: broad rind behind, tip ahead (blunt), flat red top."""
    # the wedge as a stack: rind shell behind, flesh, pale line
    w = 24
    A = [polar(7.1, a, 0, 3.7) for a in range(-90 - w, -90 + w + 1, 8)]
    flesh = [polar(6.3, a, 0, 3.7) for a in range(-90 - w, -90 + w + 1, 8)] + [(1.6, 2.9), (1.0, 3.5), (-1.0, 3.5), (-1.6, 2.9)]
    loft(m, [(inset(flesh, 0.25), 0.12), (flesh, 0.45), (flesh, 1.15), (inset(flesh, 0.12), 1.3)], "#FF4B55", tex="skin", c2="#E01E58")
    B = lambda r: [polar(r, a, 0, 3.7) for a in [-90 + (w + 2) * (2 * i / 8 - 1) for i in range(9)]]
    for r0, r1, z0, z1, c in ((6.2, 6.62, 0.08, 1.34, CREAMP), (6.55, 7.25, 0.0, 1.42, GREENP)):
        a, b = B(r0), B(r1)
        loft(m, [(ccw(b + a[::-1]), z0), (ccw(b + a[::-1]), z1)], c[0], tex="skin", c2=c[1])
        keep(m)
    for i, a in enumerate((-111, -97, -83, -69)):
        decal(m, [polar(6.62, a - 2, 0, 3.7), polar(6.62, a + 2, 0, 3.7), polar(7.2, a + 3, 0, 3.7), polar(7.2, a - 3, 0, 3.7)], 1.44, "#2E8E4A", tex="skin")
        q = [(*polar(7.27, a - 3, 0, 3.7), 0.1), (*polar(7.27, a + 3, 0, 3.7), 0.1), (*polar(7.27, a + 3, 0, 3.7), 1.36), (*polar(7.27, a - 3, 0, 3.7), 1.36)]
        patch(m, q, "#2E8E4A", up=(*polar(1, a), 0), tex="skin")
    for x, y, t in ((-1.5, -1.5, 15), (0, -1.75, 0), (1.5, -1.5, -15), (-0.85, -0.2, 8), (0.85, -0.2, -8), (0, 1.2, 0)):
        with moved(m, loc=(x, y, 1.33), rot=(0, 0, t)):
            m.lathe((0, 0, -0.04), [(0.24, 0), (0.12, 0.1)], "#4A2030", sides=6, smooth=False, tex="skin") if False else None
            flat(m, [(0, 0.42), (-0.22, -0.02), (-0.16, -0.26), (0.16, -0.26), (0.22, -0.02)], 0.0, "#4A1C30", tex="skin")
    # seeds on the cut sides, a cocktail umbrella as flag, bubbles of juice underneath
    m.tube([(-1.6, -2.6, 1.0), (-1.6, -2.7, 4.6)], 0.13, CREAMP[0], sides=5, curve=False, tex="wood", c2=WICK[1])
    m.lathe((-1.6, -2.68, 4.1), [(1.5, 0), (1.42, -0.0), (0, 0.8)][0::2], BLUEP[0], sides=8, smooth=False, tex="cloth", c2=BLUEP[1])
    for k in range(4):
        a = 90 * k
        q = [(*polar(1.5, a), 0.03), (*polar(1.5, a + 45), 0.03), (0, 0, 0.83)]
        patch(m, [(-1.6 + x, -2.68 + y, 4.1 + z) for x, y, z in q], CREAMP[0], up=(*polar(1, a + 22), 1), tex="cloth", c2=CREAMP[1])


# ====================================================================== Swamp
IRONS = ("#8F80D6", "#4E3E9E")
GOLDS = ("#FFCB3E", "#F08C2A")
BREW = ("#BEFA3E", "#4CD040")
BARK = ("#B0805E", "#6A4454")
PLANKS = ("#F3CB8C", "#C08350")
MOSS = ("#94CE40", "#2E9158")
PURP = ("#A862E8", "#5C2FA4")
RUST = ("#FF8A3A", "#D0403C")


@gate({"mouth": [0, 0, 7.6], "radius": 3.6, "faces": "up", "mover": {"kind": "spin", "axis": "z"}, "seat": 2.36})
def GateSwamp(m):
    """Witch's cauldron over a log fire. The big spoon stirs by itself."""
    n = 16
    vessel(m, n, [(3.0, 1.9), (4.9, 2.7), (5.8, 4.2), (5.4, 5.8), (4.6, 6.5), (5.1, 6.9), (5.1, 7.4), (4.9, 7.6), (4.0, 7.6), (3.85, 6.6), (3.9, 3.4)], IRONS[0], tex="metal", c2=IRONS[1])
    drum(m, 0, 0, [(2.2, 1.4), (3.3, 2.0)], IRONS[0], n=n, tex="metal", c2=IRONS[1])
    liner(m, n, [(3.98, 7.58), (3.84, 6.4), (3.9, 3.8)], "#7FD83A", tex="glow")
    swirl(m, 4.0, 4.3, 0.8, [BREW[0], "#58D84A", "#F4FFA8"], core="#FFFFF0")
    # brew boils over
    k = 20
    low = [6.7, 5.3, 6.6, 3.5, 6.2, 6.7, 4.6, 6.6, 5.6, 6.7, 3.7, 6.5, 6.7, 5.0, 6.6, 4.1, 6.6, 6.7, 4.4, 6.5]
    lo = lambda a: low[round(a / 18) % k]
    rr = lambda z: 5.42 if z > 6.3 else 5.75 if z > 5.2 else 6.12
    solid(m, [ring3(k, lambda a: rr(lo(a)), lo), ring3(k, 5.42, 6.95), ring3(k, 5.2, 7.75), ring3(k, 3.98, 7.75), ring3(k, 3.7, 6.7), ring3(k, lambda a: rr(lo(a)) - 0.4, lo)], BREW[0], closed=True, tex="goo", c2=BREW[1], smooth=True)
    # gold band, ring handles
    sheet(m, [ring3(n, 5.9, 3.95), ring3(n, 6.02, 4.0), ring3(n, 5.94, 4.55), ring3(n, 5.7, 4.6)], lambda c: (c.x, c.y, 0.1), GOLDS[0], tex="metal", c2=GOLDS[1])
    for s in (-1, 1):
        m.torus((s * 6.3, 0, 4.9), 1.15, 0.28, GOLDS[0], rot=(90, 0, s * 12), sides=8, ring=4, tex="metal", c2=GOLDS[1], smooth=False)
        m.box((s * 5.6, 0, 5.9), (1.3, 1.1, 0.7), IRONS[0], bevel=0, tex="metal", c2=IRONS[1])
    # fire: stones, logs, flames
    for k in range(6):
        a = 60 * k + 10
        rock(m, k + 3, *polar(7.3, a), 1.15, 1.2 + 0.3 * (k % 2), ("#A89AC8", "#8C80B4")[k % 2], n=6, tex="stone", c2="#5A4C88", ts=1.4)
    for k in range(5):
        a = 72 * k + 54
        p, q = polar(7.4, a), polar(1.5, a + 14)
        m.tube([(*p, 0.7), (*q, 1.3)], [0.72, 0.62], BARK[0], sides=6, curve=False, tex="wood", c2=BARK[1], smooth=False)
        facedisc(m, (*polar(7.43, a), 0.68), (*polar(1, a), 0.05), 6, 0.55, PLANKS[0], tex="wood", c2=PLANKS[1])
        for j, (r, h, c) in enumerate(((5.3, 3.0, RUST[0]), (4.4, 2.2, "#FFD83A"))):
            tongue(m, (*polar(r, a + 36 + 14 * j), 0.1), h, 0.85, c, tip=polar(0.5, a + 36), sides=5)
    # toadstools
    for x, y, h in ((-6.2, 5.2, 1.5), (-5.2, 6.2, 1.0)):
        m.tube([(x, y, 0), (x, y, h)], [0.4, 0.3], PLANKS[0], sides=5, curve=False, tex="skin")
        m.lathe((x, y, h), [(0.95, -0.1), (0.75, 0.45), (0, 0.8)], PURP[0], sides=7, smooth=False, tex="spots", c2="#FFD0F4", ts=2.4)

    m.piece("Extra", joint=(0, 0, 7.4))
    a, b = Vector((-0.6, -1.1, 4.7)), Vector((-2.9, -5.2, 13.4))
    d = (b - a).normalized()
    m.tube([a, a + (b - a) * 0.5, b], [0.42, 0.36, 0.46], PLANKS[0], sides=6, curve=False, tex="wood", c2=PLANKS[1], smooth=False)
    m.lathe(a, [(0.5, 0.35), (1.15, 0.0), (1.3, -0.45), (0.8, -0.9), (0.1, -1.0)], PLANKS[0], rot=aim(d), sides=8, tex="wood", c2=PLANKS[1])
    m.lathe(b, [(0.5, -0.25), (0.85, 0.1), (0.85, 0.5), (0.4, 0.95)], PURP[0], rot=aim(d), sides=7, smooth=False, tex="skin", c2=PURP[1])
    for t in (0.72, 0.8):
        m.lathe(a + (b - a) * t, [(0.55, -0.2), (0.6, 0.2)], GOLDS[0], rot=aim(d), sides=6, smooth=False, tex="metal", c2=GOLDS[1])


@ride
def RideSwamp(m):
    """Witch's broom, handle ahead, bound straw makes the seat."""
    m.tube([(0, 4.6, 2.35), (0.12, 3.4, 1.85), (-0.05, 1.9, 1.6), (0, 0.8, 1.5), (0, -1.5, 1.6)], [0.3, 0.36, 0.36, 0.42, 0.42], "#D08A54", sides=6, curve=False, tex="wood", c2=BARK[1], smooth=False)
    m.ball((0, 4.5, 2.35), 0.42, PURP[0], detail=1, tex="skin", c2=PURP[1])
    # seat: a flat bale with straps
    chunk(m, octo(3.2, 0.6, 2.4), 0.95, 2.1, GOLDS[0], ch=0.45, drop=0.45, tex="fur", c2=GOLDS[1], ts=1.4)
    loft(m, [(octo(2.3, 0.5, 1.7), 0.55), (octo(3.2, 0.6, 2.4), 1.0)], GOLDS[0], tex="fur", c2=GOLDS[1])
    chunk(m, octo(2.8, 0.4, 1.9), 2.0, 2.35, PURP[0], ch=0.22, tex="cloth", c2=PURP[1])
    # brush: fat bundles that fan out
    for x, z, w, c in ((0, 2.0, 0.9, GOLDS), (-1.0, 1.75, 0.85, PLANKS), (1.0, 1.75, 0.85, PLANKS), (-0.6, 1.0, 0.85, GOLDS), (0.6, 1.0, 0.85, GOLDS)):
        m.tube([(x * 0.55, -1.1, 1.55 + (z - 1.55) * 0.5), (x * 0.75, -1.9, 1.55 + (z - 1.55) * 0.8), (x * 1.5, -3.0, 1.55 + (z - 1.55) * 1.5), (x * 1.75, -3.9, 1.6 + (z - 1.55) * 1.9)], [w * 0.6, w * 0.55, w, w * 0.72], c[0], sides=6, curve=False, tex="fur", c2=GOLDS[1], ts=1.3, smooth=False)
    m.lathe((0, -1.75, 1.55), [(1.2, -0.25), (1.35, 0), (1.2, 0.25)], PURP[0], rot=(90, 0, 0), sides=8, smooth=False, tex="cloth", c2=PURP[1])
    # foot pegs and lantern
    for s in (-1, 1):
        m.tube([(0, 1.0, 1.2), (s * 2.1, 1.0, 0.8)], [0.24, 0.3], "#D08A54", sides=5, curve=False, tex="wood", c2=BARK[1])
    m.tube([(0.1, 3.3, 1.8), (0.1, 3.3, 1.0)], 0.12, IRONS[1], sides=4, curve=False, tex="metal")
    m.lathe((0.1, 3.3, 0.1), [(0.3, 0), (0.5, 0.2), (0.5, 0.7), (0.15, 1.0)], BREW[0], sides=6, smooth=False, tex="glow")


# ====================================================================== Wreck
STEELW = ("#6C86C6", "#34458E")
GOLDW = ("#FFC93A", "#E0762A")
REDW = ("#EE3F3A", "#A51C48")
DECK = ("#A8C0CC", "#5E7E98")
DECK2 = ("#8CA8BC", "#4E6C8C")
OAK = ("#C87C46", "#7E3E30")
SEA = ("#45E6E0", "#1C8FD0")


@gate({"mouth": [0, 1.4, 7.4], "radius": 3.6, "faces": "up", "mover": {"kind": "hinge", "axis": "x", "open": 108}, "seat": 3.75})
def GateWreck(m):
    """Ship's cannon that points steeply up out of a broken deck."""
    q = random.Random(4)
    # broken deck planks with ragged ends
    for i in range(8):
        x0 = -8.0 + 2 * i
        a, b = -7.4 + q.uniform(-0.5, 1.6), 7.4 - q.uniform(-0.5, 2.2)
        j = q.uniform(-0.5, 0.5)
        c = (DECK, DECK2)[i % 2]
        loft(m, [([(x0 + 0.1, a), (x0 + 1.0, a + j), (x0 + 1.9, a), (x0 + 1.9, b), (x0 + 1.0, b + 0.8 * (1 if j > 0 else -1)), (x0 + 0.1, b)], 0), ([(x0 + 0.2, a + 0.1), (x0 + 1.0, a + j + 0.1), (x0 + 1.8, a + 0.1), (x0 + 1.8, b - 0.1), (x0 + 1.0, b + 0.8 * (1 if j > 0 else -1) - 0.1), (x0 + 0.2, b - 0.1)], 0.6 + 0.12 * (i % 2))], c[0], tex="wood", c2=c[1])
    for a, h in ((20, 2.8), (62, 1.9), (118, 2.2), (160, 2.6), (205, 2.4), (335, 2.2)):  # splinters bent up round the hole
        d = Vector((*polar(1, a), 0))
        s = Vector((-d.y, d.x, 0))
        p = d * 5.9
        rings = [[tuple(p - s * 0.8), tuple(p + s * 0.8), tuple(p + s * 0.8 + d * 0.5), tuple(p - s * 0.8 + d * 0.5)], [tuple(p + d * 1.0 + s * u + Vector((0, 0, h)) + d * v) for u, v in ((-0.25, 0), (0.25, 0), (0.25, 0.3), (-0.25, 0.3))]]
        solid(m, rings, DECK[0], tex="wood", c2=DECK[1])
    n = 14
    T = dict(loc=(0, -2.0, 0.5), rot=(-26, 0, 0))
    with moved(m, **T):
        sheet(m, [ring3(n, q, z) for q, z in ((5.0, -1.2), (5.0, 1.6), (4.5, 2.1), (4.2, 5.4), (4.8, 6.0), (4.8, 7.4), (4.5, 7.7), (3.72, 7.7))], lambda c: (c.x, c.y, 0.1 if c.z < 7.5 else 50), STEELW[0], tex="metal", c2=STEELW[1])
        for r0, z0, z1 in ((5.0, 0.9, 1.7), (4.32, 3.6, 4.3), (4.8, 6.4, 7.1)):
            sheet(m, [ring3(n, q, z) for q, z in ((r0 - 0.1, z0), (r0 + 0.32, z0 + 0.1), (r0 + 0.32, z1 - 0.1), (r0 - 0.1, z1))], lambda c, zm=(z0 + z1) / 2: (c.x, c.y, (c.z - zm) * 8), GOLDW[0], tex="metal", c2=GOLDW[1])
        liner(m, n, [(3.74, 7.68), (3.66, 5.5), (3.6, 3.8)], "#2C9BE0", tex="glow")
        swirl(m, 3.8, 4.3, 0.8, [SEA[0], "#FFFFFF", "#2A9CF0"], core="#FFFFFF")
        for s in (-1, 1):
            m.lathe((s * 4.0, 0, 3.0), [(1.0, 0), (1.0, s * 2.5), (0.7, s * 2.8)], GOLDW[0], rot=(0, 90, 0), sides=8, smooth=False, tex="metal", c2=GOLDW[1])
            m.box((s * 1.7, -4.75, 7.45), (0.9, 0.9, 0.9), STEELW[0], bevel=0.1, tex="metal", c2=STEELW[1])
    # red carriage cheeks on wheels
    for s in (-1, 1):
        side_plate(m, s * 6.1, [(-5.4, 1.0), (4.6, 1.0), (4.6, 2.6), (2.6, 2.9), (2.0, 4.1), (-2.0, 4.1), (-2.6, 2.9), (-5.4, 2.6)], 1.0, REDW[0], tex="wood", c2=REDW[1])
        for y in (-3.8, 3.2):
            wheel(m, s * 7.1, y, 1.6, 1.6, 0.9, OAK, GOLDW)
    # cannon balls and a rope
    for p in ((-3.3, 6.5, 1.35), (-1.7, 6.9, 1.35)):
        m.ball(p, 0.82, "#7D8CC0", detail=1, tex="metal", c2="#3C487E", smooth=True)
    m.torus((3.4, 6.9, 1.05), 0.95, 0.42, "#F0CC8C", sides=9, ring=4, tex="cloth", c2="#B87C44")

    M = Matrix.Translation(T["loc"]) @ Euler((rad(-26), 0, 0)).to_matrix().to_4x4()
    m.piece("Extra", joint=M @ Vector((0, -4.75, 7.95)))
    with moved(m, **T):
        vessel(m, n, [(3.7, 7.78), (4.75, 7.78), (4.75, 8.25), (4.5, 8.5), (3.7, 8.5)], GOLDW[0], tex="metal", c2=GOLDW[1])
        drum(m, 0, 0, [(3.8, 7.78), (3.8, 8.25)], REDW[0], n=n, tex="wood", c2=REDW[1])
        for a, r, c in ((0, 3.3, "#FFF3D8"), (45, 2.1, GOLDW[0])):  # compass rose
            flat(m, starpoly(r, n=4, k=0.3, turn=90 + a), 8.31 if a == 0 else 8.28, c, tex="skin", c2=GOLDW[1])
        m.lathe((0, 0, 8.2), [(0.75, 0), (0.75, 0.35), (0.4, 0.6)], STEELW[0], sides=8, smooth=False, tex="metal", c2=STEELW[1])
        for a in range(45, 360, 90):
            stud(m, (*polar(4.15, a), 8.48), (0, 0, 1), 0.36, 0.28, "#FFE58A")
        m.box((0, -4.75, 8.0), (2.2, 0.9, 0.7), GOLDW[0], bevel=0.1, tex="metal", c2=GOLDW[1])
        m.torus((0, 4.95, 8.05), 0.7, 0.2, STEELW[0], sides=8, ring=4, tex="metal", c2=STEELW[1], smooth=False)


@ride
def RideWreck(m):
    """Rum barrel on its side with a saddle, oar rests and a small bow light."""
    n = 10
    with moved(m, loc=(0, 0, 1.75), rot=(-90, 0, 0)):
        m.lathe((0, 0, 0), [(1.3, -3.0), (1.3, -2.95), (1.62, -1.6), (1.75, 0), (1.62, 1.6), (1.3, 2.95), (1.3, 3.0)][0::1], OAK[0], sides=n, smooth=False, tex="wood", c2=OAK[1])
        for z, r in ((-2.5, 1.45), (-1.35, 1.7), (1.35, 1.7), (2.5, 1.45)):
            m.lathe((0, 0, z), [(r - 0.1, -0.26), (r + 0.1, -0.2), (r + 0.1, 0.2), (r - 0.1, 0.26)], GOLDW[0], sides=n, smooth=False, tex="metal", c2=GOLDW[1])
        for s in (-1, 1):
            m.lathe((0, 0, s * 2.95), [(1.0, 0), (0.95, s * 0.14)], "#E8A868", sides=n, smooth=False, tex="wood", c2=OAK[1])
    m.lathe((0, 3.05, 1.75), [(0.5, 0), (0.4, 0.55), (0.0, 0.75)], REDW[0], rot=(-90, 0, 0), sides=6, smooth=False, tex="skin", c2=REDW[1])
    chunk(m, octo(3.0, 0.5, 2.3), 3.05, 3.75, REDW[0], ch=0.35, drop=0.3, tex="cloth", c2=REDW[1])
    belt(m, [((-1.74, 0, 1.7), (-1, 0, 0)), ((-1.36, 0, 2.9), (-1, 0, 0.6)), ((-0.9, 0, 3.3), (-0.4, 0, 1))], (0, 1, 0), 0.8, 0.2, "#F0CC8C", tex="cloth", c2="#B87C44")
    belt(m, [((1.74, 0, 1.7), (1, 0, 0)), ((1.36, 0, 2.9), (1, 0, 0.6)), ((0.9, 0, 3.3), (0.4, 0, 1))], (0, 1, 0), 0.8, 0.2, "#F0CC8C", tex="cloth", c2="#B87C44")
    # two planks as skids, little steering wheel
    for s in (-1, 1):
        loft(m, [(rect(0.7, 6.0, s * 1.35, -0.1), 0.0), (rect(0.7, 6.6, s * 1.35, 0.1), 0.55)], DECK[0], tex="wood", c2=DECK[1])
        m.box((s * 1.2, 0, 0.7), (0.9, 3.2, 0.6), DECK2[0], bevel=0, tex="wood", c2=DECK2[1])
    m.tube([(0, 1.9, 3.0), (0, 1.9, 4.3)], 0.2, OAK[0], sides=5, curve=False, tex="wood", c2=OAK[1])
    m.torus((0, 1.85, 4.5), 0.85, 0.17, GOLDW[0], rot=(68, 0, 0), sides=8, ring=4, tex="metal", c2=GOLDW[1], smooth=False)
    for k in range(3):
        with moved(m, loc=(0, 1.85, 4.5), rot=(68, 0, 0)):
            m.box((0, 0, 0), (2.4, 0.2, 0.2), OAK[0], rot=(0, 0, 60 * k), bevel=0, tex="wood", c2=OAK[1])


# ====================================================================== Sundae
STRAW = ("#FF86AC", "#E94E92")
VANI = ("#FFF2CC", "#FFD68C")
MINTS = ("#74E6C0", "#22AEA8")
CHOCO = ("#99573C", "#5E2A3C")
WAFF = ("#F0A650", "#C8662C")
WAFFD = ("#C46A2E", "#8E4028")
WAFE = ("#FFD084", "#F09A46")
CHERRY = ("#F2264C", "#A20A62")
CREAMS = ("#FFFAF2", "#FFD9E4")
SPRINK = ("#FFD63A", "#6FA2FA", "#F2264C", "#74E6C0")


def scoop(m, x, y, r, h, pair, seed, n=12, skirt=True, **kw):
    """Ball of ice cream with a ruffled foot."""
    q = random.Random(seed)
    f = [q.uniform(1.04, 1.2) for _ in range(n)]
    prof = [(1.0, 0.0), (1.0, 0.16), (0.93, 0.3), (0.98, 0.42), (0.82, 0.74), (0.45, 0.95)]
    rows = []
    for k, (a, b) in enumerate(prof):
        rows.append([(*polar(r * a * (f[i] if k < 2 else 1), 360 * i / n, x, y), h * b) for i in range(n)])
    return solid(m, rows, pair[0], tex="skin", c2=pair[1], smooth=True, ts=1.2, **kw)


@gate({"mouth": [0, -0.6, 8.2], "radius": 3.6, "faces": "up", "mover": {"kind": "hinge", "axis": "x", "open": 108}, "seat": 2.2})
def GateSundae(m):
    """Waffle cone set like a funnel into a hill of ice cream, closed by a wafer fan."""
    scoops = ((0, -0.6, 6.4, 6.0, STRAW, 1, 14), (-4.7, 3.6, 3.1, 3.6, MINTS, 2, 10), (4.6, 3.9, 3.3, 4.0, VANI, 5, 10))
    n = 16
    with moved(m, loc=(0, -0.6, 0)):
        # the hill is a ring so that the cone's bottom stays open
        q = random.Random(9)
        f = [q.uniform(1.0, 1.13) for _ in range(n)]
        hill = [(6.7, 0.0, 1), (6.7, 0.9, 1), (6.2, 1.7, 0), (6.5, 2.6, 0), (5.9, 4.6, 0), (4.6, 5.9, 0), (3.2, 5.6, 0), (3.2, 0.0, 0)]
        solid(m, [[(*polar(r * (f[i] if w else 1), 360 * i / n), z * 0.84) for i in range(n)] for r, z, w in hill], STRAW[0], closed=True, tex="skin", c2=STRAW[1], smooth=True, ts=1.2)
        # cone
        vessel(m, n, [(3.6, 4.0), (4.75, 7.9), (4.75, 8.2), (4.1, 8.2), (3.4, 4.0)], WAFF[0], tex="skin", c2=WAFF[1])
        vessel(m, n, [(4.5, 7.75), (5.05, 7.8), (5.1, 8.3), (4.85, 8.55), (4.05, 8.55), (4.05, 7.75)], WAFE[0], tex="skin", c2=WAFE[1])
        liner(m, n, [(4.08, 8.5), (3.75, 6.4), (3.45, 4.4)], WAFF[0], tex="glow")
        inr = lambda z: 3.45 + (z - 4.4) * 0.153 - 0.05
        our = lambda z: 3.6 + (z - 4.0) * 0.295 + 0.05
        for rf, z0, z1, side in ((inr, 4.7, 8.4, -1), (our, 5.2, 7.8, 1)):
            for k in range(12):
                for w in (-1, 1):
                    pts = []
                    for t in (0, 1):
                        a = 30 * k + w * 30 * t
                        z = z0 + (z1 - z0) * t
                        pts.append([(*polar(rf(z), a + e), z) for e in (-2.6, 2.6)])
                    patch(m, [pts[0][0], pts[0][1], pts[1][1], pts[1][0]], WAFFD[0], up=(*(Vector(polar(side, 30 * k + w * 15))), 0.1), tex="skin", c2=WAFFD[1])
        swirl(m, 3.7, 4.9, 0.8, [STRAW[0], "#FFFFFF", MINTS[0]], core="#FFFFFF")
        # chocolate sauce over the shoulders of the hill
        long = {1: 2.5, 4: 2.1, 6: 3.0, 9: 2.4, 11: 2.9, 14: 2.3}
        H = [(3.9, 6.0), (4.6, 6.0), (5.9, 4.7), (6.55, 2.7), (6.3, 1.7)]

        def on(t, off):
            i = min(int(t), 3)
            (r0, z0), (r1, z1) = H[i], H[i + 1]
            return r0 + (r1 - r0) * (t - i) + off, (z0 + (z1 - z0) * (t - i) + off * 0.5) * 0.84

        rows = []
        for u, off in ((0, 0.05), (0.3, 0.3), (0.65, 0.34), (0.93, 0.3), (1, 0.0)):
            rows.append([(*polar(on(long.get(i, 1.15) * u, off)[0], 360 * i / n), on(long.get(i, 1.15) * u, off)[1]) for i in range(n)])
        sheet(m, rows, lambda c: (c.x, c.y, 4), CHOCO[0], tex="goo", c2=CHOCO[1], smooth=True)
        for s in (-1, 1):
            m.box((s * 1.7, -5.3, 8.15), (1.0, 1.0, 0.8), CHOCO[0], bevel=0.12, tex="skin", c2=CHOCO[1])
    for x, y, r, h, c, sd, k in scoops[1:]:
        scoop(m, x, y, r, h, c, sd, k)
    # cherry on the vanilla, cream dab under it, wafer roll in the mint
    m.lathe((4.6, 3.9, 3.7), [(1.3, -0.3), (1.35, 0.1), (0.7, 0.6)], CREAMS[0], sides=8, tex="skin", c2=CREAMS[1])
    m.ball((4.6, 3.9, 4.9), 1.0, CHERRY[0], detail=2 if False else 1, tex="skin", c2=CHERRY[1])
    m.tube([(4.6, 3.9, 5.7), (4.9, 3.8, 6.6), (5.6, 3.7, 7.1)], 0.14, "#5DBB46", sides=4, curve=False, tex="skin")
    m.tube([(-4.8, 3.6, 2.6), (-6.3, 4.4, 6.0)], 0.62, WAFE[0], sides=7, curve=False, tex="stripes", c2=CHOCO[0], ts=2.0, smooth=False)
    k = 0
    for x, y, r, h, *_ in scoops[1:]:  # sprinkles
        for a in (60, 100, 145, 20):
            d = Vector((*polar(0.75, a), 0.7))
            p = Vector((x, y, h * 0.55)) + Vector((*polar(r * 0.86, a), h * 0.12))
            m.box(p, (0.75, 0.26, 0.26), SPRINK[k % 4], rot=(0, 0, a * 3), bevel=0, tex="glow")
            k += 1

    m.piece("Extra", joint=(0, -5.75, 8.7))
    with moved(m, loc=(0, -0.6, 0)):
        k = 9
        hub = Vector((0, -4.6))
        edge = []
        for i in range(2 * k + 1):
            t = -78 + 156 * i / (2 * k)
            d = Vector((math.sin(rad(t)), math.cos(rad(t))))
            edge.append(hub + d * (9.2 * math.cos(rad(t)) ** 0.75 + 0.6 + (0.25 if i % 2 else -0.1)))
        hz = lambda i: 9.35 if i % 2 else 8.85
        inner = [hub + (e - hub) * 0.12 for e in edge]
        mid = [hub + (e - hub) * 0.88 for e in edge]
        N = 2 * k + 1
        top = [[(p.x, p.y, 9.2) for p in inner], [(p.x, p.y, hz(i) + 0.35) for i, p in enumerate(mid)], [(p.x, p.y, hz(i)) for i, p in enumerate(edge)]]
        sheet(m, top, (0, 0, 1), WAFE[0], wrap=False, pick=lambda i, j: i % 2 == 0 and j == 0, tex="skin", c2=WAFE[1])
        sheet(m, top, (0, 0, 1), WAFF[0], wrap=False, pick=lambda i, j: i % 2 == 1 and j == 0, tex="skin", c2=WAFF[1])
        sheet(m, top, (0, 0, 1), CHOCO[0], wrap=False, pick=lambda i, j: j == 1, tex="goo", c2=CHOCO[1])
        bot = [[(p.x, p.y, 8.62) for p in inner], [(p.x, p.y, 8.62) for p in edge]]
        sheet(m, bot, (0, 0, -1), WAFF[0], wrap=False, tex="skin", c2=WAFF[1])
        rim_ = [[(p.x, p.y, 8.62) for p in edge], [(p.x, p.y, hz(i)) for i, p in enumerate(edge)]]
        sheet(m, rim_, lambda c: (c.x, c.y + 0.5, 0), CHOCO[0], wrap=False, tex="goo", c2=CHOCO[1])
        for i, u in ((0, (-1, -1, 0)), (N - 1, (1, -1, 0))):
            a, b = edge[i], inner[i]
            patch(m, [(a.x, a.y, 8.62), (b.x, b.y, 8.62), (b.x, b.y, 9.2), (mid[i].x, mid[i].y, hz(i) + 0.35), (a.x, a.y, hz(i))], WAFF[0], up=u, tex="skin", c2=WAFF[1])
        drum(m, 0, -4.05, [(1.3, 8.6), (1.3, 9.2), (0.9, 9.4)], WAFE[0], n=8, tex="skin", c2=WAFE[1])
        m.box((0, -4.75, 8.75), (1.9, 1.0, 0.45), CHOCO[0], bevel=0, tex="skin", c2=CHOCO[1])


@ride
def RideSundae(m):
    """Banana split boat: glass dish, two bananas as gunwales, a cream seat between the scoops."""
    p = [(-1.0, -3.8), (1.0, -3.8), (2.2, -2.4), (2.5, 0), (2.2, 2.4), (1.0, 3.8), (-1.0, 3.8), (-2.2, 2.4), (-2.5, 0), (-2.2, -2.4)]
    loft(m, [(inset(p, 0.9), 0), (inset(p, 0.75), 0.4), (p, 1.3), (inset(p, 0.15), 1.4)], "#A9E6FB", tex="crystal", c2="#58B2EE")
    for s in (-1, 1):
        m.tube([(s * 0.7, -4.3, 2.3), (s * 1.75, -3.0, 1.75), (s * 2.35, 0, 1.45), (s * 1.75, 3.0, 1.75), (s * 0.7, 4.3, 2.4)], [0.16, 0.6, 0.72, 0.6, 0.16], "#FFE04A", sides=6, curve=False, tex="skin", c2="#FFA62F", smooth=False)
        for y in (4.3, -4.3):
            m.box((s * 0.68, y, 2.4), (0.35, 0.4, 0.4), "#8A5A2E", bevel=0, tex="skin")
    m.lathe((0, 0, 1.1), [(1.9, 0), (2.0, 0.6), (1.65, 1.1)], CREAMS[0], sides=12, tex="skin", c2=CREAMS[1])
    m.lathe((0, 2.35, 1.1), [(1.25, 0), (1.3, 0.55), (1.0, 1.15), (0.45, 1.45)], STRAW[0], sides=9, tex="skin", c2=STRAW[1])
    m.lathe((0, -2.4, 1.1), [(1.25, 0), (1.3, 0.55), (1.0, 1.15), (0.45, 1.45)], CHOCO[0], sides=9, tex="skin", c2=CHOCO[1])
    m.ball((0, 2.35, 3.0), 0.6, CHERRY[0], detail=1, tex="skin", c2=CHERRY[1])
    m.tube([(0, 2.35, 3.5), (0.2, 2.3, 4.1), (0.6, 2.2, 4.4)], 0.1, "#5DBB46", sides=4, curve=False, tex="skin")
    m.plate((0, -2.9, 0), [(-0.5, 1.8), (0.5, 1.8), (1.3, 4.3), (0.65, 4.7), (0, 4.75), (-0.65, 4.7), (-1.3, 4.3)], 0.3, WAFE[0], rot=(10, 0, 0), tex="skin", c2=WAFE[1])
    for i, (x, y, z, a) in enumerate(((-0.75, 2.6, 2.2, 20), (0.7, 2.9, 2.0, 70), (0.55, 1.85, 2.35, -30), (-0.6, -2.1, 2.4, 50), (0.6, -2.0, 2.4, -20))):
        m.box((x, y, z), (0.5, 0.18, 0.18), SPRINK[i % 4], rot=(0, 0, a), bevel=0, tex="glow")


S.run()
