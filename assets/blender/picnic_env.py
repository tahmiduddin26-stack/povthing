"""World kit for the giant picnic: an ant-high lawn with a faded blanket, red and blue gingham, wicker, jam, cutlery and watermelon."""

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


def bed(m, outline, hit, z, color, **kw):
    """What shows between the shards: a fan from the hit point, which no shard covers, so the kit keeps every triangle."""
    return decals(m, [[(*hit, z), (*a, z), (*b, z)] for a, b in zip(outline, outline[1:] + outline[:1])], color, **kw)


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


S = kit.Set("picnic_env")

RED, RED2 = "#F03C34", "#B0184C"
ROSE = "#FF9C88"  # the middle tone of red gingham
CREAM, CREAM2 = "#FFF2DC", "#F2C8A0"
CREAMT = "#F0E4D0"  # cream for faces that look straight up
BLUE, BLUE2 = "#3E8CF4", "#2450C0"
PALE = "#9CC8F8"  # the middle tone of blue gingham
SUN, SUN2 = "#FFCE30", "#F0801E"
STEEL, STEEL2 = "#E2EAF6", "#8898C4"
WICK, WICK2, WICKD = "#F0B868", "#B06C30", "#C8843C"
WOOD, WOOD2 = "#E8AE6C", "#A0603A"
GREEN, GREEN2 = "#7CCB46", "#1F8458"
JAM, JAM2 = "#E8203C", "#8E0C44"
BREAD, BREAD2 = "#FFE2AC", "#E0984C"

RG, BG = (CREAMT, ROSE, RED), (CREAMT, PALE, BLUE)


def gingham(m, area, pitch, z, tones, rot=0.0, put=None, n=(0, 0, 1), skip_light=False, **kw):
    """Checked cloth inside a convex outline. put maps (x, y) to a point, to lay it on another plane."""
    put = put or (lambda x, y: (x, y, z))
    half = int(max(math.hypot(*p) for p in area) / pitch) + 1
    cells = [[], [], []]
    for i in range(-half, half + 1):
        for j in range(-half, half + 1):
            q = move([((i + a) * pitch, (j + b) * pitch) for a, b in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))], 0, 0, rot)
            q = clip(q, area)
            if q:
                cells[i % 2 + j % 2].append([put(x, y) for x, y in q])
    for k, c in enumerate(tones):
        if cells[k] and not (skip_light and k == 0):
            decals(m, cells[k], c, n=n, **{"tex": "cloth", "c2": shade(c, 0.86), **kw})


def weave(m, x0, x1, z0, z1, nx, nz, put, n, c=WICKD, c2=WICK2):
    """Every second patch of a basket wall, painted over its base colour."""
    w, h = (x1 - x0) / nx, (z1 - z0) / nz
    decals(m, [[put(x0 + (i + a) * w, z0 + (k + b) * h) for a, b in ((0.06, 0.08), (0.94, 0.08), (0.94, 0.92), (0.06, 0.92))] for i in range(nx) for k in range(nz) if (i + k) % 2], c, n=n, tex="wood", c2=c2)


def berry(m, loc, r, tilt=(0, 0, 0), sides=9, seeds=True, leaves=6):
    """Strawberry standing on its tip, crown up, its middle at loc."""
    i = mark(m)
    prof = [(r * 0.2, -r * 1.25), (r * 0.72, -r * 0.6), (r, r * 0.25), (r * 0.82, r * 0.8), (r * 0.3, r)]
    m.lathe((0, 0, 0), prof, RED, sides=sides, tex="skin", c2=RED2)
    if seeds:
        for k in (0, 1, 2):
            for f in range(sides):
                if (f + k) % 2:
                    side_decal(m, prof[k], prof[k + 1], sides, f, [(0.5, 0.25), (0.66, 0.5), (0.5, 0.72), (0.34, 0.5)], SUN, push=0.03, tex="glow")
    star = [(r * (1.0 if k % 2 == 0 else 0.52) * math.cos(math.pi * k / leaves), r * (1.0 if k % 2 == 0 else 0.52) * math.sin(math.pi * k / leaves), r * (0.82 if k % 2 == 0 else 1.06)) for k in range(2 * leaves)]
    for side, dz in ((1, 0.0), (-1, -0.12 * r)):
        decals(m, [[(0, 0, r * 1.12 + dz), star[k], star[(k + 1) % len(star)]] for k in range(len(star))], GREEN, n=(0, 0, side), tex="skin", c2=GREEN2)
    m.tube([(0, 0, r), (r * 0.12, 0, r * 1.5)], [r * 0.14, r * 0.11], GREEN, sides=5, curve=False, tex="plain")
    pose(m, i, rot=tilt, shift=loc)


