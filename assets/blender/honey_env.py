"""World kit for the honey planet: dark amber comb floor, pale wax platforms, white and sky-blue hive paint, straw, warm wood and dripping honey."""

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


S = kit.Set("honey_env")

WAX, WAX2 = "#FFF0C6", "#F2BC5C"
WAXT = "#F4E3B4"  # wax that looks straight up, where the painted sun bleaches it
HONEY, HONEY2 = "#FFA414", "#D2560C"
GOLD, GOLD2 = "#FFD034", "#F08A1C"
SKY, SKY2 = "#5CC4FF", "#2F6AE0"
PAINT, PAINT2 = "#F6F4F0", "#B4C2DC"  # white hive paint
WOOD, WOOD2 = "#E6A862", "#9C5630"
STRAW, STRAW2 = "#F4CC78", "#BC7830"
LILAC, LILAC2 = "#9C86FF", "#5A3ED0"
LEAFG, LEAFG2 = "#86CC46", "#23805C"
RED, RED2 = "#F0503C", "#B01E48"


def hexa(r, ph=0.0):
    """Hexagon outline with corners on +-X (ph = 30: on +-Y)."""
    return circ(r, 6, ph)


def cells(m, spots, r, z, rim, fill, ph=0.0, tex="skin", c2=None, wall=0.8, **kw):
    """Painted honeycomb cells: a rim colour, then a filling."""
    decals(m, [at(move(hexa(r, ph), x, y), z) for x, y in spots], rim, tex="plain")
    decals(m, [at(move(hexa(r * wall, ph), x, y), z + 0.03) for x, y in spots], fill, tex=tex, c2=c2, **kw)


def reach(outline, a):
    """How far an outline lies from the centre in direction a (as in pol)."""
    d = pol(1, a)
    for (ax, ay), (bx, by) in zip(outline, outline[1:] + outline[:1]):
        ex, ey = bx - ax, by - ay
        k = d.x * ey - d.y * ex
        if abs(k) > 1e-9:
            t, s = (ax * ey - ay * ex) / k, (ax * d.y - ay * d.x) / k
            if t > 0 and -1e-6 <= s <= 1.000001:
                return t


def drip(m, a, r, z, end, w=0.4, sides=6, **kw):
    """Honey running over a rim of radius r at height z, down to end."""
    kw = {"tex": "goo", "c2": HONEY2, **kw}
    m.tube([pol(r - 1.1, a, z - 0.12), pol(r - 0.1, a, z - 0.1), pol(r + 0.06, a, z - 0.55), pol(r + 0.02, a, end + w), pol(r, a, end)], [w * 0.7, w, w * 0.85, w * 1.15, w * 0.5], HONEY, sides=sides, curve=False, **kw)


def coils(m, rows, loc=(0, 0, 0), sides=14, bulge=0.32, top=False):
    """Straw rope hive: rows = [(radius, z)] of the seams between the coils."""
    prof = [rows[0]]
    for (r0, z0), (r1, z1) in zip(rows, rows[1:]):
        prof += [((r0 + r1) / 2 + bulge, (z0 + z1) / 2), (r1, z1)]
    m.lathe(loc, prof + ([(0, rows[-1][1] + 0.1)] if top else []), STRAW, sides=sides, tex="cloth", c2=STRAW2, ts=0.7)
    crisp(m, 80)
    me = last(m)
    zs = [z + loc[2] for _, z in rows[1:-1]]
    for e in me.edges:  # hard seams between the ropes
        if any(all(abs(me.vertices[v].co.z - z) < 1e-3 for v in e.vertices) for z in zs):
            e.use_edge_sharp = True


# ------------------------------------------------------------------ ground and border
@S.model(tris=300, res=1024)
def HoneyTile(m):
    # loose comb: turned lattice with random gaps and low contrast, so neither the seams nor the repeat stand out
    m.piece("Body")
    ground(m, "#C07818", tex="skin", c2="#A65E12", ts=4)
    R, q = 2.35, random.Random(21)
    grid = [move([((i + (j % 2) / 2) * 1.76 * R, j * 1.524 * R)], 0.6, -0.4, 17)[0] for j in range(-7, 8) for i in range(-7, 8)]
    grid = [(x, y) for x, y in grid if max(abs(x), abs(y)) < 13.75 and q.random() < 0.72]
    tone = [q.randrange(3) for _ in grid]
    decals(m, [at(move(hexa(R * 0.97, 47), x, y), 2.03) for x, y in grid], "#A6660F", tex="skin", c2="#965810", ts=4)
    for k, (c, c2) in enumerate((("#B87014", "#A65E10"), ("#C67F20", "#B46E16"), ("#B0680F", "#9C560E"))):
        decals(m, [at(move(hexa(R * 0.82, 47), x, y), 2.06) for (x, y), t in zip(grid, tone) if t == k], c, tex="skin", c2=c2, ts=4)


