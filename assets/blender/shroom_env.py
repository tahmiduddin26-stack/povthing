"""World kit for the mushroom moon: dark violet ground, giant spotted toadstool platforms in coral, pink and gold, mint and cyan spore light."""

import math
import os
import random
import sys

import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import shade

# One-sided decals and liners have a single wall, which confuses the kit's "is this face buried" test: leave shapes marked "open" out of it.
_solid_tree = kit._tree
kit._tree = lambda ob: BVHTree.FromPolygons([], []) if ob.get("open") else _solid_tree(ob)


# ------------------------------------------------------------------ helpers
def rad(a):
    return math.radians(a)


def pol(r, a, z=0.0):
    """Point on a circle seen from above; a = 0 is the front (+Y), 90 is right (+X)."""
    return Vector((r * math.sin(rad(a)), r * math.cos(rad(a)), z))


def circ(r, n, ph=0.0):
    return [(r * math.cos(2 * math.pi * i / n + rad(ph)), r * math.sin(2 * math.pi * i / n + rad(ph))) for i in range(n)]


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


def clip(poly, area):
    """Part of a polygon inside a convex counter-clockwise outline."""
    for (ax, ay), (bx, by) in zip(area, area[1:] + area[:1]):
        side = lambda p: (bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)
        out = []
        for p, q in zip(poly, poly[1:] + poly[:1]):
            s, t = side(p), side(q)
            if s >= 0:
                out.append(p)
            if s * t < 0:
                k = s / (s - t)
                out.append((p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k))
        poly = out
        if len(poly) < 3:
            return []
    return poly


def last(m):
    return m.pieces[m.current]["parts"][-1]["ob"].data


def mark_open(m):
    m.pieces[m.current]["parts"][-1]["ob"]["open"] = True


def mark(m):
    return len(m.pieces[m.current]["parts"])


def pose(m, start, rot=(0, 0, 0), pivot=(0, 0, 0), shift=(0, 0, 0)):
    """Rotate / move everything added to the current piece since mark()."""
    R = Euler([rad(a) for a in rot]).to_matrix()
    M = Matrix.Translation(Vector(pivot) + Vector(shift)) @ R.to_4x4() @ Matrix.Translation(-Vector(pivot))
    for p in m.pieces[m.current]["parts"][start:]:
        p["ob"].data.transform(M)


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


def face_to(m, n):
    """Turn the newest open shape so its surface looks along n (open shapes have no inside to go by)."""
    me = last(m)
    mark_open(m)
    if sum((p.normal * p.area for p in me.polygons), Vector()).dot(Vector(n)) < 0:
        me.flip_normals()
    return m


def decal(m, pts, color, n=(0, 0, 1), **kw):
    """One flat painted-on polygon: costs corners - 2 triangles."""
    return decals(m, [pts], color, n, **kw)


def decals(m, polys, color, n=(0, 0, 1), **kw):
    bm = bmesh.new()
    fs = [bm.faces.new([bm.verts.new(p) for p in pts]) for pts in polys]
    bm.normal_update()  # concave shapes triangulate wrongly without a normal
    bmesh.ops.triangulate(bm, faces=fs)
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    mark_open(m)
    for f in last(m).polygons:
        if f.normal.dot(Vector(n)) < 0:
            f.flip()
    return m


def at(pts, z):
    return [(x, y, z) for x, y in pts]


def blob(m, x, y, z, r, color, n=9, seed=1, wob=0.18, **kw):
    """Uneven round spot lying flat."""
    q = random.Random(seed)
    t = q.random() * 6.28
    return decal(m, [(x + r * (1 + q.uniform(-wob, wob)) * math.cos(t + 6.2832 * i / n), y + r * (1 + q.uniform(-wob, wob)) * math.sin(t + 6.2832 * i / n), z) for i in range(n)], color, **kw)