def tuft(m, x, y, z, h, a=0, n=3, c=GREEN):
    for k in range(n):
        d = a + 360 * k / n
        m.lathe((x, y, z), [(0.26, 0), (0.2, h * 0.5), (0, h)], c, rot=(18 * math.cos(rad(d)), 18 * math.sin(rad(d)), 0), sides=3, tex="skin", c2=GREEN2, smooth=False)


# ------------------------------------------------------------------ ground and border
@S.model(tris=300, res=1024)
def PicnicTile(m):
    # plain mown lawn: everything small, soft and evenly spread, so an 8 x 8 field shows no repeat
    m.piece("Body")
    spots = [(-9.5, 9.0, 4.6, 0), (1.5, 10.2, 3.6, 1), (10.4, 7.6, 4.0, 0), (-10.4, -1.6, 3.7, 1), (0.4, 0.6, 4.4, 0), (10.2, -2.6, 3.8, 1), (-7.2, -10.6, 4.0, 0), (3.6, -9.8, 4.2, 1)]
    ground(m, "#4E9A48", [(wobbly(x, y, r, 8, k, 0.2), "#539F4B" if light else "#499346") for k, (x, y, r, light) in enumerate(spots)], tex="fur", c2="#2E7452", ts=2.6)
    q = random.Random(12)
    blades = []
    for x, y in ((-12.6, 5.4), (-13.0, -6.6), (-4.4, 12.8), (5.6, 13.0), (13.0, 3.2), (12.4, -8.0), (6.0, -13.2), (-3.0, -12.6), (-6.0, 4.0), (4.6, 5.2), (6.4, -4.4), (-4.4, -4.8), (13.2, 12.4), (-11.8, -13.0)):
        a0 = q.random() * 360
        for d in (-38, 0, 38):  # grass tufts seen from above
            u, v, o = pol(1, a0 + d), pol(1, a0 + d + 90), Vector((x, y, 2.05))
            blades.append([o - v * 0.13, o + u * 0.7 - v * 0.17, o + u * (1.7 if d == 0 else 1.35), o + u * 0.7 + v * 0.17])
    decals(m, blades, "#68B04E", tex="plain")
    for x, y, r in ((-8.8, 11.6, 0.3), (9.6, 0.4, 0.3), (-1.4, -7.6, 0.32), (1.6, 6.4, 0.24), (11.0, -12.8, 0.28), (-13.4, 0.8, 0.26)):  # crumbs
        blob(m, x, y, 2.08, r, "#AE9455", n=5, seed=int(x * 7 + 99), wob=0.15, tex="plain")
    for x, y in ((-9.8, 1.6), (0.6, 13.6), (9.2, 9.0), (1.4, -1.6), (-9.0, -9.0), (9.0, -8.6)):  # daisies
        decal(m, [(x + (0.52 if k % 2 else 0.26) * math.cos(math.pi * k / 5), y + (0.52 if k % 2 else 0.26) * math.sin(math.pi * k / 5), 2.05) for k in range(10)], "#CBD3B8", tex="plain")
        decal(m, at(move(circ(0.2, 4), x, y), 2.08), "#D0A83C", tex="plain")