@S.model(tris=500)
def HoneyWall(m):
    # three painted hive boxes in a row, honey oozing between the supers
    m.piece("Body")
    m.box((0, 0, 0.45), (16, 4.6, 0.9), WOOD, bevel=0, tex="wood", c2=WOOD2, ts=1.4)
    m.box((0, -1.6, 3.2), (16, 0.6, 4.8), WOOD, bevel=0, tex="wood", c2=WOOD2, ts=1.4)
    for x, h, c, c2, lid, lid2 in ((-5.33, 7.0, SKY, SKY2, PAINT, PAINT2), (0, 8.2, PAINT, PAINT2, SKY, SKY2), (5.33, 7.0, GOLD, GOLD2, PAINT, PAINT2)):
        z = 0.9 + (h - 0.9) * 0.52
        m.box((x, 0, (0.8 + z) / 2), (4.9, 3.9, z - 0.8), c, bevel=0, tex="wood", c2=c2, ts=0.7)
        m.box((x, 0, (z + h) / 2 + 0.1), (4.9, 3.9, h - z - 0.1), c, bevel=0, tex="wood", c2=c2, ts=0.7)
        m.box((x, 0, z + 0.05), (4.6, 3.7, 0.4), HONEY, bevel=0, tex="glow")
        m.box((x, 0, h + 0.35), (5.3, 4.7, 0.8), lid, bevel=0, taper=(0.94, 0.9), tex="metal", c2=lid2)
        m.plate((x + 0.4, 2.0, z), [(-1.8, 0.2), (1.8, 0.2), (1.75, -0.25), (1.35, -0.3), (1.25, -1.25), (0.8, -1.25), (0.65, -0.35), (-0.45, -0.3), (-0.55, -0.85), (-1.0, -0.85), (-1.15, -0.25)][::-1], 0.3, HONEY, tex="goo", c2=HONEY2)
        decal(m, [(x + a, 1.99, 1.0 + b) for a, b in ((-1.2, 0), (1.2, 0), (1.2, 0.45), (0.9, 0.65), (-0.9, 0.65), (-1.2, 0.45))], "#7A3A1C", n=(0, 1, 0), tex="plain")
        decals(m, [[(x + p, 2.0, h - 1.15 + q) for p, q in move(hexa(0.5), dx, dz)] for dx, dz in ((0, 0.3), (-0.82, -0.17), (0.82, -0.17))], lid, n=(0, 1, 0), tex="glow")


# ------------------------------------------------------------------ pillars
@S.model(tris=500)
def HoneyCap(m):
    m.piece("Body")
    o = lambda r: [(x, y * 1.08) for x, y in rect_hex(r)]
    loft(m, [(o(5.0), 0), (o(5.35), 0.9)], WOOD, tex="wood", c2=WOOD2)
    loft(m, [(o(5.4), 0.8), (o(5.75), 1.05), (o(5.7), 1.45)], HONEY, tex="goo", c2=HONEY2)
    loft(m, [(o(5.8), 1.4), (o(6.0), 1.6), (o(6.0), 2.7), (o(5.65), 3.0)], WAX, tex="skin", c2=WAX2)
    ring = [(2.98 * math.cos(rad(60 * k + 30)), 2.98 * math.sin(rad(60 * k + 30))) for k in range(6)]
    cells(m, [(0, 0)] + ring[1::2], 1.6, 3.03, "#E08A1C", "#FFC22E", tex="goo", c2="#F0901C")
    cells(m, ring[0::2], 1.6, 3.03, "#E08A1C", WAXT, c2=WAX2)
    for a, e in ((62, 1.3), (175, 0.7), (298, 1.2)):
        drip(m, a, reach(o(6.0), a) - 0.05, 3.05, e, 0.42)


