"""World kit for Gloop Gardens, stone version: an old, sturdy ruin of chunky blocks in four steps of grey, a few cracks
and a few tiny dark specks of moss in the joints. Same model names, sizes, standing tops and joints as gardens_env.py (the invisible
colliders depend on them), five new props, the watering can as a mossy stone statue and the little planet in stone.

py -3 run.py gardens_stone.py --only A,B [--draft]     py -3 run.py gardens_stone.py --pack"""

import contextlib
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

import kit

# globes.py holds the planet tools. It runs its own set when imported, so hold that back while we take them.
_run, _cull_plain = kit.Set.run, kit._cull
kit.Set.run = lambda self: None
import globes

kit.Set.run = _run
_cull_globe = kit._cull
# planets keep their soles and have their own cull, everything else culls as every other set does
kit._cull = lambda ob, trees, height: (_cull_globe if any(o.name.startswith("fine") for o in [ob]) else _cull_plain)(ob, trees, height)


def _closed_tree(ob, plain=kit._tree):
    """Open sheets have no inside, so they must never hide other faces."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    shut = all(e.is_manifold for e in bm.edges)
    bm.free()
    return plain(ob) if shut else BVHTree.FromPolygons([(0, 0, -999), (1, 0, -999), (0, 1, -999)], [(0, 1, 2)])


kit._tree = _closed_tree


_pad = kit._pad


def _grey_pad(img):
    """The kit lights tops yellow and shades violet, which turns grey stone tan and purple. Grey every pixel again,
    except the strong colours (the glowing accents, the moss specks)."""
    _pad(img)
    np = globes.np
    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    c = a[..., :3]
    top, low = c.max(-1), c.min(-1)
    sat = (top - low) / np.maximum(top, 1e-4)
    keep = np.clip((sat - 0.32) / 0.14, 0, 1)
    violet = (c[..., 2] >= top - 1e-4) & (c[..., 0] >= c[..., 1] * 0.92)
    keep[violet] = 0
    grey = (c @ np.array((0.3, 0.59, 0.11), dtype=np.float32))[..., None] * np.array((1.012, 1.0, 0.978), dtype=np.float32)
    a[..., :3] = np.clip(grey + (c - grey) * keep[..., None], 0, 1)
    img.pixels.foreach_set(a.ravel())
    img.update()


kit._pad = _grey_pad


class Stones(kit.Set):
    def _bake(self, name, jobs, lows, res, radius):
        """A gate's lid is painted away from its body, so neither the mouth nor the lid's inside is baked dark."""
        far = [j[0] for j in jobs.get("Extra", [])] if name.startswith("Gate") else []
        for o in far:
            o.data.transform(Matrix.Translation((0, 80, 0)))
        img = super()._bake(name, jobs, lows, res, radius)
        for o in far:
            o.data.transform(Matrix.Translation((0, -80, 0)))
        return img

    def _render(self, name, m, height, radius, draft):
        if name.startswith("Globe"):
            return globes.Globes._render(self, name, m, height, radius, draft)
        super()._render(name, m, height, radius, draft)
        if name.startswith("Gate"):  # a second picture with the lid open (95 degrees about x, as in gates_a.py)
            scene = globes.bpy.context.scene
            for o in list(scene.collection.objects):
                if o not in self.final:
                    globes.bpy.data.objects.remove(o)
            lid = next(o for o in self.final if o.name.endswith("__Extra"))
            j = Matrix.Translation(m.pieces["Extra"]["joint"])
            lid.data = lid.data.copy()
            lid.data.transform(j @ Matrix.Rotation(rad(95), 4, "X") @ j.inverted())
            super()._render(name + "_open", m, height * 1.12, radius * 1.05, draft)


S = Stones("gardens_stone")

# four clear steps of grey stone, each with the colour of its speckles
LIGHT, LIGHT2 = "#C9C8C5", "#A9A8A5"
STONE, STONE2 = "#AAA9A6", "#8B8A87"
MID, MID2 = "#8E8D8A", "#706F6D"
DARK, DARK2 = "#6B6A68", "#515150"
ALT, ALT2 = "#9D9C9A", "#7E7D7B"  # between STONE and MID, so big blocks do not all match
JOINT = "#565553"
MOSS, MOSS2 = "#3D5226", "#2C3B1E"
WARM, WARM2 = "#FFA62A", "#FF6A12"
TURQ, TURQ2 = "#3CF0D4", "#14B4B0"


# ---------------------------------------------------------------------- helpers
def rad(a):
    return math.radians(a)


def pol(r, a, z=0.0):
    """Point on a circle seen from above; a = 0 is the front (+Y), 90 is right (+X)."""
    return Vector((r * math.sin(rad(a)), r * math.cos(rad(a)), z))


def rect(w, d, x=0.0, y=0.0):
    return [(x - w / 2, y - d / 2), (x + w / 2, y - d / 2), (x + w / 2, y + d / 2), (x - w / 2, y + d / 2)]


def ngon(n, r, x=0.0, y=0.0, turn=0.0):
    return [(x + r * math.cos(rad(turn + 360 * i / n)), y + r * math.sin(rad(turn + 360 * i / n))) for i in range(n)]


def polar(r, deg, x=0.0, y=0.0):
    return (x + r * math.cos(rad(deg)), y + r * math.sin(rad(deg)))


def ccw(pts):
    pts = [tuple(p) for p in pts]
    return pts if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1])) > 0 else pts[::-1]


def turned(pts, deg, x=0.0, y=0.0, k=1.0):
    c, s = math.cos(rad(deg)) * k, math.sin(rad(deg)) * k
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in pts]


def inset(poly, d):
    """Push every edge of a counter-clockwise polygon inwards. d = distance or one per edge (edge i runs i -> i + 1)."""
    n = len(poly)
    d = [d] * n if not hasattr(d, "__len__") else d
    out = []
    for i in range(n):
        a, b, c = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % n])
        e0, e1 = (b - a).normalized(), (c - b).normalized()
        n0, n1 = Vector((-e0.y, e0.x)), Vector((-e1.y, e1.x))
        det = e0.x * e1.y - e0.y * e1.x
        if abs(det) < 1e-4:
            out.append(tuple(b + n0 * d[i - 1]))
            continue
        q = (n1 * d[i]) - (n0 * d[i - 1])
        t = (q.x * e1.y - q.y * e1.x) / det
        out.append(tuple(b + n0 * d[i - 1] + e0 * t))
    return out


def pool(seed, n, r, rough=0.18, x=0.0, y=0.0, sx=1.0, sy=1.0):
    rnd = random.Random(seed)
    return [(x + math.cos(2 * math.pi * i / n) * r * sx * (1 + rnd.uniform(-rough, rough)), y + math.sin(2 * math.pi * i / n) * r * sy * (1 + rnd.uniform(-rough, rough))) for i in range(n)]


def loft(m, levels, color, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Stack of outlines [(polygon, z), ...] joined into one closed hard-edged solid. Same point count everywhere."""
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for x, y in poly] for poly, z in levels]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def stone(m, poly, z0, z1, color, c2, ch=0.28, under=0.18, tex="skin", ts=0.8, **kw):
    """One cut block: chamfered above and below."""
    poly = ccw(poly)
    levels = [(inset(poly, under), z0), (poly, z0 + under), (poly, z1 - ch), (inset(poly, ch), z1)] if under else [(poly, z0), (poly, z1 - ch), (inset(poly, ch), z1)]
    return loft(m, levels, color, tex=tex, c2=c2, ts=ts, **kw)


def wedge(a0, a1, r0, r1, gap=0.1, mid=True):
    """Ring stone between two angles (0 = front, clockwise like pol)."""
    am = (a0 + a1) / 2
    pts = [pol(r0, a0), pol(r1, a0)] + ([pol(r1, am)] if mid else []) + [pol(r1, a1), pol(r0, a1)]
    return inset(ccw([(p.x, p.y) for p in pts]), gap)


def face_up(m):
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    for p in me.polygons:
        if p.normal.z < 0:
            p.flip()
    me.update()
    return m


def decal(m, poly, z, color, **kw):
    """Flat paint on a deck, always facing up."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x, y, z)) for x, y in ccw(poly)])
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    return face_up(m)


def patch(m, pts, color, up=(0, 0, 1), **kw):
    """Painted flat polygon anywhere in space, facing up."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    for p in me.polygons:
        if p.normal.dot(Vector(up)) < 0:
            p.flip()
    me.update()
    return m


def ribbon(m, path, widths, z, color, **kw):
    """Flat painted line with its own width at every point."""
    P = [Vector(p) for p in path]
    bm = bmesh.new()
    rows = []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        k = widths[i] / 2
        rows.append([bm.verts.new((p.x - d.y * s * k, p.y + d.x * s * k, z)) for s in (-1, 1)])
    for a, b in zip(rows, rows[1:]):
        bm.faces.new((a[0], b[0], b[1], a[1]))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    return face_up(m)


def crack(m, pts, z, w=0.16, color=JOINT):
    """Jagged split on a flat top."""
    ws = [w * 0.3] + [w * (1.0 - 0.25 * (i % 2)) for i in range(len(pts) - 2)] + [w * 0.15]
    return ribbon(m, pts, ws, z, color, tex="plain")