@S.model(tris=500)
def PicnicWall(m):
    # a checked windbreak held up by giant children's cutlery
    m.piece("Body")
    m.box((0, 0, 0.5), (16, 5, 1.0), GREEN, bevel=0, taper=(1, 0.86), tex="fur", c2=GREEN2, ts=1.4)
    m.box((0, -0.75, 3.7), (16, 0.7, 5.4), CREAM, bevel=0, tex="cloth", c2=CREAM2)
    gingham(m, [(-8, -2.55), (8, -2.55), (8, 2.55), (-8, 2.55)], 1.6, 0, RG, put=lambda x, z: (x, -0.36, z + 3.75), n=(0, 1, 0), skip_light=True, tex="glow")
    m.box((0, -0.75, 6.45), (16, 0.95, 0.4), RED, bevel=0, tex="cloth", c2=RED2)
    for x, kind, c, c2 in ((-6, 0, SUN, SUN2), (-2, 1, BLUE, BLUE2), (2, 2, SUN, SUN2), (6, 1, BLUE, BLUE2)):
        y = 0.15
        m.box((x, y, 2.9), (1.15, 0.8, 4.2), c, bevel=0, taper=(0.72, 0.85), tex="skin", c2=c2)
        m.box((x, y, 5.5), (0.5, 0.42, 1.6), STEEL, bevel=0, tex="metal", c2=STEEL2)
        if kind == 0:  # fork
            m.plate((x, y, 6.0), [(-0.3, 0), (0.3, 0), (1.05, 0.8), (1.05, 3.0), (0.6, 3.0), (0.55, 1.4), (0.24, 1.4), (0.22, 3.0), (-0.22, 3.0), (-0.24, 1.4), (-0.55, 1.4), (-0.6, 3.0), (-1.05, 3.0), (-1.05, 0.8)], 0.45, STEEL, tex="metal", c2=STEEL2)
        elif kind == 2:  # knife
            m.plate((x, y, 6.0), [(-0.3, 0), (0.3, 0), (0.75, 0.3), (0.85, 1.8), (0.55, 2.8), (0.0, 3.0), (-0.45, 2.8), (-0.5, 0.3)], 0.45, STEEL, tex="metal", c2=STEEL2)
        else:  # spoon
            o = lambda k: [(1.15 * k * math.cos(math.pi * i / 5), 1.5 * k * math.sin(math.pi * i / 5)) for i in range(10)]
            loft(m, [(o(0.75), -0.25), (o(1), 0.12), (o(0.78), 0.18), (o(0.55), -0.05)], STEEL, loc=(x, y, 7.45), rot=(-90, 0, 0), tex="metal", c2=STEEL2)
    for x, y, h in ((-4.1, 1.7, 1.3), (0.1, 1.5, 1.1), (4.0, 1.8, 1.4)):
        tuft(m, x, y, 0.9, h, x * 40)


# ------------------------------------------------------------------ pillars
@S.model(tris=500)
def PicnicCap(m):
    # a little table with a checked cloth
    m.piece("Body")
    o = lambda h, c=2.0: rect(h, h, c)
    loft(m, [(o(5.0, 1.6), 0), (o(5.3, 1.7), 1.0)], WOOD, tex="wood", c2=WOOD2)
    loft(m, [(o(5.95), 0.95), (o(5.9), 2.65), (o(5.55, 1.85), 3.0)], CREAM, tex="cloth", c2=CREAM2)
    for a in range(4):  # checks run on down the sides, above a red hem
        t = Matrix.Rotation(rad(90 * a), 3, "Z")
        side = lambda x, z: t @ Vector((x, 5.97 - 0.03 * (z - 0.95), z))
        nn = t @ Vector((0, 1, 0))
        decals(m, [[side(x + p, z) for p, z in ((-0.8, 1.75), (0.8, 1.75), (0.8, 2.6), (-0.8, 2.6))] for x in (-1.6, 1.6)], RED, n=nn, tex="cloth", c2=RED2)
        decals(m, [[side(x + p, z) for p, z in ((-0.8, 1.75), (0.8, 1.75), (0.8, 2.6), (-0.8, 2.6))] for x in (0, -3.2, 3.2)], ROSE, n=nn, tex="cloth", c2=RED)
    loft(m, [(o(6.0), 0.9), (o(6.0), 1.4)], RED, tex="cloth", c2=RED2)
    gingham(m, o(5.5, 1.8), 1.6, 3.03, RG)


@S.model(tris=250)
def PicnicColumn(m):
    # a round wicker drum with the same braided rim at both ends
    m.piece("Body")
    n = 14
    m.lathe((0, 0, 0), [(4.5, 0), (4.5, 0.9), (4.0, 1.0)], WICK, sides=n, tex="cloth", c2=WICK2, ts=0.6, smooth=False)
    m.lathe((0, 0, 0), [(4.0, 7.0), (4.5, 7.1), (4.5, 8)], WICK, sides=n, tex="cloth", c2=WICK2, ts=0.6, smooth=False)
    prof = [(4.05, 0.95 + 1.525 * k) for k in range(5)]
    for k, (c, c2) in enumerate(((WICK, WICK2), ("#B87434", "#7C4420"))):
        spin(m, prof, c, sides=n, pick=lambda i, r: (i + r) % 2 == k, tex="wood", c2=c2, ts=0.8, smooth=False)