def rect_hex(r, cut=0.07):
    """Hexagon with its corners trimmed: 12 points."""
    h, out = hexa(r), []
    for i in range(6):
        a, b, c = Vector(h[i - 1]), Vector(h[i]), Vector(h[(i + 1) % 6])
        out += [tuple(b + (a - b) * cut), tuple(b + (c - b) * cut)]
    return out


@S.model(tris=250)
def HoneyColumn(m):
    # a honey jar with the same gold lid at both ends
    m.piece("Body")
    n, i = 12, mark(m)
    m.lathe((0, 0, 0), [(4.5, 0), (4.5, 0.85), (4.0, 0.95)], SKY, sides=n, tex="metal", c2=SKY2, smooth=False)
    m.lathe((0, 0, 0), [(4.0, 7.05), (4.5, 7.15), (4.5, 8)], SKY, sides=n, tex="metal", c2=SKY2, smooth=False)
    m.lathe((0, 0, 0), [(3.75, 0.8), (4.2, 1.5), (4.2, 6.5), (3.75, 7.2)], HONEY, sides=n, tex="goo", c2=HONEY2, smooth=False)
    spin(m, [(4.27, 2.3), (4.27, 5.8)], PAINT, sides=n, pick=lambda k, _: k % 6 in (1, 2, 3), tex="skin", c2="#E8D4B8", smooth=False)
    for f in (2, 8):
        for du, dv, c in ((0.5, 0.65, HONEY), (0.12, 0.36, GOLD), (0.88, 0.36, GOLD)):
            side_decal(m, (4.27, 2.3), (4.27, 5.8), n, f, [(du + 0.36 * math.cos(rad(60 * k)), dv + 0.235 * math.sin(rad(60 * k))) for k in range(6)], c, push=0.05, tex="glow")
    pose(m, i, rot=(0, 0, 15))


@S.model(tris=800)
def HoneyTower(m):
    # a straw skep carrying a big comb terrace, honey pots on its six corners
    m.piece("Body")
    m.lathe((0, 0, 0), [(5.0, 0), (5.0, 0.4)], WOOD, sides=14, tex="wood", c2=WOOD2, smooth=False)
    coils(m, [(4.75, 0.35), (4.75, 1.5), (4.65, 2.65), (4.5, 3.8), (4.3, 4.6)], sides=13)
    for a in (0, 180):
        i = mark(m)
        m.plate((0, 4.9, 0.3), [(1.35, 0), (1.35, 1.3), (0.8, 2.1), (-0.8, 2.1), (-1.35, 1.3), (-1.35, 0)][::-1], 0.8, WOOD, tex="wood", c2=WOOD2)
        decal(m, [(x, 5.33, 0.35 + z) for x, z in ((0.95, 0), (0.95, 1.2), (0.55, 1.7), (-0.55, 1.7), (-0.95, 1.2), (-0.95, 0))], "#5A2A22", n=(0, 1, 0), tex="plain")
        pose(m, i, rot=(0, 0, a))
    loft(m, [(rect_hex(5.4), 3.9), (rect_hex(6.7), 4.5), (rect_hex(6.7), 4.9)], HONEY, tex="goo", c2=HONEY2)
    loft(m, [(rect_hex(6.8), 4.8), (rect_hex(7.0), 5.0), (rect_hex(7.0), 5.7), (rect_hex(6.65), 6.0)], WAX, tex="skin", c2=WAX2)
    for r, z, c, c2 in ((5.0, 6.03, SKY, SKY2), (4.4, 6.06, WAXT, WAX2), (2.3, 6.09, "#E08A1C", None), (1.9, 6.12, "#FFC22E", "#F0901C")):
        decal(m, at(hexa(r), z), c, tex="skin", c2=c2)
    decals(m, [at(move(hexa(0.62), 3.25 * math.cos(rad(60 * k + 30)), 3.25 * math.sin(rad(60 * k + 30))), 6.09) for k in range(6)], SKY, tex="skin", c2=SKY2)
    for k in range(6):
        p = pol(6.05, 90 + 60 * k, 5.9)
        m.lathe(p, [(0.62, 0), (0.95, 0.85), (0.95, 1.1), (0.72, 1.1)], GOLD, sides=6, tex="skin", c2=GOLD2, smooth=False)
        decal(m, [p + Vector((x, y, 1.13)) for x, y in hexa(0.74)], HONEY, tex="glow")
    for a, e in ((-8, 3.4), (128, 2.8), (232, 3.6)):
        drip(m, a, reach(rect_hex(6.7), a), 5.2, e, 0.45, sides=5)