def speck(m, x, y, z, r=0.28, seed=1):
    """A tiny dark speck of moss, for a joint."""
    return decal(m, pool(seed, 6, r, 0.4, x, y, 1.3, 0.8), z, MOSS, tex="plain")


def on_side(p0, p1, sides, i, u, v, push=0.04):
    r, z = p0[0] + (p1[0] - p0[0]) * v, p0[1] + (p1[1] - p0[1]) * v
    a, b = 2 * math.pi * i / sides, 2 * math.pi * (i + 1) / sides
    x, y = r * (math.cos(a) * (1 - u) + math.cos(b) * u), r * (math.sin(a) * (1 - u) + math.sin(b) * u)
    mid = (a + b) / 2
    return Vector((x + push * math.cos(mid), y + push * math.sin(mid), z)), Vector((math.cos(mid), math.sin(mid), 0))


def side_decal(m, p0, p1, sides, i, uv, color, push=0.04, **kw):
    q = [on_side(p0, p1, sides, i, u, v, push) for u, v in uv]
    return patch(m, [p for p, _ in q], color, up=q[0][1], **kw)


def spin(m, loc, profile, color, rot=(0, 0, 0), sides=12, flip=False, **kw):
    """Lathe without end caps (rims, liners). flip = seen from the inside."""
    bm = bmesh.new()
    rings = [[bm.verts.new((0, 0, z))] if r < 1e-3 else [bm.verts.new((r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), z)) for i in range(sides)] for r, z in profile]
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new(list(dict.fromkeys([a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]])))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    out = sum((p.normal.dot(Vector((p.center.x, p.center.y, 0))) for p in me.polygons))
    if (out < 0) != flip:
        me.flip_normals()
    me.transform(Matrix.Translation(Vector(loc)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4())
    return m


def boulder(m, seed, x, y, r, h, color, c2, n=7, top=0.45, z=0.0, rough=0.14, sx=1.0, sy=1.0, ts=0.9):
    p = pool(seed, n, r, rough, x, y, sx, sy)
    return loft(m, [(inset(p, r * 0.16), z), (p, z + h * 0.32), (inset(p, r * 0.07), z + h * 0.68), (inset(p, r * (1 - top)), z + h)], color, tex="skin", c2=c2, ts=ts)


@contextlib.contextmanager
def moved(m, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    """Everything built inside the block is moved as one."""
    seen = {id(q) for p in m.pieces.values() for q in p["parts"]}
    yield
    k = scale if hasattr(scale, "__len__") else (scale,) * 3
    M = Matrix.Translation(Vector(loc)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4() @ Matrix.Diagonal((*k, 1))
    for p in m.pieces.values():
        for q in p["parts"]:
            if id(q) not in seen:
                q["ob"].data.transform(M)


@contextlib.contextmanager
def on_wall(m, az, p):
    """Draw flat things on an upright face. az = where the face looks (0 = +X, 90 = +Y)."""
    with moved(m, loc=p, rot=(90, 0, az + 90)):
        yield


# ---------------------------------------------------------------------- ground and wall
# Flagstones. Joints meet every edge of the tile at the same mirrored spots and every stone on an edge has the same
# colour, so the halves of two neighbours make one stone in all four quarter turns.
EDGE_JOINTS = (-9.0, 0.0, 9.0)
EDGE_STONE = "#8E8C88"


def flagstones():
    rnd = random.Random(5)
    inner = [[(t + rnd.uniform(-1.6, 1.6), -16 + rnd.uniform(4.8, 7.2)) for t in EDGE_JOINTS] for _ in range(4)]
    border, hole = [], []
    for s in range(4):
        last = turned([inner[s - 1][-1]], -90)[0]
        P = inner[s]
        border.append(turned([(-16, -16), (EDGE_JOINTS[0], -16), P[0], last, (-16, EDGE_JOINTS[0])], 90 * s))
        for a, b, p, q in zip(EDGE_JOINTS, EDGE_JOINTS[1:], P, P[1:]):
            border.append(turned([(a, -16), (b, -16), q, p], 90 * s))
        hole += turned(P, 90 * s)
    return border, ccw(hole)


def voronoi_cells(seeds, edge):
    out = []
    for i, p in enumerate(seeds):
        cell = ccw(edge)
        for j, q in enumerate(seeds):
            if i == j:
                continue
            n = Vector((q[0] - p[0], q[1] - p[1]))
            mid = Vector(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))
            new = []
            for a, b in zip(cell, cell[1:] + cell[:1]):
                da, db = (Vector(a) - mid).dot(n), (Vector(b) - mid).dot(n)
                if da <= 0:
                    new.append(a)
                if (da < 0) != (db < 0) and abs(da - db) > 1e-6:
                    t = da / (da - db)
                    new.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            cell = new
        out.append([c for c, d in zip(cell, cell[1:] + cell[:1]) if (Vector(c) - Vector(d)).length > 0.7])
    return out


@S.model(tris=300, res=1024)
def GardensTile(m):
    m.piece("Body")
    flat = dict(tex="glow")  # even light and no painted edges: nothing marks where one tile ends
    for a in range(4):
        t = Matrix.Rotation(rad(90 * a), 3, "Z")
        patch(m, [t @ Vector(p) for p in ((-16, 16, 0), (16, 16, 0), (16, 16, 2), (-16, 16, 2))], JOINT, up=t @ Vector((0, 1, 0)), c2=JOINT, **flat)
    decal(m, rect(32, 32), 1.95, "#72706C", c2="#72706C", **flat)
    border, hole = flagstones()
    on_edge = lambda a, b: any(abs(a[k] - s) < 1e-3 and abs(b[k] - s) < 1e-3 for k in (0, 1) for s in (-16, 16))
    for c in border:
        c = ccw(c)
        d = [0.0 if on_edge(a, b) else 0.2 for a, b in zip(c, c[1:] + c[:1])]
        decal(m, inset(c, d), 2.0, EDGE_STONE, c2=EDGE_STONE, **flat)
    seeds = [(-5.0, -4.6), (4.8, -5.6), (-5.8, 4.2), (1.0, 0.4), (6.4, 3.0), (0.2, 6.8)]
    tones = ("#939290", "#888683", "#908E8A", "#8B8A87", "#959390", "#8A8884")
    for i, c in enumerate(voronoi_cells(seeds, hole)):
        decal(m, inset(c, 0.2), 2.0, tones[i], c2=tones[i], **flat)
    # a few worn patches and short cracks, all away from the edges
    for k, (x, y, r, sx, sy, col) in enumerate(((-4.6, -4.2, 2.0, 1.3, 0.8, "#8A8884"), (6.0, 3.6, 1.7, 0.8, 1.3, "#929090"), (-12.6, 11.4, 2.0, 1.1, 0.9, "#898783"), (11.8, -11.6, 2.2, 1.2, 0.8, "#929090"))):
        decal(m, pool(30 + k, 7, r, 0.25, x, y, sx, sy), 2.03, col, c2=col, **flat)
    for pts in (((2.2, -7.6), (3.6, -6.0), (3.2, -4.4), (4.6, -3.4)), ((-8.6, 3.0), (-6.8, 4.0), (-6.4, 5.8))):
        ribbon(m, pts, [0.04, 0.2, 0.16, 0.04][: len(pts) - 1] + [0.04], 2.05, "#696763", tex="glow", c2="#696763")


@S.model(tris=500)
def GardensWall(m):
    m.piece("Body")
    q = random.Random(7)
    # plinth
    stone(m, rect(16, 4.9), 0, 1.1, DARK, DARK2, ch=0.35, under=0)

    def row(z0, z1, spans, cols, d):
        for (x0, x1), (c, c2) in zip(spans, cols):
            stone(m, rect(x1 - x0 - 0.16, d + q.uniform(-0.2, 0.2), (x0 + x1) / 2, q.uniform(-0.1, 0.1)), z0, z1 + q.uniform(-0.12, 0.0), c, c2, ch=0.3, under=0.15, ts=0.7)

    A, B, C = (STONE, STONE2), (MID, MID2), (ALT, ALT2)
    row(1.05, 3.6, ((-6.6, -2.2), (-2.2, 2.6), (2.6, 6.6)), (A, B, C), 2.9)
    row(3.55, 5.9, ((-6.6, -3.9), (-3.9, 0.3), (3.6, 6.6)), (B, A, B), 2.7)  # a block is missing
    # cap stones, one broken off and one gone
    stone(m, [(-6.75, -1.7), (0.6, -1.7), (0.2, 0.1), (0.7, 1.7), (-6.75, 1.7)], 5.85, 6.9, LIGHT, LIGHT2, ch=0.3, under=0.15)
    stone(m, rect(3.2, 3.3, 5.1), 5.8, 6.75, LIGHT, LIGHT2, ch=0.3, under=0.15)
    # half posts at both ends: two neighbours make one whole post
    for s in (-1, 1):
        x = s * 7.3
        stone(m, rect(1.45, 3.9, x), 1.05, 4.4, MID, MID2, ch=0.25, under=0.1)
        stone(m, rect(1.35, 3.6, x + s * 0.02), 4.35, 7.6, STONE, STONE2, ch=0.25, under=0.1)
        stone(m, [(x - 0.72, -2.2), (s * 8.0, -2.2), (s * 8.0, 2.2), (x - 0.72, 2.2)] if s > 0 else [(-8.0, -2.2), (x + 0.72, -2.2), (x + 0.72, 2.2), (-8.0, 2.2)], 7.55, 9.0, LIGHT, LIGHT2, ch=0.45, under=0.2)
    # fallen block and rubble at the foot
    m.box((1.9, 1.3, 1.6), (2.3, 1.6, 1.4), STONE, rot=(8, -10, 24), bevel=0.3, tex="skin", c2=STONE2, ts=0.7)
    boulder(m, 3, -4.6, 1.55, 0.85, 0.9, MID, MID2, n=6, z=1.05)
    speck(m, -2.2, 1.75, 1.13, 0.3, 3)
    speck(m, 4.2, 1.8, 1.13, 0.25, 5)


# ---------------------------------------------------------------------- pillars
def paving(m, r, z, n=3, turn=20.0):
    """Middle of a platform: n big slabs round the centre."""
    for i in range(n):
        a0, a1 = turn + 360 * i / n, turn + 360 * (i + 1) / n
        arc = [pol(r, a0 + (a1 - a0) * k / 4) for k in range(5)]
        poly = inset(ccw([(0, 0)] + [(p.x, p.y) for p in arc]), 0.08)
        c, c2 = ((LIGHT, LIGHT2), ("#BBBAB7", LIGHT2), ("#D2D1CE", "#B0AFAC"))[i % 3]
        stone(m, poly, z - 0.45, z, c, c2, ch=0.12, under=0, tex="skin", ts=1.4)


@S.model(tris=500)
def GardensCap(m):
    m.piece("Body")
    n = 18
    m.lathe((0, 0, 0), [(4.45, 0), (4.5, 0.75), (4.1, 0.9)], MID, sides=n, tex="skin", c2=MID2, ts=0.8, smooth=False)
    m.lathe((0, 0, 0), [(3.9, 0.7), (5.0, 1.45), (5.0, 2.2)], DARK, sides=n, tex="skin", c2=DARK2, smooth=False)
    cols = ((STONE, STONE2), (ALT, ALT2), (STONE, STONE2), (MID, MID2))
    for i in range(9):
        c, c2 = cols[i % 4]
        stone(m, wedge(40 * i + 10, 40 * i + 50, 3.7, 6.0, gap=0.07), 1.35, 3.0, c, c2, ch=0.5, under=0, ts=0.9)
    paving(m, 3.8, 3.0)
    crack(m, [(-0.4, 0.3), (0.7, 1.2), (0.5, 2.1), (1.5, 3.3)], 3.02, 0.17)
    speck(m, -3.0, 2.2, 3.04, 0.3, 4)


@S.model(tris=250)
def GardensColumn(m):
    m.piece("Body")
    n = 14

    def flutes(out, deep, turn=0):
        return [polar(out if (i + turn) % 2 == 0 else deep, 360 * i / n) for i in range(n)]

    m.lathe((0, 0, 0), [(4.5, 0), (4.5, 0.7), (3.7, 1.0)], LIGHT, sides=n, tex="skin", c2=LIGHT2, ts=0.7, smooth=False)
    loft(m, [(flutes(4.3, 3.6), 0.8), (flutes(4.2, 3.5), 3.95)], STONE, tex="skin", c2=STONE2, ts=0.8)
    loft(m, [(flutes(3.95, 3.35), 3.95), (flutes(4.05, 3.45), 7.25)], ALT, tex="skin", c2=ALT2, ts=0.8)
    m.lathe((0, 0, 0), [(3.7, 7.0), (4.5, 7.35), (4.5, 8)], LIGHT, sides=n, tex="skin", c2=LIGHT2, ts=0.7, smooth=False)
    for i in (2, 9):
        side_decal(m, (4.5, 7.35), (4.5, 8), n, i, [(0.3, 0.1), (0.55, 0.3), (0.45, 0.5), (0.2, 0.35)], MOSS, tex="plain")


@S.model(tris=800)
def GardensTower(m):
    m.piece("Body")
    # foot: a ring of big blocks
    cols = ((MID, MID2), (STONE, STONE2), (MID, MID2), (ALT, ALT2), (STONE, STONE2))
    m.lathe((0, 0, 0), [(4.2, 0.05), (4.4, 3.2)], DARK, sides=10, tex="skin", c2=DARK2, smooth=False)
    for i in range(10):
        c, c2 = cols[i % 5]
        stone(m, wedge(36 * i, 36 * i + 36, 3.6, 5.0, gap=0.08, mid=False), 0.0, 3.0, c, c2, ch=0.4, under=0, ts=0.7)
    m.lathe((0, 0, 0), [(4.6, 2.85), (5.6, 5.3)], DARK, sides=10, tex="skin", c2=DARK2, smooth=False)
    # the deck: nine big stones round a paved middle
    for i in range(10):
        c, c2 = cols[(i + 2) % 5]
        stone(m, wedge(36 * i + 18, 36 * i + 54, 4.5, 6.55, gap=0.07), 3.6, 6.0, c, c2, ch=0.45, under=0, ts=0.8)
    paving(m, 4.6, 6.0, 3, turn=10)
    # what is left of the parapet, outside the standing top
    for i, h in enumerate((7.0, None, 6.5, 7.0, None, 6.9, None, 7.0, None, 7.0)):
        if h:
            a = 90 + 36 * i
            c, c2 = ((LIGHT, LIGHT2), (STONE, STONE2))[i % 2]
            stone(m, wedge(a - 9, a + 9, 6.35, 7.45 if i % 5 == 0 else 7.22, gap=0, mid=False), 3.6 + 0.3 * (i % 3), h, c, c2, ch=0.25, under=0, ts=0.8)
    crack(m, [(0.3, -0.2), (-0.8, 1.0), (-0.6, 2.2), (-2.0, 3.2), (-2.2, 4.4)], 6.02, 0.19)
    speck(m, 3.6, 2.7, 6.04, 0.32, 12)


# ---------------------------------------------------------------------- gadgets
@S.model(tris=500)
def GardensBouncer(m):
    m.piece("Body")
    n = 14
    p0, p1 = (3.5, 0), (3.95, 0.95)
    m.lathe((0, 0, 0), [p0, p1, (4.1, 1.0), (4.1, 1.5), (3.6, 1.55), (3.5, 1.05), (0, 1.05)], STONE, sides=n, tex="skin", c2=STONE2, ts=0.9, smooth=False)
    decal(m, [(p.x, p.y) for p in (pol(3.56, i * 360 / n + 90) for i in range(n))], 1.16, TURQ2, tex="glow", c2="#0F7E86")
    for i in range(n):  # glowing runes round the bowl
        if i % 2:
            side_decal(m, p0, p1, n, i, [(0.5, 0.15), (0.72, 0.5), (0.5, 0.85), (0.28, 0.5)], TURQ, tex="glow")
    m.piece("Extra", joint=(0, 0, 1.1))
    pts = [(0.95 * math.cos(rad(60 * i)), 0.95 * math.sin(rad(60 * i)), 1.15 + 0.13 * i) for i in range(10)]
    m.tube(pts, 0.26, TURQ, sides=4, curve=False, tex="glow")
    k = 16
    m.lathe((0, 0, 0), [(2.45, 2.35), (3.25, 2.75), (3.25, 2.95), (3.0, 3.0)], LIGHT, sides=k, tex="skin", c2=LIGHT2, ts=0.8, smooth=False)
    decal(m, ngon(k, 2.5), 3.02, TURQ, tex="glow", c2=TURQ2)
    decal(m, ngon(k, 2.0), 3.04, MID, tex="skin", c2=MID2)
    decal(m, ngon(8, 1.25), 3.06, TURQ, tex="glow", c2=TURQ2)
    decal(m, ngon(8, 0.72), 3.08, MID, tex="skin", c2=MID2)
    decal(m, ngon(4, 0.5), 3.1, TURQ, tex="glow", c2=TURQ2)
    c = pol(2.75, 137, 2.9)  # a small crystal on the rim, where the flower used to sit
    m.crystal((c.x, c.y, 2.9), 0.3, 0.67, TURQ, sides=5, c2=TURQ2, tex="glow")


@S.model(tris=400)
def GardensMover(m):
    m.piece("Body")
    cols = ((LIGHT, LIGHT2), (STONE, STONE2), (LIGHT, LIGHT2))
    for i, (x0, x1) in enumerate(((-5.75, -2.0), (-2.0, 2.0), (2.0, 5.75))):
        c, c2 = cols[i]
        stone(m, rect(x1 - x0 - 0.12, 6.9, (x0 + x1) / 2), 1.2, 2.0, c, c2, ch=0.18, under=0.1, ts=0.9)
    for s in (-1, 1):
        stone(m, rect(11.8, 0.7, 0, s * 3.3), 0.8, 1.6, DARK, DARK2, ch=0.15, under=0, tex="skin")
        for x in (-3.9, 3.9):  # millstone wheels
            m.cyl((x, s * 3.75, 1.0), 1.0, 0.55, MID, rot=(90, 0, 0), sides=12, bevel=0, tex="skin", c2=MID2, ts=0.9, smooth=False)
            m.cyl((x, s * 3.8, 1.0), 0.42, 0.7, WARM, rot=(90, 0, 0), sides=6, bevel=0, tex="glow", smooth=False)
        for k in (0, 1):
            x = s * (2.0 + 1.7 * k)
            decal(m, [(x, 1.9), (x + s * 0.9, 1.9), (x + s * 2.0, 0), (x + s * 0.9, -1.9), (x, -1.9), (x + s * 1.1, 0)], 2.04, WARM, tex="glow", c2=WARM2)
    crack(m, [(0.9, -3.3), (0.3, -1.6), (0.7, 0.4)], 2.03, 0.15)


@S.model(tris=350)
def GardensCrumble(m):
    m.piece("Body")
    q = random.Random(11)
    m.lathe((0, 0, 0), [(2.7, 0), (3.6, 0.95), (3.55, 1.4), (0, 1.4)], "#454443", sides=9, tex="skin", c2="#302F2F", smooth=False)
    n = 7
    ang = [i * 360 / n + q.uniform(-9, 9) for i in range(n)]
    inner = [pol(1.75 + q.uniform(-0.45, 0.4), a) for a in ang]

    def shard(pts, color, c2, drop=0.0, tilt=(0, 0), gap=0.14, low=0.9, split=None):
        c = sum(pts, Vector()) / len(pts)
        bm = bmesh.new()
        rows = []
        for z, g in ((low, gap + 0.25), (1.82, gap), (2.0, gap + 0.14)):
            rows.append([])
            for p in pts:
                d = p - c
                v = c + d * max(0.3, 1 - g / d.length)
                rows[-1].append(bm.verts.new((v.x, v.y, z - drop + tilt[0] * d.x + tilt[1] * d.y)))
        for a, b in zip(rows, rows[1:]):
            for i in range(len(pts)):
                j = (i + 1) % len(pts)
                bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new(rows[-1])
        bm.faces.new(rows[0])
        m._add(bm, (0, 0, 0), (0, 0, 0), color, tex="skin", c2=c2, ts=1.0, smooth=False)
        if split is not None:  # jagged split across the top
            o, a = split
            d, w = pol(1, a), pol(1, a + 90)
            v = [o - c + d * p + w * t for p, t in ((0, -0.2), (0.5, 0.14), (1.05, -0.26), (1.85, 0.03), (1.08, -0.46), (0.46, -0.08), (0, -0.44))]
            patch(m, [(c.x + u.x, c.y + u.y, 2.045 - drop + tilt[0] * u.x + tilt[1] * u.y) for u in v], "#343332", tex="plain")

    tones = (("#C4C3C0", "#9C9B98"), ("#B6B5B2", "#8F8E8B"), ("#CECDCA", "#A5A4A1"))
    shard(inner, *tones[0], split=(pol(1.45, 20), 172))
    for i in range(n):
        j = (i + 1) % n
        a, b = ang[i], ang[j] + (360 if j == 0 else 0)
        r = 3.95
        if i == 2:  # a bite is already gone
            shard([inner[i], inner[j], pol(2.9, b - 4), pol(2.7, (a + b) / 2), pol(3.2, a + 6)], *tones[1], drop=0.3, tilt=(0.045, -0.045))
        else:
            shard([inner[i], inner[j], pol(r, b), pol(r + 0.15, (a + b) / 2), pol(r, a)], *tones[(i + 1) % 3], drop=0.02 + 0.07 * (i % 3), tilt=(q.uniform(-0.025, 0.025), q.uniform(-0.025, 0.025)), split=(pol(3.82, (a + b) / 2 + 6), (a + b) / 2 + 188) if i in (0, 1, 3, 4, 6) else None)
    for f, r, w, h in ((0.3, 3.08, 0.5, 0.42), (0.56, 2.98, 0.62, 0.58), (0.8, 3.12, 0.4, 0.36)):
        m.box(pol(r, ang[2] + (ang[3] - ang[2]) * f, 1.28 + h / 2), (w, w * 0.85, h), ALT, rot=(0, 0, 70 * f + 200 * r), bevel=0, taper=0.7, tex="plain")


@S.model(tris=800)
def GardensCannon(m):
    m.piece("Body")
    n = 14
    m.lathe((0, -0.6, 0), [(3.9, 0), (4.3, 0.35), (4.3, 0.95), (4.15, 1.1)], STONE, sides=n, tex="skin", c2=STONE2, ts=0.8, smooth=False)
    piv = Vector((0, -0.8, 3.95))
    for s in (-1, 1):
        m.plate((s * 3.05, piv.y, 0.8), [(-2.0, 0), (2.0, 0), (1.35, 2.3), (0.95, 3.6), (0.4, 4.0), (-0.4, 4.0), (-0.95, 3.6), (-1.35, 2.3)], 0.6, MID, rot=(0, 0, 90), tex="skin", c2=MID2, ts=0.7)
        m.cyl((s * 3.45, piv.y, piv.z), 0.62, 0.35, WARM, rot=(0, 90, 0), sides=8, bevel=0, tex="glow", c2=WARM2, smooth=False)
    m.piece("Head", joint=piv)
    el = 42
    dr, up = Vector((0, math.cos(rad(el)), math.sin(rad(el)))), Vector((0, -math.sin(rad(el)), math.cos(rad(el))))
    rot = (el - 90, 0, 0)

    def at(x, u, w):
        return piv + Vector((x, 0, 0)) + up * u + dr * w

    spin(m, piv, [(0, -2.7), (2.3, -2.7), (2.65, -2.4), (2.6, 0.0), (1.95, 0.7), (1.9, 2.6), (2.8, 3.6), (2.8, 3.95), (2.05, 4.0)], LIGHT, rot=rot, sides=n, tex="skin", c2=LIGHT2, ts=0.9, smooth=False)
    spin(m, piv, [(2.06, 4.03), (1.72, 2.7), (1.72, 0.9), (0, 0.8)], "#C9561A", rot=rot, sides=n, flip=True, tex="glow")
    for w0, w1, r0, r1 in ((-2.2, -1.7, 2.73, 2.72), (-0.65, -0.1, 2.71, 2.69)):
        spin(m, piv, [(r0, w0), (r1, w1)], DARK, rot=rot, sides=n, tex="skin", c2=DARK2, smooth=False)
    m.torus(at(0, 0, 3.86), 2.72, 0.24, WARM, rot=rot, sides=n, ring=4, tex="glow", c2=WARM2)
    spin(m, piv, [(2.66, 4.03), (2.04, 4.05)], MID, rot=rot, sides=n, tex="skin", c2=MID2, smooth=False)
    me = m.pieces["Head"]["parts"][-1]["ob"].data
    if sum((p.normal * p.area for p in me.polygons), Vector()).dot(dr) < 0:
        me.flip_normals()
    for i in range(12):
        x, u = 2.33 * math.sin(rad(30 * i + 15)), 2.33 * math.cos(rad(30 * i + 15))
        patch(m, [at(x + 0.19 * math.sin(rad(60 * k)), u + 0.19 * math.cos(rad(60 * k)), 4.09) for k in range(6)], WARM, up=dr, tex="glow")
    m.tube([at(0, 2.3, -2.3), at(0, 4.0, -2.7), at(0, 4.6, -0.9), at(0, 3.5, 1.0), at(0, 2.15, 2.1)], 0.34, DARK, sides=5, tex="skin", c2=DARK2)


# ---------------------------------------------------------------------- decorations
def rubble(m, spots, color=MID, c2=MID2):
    for k, (x, y, r) in enumerate(spots):
        boulder(m, 40 + k, x, y, r, r * 1.1, color, c2, n=6)


@S.model(tris=500)
def GardensPropBoulders(m):
    m.piece("Body")
    boulder(m, 4, -0.6, -0.4, 2.55, 4.7, STONE, STONE2, n=8, top=0.45)
    boulder(m, 9, 1.9, 0.7, 1.8, 3.0, ALT, ALT2, n=7, top=0.5)
    boulder(m, 2, -0.2, 2.2, 1.25, 1.8, MID, MID2, n=7)
    rubble(m, ((-2.9, 1.5, 0.65), (2.3, -1.9, 0.8), (1.5, 2.8, 0.45)))


def shaft(m, x, y, z0, z1, r, color, c2, n=12, jag=None, seed=0):
    """Fluted drum. jag = how much the broken top edge goes up and down."""
    a = [polar(r if i % 2 == 0 else r * 0.88, 360 * i / n, x, y) for i in range(n)]
    if not jag:
        return loft(m, [(inset(a, 0.15), z0), (a, z0 + 0.18), (a, z1 - 0.18), (inset(a, 0.15), z1)], color, tex="skin", c2=c2, ts=0.8)
    q = random.Random(seed)
    bm = bmesh.new()
    low = [bm.verts.new((px, py, z0)) for px, py in a]
    high = [bm.verts.new((px, py, z1 + jag * math.sin(2 * math.pi * i / n + 0.8) + q.uniform(-0.25, 0.25) * jag)) for i, (px, py) in enumerate(a)]
    mid = bm.verts.new((x, y, z1 - jag * 0.6))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((low[i], low[j], high[j], high[i]))
        bm.faces.new((high[i], high[j], mid))
    bm.faces.new(low[::-1])
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, tex="skin", c2=c2, ts=0.8, smooth=False)


@S.model(tris=500)
def GardensPropPillar(m):
    m.piece("Body")
    stone(m, rect(4.4, 4.4, -0.7, -0.4), 0, 1.3, MID, MID2, ch=0.35, under=0)
    shaft(m, -0.7, -0.4, 1.25, 4.6, 1.75, STONE, STONE2)
    shaft(m, -0.7, -0.4, 4.65, 8.2, 1.65, ALT, ALT2, jag=0.9, seed=3)
    # the fallen top lies beside it
    with moved(m, loc=(1.65, 1.15, 1.15), rot=(90, 0, -35)):
        shaft(m, 0, 0, -1.3, 1.3, 1.25, STONE, STONE2)
    stone(m, rect(1.8, 1.4, -2.15, 1.75), 0, 0.9, LIGHT, LIGHT2, ch=0.25, under=0)
    rubble(m, ((2.6, -1.6, 0.6), (0.6, -2.7, 0.45)))
    speck(m, -1.9, -1.7, 1.33, 0.3, 5)


@S.model(tris=500)
def GardensPropStones(m):
    m.piece("Body")
    for k, (x, y, w, d, h, rz, lean, c, c2) in enumerate(((0.0, -1.2, 2.2, 1.2, 7.4, 4, 3, STONE, STONE2), (-2.3, 0.7, 1.8, 1.1, 5.2, 28, -8, MID, MID2), (2.3, 0.6, 1.7, 1.0, 4.3, -30, 9, ALT, ALT2))):
        with moved(m, loc=(x, y, 0), rot=(0, lean, rz)):
            a = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
            top = [(-w * 0.45, -d * 0.35), (w * 0.3, -d * 0.35), (w * 0.3, d * 0.35), (-w * 0.45, d * 0.35)]
            loft(m, [(inset(a, -0.2), -0.3), (inset(a, 0.02), h * 0.5), (inset(a, -0.06), h * 0.84), (top, h)], c, tex="skin", c2=c2, ts=0.8)
            for v in m.pieces["Body"]["parts"][-1]["ob"].data.vertices:
                if v.co.z > h * 0.95 and v.co.x < 0:
                    v.co.z -= h * 0.13
            # a glowing rune on the front
            yf = d / 2 + 0.17
            z = h * 0.55
            line = [(-0.3, 0.8), (0.25, 0.3), (-0.25, -0.2), (0.3, -0.7)]
            for (u0, v0), (u1, v1) in zip(line, line[1:]):
                patch(m, [(u * w / 2, yf, z + v) for u, v in ((u0 - 0.13, v0), (u0 + 0.13, v0), (u1 + 0.13, v1), (u1 - 0.13, v1))], TURQ, up=(0, 1, 0), tex="glow", c2=TURQ2)
    rubble(m, ((0.9, 1.9, 0.6), (-1.2, 2.3, 0.42), (-3.0, -0.9, 0.5)))


@S.model(tris=500)
def GardensPropBrazier(m):
    m.piece("Body")
    m.lathe((0, 0, 0), [(2.5, 0), (2.4, 0.8), (1.6, 1.1)], MID, sides=8, tex="skin", c2=MID2, ts=0.8, smooth=False)
    m.lathe((0, 0, 0), [(1.3, 0.9), (0.95, 2.2), (1.05, 3.4), (1.5, 3.9)], STONE, sides=8, tex="skin", c2=STONE2, ts=0.8, smooth=False)
    m.lathe((0, 0, 0), [(1.4, 3.7), (2.9, 4.6), (3.05, 5.5), (2.45, 5.55), (2.2, 5.0), (0, 4.8)], ALT, sides=10, tex="skin", c2=ALT2, ts=0.8, smooth=False)
    decal(m, ngon(10, 2.3), 5.08, "#7A2A10", tex="lava", c2=WARM)
    for x, y, h, r, tip, c in ((0.0, 0.0, 3.4, 1.35, (0.3, 0.1), WARM2), (-0.95, 0.5, 2.1, 0.8, (-0.4, 0.2), WARM), (0.9, -0.5, 2.3, 0.8, (0.45, -0.2), WARM), (0.1, 0.35, 2.2, 0.75, (0.1, 0.4), "#FFE05A")):
        bm = bmesh.new()
        rows = [[bm.verts.new((x + tip[0] * t + r * k * math.cos(rad(72 * i)), y + tip[1] * t + r * k * math.sin(rad(72 * i)), 5.0 + h * z)) for i in range(5)] for k, z, t in ((0.7, 0.0, 0.0), (1.0, 0.25, 0.1))]
        end = bm.verts.new((x + tip[0], y + tip[1], 5.0 + h))
        for i in range(5):
            j = (i + 1) % 5
            bm.faces.new((rows[0][i], rows[0][j], rows[1][j], rows[1][i]))
            bm.faces.new((rows[1][i], rows[1][j], end))
        bm.faces.new(rows[0][::-1])
        m._add(bm, (0, 0, 0), (0, 0, 0), c, tex="glow", smooth=False)
    for i in range(0, 8, 2):
        side_decal(m, (0.95, 2.2), (1.05, 3.4), 8, i, [(0.5, 0.1), (0.9, 0.5), (0.5, 0.9), (0.1, 0.5)], WARM, tex="glow")
    rubble(m, ((2.6, 1.3, 0.55), (-2.3, -1.9, 0.65)))


@S.model(tris=500)
def GardensPropArch(m):
    m.piece("Body")
    for s in (-1, 1):
        stone(m, rect(2.3, 2.5, s * 2.45), 0, 1.0, MID, MID2, ch=0.3, under=0)
        stone(m, rect(1.8, 2.0, s * 2.45), 0.95, 4.0, STONE, STONE2, ch=0.22, under=0.15)
        stone(m, rect(1.7, 1.9, s * 2.4), 4.0, 6.7, ALT, ALT2, ch=0.22, under=0.15)
    # round arch of wedge stones, the right shoulder is gone
    cz, r0, r1 = 6.65, 1.5, 3.55
    for i, (a0, a1, c, c2) in enumerate(((0, 36, STONE, STONE2), (36, 72, MID, MID2), (72, 108, LIGHT, LIGHT2), (108, 142, STONE, STONE2))):
        k = 1.12 if i == 2 else 1.0
        out = [(-math.cos(rad(a)) * r, cz + math.sin(rad(a)) * r) for a, r in ((a0 + 1.5, r0), (a0 + 1.5, r1 * k), ((a0 + a1) / 2, r1 * k * 1.03), (a1 - 1.5, r1 * k), (a1 - 1.5, r0))]
        m.plate((0, 0, 0), out, 1.95 if i == 2 else 1.75, c, tex="skin", c2=c2, ts=0.8)
    stone(m, rect(1.5, 1.7, 2.45), 6.65, 7.5, MID, MID2, ch=0.2, under=0.1)
    with moved(m, loc=(1.2, 1.9, 0.55), rot=(14, -8, 35)):
        stone(m, rect(2.0, 1.5), -0.6, 0.6, MID, MID2, ch=0.25, under=0.2)
    rubble(m, ((-1.0, -1.8, 0.55), (2.9, -1.9, 0.45)))
    speck(m, -2.4, 0.9, 1.03, 0.25, 14)


# ====================================================================== the watering can, as a statue
# Built like LandmarkGardens in landmarks_a.py: every solid is where it was (colliders were measured on it).
def lump(m, seed, x, y, r, h, color, n=16, **kw):
    p = pool(seed, max(n, 16), r, 0.055, x, y)
    return loft(m, [(p, 0), (inset(p, r * 0.12), h * 0.6), (inset(p, r * 0.4), h)], color, **kw)


def drum(m, x, y, prof, color, sides=14, **kw):
    kw.setdefault("smooth", False)
    return m.lathe((x, y, 0), prof, color, sides=sides, **kw)


def dots(m, pts, z, r, color, n=8, **kw):
    for i, (x, y) in enumerate(pts):
        decal(m, ngon(n, r * (1 - 0.18 * (i % 3)), x, y, 10 * i), z, color, **kw)


def bar(m, a, b, w, color, sides=4, **kw):
    kw.setdefault("tex", "metal")
    kw.setdefault("smooth", False)
    return m.tube([a, b], [w / 2, w / 2], color, sides=sides, curve=False, **kw)


def leaf_step(m, x, y, top, r, az, seed=0):
    """Big carved leaf on a fat stone stalk. az = where the tip points."""
    drum(m, x, y, [(3.6, 0), (2.7, 1.2), (2.3, top * 0.55), (3.2, top - 1.6), (4.3, top - 0.6)], MID, 10, tex="skin", c2=MID2, ts=0.7)
    shape = [(-1.0, 0.0), (-1.12, 0.45), (-0.78, 0.86), (-0.2, 1.0), (0.42, 0.88), (0.92, 0.5), (1.32, 0.0), (0.92, -0.5), (0.42, -0.88), (-0.2, -1.0), (-0.78, -0.86), (-1.12, -0.45)]
    p = turned(shape, az, x, y, r)
    loft(m, [(turned(shape, az, x, y, r * 0.76), top - 1.1), (p, top - 0.45), (inset(p, 0.25), top)], STONE, tex="skin", c2=STONE2, ts=0.7)
    decal(m, inset(p, 0.45), top + 0.03, "#C0BFBC", tex="skin", c2="#9E9D9A")
    d = lambda t, s=0.0: turned([(t, s)], az, x, y, r)[0]
    vein = "#6F6E6B"
    ribbon(m, [d(-0.8), d(0.2), d(1.1)], [0.7, 0.55, 0.15], top + 0.06, vein, tex="plain")
    for t in (-0.55, -0.05, 0.45):
        for s in (-1, 1):
            ribbon(m, [d(t), d(t + 0.32, s * 0.5 * (1 - 0.3 * abs(t)))], [0.42, 0.14], top + 0.06, vein, tex="plain")
    speck(m, *d(-0.7, 0.35), top + 0.09, 0.45, seed)


def pebbles(m, x, y, z, r, seed):
    """Small mossy stones where a flower grew."""
    boulder(m, seed, x, y, r, r * 1.3, STONE, STONE2, n=6, z=z)
    boulder(m, seed + 1, x + r * 1.2, y - r * 0.4, r * 0.55, r * 0.7, MID, MID2, n=6, z=z)


@S.model(tris=5000, res=1024)
def LandmarkGardens(m):
    """Stone statue of the giant watering can, leaves climbing round it, a pot stair behind."""
    m.piece("Body")
    cy = -3
    for s, x, y, r in ((1, -1, -2, 13), (2, 9, 9, 8), (3, -10, 7, 9), (4, -8, -13.4, 7.5), (5, 14, -8, 6)):
        lump(m, s, x, y, r, 1.0, "#77767A", 10, tex="skin", c2="#59585A", ts=1.5)
    # the can
    drum(m, 0, cy, [(9.6, 0), (9.6, 1.6), (9.0, 1.9), (8.6, 17.6), (9.3, 18.0), (9.3, 20.5), (8.8, 21.0)], STONE, 16, tex="skin", c2=STONE2, ts=0.75)
    drum(m, 0, cy, [(9.25, 4.6), (9.25, 7.0)], LIGHT, 16, tex="skin", c2=LIGHT2)
    drum(m, 0, cy, [(9.0, 13.6), (9.0, 14.6)], LIGHT, 16, tex="skin", c2=LIGHT2)
    decal(m, ngon(16, 8.2, 0, cy), 21.03, "#9C9B98", tex="skin", c2="#7C7B78", ts=0.8)
    for r, a0 in ((6.4, 20), (4.4, 140), (6.6, 200), (3.0, 290)):  # carved ripples in the still "water"
        ribbon(m, [polar(r, a0 + t, 0, cy) for t in (0, 22, 44, 66)], [0.1, 0.55, 0.55, 0.1], 21.06, "#6F6E6B", tex="plain")
    for x, y, k in ((-4.6, -4.9, 3), (3.6, -0.2, 7)):
        speck(m, x, y, 21.09, 0.55, k)
    for i in range(5):  # carved rosettes round the belly
        a = 11.25 + 45 * i
        with on_wall(m, a, polar(8.63, a, 0, cy) + (10.4,)):
            for k in range(6):
                decal(m, turned([(0.3, -0.25), (1.2, -0.45), (1.6, 0), (1.2, 0.45), (0.3, 0.25)], 60 * k), 0.12, LIGHT, tex="skin", c2=LIGHT2)
            decal(m, ngon(7, 0.6), 0.16, DARK, tex="plain")
    # a long crack down the belly
    for a, pts in ((78, ((0.4, 6.4), (-0.3, 4.6), (0.35, 3.2), (-0.1, 1.4), (0.3, -0.4))), (250, ((-0.5, 6.6), (0.3, 5.0), (-0.4, 3.6), (0.1, 2.2)))):
        with on_wall(m, a, polar(8.85, a, 0, cy) + (6.6,)):
            ribbon(m, pts, [0.12] + [0.34] * (len(pts) - 2) + [0.08], 0.14, "#4E4D4B", tex="plain")
    # spout and rose
    sp = [Vector(p) for p in ((7.5, -2, 4.0), (11.4, -1.0, 9.5), (14.4, 0.0, 15.0), (16.2, 0.7, 18.6))]
    m.tube(sp, [2.7, 2.2, 1.7, 1.5], STONE, sides=10, tex="skin", c2=STONE2, ts=0.75, smooth=False)
    m.lathe(sp[2] - Vector((0.3, 0, 0.6)), [(2.0, -0.5), (2.2, 0), (2.0, 0.5)], LIGHT, rot=(0, 30, 15), sides=10, smooth=False, tex="skin", c2=LIGHT2)
    d = Vector((0.75, 0.25, 0.62)).normalized()
    e = tuple(math.degrees(q) for q in d.to_track_quat("Z", "Y").to_euler())
    m.lathe(sp[3], [(1.4, -0.3), (3.4, 2.2), (3.5, 2.9), (3.1, 3.2)], ALT, rot=e, sides=12, smooth=False, tex="skin", c2=ALT2)
    with moved(m, loc=sp[3], rot=e):
        dots(m, [polar(q, a) for q, n in ((2.1, 7), (0.01, 1)) for a in [360 * i / n for i in range(n)]], 3.26, 0.5, "#3F3E3D", 6, tex="plain")
    # handle at the back
    m.tube([(6.2, -8.6, 17.4), (12, -13.6, 19.0), (15.4, -16.6, 14.0), (13.4, -15.2, 7.0), (6.6, -9.4, 4.2)], 1.15, MID, sides=8, tex="skin", c2=MID2, smooth=False)

    def pot(x, y, r, h, seed):
        drum(m, x, y, [(r * 0.98, 0), (r * 0.8, h - 1.95), (r, h - 1.95), (r, h - 0.3), (r - 0.3, h)], ALT, 14, tex="skin", c2=ALT2, ts=0.8)
        decal(m, ngon(14, r - 0.75, x, y), h + 0.03, "#BCBBB8", tex="skin", c2="#9A9996")
        dots(m, [polar(r * 0.55, 60 * i + 20 * seed, x, y) for i in range(6)], h + 0.06, 0.62, "#767573", 7, tex="plain")
        decal(m, ngon(9, 1.1, x, y), h + 0.06, "#767573", tex="plain")

    pot(15.2, 13.2, 5.8, 5, 1)
    leaf_step(m, 3.8, 14.0, 9, 5.4, 85, 31)
    leaf_step(m, -8.8, 11.2, 13, 5.4, 110, 32)
    leaf_step(m, -15.4, 0.2, 17, 5.4, 190, 33)
    pot(-13.6, -13.4, 5.8, 7, 2)
    leaf_step(m, -1.2, -17.0, 14, 5.2, 0, 34)
    # where the flower bed was: little piles of stones
    for k, (x, y, r) in enumerate(((9.5, 6.6, 1.2), (-3.4, 7.9, 1.0), (18.6, 5.2, 1.1), (-18.6, 8.6, 1.15), (9.6, -17.6, 1.2), (-18.8, -5.6, 1.1))):
        pebbles(m, x, y, 0, r, 50 + k * 2)
    for i in range(3):  # drops of magic water under the rose
        m.lathe((18.8 - 0.3 * i, 3.6 + 1.4 * i - 1.6, 15 - 3.2 * i), [(0, -0.9), (0.75, -0.2), (0.5, 0.45), (0, 1.3)], TURQ, sides=7, tex="glow")


_add = kit.Model._add


def _fine_add(self, bm, loc, rot, color, tex="plain", c2=None, ts=1.0, **kw):
    """The statue is ten times the size of a prop: finer patterns, as landmarks_a.py does."""
    if self.name.startswith("Landmark"):
        ts *= 2.6
    return _add(self, bm, loc, rot, color, tex=tex, c2=c2, ts=ts, **kw)


kit.Model._add = _fine_add


# ====================================================================== the gate (a pitcher flower) and its boat
# Copied from gates_a.py: same pieces, joints, sizes and openings, in carved stone with a warm glow in the mouth.
def at_z(poly, z):
    return [(x, y, z) for x, y in poly]


def circ(n, r, z, turn=0.0, x=0.0, y=0.0, lobe=0.0, every=2):
    """Ring of 3D points, counter-clockwise. lobe pulls every second (or n-th) corner inwards."""
    return [(x + r * (1 - (lobe if i % every else 0)) * math.cos(rad(turn + 360 * i / n)), y + r * (1 - (lobe if i % every else 0)) * math.sin(rad(turn + 360 * i / n)), z) for i in range(n)]


def at_z(poly, z):
    return [(x, y, z) for x, y in poly]


def skin(m, rings, cols, pick=None, cap0=None, cap1=None, loop=True, **kw):
    """Surface through rings of points, painted facet by facet without extra triangles.
    cols = list of (colour, colour 2, tex, ts); pick(i, j) = which one for ring gap i, side j. cap0 / cap1 = colour number of the end caps.
    Rings run counter-clockwise; going up the outside, in over the rim and down the inside always faces the right way."""
    cols = [cols] if isinstance(cols[0], str) else cols
    pick = pick or (lambda i, j: 0)
    groups = {}
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        n = len(a)
        for j in range(n if loop else n - 1):
            k = (j + 1) % n
            q = []
            for p in (a[j], a[k], b[k], b[j]):
                p = tuple(round(float(c), 5) for c in p)
                if p not in q:
                    q.append(p)
            if len(q) > 2:
                groups.setdefault(pick(i, j), []).append(q)
    for c, r in ((cap0, rings[0][::-1]), (cap1, rings[-1])):
        if c is not None:
            groups.setdefault(c, []).append([tuple(round(float(v), 5) for v in p) for p in r])

    def newell(q):
        n = Vector()
        for a, b in zip(q, q[1:] + q[:1]):
            n += Vector(a).cross(Vector(b))
        return n

    flip = 1
    if cap0 is not None and cap1 is not None:  # closed: the volume tells what is outside
        o = Vector(rings[0][0])
        flip = 1 if sum(newell([Vector(p) - o for p in q]).dot(sum((Vector(p) - o for p in q), Vector()) / len(q)) for qs in groups.values() for q in qs) > 0 else -1
    for c, qs in groups.items():
        bm, vs = bmesh.new(), {}
        for q in qs:
            bm.faces.new([vs.setdefault(p, None) or vs.__setitem__(p, bm.verts.new(p)) or vs[p] for p in q])
        col = cols[c]
        opt = dict(smooth=False, c2=col[1] if len(col) > 1 else None, tex=col[2] if len(col) > 2 else "skin", ts=col[3] if len(col) > 3 else 1.3)
        opt.update(kw)
        m._add(bm, (0, 0, 0), (0, 0, 0), col[0], **opt)
        me = m.pieces[m.current]["parts"][-1]["ob"].data
        for p, q in zip(me.polygons, qs):
            if p.normal.dot(newell(q)) * flip < 0:
                p.flip()
        me.update()
    return m


def swirl(m, ring, cols, sink=0.7, twist=26, steps=(0.7, 0.42, 0.2)):
    """Glowing whirl that fills a ring of points (16 or 12 of them). cols = light, dark, heart."""
    n = len(ring)
    c = sum((Vector(p) for p in ring), Vector()) / n
    rings = [ring]
    r = min((Vector(p) - c).length for p in ring)
    for i, k in enumerate(steps):
        a = twist * (i + 1)
        row = []
        for p in ring:
            d = Vector(p) - c
            d = d / d.length * (r * k)
            row.append((c.x + d.x * math.cos(rad(a)) - d.y * math.sin(rad(a)), c.y + d.x * math.sin(rad(a)) + d.y * math.cos(rad(a)), c.z - sink * (1 - k)))
        rings.append(row)
    skin(m, rings, [(cols[0], None, "glow"), (cols[1], None, "glow"), (cols[2], None, "glow")], pick=lambda i, j: (j // 2) % 2, cap1=2)


def well(m, poly, z1, z0, walls, cols, shrink=0.93, r=None, **kw):
    """Inside of a mouth: glowing walls from the opening (poly at z1) down to the swirl at z0. walls = colours from top to bottom."""
    n = len(walls)
    c = sum((Vector(p) for p in poly), Vector((0, 0))) / len(poly)
    f = lambda t: at_z([tuple(c + (Vector(p) - c) * (1 - (1 - shrink) * t)) for p in poly], z1 + (z0 - z1) * t)
    skin(m, [f(i / n) for i in range(n + 1)], [(w, None, "glow") for w in walls], pick=lambda i, j: i)
    end = f(1.0)
    if r:
        skin(m, [end, at_z([tuple(c + (Vector(p[:2]) - c) * 0.02) for p in end], z0)], (walls[-1], None, "glow"))
        end = circ(16, r, z0 + 0.06, x=c.x, y=c.y)
        kw["sink"] = 0
    swirl(m, end, cols, **kw)


def petal(m, path, widths, cols, thick=0.3, dome=0.0, top=5, frill=0.0, side=None, mid=None, **kw):
    """Petal or leaf: closed curved sheet along a path. dome lifts the middle, frill waves the rim.
    cols = [upper side, lower side, stripe]; the stripe runs along the middle."""
    P = [Vector(p) for p in path]
    rings = []
    for i, (p, w) in enumerate(zip(P, widths)):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        s = Vector(side).normalized() if side else d.cross(Vector((0, 0, 1))).normalized()
        u = s.cross(d).normalized()
        f = frill * (1 if i % 2 else -1)
        row = []
        for k in range(top):
            t = 2 * k / (top - 1) - 1
            row.append(p + s * w / 2 * t + u * (dome * (1 - t * t) * min(1, w / max(widths)) + (thick / 2 if abs(t) < 0.99 else f)))
        for k in range(top - 2, 0, -1):
            t = 2 * k / (top - 1) - 1
            row.append(p + s * w / 2 * t + u * (dome * (1 - t * t) * min(1, w / max(widths)) - thick / 2))
        rings.append(row)
    lines = mid if mid is not None else ({(top - 1) // 2, (top - 1) // 2 - 1} if top % 2 else {(top - 1) // 2})
    has = len(cols) > 2
    skin(m, rings, cols, pick=lambda i, j: 1 if j >= top - 1 else (2 if has and j in lines else 0), cap0=1, cap1=0, **kw)
    return m


def bump(m, p, out, r, h, color, sides=7, **kw):
    """Low bump on a surface: spots, gumballs, rivets."""
    e = tuple(math.degrees(x) for x in Vector(out).to_track_quat("Z", "Y").to_euler())
    kw.setdefault("smooth", True)
    return m.lathe(Vector(p) - Vector(out).normalized() * 0.08, [(r, 0), (r * 0.72, h * 0.72 + 0.08), (0, h + 0.08)], color, e, sides, **kw)


def bulb(m, p, r, color, sides=6, **kw):
    """Cheap round berry (closed)."""
    return m.lathe(p, [(0, -r), (r * 0.8, -r * 0.6), (r, 0.1 * r), (r * 0.7, r * 0.72), (0, r)], color, sides=sides, **kw)


def seam(m, path, z, color, w=0.2, ends=(0.45, 0.45), **kw):
    """Flat line that lies on a floor."""
    ws = [w * ends[0]] + [w] * (len(path) - 2) + [w * ends[1]]
    return ribbon(m, path, ws, z, color, **kw)


def floored(fn):
    def build(m):
        fn(m)
        for q in m.pieces["Body"]["parts"]:  # nothing dips below the floor
            for v in q["ob"].data.vertices:
                v.co.z = max(v.co.z, 0.0)

    build.__name__ = fn.__name__
    return build


@S.model(tris=1700, res=1024)
@floored
def GateGardens(m):
    m.piece("Body")
    n = 16
    lv = [(2.9, 0.0), (4.5, 1.1), (5.0, 2.7), (4.5, 4.5), (4.05, 5.8), (4.7, 6.7)]
    body = [(MID, MID2, "skin", 1.2), (STONE, STONE2, "skin", 1.2), (DARK, DARK2, "skin", 1.2), (ALT, ALT2, "skin", 1.2)]
    skin(m, [circ(n, r, z, lobe=0.07) for r, z in lv], body, pick=lambda i, j: (2 if i > 1 else 1) if j % 4 == 0 else (0 if i < 3 else 3 if i > 3 else 1))
    # fat striped lip
    lip = [(4.7, 6.7), (5.2, 7.15), (4.9, 7.65), (4.2, 7.7), (3.75, 7.3)]
    skin(m, [circ(n, r, z) for r, z in lip], [(LIGHT, LIGHT2, "skin"), (STONE, STONE2, "skin")], pick=lambda i, j: (j // 1) % 2)
    well(m, ngon(n, 3.75), 7.3, 3.6, ["#8A5A2C", "#D9963F", "#FFC46A"], ("#FFC46A", "#F09A36", "#FFDC8A"))
    # frilly petals all round, a gap at the back for the lid's hinge
    for k in range(9):
        a = -90 + 40 * k + 20
        with moved(m, rot=(0, 0, a - 90)):
            c = (STONE, STONE2) if k % 2 else (LIGHT, LIGHT2)
            petal(m, [(0, 4.4, 6.8), (0, 5.8, 7.5), (0, 7.1, 7.65), (0, 8.0, 7.2), (0, 8.35, 6.4)], [2.4, 4.0, 4.9, 3.9, 1.5], [(*c, "skin", 1.2), (DARK, DARK2, "skin", 1.2), (MID, MID2, "skin", 1.2)], thick=0.35, frill=0.28, top=4)
    # leaves and tendrils hold the pitcher
    for a in (15, 70, 165, 235, 310):
        with moved(m, rot=(0, 0, a - 90)):
            petal(m, [(0, 2.6, 0.4), (0, 4.8, 1.5), (0, 6.6, 1.2), (0, 8.2, 0.15)], [1.4, 3.0, 2.6, 0.3], [(MID, MID2, "skin"), (DARK, DARK2, "skin"), (STONE, STONE2, "skin")], thick=0.4, dome=-0.3, top=4)
    for s in (-1, 1):
        m.tube([(s * 4.0, -2.2, 0.2), (s * 6.4, -3.0, 2.0), (s * 7.2, -3.4, 4.8), (s * 6.4, -3.2, 6.0), (s * 5.8, -3.0, 5.0)], [0.5, 0.45, 0.35, 0.28, 0.2], DARK, sides=4, c2=DARK2, tex="skin")
    # lid petal
    m.piece("Extra", joint=(0, -5.0, 8.1))
    n0 = len(m.pieces["Extra"]["parts"])
    petal(m, [(0, -5.0, 8.2), (0, -3.6, 8.3), (0, -1.4, 8.3), (0, 1.0, 8.3), (0, 3.2, 8.3), (0, 4.8, 8.2), (0, 5.9, 8.15)], [2.2, 7.4, 10.6, 11.0, 9.0, 5.6, 1.6],
          [(STONE, STONE2, "skin", 1.2), (MID, MID2, "skin", 1.2), (LIGHT, LIGHT2, "skin")], thick=0.5, dome=1.3, top=7, frill=0.22, side=(1, 0, 0), mid={2, 3})
    for x, y in ((-3.2, 0.6), (3.2, 0.6), (-2.6, -2.2), (2.6, -2.2), (2.3, 3.0), (-2.3, 3.0)):
        w = 10.7 - abs(y) * (0.6 if y > 0 else 0.75)
        bump(m, (x, y, 8.6 + 1.3 * w / 11 * (1 - (2 * x / w) ** 2)), (x * 0.18, 0, 1), 0.62, 0.2, DARK, sides=4, tex="skin", c2=DARK2)
    m.tube([(0, -4.4, 8.7), (0, -4.9, 9.8), (0, -4.3, 10.9), (0, -3.5, 10.8)], [0.6, 0.5, 0.38, 0.25], MID, sides=6, c2=MID2, tex="skin")


@S.model(tris=750, res=1024)
@floored
def RideGardens(m):
    """Curled leaf boat, carved from stone."""
    m.piece("Body")
    rows = [(-3.9, 1.5, 0.25, 2.1), (-3.1, 0.75, 1.3, 1.9), (-1.9, 0.9, 1.75, 1.8), (0, 0.9, 1.85, 1.9), (1.9, 0.9, 1.75, 1.8), (3.1, 1.25, 1.15, 2.0), (4.05, 2.4, 0.15, 2.6)]
    rings = []
    for y, z, w, e in rows:  # floor height, floor half width, rim height
        o = w + 0.85 * min(1, w)
        rings.append([(-o, y, e), (-w, y, z), (-0.28 * min(1, w), y, z), (0.28 * min(1, w), y, z), (w, y, z), (o, y, e), (w * 1.05 + 0.1, y, z - 0.55), (0, y, max(0, z - 0.9)), (-w * 1.05 - 0.1, y, z - 0.55)])
    skin(m, rings, [(STONE, STONE2, "skin"), (DARK, DARK2, "skin"), (LIGHT, LIGHT2, "skin")], pick=lambda i, j: (0, 0, 2, 0, 0, 1, 1, 1, 1)[j], cap0=1, cap1=1)
    for s in (-1, 1):  # veins
        for y in (-2.3, -0.9, 0.5):
            seam(m, [(0, y, 0), (s * 1.6, y + 0.95, 0)], 0.94, JOINT, w=0.26, tex="plain")
    m.tube([(0, -3.4, 1.0), (0, -4.4, 1.9), (0, -4.6, 3.2), (0, -3.9, 3.7), (0, -3.6, 3.1)], [0.4, 0.34, 0.27, 0.22, 0.16], MID, sides=6, c2=MID2, tex="skin")
    # carved beetle on the bow
    with moved(m, loc=(0, 2.95, 1.2), rot=(28, 0, 0)):
        m.lathe((0, 0, 0), [(0.75, 0), (0.62, 0.42), (0, 0.72)], LIGHT, sides=8, c2=LIGHT2, tex="skin")
        m.lathe((0, 0.68, 0.0), [(0.4, 0), (0.3, 0.3), (0, 0.42)], DARK, sides=6, tex="skin", c2=DARK2)
        for x, y in ((-0.34, 0.1), (0.34, 0.1), (0, -0.4)):
            bump(m, (x, y, 0.52), (x, y, 1), 0.17, 0.08, DARK, sides=5, tex="skin", c2=DARK2)
    # pebbles in the leaf
    for x, y in ((1.5, -2.2), (-1.45, 2.3)):
        bulb(m, (x, y, 1.15), 0.32, ALT, tex="skin", c2=ALT2)


# ====================================================================== the little planet
@S.model(tris=2200, res=1024)
def GlobeGardens(m):
    g = globes.Globe(m)
    np, scattered = globes.np, globes.scattered

    def paint(p):
        p.base("#97968F", "#787772", "skin", 2.2)
        d0 = p.d
        warp = np.stack([p.noise(3.0, k) for k in (21, 34, 55)], 1)
        p.d = d0 + warp * 0.16
        p.d = p.d / np.linalg.norm(p.d, axis=1)[:, None]
        i, e = p.cells(scattered(46, 9))
        p.d = d0
        for k, (c, c2) in enumerate((("#BAB9B6", "#9A9996"), ("#7C7B79", "#636260"), ("#A5A4A1", "#868582"), ("#8D8C89", "#71706D"))):
            p.layer(np.where(i % 5 == k, e - 0.5, -9.0), c, c2, "skin", 2.2, up=0.9, soft=0.4)
        p.layer(1.0 - e + p.noise(7, 2) * 0.5, "#4F4E4D", "#3C3B3B", "plain", up=-0.8, soft=0.35)
        p.layer(p.discs([(18, 28, 11), (-6, 52, 8), (24, 176, 10), (-42, -104, 11), (-58, 64, 9), (44, -92, 7)], 5, 6), "#666563", "#4E4D4C", "skin", 2.6, up=-1.2, rim="#B4B3B0", rimw=1.8)
        pts = scattered(26, 11)
        p.layer(1.7 - np.degrees(np.arccos(np.clip(p.d @ pts.T, -1, 1))).min(1), "#3D5226", soft=0.4)

    g.ball(paint)

    def pillar(m, h, c=LIGHT, c2=LIGHT2, x=0.0, y=0.0):
        m.lathe((x, y, 0), [(2.3, -1.2), (2.2, 0.9), (1.7, 1.0)], MID, sides=8, smooth=False, tex="skin", c2=MID2, ts=1.6)
        m.lathe((x, y, 0), [(1.45, 0.8), (1.35, h), (0.2, h + 0.9)], c, sides=7, smooth=False, tex="skin", c2=c2, ts=1.6)

    with g.at(86, 0) as mm:  # the great arch on the north pole
        for s in (-1, 1):
            mm.box((s * 3.6, 0, 2.6), (2.6, 2.8, 7.4), STONE, bevel=0.3, tex="skin", c2=STONE2, ts=1.6)
        mm.box((0, 0, 7.4), (11.4, 3.2, 2.4), LIGHT, bevel=0.4, tex="skin", c2=LIGHT2, ts=1.6)
        mm.box((0.6, 0, 9.2), (4.2, 2.6, 1.6), ALT, bevel=0.3, tex="skin", c2=ALT2, ts=1.6)
    for lat, lon, h in ((26, -48, 6.6), (12, 100, 7), (-32, 40, 6.6), (-80, 0, 6)):
        with g.at(lat, lon, spin=lon) as mm:
            pillar(mm, h)
            pillar(mm, h * 0.55, ALT, ALT2, 4.2, 1.0)
    for lat, lon in ((30, 165), (-22, -140)):  # rings of standing stones
        with g.at(lat, lon, spin=lon) as mm:
            for k in range(4):
                x, y = polar(3.8, 90 * k + 20)
                mm.box((x, y, 1.6 + 0.3 * (k % 2)), (1.9, 1.1, 5.0 + 0.6 * (k % 2)), (STONE, ALT)[k % 2], rot=(0, 0, 90 * k + 110), taper=0.6, bevel=0, tex="skin", c2=(STONE2, ALT2)[k % 2], ts=1.6)
    with g.at(-6, 58, spin=-30) as mm:  # a piece of old wall
        for x, z, w, c in ((-4.0, 0.9, 3.8, STONE), (0.0, 0.9, 3.8, MID), (4.0, 0.9, 3.8, ALT), (-2.0, 3.5, 3.8, ALT), (2.0, 3.3, 3.4, STONE), (-2.6, 5.7, 2.6, LIGHT)):
            mm.box((x, 0, z), (w, 2.2, 2.4), c, bevel=0, tex="skin", c2=DARK, ts=1.6)
    for lat, lon, r in ((42, 60, 3.4), (-12, -28, 3.2), (50, -120, 3.6), (-48, 110, 3.6)):
        with g.at(lat, lon, spin=lat * 3) as mm:
            boulder(mm, int(abs(lat)), 0, 0, r, r * 1.35, STONE, STONE2, z=-1.0, ts=1.6)
            boulder(mm, int(abs(lon)), r * 1.15, 0.6, r * 0.62, r * 0.8, MID, MID2, n=6, z=-0.8, ts=1.6)
    for lon in (90, -90):  # two tall pillars at the sides, so the planet is as wide as before
        with g.at(0, lon) as mm:
            pillar(mm, 7.2)
    globes.cloud(g, 38, 20, 0.62, color="#E2E2E2", c2="#B4B4B6", spin=20)
    globes.cloud(g, 10, -165, 0.75, color="#E2E2E2", c2="#B4B4B6", spin=-20)
    g.done()


S.run()