@S.model(tris=800)
def PicnicTower(m):
    # the hamper: woven sides, a strapped lid with a blue cloth, strawberries on the corners
    m.piece("Body")
    o = lambda h, c=0.9: rect(h, h, c)
    loft(m, [(o(5.7), 0), (o(6.2), 3.9)], WICK, tex="wood", c2=WICK2)
    for a in range(4):
        t = Matrix.Rotation(rad(90 * a), 3, "Z")
        weave(m, -5.0, 5.0, 0.35, 3.6, 7, 3, lambda x, z: t @ Vector((x * (1 + 0.02 * z), 5.74 + 0.128 * z, z)), t @ Vector((0, 1, 0)), "#B87434", "#7C4420")
    loft(m, [(o(6.75), 3.75), (o(6.75), 4.45)], WICKD, tex="cloth", c2=WICK2, ts=0.6)
    loft(m, [(o(6.55), 4.4), (o(6.55), 5.6), (o(6.2, 0.8), 6.0)], WICK, tex="wood", c2=WICK2)
    decal(m, at(rect(4.35, 4.35), 6.03), BLUE, tex="cloth", c2=BLUE2)
    gingham(m, rect(4.0, 4.0), 1.6, 6.06, BG)
    for s in (-1, 1):  # straps, buckles and side handles
        x = s * 5.25
        decal(m, [(x - 0.45, 6.2, 6.04), (x + 0.45, 6.2, 6.04), (x + 0.45, -6.2, 6.04), (x - 0.45, -6.2, 6.04)], RED, tex="skin", c2=RED2)
        for f in (-1, 1):
            m.box((x, f * 6.62, 4.55), (0.9, 0.42, 2.3), RED, bevel=0, tex="skin", c2=RED2)
            m.box((x, f * 6.78, 4.1), (1.3, 0.4, 0.8), SUN, bevel=0, tex="metal", c2=SUN2)
        m.tube([(s * 6.3, -1.7, 2.6), (s * 7.0, -1.4, 3.2), (s * 7.0, 1.4, 3.2), (s * 6.3, 1.7, 2.6)], 0.32, RED, sides=6, curve=False, tex="skin", c2=RED2)
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        p = Vector((sx * 5.35, sy * 5.35, 6.0))
        m.lathe(p, [(0.95, 0.12), (1.02, 0.5), (0.72, 1.15), (0.28, 1.6), (0, 1.68)], RED, sides=8, tex="spots", c2="#FFD070", ts=2.6)
        decals(m, [[p + pol(0.5, 60 * k - 30, 0.32), p + pol(1.4, 60 * k, 0.08), p + pol(0.5, 60 * k + 30, 0.32)] for k in range(6)], GREEN, tex="skin", c2=GREEN2)


# ------------------------------------------------------------------ gadgets
@S.model(tris=500)
def PicnicBouncer(m):
    # a jam jar whose cloth lid is stretched tight as a drum
    m.piece("Body")
    n = 16
    m.lathe((0, 0, 0), [(3.3, 0), (3.7, 0.4), (3.7, 1.0), (3.1, 1.35)], JAM, sides=n, tex="goo", c2=JAM2)
    m.piece("Extra", joint=(0, 0, 1.1))
    m.lathe((0, 0, 0), [(3.0, 1.2), (3.05, 2.2), (2.85, 2.75), (2.35, 3.0)], BLUE, sides=n, tex="cloth", c2=BLUE2)
    crisp(m, 30)
    bm = bmesh.new()  # ruffled skirt, two-sided
    k2 = 2 * 11
    rows = [[bm.verts.new(pol(r + (0.0 if k % 2 else dr), k * 360 / k2, z - (0.0 if k % 2 else dz))) for k in range(k2)] for r, dr, z, dz in ((3.0, 0, 1.95, 0), (3.7, 0.3, 1.35, 0.3), (2.95, 0, 1.75, 0))]
    for a, b in zip(rows, rows[1:]):
        for k in range(k2):
            bm.faces.new((a[k], a[(k + 1) % k2], b[(k + 1) % k2], b[k]))
    m._add(bm, (0, 0, 0), (0, 0, 0), PALE, tex="cloth", c2=BLUE, smooth=False)
    mark_open(m)
    m.torus((0, 0, 2.0), 3.05, 0.2, SUN, sides=n, ring=4, tex="skin", c2=SUN2)
    gingham(m, circ(2.33, n), 1.05, 3.02, BG)
    decal(m, at(circ(1.55, 12), 3.05), CREAMT, tex="cloth", c2=CREAM2)
    for y in (-0.95, 0.0):
        decal(m, at([(-0.95, y), (0, y + 0.72), (0.95, y), (0.95, y + 0.45), (0, y + 1.17), (-0.95, y + 0.45)], 3.08), RED, tex="skin", c2=RED2)