# ------------------------------------------------------------------ gadgets
@S.model(tris=500)
def HoneyBouncer(m):
    # a springy blossom growing out of a wax cell
    m.piece("Body")
    loft(m, [(hexa(3.5, 30), 0), (hexa(3.75, 30), 0.7), (hexa(3.45, 30), 0.95), (hexa(2.95, 30), 0.95), (hexa(2.8, 30), 0.65)], WAX, tex="skin", c2=WAX2)
    decal(m, at(hexa(2.85, 30), 0.72), HONEY, tex="goo", c2=HONEY2)
    m.piece("Extra", joint=(0, 0, 0.7))
    m.lathe((0, 0, 0), [(1.0, 0.6), (0.75, 1.1), (1.7, 1.9)], LEAFG, sides=8, tex="skin", c2=LEAFG2)
    for i in range(9):
        a = i * 40 + 20
        leaf(m, pol(1.3, a, 1.75), pol(4.05, a, 2.2 - 0.12 * (i % 2)), 2.1, "#7FA0FF" if i % 2 else "#93B4FF", lift=0.22, thick=0.24, cup=0.14, shape=[0.5, 0.95, 0.9, 0.5], tex="skin", c2="#4A55E0")
    m.lathe((0, 0, 0), [(1.9, 1.75), (2.25, 2.25), (2.1, 2.8), (1.75, 3.0)], GOLD, sides=14, tex="scales", c2=GOLD2, ts=1.6)
    crisp(m, 40)
    for y in (-1.05, 0.05):
        decal(m, at([(-1.15, y), (0, y + 0.85), (1.15, y), (1.15, y + 0.5), (0, y + 1.35), (-1.15, y + 0.5)], 3.04), PAINT, tex="plain")


@S.model(tris=400)
def HoneyMover(m):
    # a hive frame with its comb, rolling on jar lids
    m.piece("Body")
    m.box((0, 0, 1.4), (10.4, 5.9, 1.16), WAX, bevel=0, tex="skin", c2=WAX2)
    for s in (-1, 1):
        m.box((0, s * 3.2, 1.4), (12, 0.95, 1.2), WOOD, bevel=0, tex="wood", c2=WOOD2)
        m.box((s * 5.35, 0, 1.45), (1.2, 5.46, 1.1), WOOD, bevel=0, tex="wood", c2=WOOD2)
        for x in (-3.4, 3.4):
            m.cyl((x, s * 3.72, 0.95), 0.95, 0.5, SKY, rot=(90, 0, 0), sides=12, bevel=0, tex="metal", c2=SKY2, smooth=False)
            m.cyl((x, s * 3.76, 0.95), 0.4, 0.52, GOLD, rot=(90, 0, 0), sides=6, bevel=0, tex="skin", c2=GOLD2, smooth=False)
        for k in (0, 1):
            decal(m, at(chevron(s * (0.6 + 1.6 * k), s, 1.75, 0.85, 1.0), 2.05), SKY2 if k else "#4A9CF4", tex="skin", c2="#2E50C8")
    cells(m, [(x, y) for x in (-3.95, 3.95) for y in (-2.05, 2.05)] + [(0, 2.05), (0, -2.05)], 0.72, 2.0, "#E08A1C", "#FFC22E", tex="goo", c2="#F0901C")


