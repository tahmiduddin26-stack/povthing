"""Pickups and chests. Tiny ones are seen in hundreds at about 20 pixels: one bold shape, one loud colour, one white glint."""

import math
import os
import sys
from contextlib import contextmanager

import bmesh
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import INK, shade

S = kit.Set("loot")
GOLD, AMBER = "#FFC012", "#F0581A"
WHITE = "#FFFFFF"


# ------------------------------------------------------------------ helpers
def rad(a):
    return math.radians(a)


def move(p, M):
    p["ob"].data.transform(M)
    if p["eye"]:
        p["eye"]["c"] = M @ p["eye"]["c"]
        p["eye"]["d"] = (M.to_3x3() @ p["eye"]["d"]).normalized()


@contextmanager
def group(m, rot=(0, 0, 0), at=(0, 0, 0)):
    """Everything added inside is turned about the origin, then moved to `at`."""
    parts = m.pieces[m.current]["parts"]
    n = len(parts)
    yield
    M = Matrix.Translation(Vector(at)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4()
    for p in parts[n:]:
        move(p, M)


def settle(m):
    """Lowest point on Z = 0, centred on X = Y = 0, pivot at the middle of the base so pickups spin in place."""
    pts = [v.co for p in m.pieces.values() for q in p["parts"] for v in q["ob"].data.vertices]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    d = Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    for p in m.pieces.values():
        p["joint"] = Vector((0, 0, 0))
        for q in p["parts"]:
            move(q, Matrix.Translation(d))
    show_back(m)


def show_back(m):
    """Preview only: LOOT_BACK=1 turns the draft round to check the far side."""
    if os.environ.get("LOOT_BACK") and "--draft" in sys.argv:
        for p in m.pieces.values():
            for q in p["parts"]:
                move(q, Matrix.Rotation(math.pi, 4, "Z"))


def swing_open(m, deg=105):
    """Preview only: LOOT_OPEN=1 shows the lid open, to check the inside. Never used for the real bake."""
    if os.environ.get("LOOT_OPEN") and "--draft" in sys.argv:
        j = m.pieces["Head"]["joint"]
        M = Matrix.Translation(j) @ Matrix.Rotation(rad(deg), 4, "X") @ Matrix.Translation(-j)
        for q in m.pieces["Head"]["parts"]:
            move(q, M)
    show_back(m)


def rings(m, rows, color, cap0=True, cap1=True, poke=0.0, **kw):
    """Skin over rings of points; a one-point ring is a tip. Rings must have equal counts.
    poke = split faces larger than this at their middle. Needed for panels whose corners hide in posts:
    the kit removes a face when its corners and its middle are buried, even if the rest shows."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rows]
    n = max(len(r) for r in rows)
    for a, b in zip(vs, vs[1:]):
        for i in range(n):
            j = (i + 1) % n
            q = list(dict.fromkeys([a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]))
            if len(q) >= 3:
                bm.faces.new(q)
    for r, c in ((vs[0], cap0), (vs[-1], cap1)):
        if c and len(r) > 2:
            bm.faces.new(r)
    if poke:
        bmesh.ops.poke(bm, faces=[f for f in bm.faces if f.calc_area() > poke])
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def ring(r, z, n, off=0.0, sy=1.0):
    return [(r * math.cos(2 * math.pi * (i + off) / n), r * sy * math.sin(2 * math.pi * (i + off) / n), z) for i in range(n)]


def gem(m, r, h, color, c2, at=(0, 0, 0), rot=(0, 0, 0), n=8, table=0.58, crown=0.3, girdle=0.05, lit=None, ts=1.0):
    """Brilliant-cut stone standing on its point: triangle facets all round and a flat table on top."""
    bm = bmesh.new()
    gz = h * (1 - crown)
    tip = bm.verts.new((0, 0, 0))
    lo = [bm.verts.new(p) for p in ring(r * 0.62, gz * 0.5, n, 0.5)]
    g0 = [bm.verts.new(p) for p in ring(r, gz - girdle * h, n)]
    g1 = [bm.verts.new(p) for p in ring(r, gz + girdle * h, n)]
    tb = [bm.verts.new(p) for p in ring(r * table, h, n, 0.5)]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((tip, lo[j], lo[i]))
        bm.faces.new((lo[i], lo[j], g0[j]))
        bm.faces.new((lo[i], g0[j], g0[i]))
        bm.faces.new((g0[i], g0[j], g1[j], g1[i]))
        bm.faces.new((g1[i], g1[j], tb[i]))
        bm.faces.new((g1[j], tb[j], tb[i]))
    bm.faces.new(tb)
    with group(m, rot, at):
        m._add(bm, (0, 0, 0), (0, 0, 0), color, tex="crystal", c2=c2, smooth=False, ts=ts)
        if lit:  # paler table, the bright spot the camera sees
            e = h * 0.035
            rings(m, [ring(r * table * 0.84, h - e, n, 0.5), ring(r * table * 0.74, h + e, n, 0.5)], lit, tex="glow")
    return m


def shard(m, base, d, r, h, color, c2, n=6, tex="crystal", **kw):
    """Pointed crystal growing from base along d."""
    e = Vector(d).normalized().to_track_quat("Z", "Y").to_euler()
    m.lathe(base, [(r * 0.72, 0), (r, h * 0.42), (0, h)], color, rot=tuple(math.degrees(x) for x in e), sides=n, tex=tex, c2=c2, smooth=False, **kw)
    return m


def dab(m, src, rx, ry, color=WHITE, n=6, curve=0.7, spin=0, tex="glow", **kw):
    """Painted highlight on the surface: src = (point, direction) of a ray shot at the model from outside.
    curve = rough radius of the surface there, so no corner of the highlight sinks in."""
    o, d = Vector(src[0]), Vector(src[1]).normalized()
    hits = [h for h in (kit._tree(p["ob"]).ray_cast(o, d) for p in m.pieces[m.current]["parts"]) if h[0] is not None]
    assert hits, "dab missed the model"
    p, nn = min(hits, key=lambda h: h[3])[:2]
    nn = nn if nn.dot(d) < 0 else -nn
    lift = max(rx, ry) ** 2 / (2 * curve) + 0.025
    q = nn.to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(rad(spin), 4, "Z")
    q.translation = p
    rows = [[q @ Vector((x * rx, y * ry, -0.05)) for x, y, _ in ring(1, 0, n)], [q @ Vector((x * rx * 0.9, y * ry * 0.9, lift)) for x, y, _ in ring(1, 0, n)]]
    return rings(m, rows, color, tex=tex, **kw)


def facet(m, pts, color, lift=0.008, shrink=0.93, tex="glow"):
    """Repaint one flat face: a paler copy of it laid just on top. Points anticlockwise seen from outside."""
    v = [Vector(p) for p in pts]
    c = sum(v, Vector()) / len(v)
    n = (v[1] - v[0]).cross(v[2] - v[0]).normalized()
    return rings(m, [[c + (p - c) * shrink - n * 0.03 for p in v], [c + (p - c) * shrink + n * lift for p in v]], color, tex=tex)


class PerVertex:
    """Stands in for a part's single colour: the kit unpacks it once per vertex, in order, and gets the next colour each time."""

    def __init__(self, colors):
        self.colors, self.i = colors, 0

    def __iter__(self):
        c = self.colors[self.i % len(self.colors)]
        self.i += 1
        return iter(c)


def tint(m, fn, keys=("c",)):
    """Smooth gradient on the shape added last: fn(point) -> "#RRGGBB"."""
    q = m.pieces[m.current]["parts"][-1]
    for k in keys:
        q[k] = PerVertex([kit._lin(fn(v.co)) for v in q["ob"].data.vertices])
    return m


def blend(a, b, t):
    t = max(0.0, min(1.0, t))
    a, b = ([int(c[i : i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def drape(m, at, d, rx, ry, color=WHITE, n=8, spin=0, lift=0.01, host=-1):
    """Highlight that follows the surface: an oval stamped along d onto a part, cut out of that part's own faces.
    Almost flush, bends with the shape and never sticks out. host = which part of the piece, last one by default."""
    d = Vector(d).normalized()
    q = d.to_track_quat("-Z", "Y").to_matrix() @ Matrix.Rotation(rad(spin), 3, "Z")
    pts = [Vector(at) + q @ Vector((x * rx, y * ry, 0)) for x, y, _ in ring(1, 0, n, 0.5)]
    bm = bmesh.new()
    bm.from_mesh(m.pieces[m.current]["parts"][host]["ob"].data)
    bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.dot(d) > -0.05], context="FACES")
    mid = sum(pts, Vector()) / n
    for a, b in zip(pts, pts[1:] + pts[:1]):
        out = (b - a).cross(d).normalized()
        out = out if out.dot(a - mid) > 0 else -out
        bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=a, plane_no=out, clear_outer=True)
    assert bm.faces, "drape missed the part"
    bm.normal_update()
    for v, nn in [(v, v.normal.copy()) for v in bm.verts]:
        v.co += nn * lift
    m._add(bm, (0, 0, 0), (0, 0, 0), color, tex="glow")
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    if sum(f.area * f.normal.dot(d) for f in me.polygons) > 0:
        me.flip_normals()
    return m


def sweep(m, path, half, d, color, y=0.0, closed=False, **kw):
    """Flat strap along a path of (x, z): half = half thickness in the path's plane, d = half width along Y."""
    rows, k = [], len(path)
    for i, (x, z) in enumerate(path):
        a, b = (path[i - 1], path[(i + 1) % k]) if closed else (path[max(i - 1, 0)], path[min(i + 1, k - 1)])
        t = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        rows.append([(x - t.y * u, y + v, z + t.x * u) for u, v in ((-half, -d), (half, -d), (half, d), (-half, d))])
    return rings(m, rows, color, **kw)


def puff(m, outline, mid, t, color, rim=0.35, inner=0.62, crown=1.12, back=1.0, y=0.0, **kw):
    """Inflated cut-out facing +Y: outline of (x, z), thickest in the middle. back 0 = flat back."""
    c = Vector((mid[0], 0, mid[1]))
    pt = lambda p, s, d: Vector((mid[0] + (p[0] - mid[0]) * s, y + d, mid[1] + (p[1] - mid[1]) * s))
    rows = [[c + Vector((0, y - (t * crown * back or t * rim), 0))]]
    if back:
        rows.append([pt(p, inner, -t * back) for p in outline])
    rows.append([pt(p, 1, -t * rim) for p in outline])
    rows.append([pt(p, 1, t * rim) for p in outline])
    rows.append([pt(p, inner, t) for p in outline])
    rows.append([c + Vector((0, y + t * crown, 0))])
    kw.setdefault("smooth", True)
    return rings(m, rows, color, **kw)


def star(r, r2, n=5, blunt=0.0, a0=90):
    """Star outline; blunt > 0 cuts the tips into two points."""
    out = []
    for i in range(n):
        a = a0 + 360 * i / n
        tips = (a - blunt, a + blunt) if blunt else (a,)
        out += [(r * math.cos(rad(t)), r * math.sin(rad(t))) for t in tips]
        out.append((r2 * math.cos(rad(a + 180 / n)), r2 * math.sin(rad(a + 180 / n))))
    return out


def orb(m, loc, r, color, u=10, v=7, **kw):
    """Round ball that stays round for few triangles. r = number or (x, y, z)."""
    r = (r, r, r) if not hasattr(r, "__len__") else r
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1)
    bmesh.ops.scale(bm, vec=r, verts=bm.verts)
    return m._add(bm, loc, (0, 0, 0), color, **kw)


def eye(m, loc, r, look=(0, 1, 0.75), iris="#3A2A6B", size=0.7, white=WHITE, u=8, v=6):
    """The kit's painted eye on a cheaper ball."""
    d = Vector(look).normalized()
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bm.transform(d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    return m._add(bm, loc, (0, 0, 0), white, tex="eye", c2=iris, eye={"c": Vector(loc), "d": d, "size": size, "slit": False, "pupil": kit._lin(INK)})


def beam(m, sec, x0, x1, color, x_scale=1.0, **kw):
    """Section of (y, z) points run along X."""
    return rings(m, [[(x0, y, z) for y, z in sec], [(x1, y, z) for y, z in sec]], color, **kw)


def panel(m, loc, size, color, taper=1.0, **kw):
    """Plain box whose faces are split at their middles (see rings)."""
    x, y, z = (v / 2 for v in size)
    rows = [[(loc[0] + sx * x * k, loc[1] + sy * y * k, loc[2] + sz * z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for sz, k in ((-1, 1.0), (1, taper))]
    return rings(m, rows, color, poke=0.01, **kw)


def slab(m, xs, y, z0, z1, color, poke=2.0, **kw):
    """Box cut into strips at the given X stations, so that every strip has a corner or a middle in the open."""
    return rings(m, [[(x, -y, z0), (x, y, z0), (x, y, z1), (x, -y, z1)] for x in xs], color, poke=poke, **kw)


def arc(ry, rz, n, z=0.0, a0=0.0, a1=180.0):
    return [(ry * math.cos(rad(a0 + (a1 - a0) * i / n)), z + rz * math.sin(rad(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def washer(m, loc, r0, r1, t, color, n=14, rot=(0, 0, 0), **kw):
    """Flat ring with a real thickness."""
    rows = [[(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for r, z in ((r0, -t / 2), (r1, -t / 2), (r1, t / 2), (r0, t / 2))] for i in range(n)]
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rows]
    for i in range(n):
        for j in range(4):
            bm.faces.new((vs[i][j], vs[(i + 1) % n][j], vs[(i + 1) % n][(j + 1) % 4], vs[i][(j + 1) % 4]))
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def coin(m, r, t, at=(0, 0, 0), rot=(0, 0, 0), n=9, color=GOLD, c2=AMBER, face=None):
    """Plain coin, 25 to 50 triangles. face = colour of a raised middle."""
    with group(m, rot, at):
        rings(m, [ring(r, -t / 2, n), ring(r, t / 2, n)], color, tex="metal", c2=c2)
        if face:
            rings(m, [ring(r * 0.68, t * 0.3, n), ring(r * 0.62, t * 0.72, n)], face, tex="metal", c2=c2)
    return m


# ------------------------------------------------------------------ gems
@S.model(tris=70, res=256)
def LootGemSmall(m):
    m.piece("Body")
    rows = [[(0, 0, 0)], ring(0.46, 0.52, 6), ring(0.46, 0.76, 6), ring(0.19, 1.2, 6)]
    with group(m, rot=(38, 10, 0)):
        rings(m, rows, "#2CFF52", tex="crystal", c2="#00BE92", ts=0.4)
        facet(m, [rows[2][1], rows[2][2], rows[3][2], rows[3][1]], "#D2FFA0")
        facet(m, [rows[1][0], rows[1][1], rows[2][1], rows[2][0]], "#8CFF7A")
    settle(m)


@S.model(tris=100, res=256)
def LootGemMedium(m):
    m.piece("Body")
    n, r, h = 8, 0.74, 1.15
    g, t = ring(r, h * 0.75, n), ring(r * 0.6, h, n, 0.5)
    with group(m, rot=(34, 8, 0)):
        gem(m, r, h, "#1E9CFF", "#2A3CFF", n=n, table=0.6, crown=0.3, lit="#74E6FF", ts=0.4)
        facet(m, [g[2], g[3], t[2]], "#8CE4FF")
        facet(m, [g[1], t[1], t[0]], "#5CC4FF")
    settle(m)


@S.model(tris=180, res=256)
def LootGemLarge(m):
    m.piece("Body")
    rows = [[(0, 0, 0)], ring(0.5, 0.6, 6), ring(0.58, 1.0, 6), ring(0.24, 1.85, 6)]
    with group(m, rot=(26, 0, 0)):
        rings(m, rows, "#B63CFF", tex="crystal", c2="#6A1EF5", ts=0.4)
        facet(m, [rows[2][1], rows[2][2], rows[3][2], rows[3][1]], "#EBB8FF")
        for az, el, r, h in ((0, 40, 0.3, 1.25), (180, 40, 0.3, 1.25), (52, 8, 0.25, 1.05), (128, 8, 0.25, 1.05), (270, 30, 0.27, 1.1)):
            d = Vector((math.cos(rad(az)) * math.cos(rad(el)), math.sin(rad(az)) * math.cos(rad(el)), math.sin(rad(el))))
            shard(m, d * 0.16 + Vector((0, 0, 0.62)), d, r, h, "#FF4FDC", "#B81EF0", n=4, ts=0.4)
    settle(m)


@S.model(tris=300, res=256)
def LootGemBoss(m):
    m.piece("Body")
    # gold crown seat, claws up, holding one huge ruby
    m.lathe((0, 0, 0), [(0.62, 0), (0.8, 0.16), (0.62, 0.42), (0.86, 0.72)], GOLD, sides=8, tex="metal", c2=AMBER, smooth=False)
    for i in range(5):
        a = rad(90 + 72 * i)
        d = Vector((math.cos(a), math.sin(a), 0))
        m.tube([d * 0.62 + Vector((0, 0, 0.55)), d * 1.28 + Vector((0, 0, 1.0)), d * 1.16 + Vector((0, 0, 1.78))], [0.22, 0.2, 0.0], GOLD, sides=4, curve=False, tex="metal", c2=AMBER)
    for i in range(5):
        a = rad(126 + 72 * i)
        d = Vector((math.cos(a), math.sin(a), 0.42))
        shard(m, d * 0.45 + Vector((0, 0, 0.42)), d, 0.3, 1.35, "#FF9A0F", "#FF3A14", n=4, ts=0.4)
    n, r, h, at, rot = 8, 1.05, 1.75, (0, 0.02, 0.42), (-10, 0, 0)
    gem(m, r, h, "#FF0038", "#D8005E", at=at, rot=rot, n=n, table=0.55, crown=0.36, ts=0.02)  # tiny ts = no white streaks
    axis = (Matrix.Rotation(rad(rot[0]), 3, "X") @ Vector((0, 0, 1))).normalized()
    tint(m, lambda p: blend("#FF0038", "#FF1478", ((p - Vector(at)).dot(axis) / h - 0.72) / 0.28))  # crown turns hot pink towards the table
    with group(m, rot, at):
        t = [Vector(p) for p in ring(r * 0.55, h, n, 0.5)]
        facet(m, t, "#FFC21E", lift=0.012, shrink=0.9)
        tint(m, lambda p: blend("#FFD028", "#FF2A78", 0.5 - p.y / (r * 0.95)))
        drape(m, (0.12, -0.2, h + 1), (0, 0, -1), 0.08, 0.2, n=6, spin=50)
    settle(m)


# ------------------------------------------------------------------ coins
def monster_coin(m, r, t, n=14, eyes=True):
    rings(m, [ring(r, -t / 2, n), ring(r, t / 2, n), ring(r * 0.82, t / 2, n), ring(r * 0.76, t * 0.22, n)], GOLD, tex="metal", c2=AMBER)
    # horned head stamped in the middle: this game's own money
    k = r * 0.58
    side = [(0.13, -0.52), (0.28, -0.98), (0.44, -0.5), (0.72, -0.36), (0.78, 0.1), (1.12, 0.46), (1.02, 1.02), (0.76, 0.66), (0.4, 0.54)]
    head = side + [(-x, z) for x, z in reversed(side)]
    m.plate((0, 0, t * 0.36), [(x * k, z * k) for x, z in head], t * 0.6, "#FFF08A", rot=(90, 0, 0), tex="metal", c2=GOLD)
    for s in (-1, 1) if eyes else ():
        m.plate((0, 0, t * 0.62), [(s * k * x, z * k) for x, z in ((0.1, -0.08), (0.56, 0.3), (0.52, -0.24))], t * 0.24, "#B0400E", rot=(90, 0, 0), tex="glow")


@S.model(tris=190, res=256)
def LootCoin(m):
    m.piece("Body")
    with group(m, rot=(-32, 10, 0)):
        monster_coin(m, 0.75, 0.24)
    settle(m)


@S.model(tris=270, res=256)
def LootCoinPile(m):
    m.piece("Body")
    rings(m, [ring(0.8, 0, 6), ring(0.7, 0.55, 6)], GOLD, cap0=False, tex="metal", c2=AMBER)
    n, k, t = 7, 0.7, 0.2
    for i in range(5):
        with group(m, rot=(0, 0, 72 * i + 14), at=(0, 0, 0.36 + 0.09 * (i % 2))):
            with group(m, rot=(0, 20 + 8 * (i % 2), 0), at=(0.84, 0, 0)):  # no undersides: they face the floor
                rings(m, [ring(k, -t / 2, n), ring(k, t / 2, n), ring(k * 0.76, t / 2, n)], "#FFC826", cap0=False, cap1=False, tex="metal", c2=AMBER)
                rings(m, [ring(k * 0.76, t / 2, n), [(0, 0, t * 0.12)]], "#FF9A14", cap0=False, tex="metal", c2=AMBER)
                rings(m, [ring(k * 0.36, t * 0.2, 4), [(0, 0, t * 0.95)]], "#FFDC3C", cap0=False, tex="glow")
    with group(m, rot=(-15, 8, 0), at=(0, 0.02, 0.9)):
        monster_coin(m, 0.8, 0.28, n=9, eyes=False)
    settle(m)


# ------------------------------------------------------------------ power ups
# Flat ones lean back 58 degrees: still facing the high camera from every side while they spin.
@S.model(tris=180, res=256)
def LootHeart(m):
    m.piece("Body")
    half = [(0.24, 0.72), (0.56, 0.8), (0.86, 0.62), (0.98, 0.28), (0.88, -0.1), (0.62, -0.46), (0.3, -0.78)]
    pts = [(0, 0.46)] + half + [(0, -0.95)] + [(-x, z) for x, z in reversed(half)]
    with group(m, rot=(58, 0, 0)):
        puff(m, pts, (0, 0.05), 0.42, "#FF1F50", rim=0.42, inner=0.68, back=0.8)
        tint(m, lambda p: blend("#C80032", "#FF1F50", (p.z + 0.95) / 0.95) if p.z < 0 else blend("#FF1F50", "#FF6EB4", p.z / 0.72))
        drape(m, (-0.52, 3, 0.42), (0, -1, 0), 0.1, 0.22, spin=42)
        drape(m, (-0.7, 3, 0.08), (0, -1, 0), 0.07, 0.08, n=6, host=0)
    settle(m)


@S.model(tris=200, res=256)
def LootMagnet(m):
    m.piece("Body")
    R, w = 0.62, 0.24
    path = [(-R, 0.55), (-R, 0.0)] + [(-R * math.cos(rad(a)), -R * math.sin(rad(a))) for a in (30, 60, 90, 120, 150)] + [(R, 0.0), (R, 0.55)]

    with group(m, rot=(56, 0, 0)):
        sweep(m, path, w, 0.27, "#FF3034", tex="metal", c2="#C0125E")
        for s in (-1, 1):
            m.box((s * R, 0, 0.78), (w * 2.25, 0.6, 0.5), "#F4F8FF", bevel=0.05, tex="metal", c2="#8FB0E8")
            bolt = [(-0.1, 0.0), (0.12, 0.04), (0.04, 0.26), (0.2, 0.3), (-0.1, 0.72), (-0.04, 0.4), (-0.2, 0.36)]
            m.plate((s * R, 0.02, 1.0), [(s * x * 1.1, z) for x, z in bolt], 0.16, "#FFE93B", tex="glow")
    settle(m)


@S.model(tris=260, res=256)
def LootBomb(m):
    m.piece("Body")
    with group(m, rot=(8, 8, 0)):  # leans back so the face looks up at the camera
        orb(m, (0, 0, 0), 1.0, "#4A5CFF", u=10, v=6, tex="metal", c2="#3A1FC0")
        for s in (-1, 1):  # angry eyes, wrapped on the ball so no corner lifts off
            n = Vector((s * 0.32, 0.72, 0.6)).normalized()
            q = n.to_track_quat("Y", "Z").to_matrix().to_4x4()
            on = lambda x, z, r: (q @ Vector((s * x, 0.96, z))).normalized() * r
            pts = [(-0.24, -0.28), (0.25, -0.28), (0.33, 0.34), (-0.24, 0.0)]
            rings(m, [[on(x, z, r) for x, z in pts] for r in (0.88, 1.05)] + [[on(0.02, -0.07, 1.07)]], "#FFF04A", tex="glow")
            pupil = [(-0.16, -0.21), (0.07, -0.21), (0.1, 0.05), (-0.14, -0.01)]
            rings(m, [[on(x, z, r) for x, z in pupil] for r in (1.0, 1.1)], INK, tex="glow")
        dab(m, ((-2.6, 0.1, 1.9), (2.6, -0.1, -1.9)), 0.11, 0.24, n=5, spin=62, curve=0.95)
        m.lathe((0, 0, 0.86), [(0.42, 0), (0.42, 0.2), (0.32, 0.28)], "#FFC012", sides=6, tex="metal", c2="#D8321E", smooth=False)
        m.tube([(0, 0, 1.0), (0.2, -0.1, 1.42), (0.78, -0.18, 1.62)], [0.17, 0.16, 0.14], "#FFE6B0", sides=3, curve=False, tex="bone", c2="#C88A50")
        with group(m, rot=(-52, 0, 0), at=(0.95, -0.18, 1.62)):  # spark: a burst that faces the camera
            m.plate((0, 0, 0), star(0.58, 0.28, a0=100), 0.18, "#FF6A14", rot=(90, 0, 0), tex="glow")
            m.plate((0, 0, 0.08), star(0.36, 0.17, a0=100), 0.14, "#FFF27A", rot=(90, 0, 0), tex="glow")
    settle(m)


@S.model(tris=200, res=256)
def LootStar(m):
    m.piece("Body")
    with group(m, rot=(58, 0, 0)):
        puff(m, star(1.12, 0.62, blunt=8), (0, 0), 0.32, "#FF8A14", rim=0.6, inner=0.78, back=0.7, crown=1.0, tex="skin", c2="#F03A3A", smooth=False)
        puff(m, star(0.86, 0.43), (0, 0), 0.26, "#FFE52E", rim=0.3, inner=0.5, back=0, crown=1.35, y=0.26, tex="crystal", c2="#FFC21E", smooth=False)
        dab(m, ((-0.2, 3, 0.3), (0, -1, 0)), 0.045, 0.12, spin=18, curve=3)
    settle(m)


@S.model(tris=240, res=256)
def LootPotion(m):
    m.piece("Body")
    with group(m, rot=(20, 12, 0)):
        m.lathe((0, 0, 0), [(0.42, 0), (0.8, 0.28), (0.88, 0.62), (0.76, 0.96)], "#FF38C0", sides=10, tex="goo", c2="#9A1BE0")
        m.lathe((0, 0, 0), [(0.5, 0.84), (0.74, 0.94), (0.64, 1.14), (0.34, 1.32), (0.3, 1.58)], "#62E2FF", sides=10, tex="crystal", c2="#22A8F0")
        m.lathe((0, 0, 1.5), [(0.42, 0), (0.42, 0.17)], GOLD, sides=8, tex="metal", c2=AMBER, smooth=False)
        m.lathe((0, 0, 1.62), [(0.27, 0), (0.34, 0.36)], "#D98A46", sides=7, tex="wood", c2="#8A4426", smooth=False)
        for az, z, rx, ry, c in ((142, 0.66, 0.09, 0.2, WHITE), (104, 0.55, 0.12, 0.12, "#FFB8F2"), (120, 0.76, 0.07, 0.07, "#FFB8F2")):
            d = Vector((math.cos(rad(az)), math.sin(rad(az)), 0))
            drape(m, d * 3 + Vector((0, 0, z)), -d, rx, ry, c, n=6, host=0)
    settle(m)


@S.model(tris=230, res=256)
def LootKey(m):
    m.piece("Body")
    with group(m, rot=(58, -22, 0)):
        with group(m, rot=(-90, 0, 0), at=(0, 0, 0.8)):
            rings(m, [ring(0.56, -0.17, 10), ring(0.62, 0.0, 10), ring(0.5, 0.18, 10)], GOLD, tex="metal", c2=AMBER)
        eye(m, (0, 0.18, 0.8), 0.33, look=(0.0, 1, 0.12), iris="#19C8E8", size=0.74)
        for s in (-1, 1):
            m.tube([(s * 0.36, 0, 1.12), (s * 0.62, 0, 1.36), (s * 0.56, 0.0, 1.74)], [0.17, 0.14, 0.0], "#FF5A3C", sides=5, curve=False, tex="bone", c2="#C0204A")
        rings(m, [ring(0.17, 0.35, 6), ring(0.15, -1.1, 6)], GOLD, tex="metal", c2=AMBER)
        m.box((0.3, 0, -0.9), (0.42, 0.24, 0.2), "#FFDA4A", bevel=0, tex="metal", c2=AMBER)
        m.box((0.25, 0, -0.5), (0.32, 0.24, 0.2), "#FFDA4A", bevel=0, tex="metal", c2=AMBER)
        m.lathe((0, 0, 0.12), [(0.24, -0.08), (0.24, 0.08)], "#FF5A3C", sides=6, tex="metal", c2="#C0204A", smooth=False)
    settle(m)


# ------------------------------------------------------------------ chests
def shell(m, sec, t, x0, x1, color, poke=0.0, **kw):
    """Hollow lid: an open section of (y, z) points with thickness t, run along X."""
    c = Vector((0, min(p[1] for p in sec)))
    inner = []
    for y, z in sec:
        v = Vector((y, z)) - c
        inner.append(c + v * (1 - t / max(v.length, 1e-3)))
    bm = bmesh.new()  # strips of quads: one concave end face would triangulate across the opening
    rows = [[bm.verts.new(q) for q in ((x0, a[0], a[1]), (x1, a[0], a[1]), (x1, b[0], b[1]), (x0, b[0], b[1]))] for a, b in zip(sec, inner)]
    for a, b in zip(rows, rows[1:]):
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    if poke:
        bmesh.ops.poke(bm, faces=[f for f in bm.faces if f.calc_area() > poke])
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def dome(m, loc, r, cut, color, u=12, n=5, **kw):
    """Ball cut off flat at angle `cut` below its middle."""
    prof = [(math.cos(rad(cut + (90 - cut) * i / n)), math.sin(rad(cut + (90 - cut) * i / n))) for i in range(n + 1)]
    rows = [[(loc[0] + r[0] * p * math.cos(2 * math.pi * i / u), loc[1] + r[1] * p * math.sin(2 * math.pi * i / u), loc[2] + r[2] * z) for i in range(u)] for p, z in prof[:-1]]
    return rings(m, rows + [[(loc[0], loc[1], loc[2] + r[2])]], color, smooth=True, **kw)


def pyramid(m, loc, normal, r, h, color, c2, n=4, sx=1.0, spin=0):
    """Low cut stone set into a surface."""
    q = Vector(normal).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(rad(spin), 4, "Z")
    q.translation = Vector(loc)
    rows = [[q @ Vector((x * sx, y, -0.06)) for x, y, _ in ring(r, 0, n)], [q @ Vector((x * sx, y, h * 0.45)) for x, y, _ in ring(r * 0.92, 0, n)], [q @ Vector((x * sx, y, h)) for x, y, _ in ring(r * 0.45, 0, n)]]
    return rings(m, rows, color, tex="crystal", c2=c2)


@S.model(tris=900, res=512)
def LootChestWood(m):
    W, D, H = 3.9, 2.7, 1.6
    WOOD, DARK, IRON, NAVY = "#E08E3E", "#8E3A1E", "#A4B8E0", "#4A5AA8"
    m.piece("Body", joint=(0, 0, 0))
    tones = (WOOD, "#C9742E", "#E89A48", "#CF7C34", "#DE8A3A")
    for i, c in enumerate(tones):
        g = 0.07 * (i % 2)
        m.box((-W / 2 + W / 10 + i * W / 5, 0, H / 2 - 0.01), (W / 5 - 0.01, D + g, H - 0.1), c, bevel=0.05, taper=(1, 1.04), tex="wood", c2=DARK, ts=0.8)
    m.box((0, 0, 0.17), (W + 0.22, D + 0.24, 0.34), IRON, bevel=0.06, tex="metal", c2=NAVY)
    for s in (-1, 1):
        m.box((s * 1.2, 0, H / 2), (0.44, D + 0.26, H - 0.02), IRON, bevel=0.05, tex="metal", c2=NAVY)
        m.box((s * W / 2, 0, H * 0.62), (0.3, 0.9, 0.26), GOLD, bevel=0.06, tex="metal", c2=AMBER)
    m.box((0, D / 2 + 0.1, H * 0.62), (0.86, 0.2, 0.8), GOLD, bevel=0.06, tex="metal", c2=AMBER)
    # treasure heap, seen when the lid swings open
    m.box((0, 0, H - 0.05), (W - 0.45, D - 0.45, 0.1), "#6A2E1E", bevel=0, tex="wood", c2="#3A1420")
    orb(m, (0, 0, H - 0.05), (W / 2 - 0.35, D / 2 - 0.35, 0.62), GOLD, u=9, v=6, tex="scales", c2=AMBER, ts=1.6)
    pyramid(m, (-0.7, 0.35, H + 0.4), (-0.3, 0.5, 1), 0.34, 0.3, "#2BF05A", "#009C8C", n=6)
    pyramid(m, (0.75, 0.2, H + 0.42), (0.4, 0.3, 1), 0.3, 0.3, "#FF3A5E", "#B0105E", n=6)

    m.piece("Head", joint=(0, -D / 2, H))
    N, RY, RZ = 6, D / 2 + 0.06, 1.2
    for i in range(N):
        k = 1.0 + 0.035 * (i % 2)
        sec = arc(RY * k, RZ * k, 1, H, 180 * i / N, 180 * (i + 1) / N) + arc(RY * 0.8, RZ * 0.8, 1, H, 180 * i / N, 180 * (i + 1) / N)[::-1]
        beam(m, sec, -W / 2, W / 2, tones[(i * 2 + 1) % 5], tex="stripes", c2="#A5552A", ts=4.5)
    for s in (-1, 1):
        beam(m, arc(RY * 0.93, RZ * 0.93, N, H), s * W / 2 - s * 0.08, s * W / 2 - s * 0.3, "#C9742E", tex="wood", c2=DARK)
        shell(m, arc(RY + 0.17, RZ + 0.17, N, H), 0.3, s * 1.2 - 0.22, s * 1.2 + 0.22, IRON, tex="metal", c2=NAVY)
        shell(m, arc(RY + 0.1, RZ + 0.1, N, H), 0.3, s * W / 2 - 0.12, s * W / 2 + 0.12, IRON, tex="metal", c2=NAVY)
        m.box((0, s * RY, H + 0.13), (W + 0.18, 0.26, 0.26), IRON, bevel=0.05, tex="metal", c2=NAVY)
    m.box((0, D / 2 + 0.26, H + 0.02), (0.95, 0.3, 0.9), GOLD, bevel=0.1, tex="metal", c2=AMBER)
    m.cyl((0, D / 2 + 0.41, H + 0.1), 0.17, 0.08, INK, rot=(90, 0, 0), sides=8, bevel=0, tex="glow")
    m.box((0, D / 2 + 0.41, H - 0.12), (0.14, 0.08, 0.3), INK, bevel=0, tex="glow")
    swing_open(m)


@S.model(tris=900, res=512)
def LootChestGold(m):
    W, D, H = 4.0, 2.9, 1.7
    RED, PLUM, LITE = "#F0265E", "#8A1290", "#FFE468"
    m.piece("Body", joint=(0, 0, 0))
    slab(m, (-W / 2 + 0.15, -1.02, 0, 1.02, W / 2 - 0.15), D / 2 - 0.15, 0.41, H - 0.01, RED, tex="cloth", c2=PLUM)
    m.box((0, 0, 0.38), (W + 0.1, D + 0.1, 0.34), GOLD, bevel=0.08, tex="metal", c2=AMBER)
    for s in (-1, 1):
        for t in (-1, 1):
            m.box((s * (W / 2 - 0.2), t * (D / 2 - 0.2), H / 2 + 0.16), (0.56, 0.56, H - 0.34), LITE, bevel=0.1, tex="metal", c2=AMBER)
            m.lathe((s * (W / 2 - 0.16), t * (D / 2 - 0.16), 0), [(0.2, 0), (0.38, 0.16), (0.24, 0.34)], GOLD, sides=5, tex="metal", c2=AMBER, smooth=False)
        pyramid(m, (s * 1.02, D / 2 - 0.15, H * 0.56), (0, 1, 0), 0.4, 0.22, "#38E0FF", "#2A5BF0", sx=0.85)
        pyramid(m, (s * (W / 2 - 0.15), 0, H * 0.56), (s, 0, 0), 0.42, 0.22, "#38E0FF", "#2A5BF0")
    m.box((0, D / 2 - 0.06, H * 0.55), (0.86, 0.26, H - 0.6), GOLD, bevel=0.06, tex="metal", c2=AMBER)
    m.box((0, 0, H - 0.05), (W - 0.5, D - 0.5, 0.1), "#7A1020", bevel=0, tex="cloth", c2=PLUM)
    orb(m, (0, 0, H - 0.05), (W / 2 - 0.4, D / 2 - 0.4, 0.6), "#FFD93B", u=9, v=6, tex="scales", c2=AMBER, ts=1.6)
    for x, y, c, c2 in ((-0.8, 0.3, "#38E0FF", "#2A5BF0"), (0.1, 0.45, "#FF4FD0", "#8A1BE0"), (0.9, 0.2, "#2BF05A", "#009C8C")):
        pyramid(m, (x, y, H + 0.38), (x * 0.4, y, 1), 0.36, 0.34, c, c2, n=6)

    m.piece("Head", joint=(0, -D / 2, H))
    y0, y1, z1, z2 = D / 2 - 0.02, D / 2 - 0.5, H + 0.42, H + 1.12
    sec = [(y0, H), (y0, z1), (y1, z2), (-y1, z2), (-y0, z1), (-y0, H)]
    big = [(y0 + 0.14, H), (y0 + 0.14, z1 + 0.05), (y1 + 0.08, z2 + 0.13), (-y1 - 0.08, z2 + 0.13), (-y0 - 0.14, z1 + 0.05), (-y0 - 0.14, H)]
    shell(m, sec, 0.3, -W / 2 + 0.2, W / 2 - 0.2, RED, poke=1.5, tex="cloth", c2=PLUM)
    for s in (-1, 1):
        beam(m, big, s * (W / 2 + 0.02), s * (W / 2 - 0.44), LITE, tex="metal", c2=AMBER)
        m.box((0, s * y1, z2 + 0.02), (W - 0.7, 0.26, 0.24), GOLD, bevel=0, tex="metal", c2=AMBER)
        m.box((0, s * (y0 + 0.04), H + 0.17), (W - 0.7, 0.24, 0.34), GOLD, bevel=0, tex="metal", c2=AMBER)
        pyramid(m, (s * (W / 2 - 0.21), 0, z2 + 0.13), (0, 0, 1), 0.2, 0.16, RED, PLUM, n=6)
    # the jewel the camera sees
    m.lathe((0, 0, z2 - 0.05), [(0.92, 0), (0.86, 0.26), (0.62, 0.34)], GOLD, sides=10, tex="metal", c2=AMBER, smooth=False)
    gem(m, 0.68, 0.8, "#2FDCFF", "#2A5BF0", at=(0, 0, z2 - 0.19), n=8, table=0.58, crown=0.46, lit="#D8FBFF")
    # crown shaped lock
    crown = [(-0.62, -0.62), (0, -0.86), (0.62, -0.62), (0.74, 0.42), (0.36, 0.08), (0, 0.6), (-0.36, 0.08), (-0.74, 0.42)]
    m.plate((0, D / 2 + 0.2, H + 0.16), crown, 0.28, LITE, bevel=0.0, tex="metal", c2=AMBER)
    pyramid(m, (0, D / 2 + 0.34, H - 0.1), (0, 1, 0), 0.32, 0.22, "#FF4FD0", "#8A1BE0", n=6)
    swing_open(m)


@S.model(tris=900, res=512)
def LootChestCosmic(m):
    W, D, H = 3.7, 2.7, 1.6
    NIGHT, MAG, CYAN, LILAC = "#6A3CFF", "#D02BD8", "#54F4FF", "#C8B8FF"
    m.piece("Body", joint=(0, 0, 0))
    m.box((0, 0, H / 2 + 0.05), (W - 0.45, D - 0.45, H - 0.1), NIGHT, bevel=0.1, taper=1.14, tex="skin", c2=MAG, ts=0.7)
    m.box((0, 0, 0.17), (W - 0.2, D - 0.2, 0.34), LILAC, bevel=0.1, tex="metal", c2="#6A5AE0")
    m.box((0, 0, H - 0.1), (W + 0.1, D + 0.1, 0.18), CYAN, bevel=0.05, tex="glow")
    for s in (-1, 1):
        for t in (-1, 1):
            m.tube([(s * (W / 2 - 0.2), t * (D / 2 - 0.2), 0.1), (s * (W / 2 - 0.12), t * (D / 2 - 0.12), 0.8), (s * (W / 2 - 0.02), t * (D / 2 - 0.02), H - 0.02)], [0.3, 0.26, 0.32], LILAC, sides=5, curve=False, tex="metal", c2="#6A5AE0", smooth=False)
    for x, z, r, c in ((-1.15, 0.98, 0.3, "#FFE93B"), (-0.62, 0.6, 0.17, WHITE), (1.18, 0.64, 0.24, WHITE), (1.12, 1.12, 0.17, CYAN)):
        m.plate((x, D / 2 - 0.13 + z * 0.09, z), star(r, r * 0.34, n=4), 0.16, c, tex="glow")
    m.box((0, 0, H - 0.02), (W - 0.4, D - 0.4, 0.1), "#B8FBFF", bevel=0, tex="glow")
    orb(m, (0, 0, H), (W / 2 - 0.45, D / 2 - 0.4, 0.42), "#FF7AF0", u=9, v=6, tex="goo", c2="#6A3CFF")
    for x, y, r in ((-0.75, 0.25, 0.42), (0.7, 0.35, 0.36), (0.05, -0.2, 0.5)):
        m.plate((x, y, H + 0.34), star(r, r * 0.45), 0.16, "#FFF07A", rot=(84, 0, 20 * x), tex="glow")

    m.piece("Head", joint=(0, -D / 2, H))
    m.box((0, 0, H + 0.2), (W + 0.25, D + 0.25, 0.4), NIGHT, bevel=0.1, tex="skin", c2=MAG, ts=0.7)
    slab(m, (-W / 2 + 0.05, -1.0, 1.0, W / 2 - 0.05), D / 2 - 0.05, H + 0.3, H + 0.5, "#4FEBFF", poke=0, tex="goo", c2="#5A7BFF")
    # ringed planet for a lid
    dome(m, (0, 0, H + 0.78), (1.24, 1.2, 1.08), -34, "#FF6FD0", tex="stripes", c2="#7A2BFF", ts=1.6)
    m.box((0, 0, H + 0.03), (W - 0.7, D - 0.7, 0.12), "#FF7AF0", bevel=0, tex="goo", c2="#7A3CFF")
    washer(m, (0, 0, H + 1.12), 1.36, 1.78, 0.18, "#FFD83A", n=16, rot=(-14, 12, 0), tex="shell", c2="#FF7A3A", ts=1.6)
    orb(m, (1.54, 0.7, H + 0.86), 0.3, CYAN, u=6, v=4, tex="skin", c2="#2A8BF0")
    for s in (-1, 1):
        for t in (-1, 1):
            shard(m, (s * (W / 2 - 0.1), t * (D / 2 - 0.1), H + 0.2), (s * 0.5, t * 0.5, 1), 0.24, 0.85, CYAN, "#2A6BF0", n=4)
    puff(m, star(0.76, 0.39), (0, 0), 0.32, "#FFE93B", rim=0.5, inner=0.5, back=0, y=D / 2 + 0.27, tex="metal", c2="#FF9A1F", smooth=False)
    for q in m.pieces["Head"]["parts"][-1:]:
        move(q, Matrix.Translation((0, 0, H - 0.05)))
    swing_open(m)


@S.model(tris=900, res=512)
def LootSkyCrate(m):
    A, H = 3.5, 2.2
    BLUE, DEEP, ORANGE, CREAM = "#2F8CFF", "#2B3BC8", "#FF7A1E", "#FFF1D2"
    m.piece("Body", joint=(0, 0, 0))
    panel(m, (0, 0, H / 2 + 0.05), (A - 0.24, A - 0.24, H - 0.1), "#FF8A2A", tex="wood", c2="#C8321E")
    for z in (0.2, H - 0.17):
        m.box((0, 0, z), (A, A, 0.34), CREAM, bevel=0.05, tex="metal", c2="#B8A8D8")
    for s in (-1, 1):
        for t in (-1, 1):
            m.box((s * (A / 2 - 0.18), t * (A / 2 - 0.18), H / 2), (0.56, 0.56, H), "#FFC81E", bevel=0.07, tex="metal", c2=AMBER)
        m.plate((s * (A / 2 - 0.08), 0, H / 2), star(0.62, 0.31), 0.24, "#FFF1D2", rot=(0, 0, 90), tex="glow")
    m.plate((0, A / 2 - 0.08, H / 2), star(0.62, 0.31), 0.24, "#FFF1D2", tex="glow")
    m.box((0, 0, H - 0.02), (A - 0.6, A - 0.6, 0.1), "#1E2A78", bevel=0, tex="wood")
    orb(m, (0, 0, H - 0.05), (1.25, 1.25, 0.36), GOLD, u=9, v=6, tex="scales", c2=AMBER, ts=1.6)
    pyramid(m, (-0.5, 0.4, H + 0.17), (-0.3, 0.4, 1), 0.4, 0.22, "#B44DFF", "#5A1BD8", n=6)
    pyramid(m, (0.55, 0.2, H + 0.17), (0.4, 0.3, 1), 0.4, 0.22, "#2BF05A", "#009C8C", n=6)

    m.piece("Head", joint=(0, -A / 2, H))
    m.box((0, 0, H + 0.28), (A + 0.24, A + 0.24, 0.56), BLUE, bevel=0.14, tex="metal", c2=DEEP)
    for r in (0, 90):
        m.box((0, 0, H + 0.3), (0.66, A + 0.4, 0.64), CREAM, rot=(0, 0, r), bevel=0.05, tex="cloth", c2="#C8A0C0")
    with group(m, rot=(-90, 0, 180), at=(0, 0.1, H + 0.58)):  # star badge on the lid, for the camera above
        puff(m, star(1.12, 0.58, blunt=7), (0, 0), 0.24, "#FFE02E", rim=0.6, inner=0.72, back=0, y=0.0, crown=1.1, tex="metal", c2="#FF9A1F", smooth=False)
    # parachute, blown back so the crate stays in view
    n, c0 = 12, Vector((0, -1.75, H + 2.55))
    q = Matrix.Translation(c0) @ Euler((rad(30), 0, 0)).to_matrix().to_4x4()
    prof = [(2.45, 0.0), (2.1, 0.8), (1.25, 1.38)]
    pt = lambda r, z, i: q @ Vector((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z))
    dome = [[pt(r, z, i) for i in range(n)] for r, z in prof] + [[q @ Vector((0, 0, 1.58))]]
    under = [[q @ Vector((0, 0, 1.15))]] + [[pt(r * 0.94, z - 0.02, i) for i in range(n)] for r, z in (prof[1], prof[0])]
    rings(m, under + dome, CREAM, tex="cloth", c2="#D8A8C8")
    for g in range(0, n, 2):  # orange gores, a touch prouder than the cream dome
        out = [[pt(r * 1.035, z * 1.035 + 0.02, g + e) for e in (0, 1)] for r, z in prof]
        inn = [[pt(r * 0.97, z * 0.97 - 0.03, g + e) for e in (0, 1)] for r, z in prof]
        rings(m, [[out[i][0], out[i][1], inn[i][1], inn[i][0]] for i in range(3)] + [[q @ Vector((0, 0, 1.64))]], ORANGE, tex="cloth", c2="#E02A3A")
    m.lathe(q @ Vector((0, 0, 1.58)), [(0.32, -0.06), (0.24, 0.18)], "#FFC81E", rot=(30, 0, 0), sides=6, tex="metal", c2=AMBER, smooth=False)
    for i in (1, 4, 7, 10):
        a = pt(prof[0][0] * 0.96, 0.05, i + 0.5)
        b = Vector((math.copysign(A / 2 - 0.15, a.x), math.copysign(A / 2 - 0.15, a.y - c0.y), H + 0.48))
        m.tube([b, a], [0.09, 0.08], "#FFF6E0", sides=3, tex="cloth", c2="#C8A0C0")
    swing_open(m)


@S.model(tris=850, res=512)
def LootGift(m):
    A, H = 2.9, 2.0
    TEAL, SEA, PINK, ROSE = "#1FD3E6", "#1E7BE0", "#FF3D8B", "#C01478"
    m.piece("Body", joint=(0, 0, 0))
    m.box((0, 0, H / 2), (A, A, H), TEAL, bevel=0.1, tex="cloth", c2=SEA)
    m.box((0, 0, H + 0.24), (A + 0.36, A + 0.36, 0.62), "#4FE6F2", bevel=0.12, tex="cloth", c2=SEA)
    for r in (0, 90):
        m.box((0, 0, H / 2), (0.72, A + 0.16, H), PINK, rot=(0, 0, r), bevel=0.04, tex="cloth", c2=ROSE)
        m.box((0, 0, H + 0.26), (0.76, A + 0.54, 0.7), "#FF5A9E", rot=(0, 0, r), bevel=0.06, tex="cloth", c2=ROSE)
    dots = ((-0.95, 0.45, 0.24), (-0.72, 1.3, 0.2), (0.74, 0.5, 0.2), (0.98, 1.22, 0.25))
    for az in (0, 90, -90):  # polka dots on the three sides that show, and on the lid corners
        for x, z, r in dots:
            q = Matrix.Rotation(rad(az), 4, "Z") @ Matrix.Translation((x, A / 2, z)) @ Matrix.Rotation(rad(-90), 4, "X")
            rings(m, [[q @ Vector(p) for p in ring(r, d, 7)] for d in (-0.05, 0.03)], "#FFF3C4", tex="plain", c2="#FFC861")
    for x, y, r in ((-1.2, 0.72, 0.2), (1.22, -0.75, 0.24), (-1.15, -1.1, 0.22), (1.25, 1.2, 0.2)):
        rings(m, [ring(r, d, 7) for d in (-0.05, 0.03)], "#FFF3C4", tex="plain", c2="#FFC861")
        move(m.pieces["Body"]["parts"][-1], Matrix.Translation((x, y, H + 0.55)))
    top = H + 0.55
    loop = [(0.08, 0.04), (0.5, 0.62), (1.05, 0.9), (1.5, 0.72), (1.48, 0.28), (0.95, 0.08), (0.4, 0.02)]
    for az, k in ((0, 1.0), (180, 1.0), (90, 0.8), (270, 0.8)):
        with group(m, rot=(0, 0, az), at=(0, 0, top)):
            sweep(m, [(x * k, z * k) for x, z in loop], 0.08, 0.42 * k, PINK if az % 180 == 0 else "#FF6FAE", tex="cloth", c2=ROSE)
    for az, k in ((58, 1.0), (127, 0.9)):  # tails lying over the lid
        with group(m, rot=(0, 0, az), at=(0, 0, top)):
            sweep(m, [(0.1, 0.3), (0.7, 0.22), (1.3 * k, 0.34), (1.85 * k, 0.12), (2.2 * k, -0.35)], 0.07, 0.24, PINK, tex="cloth", c2=ROSE)
    m.box((0, 0, top + 0.28), (0.66, 0.66, 0.56), "#FF82B6", bevel=0.16, tex="cloth", c2=ROSE)
    settle(m)


@S.model(tris=880, res=512)
def LootTrophy(m):
    VIOLET, NAVY = "#7A4DFF", "#3A1BB0"
    m.piece("Body", joint=(0, 0, 0))
    m.box((0, 0, 0.32), (2.6, 2.6, 0.64), VIOLET, bevel=0.14, taper=0.92, tex="stone", c2=NAVY)
    m.box((0, 0, 0.78), (1.95, 1.95, 0.36), "#A884FF", bevel=0.1, tex="stone", c2=NAVY)
    m.box((0, 1.22, 0.34), (1.3, 0.2, 0.4), GOLD, bevel=0.05, tex="metal", c2=AMBER)
    cup = [(0.8, 0.92), (0.66, 1.1), (0.34, 1.26), (0.32, 1.46), (0.52, 1.58), (0.36, 1.72), (0.9, 1.96), (1.36, 2.45), (1.46, 3.15), (1.2, 3.15), (1.05, 2.7), (0, 2.6)]
    m.lathe((0, 0, 0), cup, GOLD, sides=12, tex="metal", c2=AMBER)
    washer(m, (0, 0, 3.15), 1.22, 1.64, 0.3, "#FFE468", n=12, tex="metal", c2=AMBER)
    for s in (-1, 1):  # monster horns for handles
        m.tube([(s * 1.1, 0, 2.3), (s * 1.95, 0, 2.2), (s * 2.45, 0, 2.95), (s * 2.1, 0, 4.0)], [0.42, 0.37, 0.27, 0.0], "#FFF0D0", sides=6, tex="bone", c2="#E0784A")
        m.lathe((s * 1.4, 0, 2.28), [(0.5, -0.12), (0.5, 0.12)], "#FF5A3C", rot=(0, 90, 0), sides=8, tex="metal", c2="#C0204A", smooth=False)
    with group(m, rot=(16, 0, 0), at=(0, 1.28, 2.62)):
        pyramid(m, (0, 0, 0), (0, 1, 0), 0.42, 0.24, "#38E0FF", "#2A5BF0", n=6)
    with group(m, rot=(32, 0, 0), at=(0, -0.1, 3.75)):
        puff(m, star(1.3, 0.7, blunt=8), (0, 0), 0.42, "#FF4FC0", rim=0.5, inner=0.62, back=0.8, tex="crystal", c2="#8A1BE0", smooth=False)
    settle(m)



S.run()