@S.model(tris=400)
def PicnicMover(m):
    # a serving board on lemon-slice wheels
    m.piece("Body")
    o = lambda hx, hy, c: rect(hx, hy, c, 2)
    loft(m, [(o(5.2, 3.3, 0.9), 0.95), (o(5.4, 3.5, 1.0), 1.75), (o(5.15, 3.25, 0.9), 2.0)], WOOD, tex="wood", c2=WOOD2)
    decal(m, at(o(4.8, 2.9, 0.8), 2.03), CREAMT, tex="wood", c2="#F0C48C")
    for s in (-1, 1):
        for k in (0, 1):
            decal(m, at(chevron(s * (0.6 + 1.75 * k), s, 1.9, 0.95, 1.1), 2.06), BLUE if k else RED, tex="skin", c2=BLUE2 if k else RED2)
        m.tube([(s * 5.1, -1.3, 1.5), (s * 5.75, -1.1, 1.6), (s * 5.75, 1.1, 1.6), (s * 5.1, 1.3, 1.5)], 0.25, RED, sides=5, curve=False, tex="skin", c2=RED2)
        for x in (-3.3, 3.3):
            i = mark(m)
            m.lathe((0, 0, 0), [(1.0, -0.6), (1.0, 0.0)], SUN, sides=10, tex="skin", c2=SUN2, smooth=False)
            decal(m, at(circ(0.88, 8), 0.02), CREAM, tex="plain")
            decals(m, [[(0.72 * math.cos(rad(72 * k + d)) * f, 0.72 * math.sin(rad(72 * k + d)) * f, 0.05) for d, f in ((36, 0.16), (5, 1), (67, 1))] for k in range(5)], "#FFB81C", tex="glow")
            pose(m, i, rot=(-90 * s, 0, 0), shift=(x, s * 3.95, 1.0))


@S.model(tris=350)
def PicnicCrumble(m):
    # a jam biscuit, its top snapped to pieces
    m.piece("Body")
    n = 16
    wavy = lambda r: [(x * (1 if i % 2 else 0.93), y * (1 if i % 2 else 0.93)) for i, (x, y) in enumerate(circ(r, n))]
    loft(m, [(wavy(3.6), 0), (wavy(3.9), 0.7)], "#E8A850", tex="bone", c2="#B4682A")
    loft(m, [(circ(3.6, 14), 0.6), (circ(3.5, 14), 1.35)], JAM, cap1=False, tex="goo", c2=JAM2)
    mark_open(m)
    bed(m, circ(3.5, 14), (0.3, -0.35), 1.35, JAM, tex="goo", c2=JAM2)
    shards(m, wavy(4.0), (0.3, -0.35), [1, 4, 6, 9, 11, 14], 1.05, 2.0, ["#FFD488", "#F8C470"], gap=0.17, bev=0.14, skip=(5,), seed=6, tex="bone", c2="#D88838")
    for x, y, h, a in ((2.0, -2.3, 0.5, 20), (1.35, -2.9, 0.4, 65), (2.6, -1.5, 0.36, 40)):
        m.box((x, y, 1.3 + h / 2), (h * 1.3, h, h), "#FFD488", rot=(0, 0, a), bevel=0, taper=0.7, tex="bone", c2="#D88838")
    for x, y in ((-2.3, 0.7), (-0.8, 2.6), (2.5, 1.5), (-2.8, -1.2), (1.1, 2.3)):  # sugar crystals
        blob(m, x, y, 2.03, 0.3, CREAMT, n=5, seed=int(x * 10 + 50), wob=0.1, tex="plain")