@S.model(tris=350)
def HoneyCrumble(m):
    # an old wax cell lid, split, honey welling up in the cracks
    m.piece("Body")
    h = hexa(4.0, 30)
    rim = [(ax + (bx - ax) * t, ay + (by - ay) * t) for (ax, ay), (bx, by) in zip(h, h[1:] + h[:1]) for t in (0, 0.34, 0.66)]
    loft(m, [(hexa(2.7, 30), 0), (hexa(3.75, 30), 0.92), (hexa(3.65, 30), 1.45)], HONEY, cap1=False, tex="goo", c2=HONEY2)
    mark_open(m)
    bed(m, hexa(3.65, 30), (-0.35, 0.3), 1.45, HONEY, tex="goo", c2=HONEY2)
    shards(m, rim, (-0.35, 0.3), [1, 4, 8, 11, 14, 16], 0.95, 2.0, [WAXT, "#EBD08E"], gap=0.17, bev=0.13, skip=(4,), seed=8, tex="skin", c2="#D8923C")
    decals(m, [at(move(hexa(r, 30), x, y), 2.03) for x, y, r in ((1.9, 1.7, 0.6), (-2.4, -0.7, 0.55), (-1.5, 2.3, 0.5))], "#D98A2A", tex="plain")
    for x, y, h, a in ((1.45, -1.75, 0.5, 20), (0.85, -2.6, 0.42, 65), (1.85, -2.4, 0.34, 40)):
        m.box((x, y, 1.4 + h / 2), (h * 1.3, h, h), WAXT, rot=(0, 0, a), bevel=0, taper=0.7, tex="skin", c2="#D8923C")


@S.model(tris=800)
def HoneyCannon(m):
    # a beekeeper's smoker, its spout wide enough to climb into
    m.piece("Body")
    slab(m, rect(3.3, 3.6, 0.9), 0, 0.7, WOOD, bev=0.15, tex="wood", c2=WOOD2)
    P = Vector((0, -0.5, 3.6))
    for s in (-1, 1):
        m.plate((s * 2.75, P.y, 0.6), [(-2.0, 0), (2.0, 0), (1.1, 2.6), (0.7, 3.6), (-0.7, 3.6), (-1.1, 2.6)], 0.6, SKY, rot=(0, 0, 90), tex="wood", c2=SKY2)
        m.cyl((s * 3.15, P.y, P.z), 0.75, 0.4, GOLD, rot=(0, 90, 0), sides=6, bevel=0, tex="metal", c2=GOLD2, smooth=False)
    m.piece("Head", joint=P)
    i, n = mark(m), 14
    spin(m, [(0, -2.7), (1.9, -2.7), (2.2, -2.3), (2.2, 1.3)], PAINT, sides=n, tex="metal", c2=PAINT2)
    crisp(m, 50)
    spin(m, [(2.1, 1.2), (2.35, 1.35), (2.75, 2.7), (2.75, 3.3), (2.3, 3.4)], GOLD, sides=n, tex="metal", c2=GOLD2)
    crisp(m, 40)
    spin(m, [(2.31, 3.4), (1.95, 2.0), (1.85, 0.4), (0, 0.3)], "#F08018", sides=n, up=True, tex="glow")
    spin(m, [(1.98, 1.95), (1.9, 1.2)], "#FFD968", sides=n, up=True, tex="glow")
    for z in (-1.9, 0.5):
        spin(m, [(2.15, z), (2.34, z + 0.08), (2.34, z + 0.42), (2.15, z + 0.5)], SKY, sides=n, tex="metal", c2=SKY2, smooth=False)
    # leather bellows on its back
    r = lambda a, b: rect(a, b, 0.35)
    loft(m, [(r(1.25, 1.5), 1.6), (r(1.25, 1.5), 2.35), (r(1.0, 1.25), 2.6), (r(1.3, 1.55), 2.85), (r(1.05, 1.3), 3.1), (r(1.35, 1.6), 3.35)], RED, rot=(90, 0, 0), loc=(0, 0, -1.2), tex="skin", c2=RED2)
    loft(m, [(r(1.5, 1.75), 3.36), (r(1.5, 1.75), 3.7)], WOOD, rot=(90, 0, 0), loc=(0, 0, -1.2), tex="wood", c2=WOOD2)
    pose(m, i, rot=(-46, 0, 0), shift=P)