def spin(m, profile, color, loc=(0, 0, 0), rot=(0, 0, 0), sides=12, flip=False, pick=None, up=False, **kw):
    """Lathe without end caps (rims, liners). flip = seen from the inside, up = seen from above. pick(i, row) keeps only some facets."""
    bm = bmesh.new()
    rings = [[bm.verts.new((0, 0, z))] if r < 1e-3 else [bm.verts.new((r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), z)) for i in range(sides)] for r, z in profile]
    for k, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(sides):
            if pick is None or pick(i, k):
                j = (i + 1) % sides
                bm.faces.new(list(dict.fromkeys([a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]])))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    me = last(m)
    mark_open(m)
    for p in me.polygons:  # loose facets cannot agree among themselves which way is out
        d = p.normal.z if up else p.normal.dot(Vector((p.center.x, p.center.y, 0)))
        if (d < 0) != flip:
            p.flip()
    me.transform(Matrix.Translation(Vector(loc)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4())
    return m


def on_side(p0, p1, sides, i, u, v, push=0.04):
    """Point on facet i of a lathe wall between profile points p0 and p1; u across, v up (0..1)."""
    r, z = p0[0] + (p1[0] - p0[0]) * v, p0[1] + (p1[1] - p0[1]) * v
    a, b = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
    x, y = r * (math.cos(a) * (1 - u) + math.cos(b) * u), r * (math.sin(a) * (1 - u) + math.sin(b) * u)
    mid = (a + b) / 2
    return Vector((x + push * math.cos(mid), y + push * math.sin(mid), z)), Vector((math.cos(mid), math.sin(mid), 0))


def side_decal(m, p0, p1, sides, i, uv, color, push=0.04, **kw):
    q = [on_side(p0, p1, sides, i, u, v, push) for u, v in uv]
    return decal(m, [p for p, _ in q], color, n=q[0][1], **kw)


def loft(m, rings, color, cap0=True, cap1=True, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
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
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=caps)
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def slab(m, outline, z0, z1, color, bev=0.0, **kw):
    """Upright extrusion of an outline with a bevelled top."""
    return loft(m, [(outline, z0), (outline, z1 - bev)] + ([(grow(outline, -bev), z1)] if bev else []), color, **kw)


def shards(m, rim, hit, cuts, z0, z1, colors, gap=0.16, bev=0.0, skip=(), drops=(0, 0.08, 0.03, 0.12), jag=0.35, seed=1, **kw):
    """A broken slab: the outline `rim` split along jagged cracks from `hit` to the rim points numbered in `cuts`."""
    q = random.Random(seed)
    n = len(rim)
    ways = []
    for k in cuts:
        a, b = Vector(hit), Vector(rim[k])
        s = Vector((-(b - a).y, (b - a).x)).normalized()
        ways.append([tuple(a + (b - a) * t + s * jag * f * q.uniform(0.6, 1.2)) for t, f in ((0.36, 1), (0.7, -1))])
    for i, k in enumerate(cuts):
        if i in skip:
            continue
        k2 = cuts[(i + 1) % len(cuts)]
        run = [rim[j % n] for j in range(k, (k2 if k2 > k else k2 + n) + 1)]
        poly = grow([hit] + ways[i] + run + ways[(i + 1) % len(cuts)][::-1], -gap)
        slab(m, poly, z0, z1 - drops[i % len(drops)], colors[i % len(colors)], bev=bev, **kw)


LEAF = [0.3, 0.82, 1.0, 0.9, 0.58, 0.0]
SHORT = [0.45, 1.0, 0.75, 0.0]
PETAL = [0.6, 0.95, 1.0, 0.86, 0.42]


def leaf(m, base, tip, width, color, lift=0.0, up=(0, 0, 1), thick=0.16, cup=0.3, shape=LEAF, **kw):
    """Bent, folded leaf or petal with a real thickness. lift = how high it arches."""
    b, t, u = Vector(base), Vector(tip), Vector(up).normalized()
    ctrl = (b + t) / 2 + u * lift * 2
    n = len(shape) - 1
    bm, rows = bmesh.new(), []
    for i, f in enumerate(shape):
        s = i / n
        p = b * (1 - s) ** 2 + ctrl * 2 * s * (1 - s) + t * s * s
        d = ((ctrl - b) * (1 - s) + (t - ctrl) * s).normalized()
        side = d.cross(u).normalized()
        nn = side.cross(d).normalized()
        w = width / 2 * f
        if f < 1e-3:
            rows.append([bm.verts.new(p)])
        else:
            rows.append([bm.verts.new(q) for q in (p - side * w + nn * cup * w, p + nn * thick / 2, p + side * w + nn * cup * w, p - nn * thick / 2)])
    for a, c in zip(rows, rows[1:]):
        for j in range(4):
            q = list(dict.fromkeys([a[j % len(a)], a[(j + 1) % 4 % len(a)], c[(j + 1) % 4 % len(c)], c[j % len(c)]]))
            if len(q) >= 3:
                bm.faces.new(q)
    for row in (rows[0], rows[-1]):
        if len(row) > 1:
            bm.faces.new(row)
    kw.setdefault("tex", "leaf")
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def orb(m, loc, r, color, u=8, v=6, squash=1.0, **kw):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bmesh.ops.scale(bm, vec=(1, 1, squash), verts=bm.verts)
    return m._add(bm, loc, (0, 0, 0), color, **kw)


def aim(n):
    """Rotation (degrees) that turns +Z to n."""
    return tuple(math.degrees(x) for x in Vector(n).normalized().to_track_quat("Z", "Y").to_euler())


def ground(m, color, patches=(), **kw):
    """32 x 32 x 2 slab. The skirt and top are loose faces, so they get no painted edge light and neighbours meet without a line.
    patches = [(outline, color)] are cut into the top."""
    for a in range(4):
        t = Matrix.Rotation(rad(90 * a), 3, "Z")
        decal(m, [t @ Vector(p) for p in ((-16, 16, 0), (16, 16, 0), (16, 16, 2), (-16, 16, 2))], color, n=t @ Vector((0, 1, 0)), **kw)
    outs = [[Vector(p) for p in o] for o, _ in patches]
    pts, faces = [Vector(p) for p in rect(16, 16)], [[0, 1, 2, 3]]
    for o in outs:
        faces.append(list(range(len(pts), len(pts) + len(o))))
        pts += o
    vs, _, fs, *_ = delaunay_2d_cdt(pts, [], faces, 1, 1e-4)

    def patch(f):
        c = sum((vs[a] for a in f), Vector((0, 0))) / len(f)
        for k, o in enumerate(outs):
            if sum((a.y > c.y) != (b.y > c.y) and c.x < a.x + (c.y - a.y) / (b.y - a.y) * (b.x - a.x) for a, b in zip(o, o[1:] + o[:1])) % 2:
                return k + 1
        return 0

    for k in range(len(outs) + 1):
        decals(m, [[(vs[a].x, vs[a].y, 2) for a in f] for f in fs if patch(f) == k], color if k == 0 else patches[k - 1][1], **kw)


def wobbly(x, y, r, n=9, seed=1, wob=0.18):
    q = random.Random(seed)
    return [(x + r * q.uniform(1 - wob, 1 + wob) * math.cos(6.2832 * k / n), y + r * q.uniform(1 - wob, 1 + wob) * math.sin(6.2832 * k / n)) for k in range(n)]


def chevron(x, s, w=1.7, t=0.95, d=1.1):
    """Arrow head outline pointing along s * X, its back at x."""
    p = [(x, w), (x + s * t, w), (x + s * (t + d), 0), (x + s * t, -w), (x, -w), (x + s * d, 0)]
    return p


S = kit.Set("shroom_env")

CORAL, CORAL2 = "#FF6A3C", "#D81F5E"
PINK, PINK2 = "#FF62B4", "#B422A8"
GOLD, GOLD2 = "#FFC62E", "#F0701E"
MINT, MINT2 = "#4FF0B4", "#129CA8"
GLOW, GLOW2 = "#5CF5E8", "#28A8E0"
FLESH, FLESH2 = "#F6E6F2", "#C6A8E4"  # stems
SPOT, SPOT2 = "#F4E4D0", "#F2B08C"  # cream for faces looking up
ROCK, ROCK2 = "#8A62C8", "#4A2C8C"
BARK, BARK2 = "#8E5AA0", "#4C2A70"


def button(m, c, n, r, color=SPOT, h=0.16, sides=6, **kw):
    """Raised round spot on a cap."""
    kw.setdefault("tex", "skin")
    kw.setdefault("c2", SPOT2)
    m.lathe(Vector(c), [(r, -0.2), (r * 0.76, h)], color, rot=aim(n), sides=sides, **kw)


def cap(m, c, R, H, color, c2, sides=10, tex="spots", gill=GLOW, dots=(), dot=SPOT, low=0.22, tilt=(0, 0, 0), lite=False, **kw):
    """Domed mushroom cap, rim centre at c. dots = [(angle, height angle, radius)]."""
    i = mark(m)
    prof = [(R * 0.97, -H * 0.1), (R * 0.9, H * 0.52), (R * 0.52, H * 0.92), (0, H)] if lite else [(R * 0.93, -H * 0.12), (R, H * low), (R * 0.86, H * 0.6), (R * 0.5, H * 0.92), (0, H)]
    m.lathe((0, 0, 0), prof, color, sides=sides, tex=tex, c2=c2, **kw)
    crisp(m, 75)
    decal(m, at(circ(R * 0.92, sides), -H * (0.1 if lite else 0.12) - 0.02), gill, n=(0, 0, -1), tex="glow")
    for a, e, r in dots:
        p = pol(R * 0.97 * math.cos(rad(e)), a, H * (low * 0.5 + (1 - low * 0.5) * math.sin(rad(e))))
        button(m, p, pol(math.cos(rad(e)) / R, a, math.sin(rad(e)) / H), r, dot)
    pose(m, i, rot=tilt, shift=c)


def stem(m, a, b, r0, r1, sides=7, bend=0.0, **kw):
    a, b = Vector(a), Vector(b)
    kw = {"tex": "wood", "c2": FLESH2, "ts": 0.8, **kw}
    mid = (a + b) / 2 + Vector((bend, 0, 0))
    m.tube([a, mid, b] if bend else [a, b], [r0, (r0 + r1) / 2 * 0.92, r1] if bend else [r0, r1], FLESH, sides=sides, curve=False, **kw)


def rock(m, r, h, sides=9, **kw):
    m.lathe((0, 0, 0), [(r, 0), (r * 0.92, h * 0.55), (r * 0.6, h), (0, h)], ROCK, sides=sides, tex="stone", c2=ROCK2, ts=1.2, smooth=False, **kw)


# ------------------------------------------------------------------ ground and border
@S.model(tris=300, res=1024)
def ShroomTile(m):
    m.piece("Body")
    kw = dict(tex="goo", c2="#4A3284", ts=3.2)
    # soft, uneven craters and evenly spread specks: nothing may stand out when the tile repeats 8 x 8
    craters = [(-8.6, 8.2, 3.4), (7.8, -8.4, 3.9), (8.8, 8.6, 2.3), (-8.8, -6.4, 2.7), (0.4, 0.8, 2.0)]
    ground(m, "#5A3A8C", [(wobbly(x, y, r, 9, k, 0.16), "#523482") for k, (x, y, r) in enumerate(craters)], **kw)
    for k, (x, y, r) in enumerate(craters):  # low crater rims
        o = wobbly(x, y, r, 9, k, 0.16)
        inner, outer = grow(o, -0.2), grow(o, 0.5)
        decals(m, [[(*inner[i - 1], 2.03), (*outer[i - 1], 2.03), (*outer[i], 2.03), (*inner[i], 2.03)] for i in range(9)], "#66449A", **kw)
    q = random.Random(3)
    dots = [(-12.6, 1.4, 0.3), (-3.0, 6.2, 0.36), (3.4, 12.6, 0.3), (12.8, 1.8, 0.34), (4.6, -2.8, 0.28), (-3.6, -11.8, 0.34), (-2.4, -4.2, 0.28), (12.6, -14.0, 0.3), (-13.4, 13.6, 0.28), (-13.2, -12.8, 0.32)]
    decals(m, [at(move(circ(r, 6), x, y, q.random() * 60), 2.05) for x, y, r in dots], "#4796A8", tex="glow")
    for x, y, r in ((-3.6, 12.6, 0.6), (4.4, 4.8, 0.55), (1.2, -13.0, 0.55)):  # button mushrooms, low enough to walk over
        spin(m, [(r, 2.0), (r * 0.75, 2.2), (0, 2.28)], "#945090", loc=(x, y, 0), sides=6, up=True, tex="skin", c2="#A87898", ts=5)


@S.model(tris=500)
def ShroomWall(m):
    m.piece("Body")
    m.box((0, 0, 0.55), (16, 5, 1.1), ROCK, bevel=0, taper=(1, 0.9), tex="stone", c2=ROCK2, ts=1.6)
    m.box((0, -1.2, 3.2), (16, 1.6, 5.0), BARK, bevel=0, tex="wood", c2=BARK2, ts=1.4)
    for x, y, h, r, R, c, c2, a in ((-5.75, -0.6, 6.6, 1.35, 2.25, CORAL, CORAL2, 25), (-1.9, -0.15, 5.0, 1.25, 2.3, GOLD, GOLD2, 140), (2.0, -0.7, 7.3, 1.45, 2.65, PINK, PINK2, 200), (5.8, -0.1, 5.6, 1.25, 2.2, CORAL, CORAL2, 80)):
        stem(m, (x, y, 0.6), (x, y, h + 0.2), r, r * 0.75, sides=7)
        cap(m, (x, y, h), R, 1.75, c, c2, sides=9, tex="skin", lite=True, dots=[(a, 38, 0.55), (a + 130, 35, 0.5), (a + 245, 42, 0.5)][: 3 if x < 0 else 2])
    for x, r in ((-3.8, 0.75), (3.9, 0.8)):
        stem(m, (x, 1.45, 0.9), (x, 1.5, 1.9), 0.3, 0.24, sides=5)
        spin(m, [(r, 1.7), (r * 0.72, 2.25), (0, 2.5)], GLOW, loc=(x, 1.5, 0), sides=6, up=True, tex="glow")
        spin(m, [(0.2, 1.75), (r, 1.7)], GLOW2, loc=(x, 1.5, 0), sides=6, up=True, flip=True, tex="glow")


# ------------------------------------------------------------------ pillars
@S.model(tris=500)
def ShroomCap(m):
    m.piece("Body")
    n = 18
    m.lathe((0, 0, 0), [(4.5, 0), (4.5, 0.45)], FLESH, sides=n, tex="wood", c2=FLESH2, smooth=False)
    for k, c in enumerate((GLOW, "#2A86C8")):  # glowing gills
        spin(m, [(4.3, 0.4), (5.75, 1.05)], c, sides=n, flip=True, up=True, pick=lambda i, _: i % 2 == k, tex="glow", smooth=False)
    m.lathe((0, 0, 0), [(4.2, 0.5), (5.7, 0.98), (6.0, 1.35), (6.0, 1.95), (5.75, 2.6), (5.2, 3.0)], CORAL, sides=n, tex="skin", c2=CORAL2)
    crisp(m, 32)
    for i, (x, y, r) in enumerate(((0.3, 0.1, 1.5), (-2.9, 2.0, 1.0), (2.7, 2.4, 1.15), (2.9, -2.0, 0.85), (-0.9, -3.3, 1.05), (-3.7, -0.9, 0.62), (0.0, 3.9, 0.62))):
        blob(m, x, y, 3.04, r, SPOT, n=11, seed=i, wob=0.05, tex="skin", c2=SPOT2)
    for i in range(6):
        button(m, pol(5.88, i * 60 + 22, 1.95), pol(1, i * 60 + 22, 0.25), 0.55, sides=6)


@S.model(tris=250)
def ShroomColumn(m):
    m.piece("Body")
    n = 12
    m.lathe((0, 0, 0), [(4.5, 0), (4.5, 0.6), (3.75, 1.7), (3.65, 6.2), (4.5, 7.4), (4.5, 8)], FLESH, sides=n, tex="wood", c2=FLESH2, ts=0.9)
    crisp(m, 60)
    for a, z, r, c in ((18, 2.5, 1.0, CORAL), (44, 3.7, 0.85, GOLD), (14, 4.9, 0.75, CORAL), (200, 3.6, 1.0, GOLD), (226, 4.8, 0.8, CORAL)):  # shelf mushrooms
        m.lathe(pol(4.42 - r, a, z), [(r, -0.05), (r * 0.8, 0.5), (0, 0.75)], c, rot=(0, 0, 0), sides=8, tex="skin", c2=CORAL2)
    for i, v in ((0, 0.25), (2, 0.75), (5, 0.6), (6, 0.2), (10, 0.35), (11, 0.8)):
        side_decal(m, (3.75, 1.7), (3.65, 6.2), n, i, [(0.5 + 0.27 * math.cos(k * math.pi / 3), v + 0.12 * math.sin(k * math.pi / 3)) for k in range(6)], GLOW, tex="glow")


@S.model(tris=800)
def ShroomTower(m):
    m.piece("Body")
    n = 20
    m.lathe((0, 0, 0), [(4.8, 0), (4.4, 0.8), (4.2, 3.0)], FLESH, sides=n, tex="wood", c2=FLESH2, ts=0.9)
    spin(m, [(4.25, 2.1), (5.15, 1.4), (4.3, 1.42)], SPOT, sides=n, tex="skin", c2=FLESH2)
    for k, c in enumerate((GLOW, "#2A86C8")):
        spin(m, [(4.1, 2.7), (6.5, 3.55)], c, sides=n, flip=True, up=True, pick=lambda i, _: i % 2 == k, tex="glow", smooth=False)
    m.lathe((0, 0, 0), [(4.0, 2.9), (6.45, 3.45), (6.9, 3.95), (6.85, 4.7), (6.45, 5.5), (5.75, 6.0)], PINK, sides=n, tex="skin", c2=PINK2)
    crisp(m, 32)
    blob(m, 0, 0, 6.04, 2.4, SPOT, n=16, seed=2, wob=0.02, tex="skin", c2=SPOT2)
    for i in range(9):
        p = pol(4.25, i * 40 + 20)
        blob(m, p.x, p.y, 6.04, (0.85, 0.6, 0.7)[i % 3], SPOT, n=9, seed=i, wob=0.05, tex="skin", c2=SPOT2)
    for i in range(4):  # lantern mushrooms on the corners
        a = 45 + 90 * i
        t = pol(8.1, a, 6.1)
        m.tube([pol(4.2, a, 2.4), pol(6.9, a, 3.0), pol(8.0, a, 4.4), t], [0.5, 0.45, 0.36, 0.3], FLESH, sides=5, curve=False, tex="wood", c2=FLESH2)
        m.lathe(t, [(1.3, -0.2), (1.32, 0.15), (0.95, 0.75), (0, 1.1)], MINT, sides=8, tex="glow")


# ------------------------------------------------------------------ gadgets
@S.model(tris=500)
def ShroomBouncer(m):
    m.piece("Body")
    n = 16
    m.lathe((0, 0, 0), [(3.75, 0), (3.95, 0.45), (3.4, 0.95), (2.4, 0.95)], ROCK, sides=9, tex="stone", c2=ROCK2, ts=1.2, smooth=False)
    for i in range(3):
        a = 60 + 120 * i
        m.lathe(pol(3.35, a, 0.6), [(0.22, 0), (0.62, 0.35), (0.45, 0.72), (0, 0.85)], GOLD, sides=6, tex="glow")
    m.piece("Extra", joint=(0, 0, 0.85))
    m.lathe((0, 0, 0), [(1.7, 0.7), (1.35, 1.1), (1.5, 1.6)], FLESH, sides=9, tex="wood", c2=FLESH2)
    spin(m, [(1.3, 1.53), (3.58, 1.435)], GOLD, sides=n, up=True, flip=True, tex="glow")
    m.lathe((0, 0, 0), [(1.2, 1.55), (3.6, 1.45), (3.8, 1.75), (3.5, 2.35), (2.85, 2.75), (2.3, 2.92)], MINT, sides=n, tex="goo", c2=MINT2)
    crisp(m, 40)
    for y in (-1.35, 0.1):
        decal(m, at([(-1.5, y), (0, y + 1.15), (1.5, y), (1.5, y + 0.65), (0, y + 1.8), (-1.5, y + 0.65)], 2.97), SPOT, tex="plain")
    for i in range(7):
        a = i * 360 / 7 + 26
        button(m, pol(3.42, a, 2.28), pol(1, a, 1.1), 0.42, sides=6)


@S.model(tris=400)
def ShroomMover(m):
    m.piece("Body")
    o = lambda hx, hy, c: rect(hx, hy, c, 3)
    loft(m, [(o(3.4, 1.9, 1.3), 0), (o(3.0, 1.5, 1.2), 0.9)], FLESH, tex="wood", c2=FLESH2)
    loft(m, [(o(3.1, 1.6, 1.2), 0.45), (o(5.7, 3.7, 2.9), 0.95)], GLOW, tex="glow", cap1=False)
    loft(m, [(o(5.7, 3.7, 2.9), 0.9), (o(6.0, 4.0, 3.1), 1.2), (o(5.95, 3.95, 3.05), 1.55), (o(5.35, 3.35, 2.6), 2.0)], GOLD, tex="skin", c2=GOLD2, smooth=True)
    crisp(m, 35)
    for s in (-1, 1):
        for k in (0, 1):
            decal(m, at(chevron(s * (0.75 + 1.75 * k), s, 1.8), 2.05), "#7A3CB8" if k else "#C83C9C", tex="skin", c2="#5A2C9C")
        for y in (-2.45, 2.45):
            blob(m, s * 2.0, y, 2.05, 0.5, SPOT, n=8, seed=3, wob=0.05, tex="plain")
            button(m, (s * 4.7, y * 1.28, 1.62), (s * 0.5, y * 0.32, 0.75), 0.42, sides=6)


@S.model(tris=350)
def ShroomCrumble(m):
    # a dried-out cap in pieces, spore light leaking through the cracks
    m.piece("Body")
    n = 17
    m.lathe((0, 0, 0), [(2.3, 0), (2.4, 0.6), (3.6, 1.15), (3.5, 1.45)], "#F0409C", sides=14, tex="glow", smooth=False)
    rim = [(x * (1 + 0.03 * (-1) ** i), y * (1 + 0.03 * (-1) ** i)) for i, (x, y) in enumerate(circ(3.95, n, 10))]
    shards(m, rim, (0.5, 0.3), [0, 3, 6, 9, 11, 14], 1.0, 2.0, ["#E8D4F0", "#DCC2EA"], gap=0.17, bev=0.13, skip=(1,), seed=4, tex="skin", c2="#A070C8")
    for x, y, r in ((-2.4, 1.2, 0.62), (2.7, -1.4, 0.5), (0.9, -2.9, 0.5), (-1.9, -1.9, 0.55), (2.9, 0.75, 0.32)):
        blob(m, x, y, 2.03, r, "#C89AD8", n=8, seed=int(x * 9), wob=0.08, tex="skin", c2="#8E58B8")
    for x, y, h, a in ((1.9, 2.3, 0.5, 20), (1.0, 3.0, 0.42, 65), (2.6, 2.0, 0.36, 40)):
        m.box((x, y, 1.42 + h / 2), (h * 1.3, h, h), "#DCC2EA", rot=(0, 0, a), bevel=0, taper=0.7, tex="skin", c2="#A070C8")


@S.model(tris=800)
def ShroomCannon(m):
    # a trumpet mushroom growing between two toadstools
    m.piece("Body")
    m.lathe((0, 0, 0), [(3.6, 0), (3.75, 0.5), (3.3, 0.95)], BARK, sides=12, tex="wood", c2=BARK2, smooth=False)
    decal(m, at(circ(3.1, 12), 0.98), "#D8A8D0", tex="shell", c2="#8E4C98", ts=1.6)
    P = Vector((0, -0.4, 3.7))
    for s in (-1, 1):
        stem(m, (s * 2.75, P.y, 0.7), (s * 2.75, P.y, P.z + 0.3), 0.75, 0.6, sides=7)
        cap(m, (s * 2.75, P.y, P.z + 0.15), 1.15, 1.0, CORAL, CORAL2, sides=9, tex="skin", dots=[(s * 60, 35, 0.3), (s * 60 + 130, 40, 0.26), (s * 60 - 120, 40, 0.26)])
    m.piece("Head", joint=P)
    i, n = mark(m), 14
    prof = [(0, -2.5), (1.15, -2.35), (1.62, 0.4), (1.85, 1.6), (2.5, 2.7), (3.05, 3.3)]
    for k, c in enumerate((PINK, "#D93AA4")):
        spin(m, prof, c, sides=n, pick=lambda a, _: a % 2 == k, tex="skin", c2=PINK2, smooth=False)
    spin(m, [(3.05, 3.3), (2.95, 3.5), (2.6, 3.3)], SPOT, sides=n, up=True, tex="skin", c2="#FFB0D8")
    spin(m, [(2.6, 3.3), (2.0, 2.3), (1.42, 0.6), (0, 0.2)], GLOW, sides=n, up=True, tex="glow")
    m.pieces["Head"]["parts"][-1]["c"] = kit._lin("#36C6D2")
    spin(m, [(2.02, 2.36), (1.8, 1.8)], GOLD, sides=n, up=True, tex="glow")
    for q in m.pieces["Head"]["parts"][i:]:  # wavy lip
        for v in q["ob"].data.vertices:
            r = math.hypot(v.co.x, v.co.y)
            v.co.z += 0.24 * (r / 3) ** 3 * math.sin(4 * math.atan2(v.co.y, v.co.x) + 0.6)
    spin(m, [(1.4, -0.9), (1.9, -0.75), (1.9, -0.3), (1.5, -0.15)], GOLD, sides=n, tex="skin", c2=GOLD2, smooth=False)
    pose(m, i, rot=(-46, 0, 0), shift=P)


# ------------------------------------------------------------------ decorations
@S.model(tris=500)
def ShroomPropLantern(m):
    m.piece("Body")
    rock(m, 2.1, 0.9)
    top = Vector((0.5, 0.5, 8.1))
    m.tube([(-0.3, -0.3, 0.5), (-0.7, -0.5, 3.0), (-0.2, -0.1, 5.8), top + Vector((0, 0, 0.6))], [0.75, 0.55, 0.45, 0.45], FLESH, sides=6, tex="wood", c2=FLESH2)
    i = mark(m)
    m.lathe((0, 0, 0), [(3.0, -0.5), (3.25, -0.1), (2.75, 1.35), (1.7, 2.6), (0.5, 3.15), (0, 3.2)], "#38DCCB", sides=11, tex="goo", c2="#2A78E0")
    decal(m, at(circ(2.97, 11), -0.52), GOLD, n=(0, 0, -1), tex="glow")
    for a, e, z, r in ((10, 2.75, 1.3, 0.6), (85, 2.55, 1.6, 0.48), (150, 2.75, 1.25, 0.55), (225, 2.5, 1.65, 0.6), (300, 2.7, 1.35, 0.5), (50, 1.45, 2.75, 0.42), (190, 1.4, 2.8, 0.45)):
        button(m, pol(e, a, z), pol(1, a, 0.75 if z < 2 else 1.4), r)
    for a in (20, 140, 260):  # glowing spore drops
        m.lathe(pol(2.35, a, -2.0), [(0, 0), (0.42, 0.45), (0.1, 1.2), (0.1, 1.8)], GOLD, sides=5, tex="glow")
    pose(m, i, rot=(-9, 6, 0), shift=top)
    stem(m, (1.4, 0.9, 0.3), (1.6, 1.1, 1.7), 0.26, 0.2, sides=5)
    cap(m, (1.6, 1.1, 1.6), 0.9, 0.8, PINK, SPOT, sides=8, lite=True)


@S.model(tris=500)
def ShroomPropCluster(m):
    m.piece("Body")
    rock(m, 2.5, 0.7, 10)
    stem(m, (0, -0.4, 0.3), (0.2, -0.4, 4.4), 0.85, 0.55, sides=8, bend=-0.25)
    cap(m, (0.2, -0.4, 4.2), 2.5, 1.9, CORAL, CORAL2, sides=12, tex="skin", dots=[(5, 30, 0.6), (75, 35, 0.48), (140, 30, 0.6), (215, 38, 0.5), (290, 32, 0.6), (30, 72, 0.5)], tilt=(-6, 5, 0))
    stem(m, (1.3, 1.0, 0.3), (1.9, 1.3, 2.3), 0.5, 0.36, sides=6)
    cap(m, (1.9, 1.3, 2.2), 1.4, 1.1, GOLD, SPOT, sides=9, lite=True, tilt=(-10, 12, 0))
    stem(m, (-1.3, 1.0, 0.3), (-1.7, 1.4, 1.6), 0.4, 0.3, sides=6)
    cap(m, (-1.7, 1.4, 1.5), 1.1, 0.95, PINK, SPOT, sides=8, lite=True, tilt=(-10, -12, 0))


@S.model(tris=500)
def ShroomPropMorel(m):
    m.piece("Body")
    rock(m, 2.0, 0.6)
    stem(m, (0, 0, 0.3), (0, 0, 2.7), 1.05, 0.8, sides=9)
    n, prof = 12, [(1.95, 2.3), (2.25, 3.2), (2.05, 4.3), (1.6, 5.3), (0.95, 6.1), (0.3, 6.5)]
    m.lathe((0, 0, 0), [(0.7, 2.45)] + prof, GOLD, sides=n, tex="skin", c2=GOLD2, smooth=False)
    for k in range(4):  # honeycomb pits
        for i in range(n):
            if (i + k) % 2 == 0:
                side_decal(m, prof[k], prof[k + 1], n, i, [(0.5, 0.02), (0.98, 0.3), (0.98, 0.7), (0.5, 0.98), (0.02, 0.7), (0.02, 0.3)], "#A8386A", push=0.03, tex="skin", c2="#6A1E68")
    for a, h in ((60, 1.5), (150, 1.1), (290, 1.7)):
        m.lathe(pol(1.75, a, 0.3), [(0.16, 0), (0.18, h * 0.6), (0.55, h * 0.6), (0.4, h), (0, h * 1.2)], GLOW, sides=6, tex="glow")


@S.model(tris=500)
def ShroomPropLog(m):
    m.piece("Body")
    n = 12
    i = mark(m)
    spin(m, [(1.55, -3.2), (1.75, -2.4), (1.65, 1.6), (1.8, 3.2)], BARK, sides=n, tex="wood", c2=BARK2, ts=1.0, smooth=False)
    for s in (-1, 1):  # hollow ends
        r = 1.8 if s > 0 else 1.55
        spin(m, [(r, s * 3.2), (r - 0.4, s * 3.22)], "#E4B8D8", sides=n, up=True, flip=s < 0, tex="skin", c2="#A868B0", smooth=False)
        spin(m, [(r - 0.4, s * 3.22), (r - 0.5, s * 1.9), (0, s * 1.8)], "#5A2A78", sides=n, up=True, flip=s < 0, tex="plain", smooth=False)
    pose(m, i, rot=(0, 90, 0), shift=(0, 0, 1.62))
    pose(m, i, rot=(0, 0, 16))
    for x, y, z, r, c in ((-1.6, 1.35, 1.7, 1.0, CORAL), (0.3, 1.75, 1.25, 0.85, GOLD), (1.4, 1.95, 2.1, 0.95, CORAL)):
        m.lathe((x, y, z), [(r, -0.05), (r * 0.8, 0.32), (0, 0.5)], c, sides=8, tex="spots", c2=SPOT, ts=1.4)
    stem(m, (-0.9, -0.2, 2.9), (-1.0, -0.1, 4.0), 0.35, 0.28, sides=6)
    cap(m, (-1.0, -0.1, 3.9), 1.15, 0.95, MINT, MINT2, sides=9, tex="skin", gill=GOLD, lite=True, dots=[(20, 35, 0.3), (140, 38, 0.3), (260, 35, 0.3)])
    stem(m, (1.2, 0.2, 2.9), (1.3, 0.3, 3.5), 0.26, 0.2, sides=5)
    cap(m, (1.3, 0.3, 3.4), 0.75, 0.7, PINK, SPOT, sides=7, lite=True)


@S.model(tris=500)
def ShroomPropPuffball(m):
    m.piece("Body")
    rock(m, 2.7, 0.55, 10)
    for x, y, r, c, c2, tilt in ((-0.5, -0.3, 1.75, "#FFB0DC", "#C858C0", (-14, -8, 0)), (1.65, 0.8, 1.05, "#8CF0E0", "#3A9CE0", (-18, 20, 0)), (0.0, 1.95, 0.7, GOLD, GOLD2, (-30, 0, 0))):
        i, n = mark(m), 11 if r > 1.5 else 8
        m.lathe((0, 0, 0), [(r * 0.55, -r * 0.8), (r * 0.98, -r * 0.2), (r * 0.92, r * 0.4), (r * 0.5, r * 0.85), (r * 0.34, r * 1.08)], c, sides=n, tex="spots", c2=c2, ts=1.5)
        spin(m, [(r * 0.34, r * 1.08), (r * 0.2, r * 0.8), (0, r * 0.75)], "#FFF08C", sides=n, up=True, tex="glow", smooth=False)
        pose(m, i, rot=tilt, shift=(x, y, r * 0.85 + 0.2))
    # a puff of spores, each ball sunk into the next so nothing floats
    d = Vector((-0.75, 0.15, 3.3))
    for k, (dx, dy, dz, r) in enumerate(((0, 0, 0, 0.55), (0.45, 0.25, 0.6, 0.5), (-0.3, 0.45, 0.85, 0.42), (0.2, 0.55, 1.3, 0.34))):
        orb(m, d + Vector((dx, dy, dz)), r, "#FFE86A", u=6, v=4, tex="glow")


S.run()