@S.model(tris=800)
def PicnicCannon(m):
    # a picnic flask slung between two watermelon slices
    m.piece("Body")
    m.lathe((0, 0, 0), [(3.5, 0), (3.8, 0.35), (3.8, 0.7), (3.4, 0.85), (3.2, 0.6)], CREAM, sides=14, tex="skin", c2=CREAM2)
    crisp(m, 30)
    spin(m, [(3.79, 0.73), (3.42, 0.87)], BLUE, sides=14, up=True, tex="skin", c2=BLUE2)
    P = Vector((0, -0.4, 3.7))
    for s in (-1, 1):
        x = s * 2.7
        arc = [(2.35 * math.sin(rad(a)), 3.75 - 3.3 * math.cos(rad(a))) for a in (-44, -22, 0, 22, 44)]
        arc2 = [(2.62 * math.sin(rad(a)), 3.75 - 3.65 * math.cos(rad(a))) for a in (-44, -22, 0, 22, 44)]
        m.plate((x, P.y, 0.35), arc + [(0.45, 4.0), (-0.45, 4.0)], 0.7, "#FF4858", rot=(0, 0, 90), tex="skin", c2=RED2)
        m.plate((x, P.y, 0.35), arc2 + arc[::-1], 0.86, GREEN, rot=(0, 0, 90), tex="stripes", c2="#1E7848", ts=2)
        decals(m, [[(x + s * 0.37, P.y + a + p, 0.35 + b + q) for p, q in ((0, -0.2), (0.11, 0), (0, 0.2), (-0.11, 0))] for a, b in ((-0.8, 1.7), (0, 1.35), (0.8, 1.7), (-0.42, 2.4), (0.42, 2.4))], "#3A1C2C", n=(s, 0, 0), tex="plain")
        m.cyl((x + s * 0.1, P.y, P.z), 0.6, 0.95, SUN, rot=(0, 90, 0), sides=8, bevel=0, tex="metal", c2=SUN2, smooth=False)
    m.piece("Head", joint=P)
    i, n = mark(m), 14
    spin(m, [(0, -2.8), (1.6, -2.8), (1.85, -2.5), (1.95, -1.5)], SUN, sides=n, tex="skin", c2=SUN2)
    crisp(m, 50)
    spin(m, [(1.9, -1.6), (2.2, -1.4), (2.2, 1.4), (2.0, 1.8)], RED, sides=n, tex="metal", c2=RED2)
    crisp(m, 50)
    for z in (-0.9, 0.2):
        spin(m, [(2.24, z), (2.24, z + 0.55)], CREAM, sides=n, tex="skin", c2=CREAM2, smooth=False)
    spin(m, [(2.0, 1.7), (2.05, 2.2), (2.65, 2.9), (2.65, 3.5), (2.25, 3.6)], STEEL, sides=n, tex="metal", c2=STEEL2)
    crisp(m, 35)
    spin(m, [(2.25, 3.6), (1.9, 2.2), (1.8, 0.6), (0, 0.5)], "#3C74E0", sides=n, up=True, tex="glow")
    spin(m, [(1.94, 2.2), (1.86, 1.5)], PALE, sides=n, up=True, tex="glow")
    m.tube([(0, -2.0, -1.3), (0, -3.1, -1.1), (0, -3.1, 1.0), (0, -2.0, 1.2)], 0.3, BLUE, sides=6, curve=False, tex="skin", c2=BLUE2)
    pose(m, i, rot=(-46, 0, 0), shift=P)