# ------------------------------------------------------------------ decorations
@S.model(tris=500)
def HoneyPropDipper(m):
    m.piece("Body")
    m.lathe((0, 0, 0), [(2.4, 0), (2.2, 0.3), (1.1, 0.55), (0.8, 1.3)], HONEY, sides=10, tex="goo", c2=HONEY2)
    i = mark(m)
    m.lathe((0, 0, 0), [(0.6, 0.3), (0.5, 3.0), (0.62, 5.6), (0.55, 6.4)], WOOD, sides=9, tex="wood", c2=WOOD2)
    prof = []
    for k, r in enumerate((1.3, 1.75, 1.9, 1.75)):  # the ridges
        z = 6.2 + k * 0.95
        prof += [(0.9, z), (r, z + 0.22), (r, z + 0.68)]
    m.lathe((0, 0, 0), prof, WOOD, sides=10, tex="wood", c2=WOOD2)
    crisp(m, 30)
    m.lathe((0, 0, 0), [(1.6, 9.75), (1.5, 10.25), (0.9, 10.75), (0, 10.95)], HONEY, sides=10, tex="goo", c2=HONEY2)
    for a, e in ((20, 6.9), (130, 7.9), (250, 7.3)):
        drip(m, a, 1.85, 10.3, e, 0.45, sides=5)
    pose(m, i, rot=(-5, 7, 0))


@S.model(tris=500)
def HoneyPropSkep(m):
    m.piece("Body")
    for a in (45, 135, 225, 315):
        m.box(pol(2.35, a, 0.7), (0.6, 0.6, 1.4), WOOD, rot=(0, 0, a), bevel=0, tex="wood", c2=WOOD2)
    m.lathe((0, 0, 0), [(3.0, 1.3), (3.0, 1.75)], SKY, sides=12, tex="wood", c2=SKY2, smooth=False)
    coils(m, [(2.45, 1.7), (2.4, 2.65), (2.25, 3.6), (1.85, 4.55), (1.15, 5.35), (0.4, 5.8)], sides=12, bulge=0.3, top=True)
    m.torus((0, 0, 6.15), 0.42, 0.17, STRAW, rot=(90, 0, 30), sides=8, ring=4, tex="cloth", c2=STRAW2)
    m.plate((0, 2.35, 1.7), [(0.95, 0), (0.95, 0.95), (0.55, 1.6), (-0.55, 1.6), (-0.95, 0.95), (-0.95, 0)][::-1], 1.0, WOOD, tex="wood", c2=WOOD2)
    decal(m, [(x, 2.87, 1.76 + z) for x, z in ((0.65, 0), (0.65, 0.85), (0.38, 1.28), (-0.38, 1.28), (-0.65, 0.85), (-0.65, 0))], "#5A2A22", n=(0, 1, 0), tex="plain")
    m.lathe((0, 0, 0), [(1.75, 4.95), (1.5, 5.45), (0.8, 5.95), (0, 6.05)], HONEY, sides=10, tex="goo", c2=HONEY2)
    for a, e in ((40, 3.9), (320, 3.4), (190, 3.6)):
        i = mark(m)
        m.tube([pol(1.45, a, 5.3), pol(2.2, a, 4.6), pol(2.6, a, e + 0.3), pol(2.6, a, e - 0.15)], [0.34, 0.4, 0.42, 0.18], HONEY, sides=5, curve=False, tex="goo", c2=HONEY2)


@S.model(tris=500)
def HoneyPropJar(m):
    m.piece("Body")
    n, i = 12, mark(m)
    m.lathe((0, 0, 0), [(1.85, 0), (2.25, 0.4), (2.25, 3.7), (1.75, 4.3), (1.7, 4.6)], HONEY, sides=n, tex="goo", c2=HONEY2)
    spin(m, [(2.32, 1.0), (2.32, 3.2)], PAINT, sides=n, pick=lambda k, _: k in (1, 2, 3, 4, 5), tex="skin", c2="#E8D4B8", smooth=False)
    for du, dv, c in ((0.5, 0.66, HONEY), (0.0, 0.36, GOLD), (1.0, 0.36, GOLD)):
        side_decal(m, (2.32, 1.0), (2.32, 3.2), n, 3, [(du + 0.46 * math.cos(rad(60 * k)), dv + 0.255 * math.sin(rad(60 * k))) for k in range(6)], c, push=0.05 if du == 0.5 else 0.06, tex="glow")
    pose(m, i, rot=(0, 0, -15))
    # cloth lid with a zigzag skirt
    bm = bmesh.new()
    rows = [[bm.verts.new(pol(r + (0.25 * (k % 2) if j == 2 else 0), k * 18, z - (0.3 * (k % 2) if j == 2 else 0))) for k in range(20)] for j, (r, z) in enumerate(((1.95, 5.3), (2.0, 4.75), (2.55, 4.05)))]
    bm.faces.new(rows[0])
    for a, b in zip(rows, rows[1:]):
        for k in range(20):
            bm.faces.new((a[k], a[(k + 1) % 20], b[(k + 1) % 20], b[k]))
    m._add(bm, (0, 0, 0), (0, 0, 0), SKY, tex="cloth", c2=SKY2, smooth=False)
    face_to(m, (0, 0, 1))
    decals(m, [at(move(hexa(0.42), x, y), 5.34) for x, y in ((0, 0), (0.95, 0.55), (-0.95, 0.55), (0, -1.1), (0.95, -0.55), (-0.95, -0.55), (0, 1.1))], PAINT, tex="plain")
    m.torus((0, 0, 4.8), 1.98, 0.17, RED, sides=12, ring=4, tex="skin", c2=RED2)
    drip(m, 60, 2.2, 3.9, 0.3, 0.34)