# ------------------------------------------------------------------ decorations
@S.model(tris=500)
def PicnicPropParasol(m):
    m.piece("Body")
    m.lathe((0, 0, 0), [(1.9, 0), (1.9, 0.4), (1.2, 0.8), (0.5, 0.95)], BLUE, sides=12, tex="skin", c2=BLUE2)
    crisp(m, 40)
    top = Vector((0, 0.75, 10.4))
    m.tube([(0, 0, 0.6), (0, 0, 6.2), top], 0.26, CREAM, sides=7, curve=False, tex="skin", c2=CREAM2)
    m.cyl((0, 0, 6.0), 0.4, 0.5, SUN, sides=7, bevel=0, tex="metal", c2=SUN2, smooth=False)
    i, n = mark(m), 12
    prof = [(3.9, -2.35), (3.85, -1.75), (2.2, -0.55), (0, 0.2)]
    for k, (c, c2) in enumerate(((RED, RED2), (CREAM, CREAM2))):
        spin(m, prof, c, sides=n, pick=lambda a, _: a % 2 == k, tex="cloth", c2=c2, smooth=False)
    spin(m, [(3.85, -2.35), (3.8, -1.8), (2.15, -0.62), (0, 0.1)], ROSE, sides=n, flip=True, tex="cloth", c2=RED, smooth=False)
    orb(m, (0, 0, 0.35), 0.38, SUN, u=7, v=5, tex="skin", c2=SUN2)
    for q in m.pieces["Body"]["parts"][i:-1]:  # points on the hanging edge
        for v in q["ob"].data.vertices:
            if v.co.z < -2.3 and round(math.degrees(math.atan2(v.co.y, v.co.x)) / 30) % 2:
                v.co.z += 0.32
    pose(m, i, rot=(-16, 0, 0), shift=top)


@S.model(tris=500)
def PicnicPropJuice(m):
    m.piece("Body")
    m.box((0, 0, 2.5), (3.8, 2.7, 5.0), BLUE, bevel=0.14, tex="skin", c2=BLUE2)
    for z, h, c, c2 in ((0.75, 0.7, SUN, SUN2), (4.55, 0.45, SUN, SUN2)):
        m.box((0, 0, z), (3.9, 2.8, h), c, bevel=0, tex="skin", c2=c2)
    for f in (-1, 1):  # orange slice on front and back
        put = lambda x, z, y: (x * f, f * y, z + 2.7)
        for r, y, c in ((1.32, 1.37, "#FF9A1C"), (1.12, 1.4, CREAM)):
            decal(m, [put(x, z, y) for x, z in circ(r, 12)], c, n=(0, f, 0), tex="glow")
        decals(m, [[put(0.98 * k * math.cos(rad(60 * j + d)), 0.98 * k * math.sin(rad(60 * j + d)), 1.43) for d, k in ((30, 0.15), (5, 1), (30, 1.06), (55, 1))] for j in range(6)], "#FFB02C", n=(0, f, 0), tex="glow")
    m.box((0, 0, 5.05), (3.3, 2.2, 0.3), CREAM, bevel=0, tex="skin", c2=CREAM2)
    s = Vector((0.9, -0.3, 5.0))
    pts = [s, s + Vector((0, 0, 0.75)), s + Vector((0, 0, 1.5)), s + Vector((-0.1, 0, 2.1)), s + Vector((-0.75, 0.2, 2.6)), s + Vector((-1.5, 0.45, 2.85))]
    for k in range(5):  # striped straw
        m.tube([pts[k], pts[k + 1]], 0.27, RED if k % 2 else CREAM, sides=7, curve=False, tex="skin", c2=RED2 if k % 2 else CREAM2)
        if 0 < k < 5 and k > 2:
            orb(m, pts[k], 0.275, CREAM if k % 2 else RED, u=7, v=4, tex="skin")


@S.model(tris=500)
def PicnicPropJam(m):
    m.piece("Body")
    n = 14
    m.lathe((0, 0, 0), [(1.9, 0), (2.3, 0.35), (2.3, 3.4), (1.95, 3.85)], JAM, sides=n, tex="goo", c2=JAM2)
    m.lathe((0, 0, 0), [(1.98, 3.75), (2.15, 3.9), (2.15, 4.6), (1.85, 4.65), (1.75, 4.2)], "#CFF0F4", sides=n, tex="skin", c2="#7CC0DC")
    crisp(m, 40)
    decal(m, at(circ(1.8, n), 4.3), JAM, tex="goo", c2=JAM2)
    for x, y, r in ((-0.7, 0.75, 0.55), (0.3, -0.9, 0.42)):  # lumps of fruit
        m.lathe((x, y, 4.15), [(r, 0), (r * 0.8, r * 0.7), (0, r)], "#FF4C58", sides=7, tex="spots", c2="#FFD070", ts=2)
    p0, p1 = (2.33, 0.9), (2.33, 2.95)
    spin(m, [p0, p1], CREAM, sides=n, pick=lambda k, _: k in (1, 2, 3, 4, 5), tex="skin", c2="#EED0A8", smooth=False)
    i = 3
    side_decal(m, p0, p1, n, i, [(0.5, 0.08), (0.05, 0.42), (0.02, 0.62), (0.25, 0.74), (0.75, 0.74), (0.98, 0.62), (0.95, 0.42)], RED, push=0.03, tex="glow")
    side_decal(m, p0, p1, n, i, [(0.5, 0.55), (0.12, 0.74), (0.3, 0.82), (0.5, 0.95), (0.7, 0.82), (0.88, 0.74)], "#3FA848", push=0.05, tex="glow")
    # the spoon stuck in it
    a, b = Vector((0.55, 0.1, 3.9)), Vector((1.7, -0.8, 7.4))
    m.tube([a, a + (b - a) * 0.55], [0.18, 0.2], STEEL, sides=6, curve=False, tex="metal", c2=STEEL2)
    m.tube([a + (b - a) * 0.5, a + (b - a) * 0.62, b], [0.26, 0.32, 0.42], SUN, sides=7, curve=False, tex="skin", c2=SUN2)
    m.tube([(-0.5, 1.75, 4.45), (-0.62, 2.28, 4.5), (-0.62, 2.42, 3.6), (-0.6, 2.4, 3.05)], [0.3, 0.34, 0.3, 0.16], JAM, sides=5, curve=False, tex="goo", c2=JAM2)


@S.model(tris=500)
def PicnicPropStrawberry(m):
    m.piece("Body")
    berry(m, (0.2, -0.1, 1.75), 1.7, tilt=(-62, 0, 155), sides=12, leaves=7)
    berry(m, (-1.9, 1.5, 0.95), 0.95, tilt=(-35, -40, 20), sides=8, seeds=True, leaves=5)


@S.model(tris=500)
def PicnicPropSandwich(m):
    m.piece("Body")

    def tri(k, w=0.0):  # sandwich half: a wide triangle with blunt corners
        p = [(-3.1, -1.7), (-2.6, -2.1), (2.6, -2.1), (3.1, -1.7), (0.45, 2.5), (-0.45, 2.5)]
        return [(x * k, y * k) for x, y in p]

    def ragged(k, d):  # frilly filling
        p, out = tri(k), []
        for i, (a, b) in enumerate(zip(p, p[1:] + p[:1])):
            m_ = 5 if (Vector(a) - Vector(b)).length > 2 else 1
            for j in range(m_):
                q = Vector(a).lerp(Vector(b), j / m_)
                out.append(tuple(q * (1 + (d if (i + j) % 2 else 0))))
        return out

    loft(m, [(rect(3.6, 3.0, 1.0), 0), (rect(3.9, 3.3, 1.1), 0.35)], BLUE, tex="skin", c2=BLUE2)  # paper plate
    loft(m, [(tri(0.97), 0.25), (tri(1.0), 0.5), (tri(1.0), 1.0)], BREAD, tex="bone", c2=BREAD2)
    g = ragged(1.0, 0.13)
    loft(m, [(grow(g, -0.3), 0.95), (g, 1.1), (grow(g, -0.3), 1.3)], "#86D83E", tex="leaf", c2="#1FA05A")
    loft(m, [(tri(1.02), 1.25), (tri(1.02), 1.55)], RED, tex="skin", c2=RED2)
    loft(m, [(ragged(0.98, 0.1), 1.5), (ragged(0.98, 0.1), 1.72)], SUN, tex="skin", c2=SUN2)
    loft(m, [(tri(1.0), 1.7), (tri(1.0), 2.25), (tri(0.95), 2.45)], BREAD, tex="bone", c2=BREAD2)
    decal(m, at(tri(0.86), 2.47), "#FFEFC8", tex="skin", c2=BREAD2)
    m.cyl((0, -0.5, 3.6), 0.13, 2.8, WOOD, sides=5, bevel=0, tex="wood", c2=WOOD2)
    orb(m, (0, -0.5, 3.0), 0.55, "#7DB83A", u=8, v=5, tex="skin", c2="#3E7A2C")
    m.plate((0.05, -0.5, 4.5), [(0, -0.6), (1.7, 0), (0, 0.6)], 0.2, RED, rot=(0, 0, -20), tex="cloth", c2=RED2)


S.run()