@S.model(tris=500)
def HoneyPropComb(m):
    # a broken chunk of comb standing up in six-sided steps
    m.piece("Body")
    m.lathe((0, 0, 0), [(3.3, 0), (3.1, 0.25), (0, 0.3)], HONEY, sides=11, tex="goo", c2=HONEY2)
    r = 1.0
    pts = [(0, 0, 4.0), (1, 0, 3.0), (-1, 0, 2.5), (0, 1, 2.3), (-1, 1, 1.5), (1, -1, 3.6), (0, -1, 3.2), (2, -1, 2.0), (1, 1, 1.0), (-2, 1, 0.95), (-1, -1, 1.8)]
    for k, (a, b, h) in enumerate(pts):
        x, y = 1.76 * (a + b / 2), 1.52 * b
        m.lathe((x, y, 0.1), [(r, 0), (r, h), (r * 0.74, h), (r * 0.74, h - 0.35)], WAX if k % 3 else GOLD, rot=(0, 0, 30), sides=6, tex="skin", c2=WAX2 if k % 3 else GOLD2, smooth=False)
        decal(m, at(move(hexa(r * 0.75, 30), x, y), h - 0.12), HONEY if k % 2 else "#FFBE30", tex="goo", c2=HONEY2)


@S.model(tris=500)
def HoneyPropClover(m):
    m.piece("Body")
    for i, a in enumerate((20, 140, 260)):  # trefoil leaves
        p = pol(1.55, a, 0.95 + 0.2 * i)
        m.tube([pol(0.15, a, 0.1), pol(0.9, a, 0.7), p], [0.18, 0.15, 0.13], LEAFG, sides=4, curve=False, tex="plain")
        for d in (-75, 0, 75):
            leaf(m, p, p + pol(1.45, a + d, 0.12), 1.25, LEAFG, lift=0.12, thick=0.18, cup=0.2, shape=[0.35, 1.0, 0.75], c2=LEAFG2)
    for x, y, z, r in ((-0.2, 0.1, 3.4, 1.35), (1.5, 0.9, 2.2, 0.95)):
        m.tube([(x * 0.2, y * 0.2 - 0.1, 0), (x * 0.6 - 0.1, y * 0.5, z * 0.5), (x, y, z)], [0.24, 0.2, 0.2], LEAFG, sides=5, curve=False, tex="plain")
        m.lathe((x, y, z - r * 0.25), [(r * 0.45, -r * 0.35), (r * 1.1, r * 0.0), (r * 1.12, r * 0.5), (r * 0.72, r * 1.08), (0, r * 1.25)], LILAC, sides=14, tex="skin", c2=LILAC2, smooth=False)
        me = last(m)
        for v in me.vertices:  # pleat the ball into florets
            d = Vector((v.co.x - x, v.co.y - y))
            if round(math.degrees(math.atan2(d.y, d.x)) / (360 / 14)) % 2:
                v.co.x, v.co.y, v.co.z = x + d.x * 0.8, y + d.y * 0.8, v.co.z + r * 0.06
        m.lathe((x, y, z + r * 0.72), [(r * 0.6, 0), (r * 0.42, r * 0.32), (0, r * 0.4)], "#E4D4FF", sides=8, tex="skin", c2=LILAC, smooth=False)


S.run()
