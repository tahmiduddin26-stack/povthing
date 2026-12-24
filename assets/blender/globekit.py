"""Helpers for the little toy planets (the tools of globes.py without its models). Use: from globekit import *

A planet is a closed ball (radius 29.5, centre 0, 0, 40) with landmarks sunk into it, everything inside radius 40.
The ball's picture is painted in numpy from the direction of each point (see Paint) on a very fine sphere and baked
onto a 720 triangle ball, so chequers, coast lines and drips are crisp and cost no triangles.

    g = Globe(m)
    g.ball(paint, shape=None)      paint(p) draws on a Paint, shape(d) gives the ball's radius per direction
    with g.at(lat, lon, s=1):      everything built inside stands on the surface there: origin on the ground, Z = out,
        m.box(...)                 Y = towards the south pole. lon 0 = front (+Y), positive = to the viewer's right
    g.done()                       complains when something sticks out too far

Previews: front from a little above, then two views from behind (above, below).
"""

import contextlib
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import kit
import tones
from kit import shade

DRAFT = "--draft" in sys.argv
C = Vector((0, 0, 40))
R = 29.5
LIMIT = 40.0
BIG = 1.18  # landmarks are toys on a toy: oversized. at() shrinks one that would pass LIMIT


# ------------------------------------------------------------------ painting the ball
def smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def vnoise(p, seed=0):
    """Value noise in 3D, -1..1."""
    i = np.floor(p).astype(np.int64)
    f = p - i
    f = f * f * (3 - 2 * f)

    def h(dx, dy, dz):
        n = ((i[:, 0] + dx) * 374761393 + (i[:, 1] + dy) * 668265263 + (i[:, 2] + dz) * 1440662683 + seed * 974634777) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFFFF) / 0xFFFFFF

    x, y, z = f[:, 0], f[:, 1], f[:, 2]
    a = [[h(0, j, k) * (1 - x) + h(1, j, k) * x for k in (0, 1)] for j in (0, 1)]
    b = [a[0][k] * (1 - y) + a[1][k] * y for k in (0, 1)]
    return (b[0] * (1 - z) + b[1] * z) * 2 - 1


def aim(lat, lon):
    a, o = math.radians(lat), math.radians(lon)
    return np.array((-math.sin(o) * math.cos(a), math.cos(o) * math.cos(a), math.sin(a)))


def south(lat, lon):
    a, o = math.radians(lat), math.radians(lon)
    return np.array((-math.sin(o) * math.sin(a), math.cos(o) * math.sin(a), -math.cos(a)))


def geodesic(n):
    """Points and triangles of an icosahedron split n times along every edge."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
    index, pts, tris = {}, [], []

    def get(v):
        v = v.normalized()
        k = tuple(round(x, 4) + 0.0 for x in v)
        if k not in index:
            index[k] = len(pts)
            pts.append(tuple(v))
        return index[k]

    for f in bm.faces:
        a, b, c = (v.co.copy() for v in f.verts)
        row = [[get((a * (n - i - j) + b * i + c * j) / n) for j in range(n - i + 1)] for i in range(n + 1)]
        for i in range(n):
            for j in range(n - i):
                tris.append((row[i][j], row[i + 1][j], row[i][j + 1]))
                if j < n - i - 1:
                    tris.append((row[i + 1][j], row[i + 1][j + 1], row[i][j + 1]))
    bm.free()
    return np.array(pts), tris


def scattered(n, seed):
    v = np.random.default_rng(seed).normal(size=(n, 3))
    v /= np.linalg.norm(v, axis=1)[:, None]
    for _ in range(25):  # push apart, so cells get similar sizes
        d = v[:, None] - v[None]
        l = np.linalg.norm(d, axis=2) + 1e-6
        v += (d / l[..., None] ** 3).sum(1) * 0.5 / n
        v /= np.linalg.norm(v, axis=1)[:, None]
    return v


class Paint:
    """Fields are signed distances in degrees, positive inside. layer() paints where a field is positive."""

    def __init__(self, d):
        self.d, self.n = d, len(d)
        self.lat = np.degrees(np.arcsin(np.clip(d[:, 2], -1, 1)))
        self.lon = np.degrees(np.arctan2(-d[:, 0], d[:, 1]))
        self.h = np.zeros(self.n)
        self.tex = np.zeros(self.n, dtype=int)

    def base(self, color, c2=None, tex="plain", ts=1.6):
        self.col = np.tile(np.array(kit._lin(color)), (self.n, 1))
        self.col2 = np.tile(np.array(kit._lin(c2 or shade(color, 0.62))), (self.n, 1))
        self.ts = np.full(self.n, float(ts))
        self.tex[:] = kit.TEX.index(tex)
        return self

    def layer(self, f, color, c2=None, tex=None, ts=None, up=0.0, soft=0.5, rim=None, rimw=1.6, only=None):
        """rim = colour of a line drawn just outside the edge. up = studs it is raised (baked shading only). only = mask 0..1."""
        k = 1.0 if only is None else only
        if rim:
            self.layer(f + rimw, rim, soft=soft, up=0, only=only)
        a = smooth(f, -soft, soft) * k
        self.col += (np.array(kit._lin(color)) - self.col) * a[:, None]
        self.col2 += (np.array(kit._lin(c2 or shade(color, 0.62))) - self.col2) * a[:, None]
        self.h += up * smooth(f, -soft * 2, soft * 2) * k
        if tex:
            self.tex[a > 0.5] = kit.TEX.index(tex)
        if ts:
            self.ts[a > 0.5] = ts
        return self

    # fields
    def noise(self, scale, seed=0, octaves=3):
        return sum(vnoise(self.d * scale * 2**o + 7.3 * o, seed + o) / 2**o for o in range(octaves)) / 1.5

    def angle(self, lat, lon):
        return np.degrees(np.arccos(np.clip(self.d @ aim(lat, lon), -1, 1)))

    def disc(self, lat, lon, r, wob=0.0, scale=4.0, seed=0):
        return r - self.angle(lat, lon) + (self.noise(scale, seed) * wob if wob else 0)

    def discs(self, spots, wob=0.0, scale=4.0, seed=0):
        n = self.noise(scale, seed) * wob if wob else 0
        return np.max([r - self.angle(a, o) for a, o, r in spots], axis=0) + n

    def flat(self, lat, lon, spin=0):
        """Map around a point: x, y in degrees (y towards south)."""
        z, y = aim(lat, lon), south(lat, lon)
        x = np.cross(y, z)
        u, v, a = self.d @ x, self.d @ y, self.angle(lat, lon)
        l = np.hypot(u, v) + 1e-9
        u, v = u / l * a, v / l * a
        c, s = math.cos(math.radians(spin)), math.sin(math.radians(spin))
        return u * c + v * s, v * c - u * s

    def cells(self, pts):
        """Nearest point's index, and the distance in degrees to the border of its cell."""
        idx, edge = np.empty(self.n, int), np.empty(self.n)
        for s in range(0, self.n, 20000):
            q = np.arccos(np.clip(self.d[s : s + 20000] @ pts.T, -1, 1))
            o = np.argpartition(q, 1, axis=1)[:, :2]
            v = np.take_along_axis(q, o, 1)
            first = v.argmin(1)
            idx[s : s + 20000] = np.take_along_axis(o, first[:, None], 1)[:, 0]
            edge[s : s + 20000] = np.abs(v[:, 0] - v[:, 1]) / 2
        return idx, np.degrees(edge)

    def tufts(self, n, seed, size=1.0):
        """Little three-bladed grass marks, all pointing north."""
        pts = scattered(n, seed)
        q = self.d @ pts.T
        k = q.argmax(1)
        z = pts[k]
        x = np.cross(np.array((0, 0, 1.0)), z)
        x /= np.linalg.norm(x, axis=1)[:, None] + 1e-6
        y = np.cross(z, x)
        u, v = np.degrees((self.d * x).sum(1)) / size, np.degrees((self.d * y).sum(1)) / size
        best = np.full(self.n, 9.0)
        for ex, ey in ((-1.5, 1.6), (0, 2.5), (1.5, 1.6)):
            s = np.clip((u * ex + v * ey) / (ex * ex + ey * ey), 0, 1)
            best = np.minimum(best, np.hypot(u - s * ex, v - s * ey) + 0.3 * s)
        return (0.62 - best) * size

    def grid(self, n):
        """Squares all over the ball (a rounded cube, n x n per side): cell number, chequer 0/1, distance to the border."""
        d = self.d
        ax = np.abs(d).argmax(1)
        r = np.arange(self.n)
        c = d[r, ax]
        u = np.degrees(np.arctan2(d[r, (ax + 1) % 3], np.abs(c)))
        v = np.degrees(np.arctan2(d[r, (ax + 2) % 3], np.abs(c)))
        s = 90 / n
        iu, iv = np.clip(np.floor((u + 45) / s), 0, n - 1).astype(int), np.clip(np.floor((v + 45) / s), 0, n - 1).astype(int)
        e = np.minimum(s / 2 - np.abs(u + 45 - (iu + 0.5) * s), s / 2 - np.abs(v + 45 - (iv + 0.5) * s))
        side = ax * 2 + (c > 0)
        return side * n * n + iu * n + iv, (iu + iv + ax + (c > 0)) % 2, e

    def drips(self, lat, seed=1, depth=14, n=14):
        """A cap over the north whose edge hangs down in drops."""
        o = np.radians(self.lon)
        rng = np.random.default_rng(seed)
        low = np.full(self.n, float(lat))
        for i in range(n):
            c, w, l = 2 * math.pi * (i + rng.uniform(-0.2, 0.2)) / n, rng.uniform(5, 8.5), rng.uniform(0.35, 1) * depth
            x = np.degrees(np.abs((o - c + math.pi) % (2 * math.pi) - math.pi)) * math.cos(math.radians(lat))
            low = np.minimum(low, lat - l * np.sqrt(np.clip(1 - (x / w) ** 2, 0, 1)))
        return self.lat - low


def star_field(x, y, r, k=0.45, n=5, turn=0.0):
    a = (np.degrees(np.arctan2(x, -y)) + turn) % (360 / n)
    a = np.radians(np.minimum(a, 360 / n - a))
    q = np.hypot(x, y)
    px, py = q * np.cos(a), q * np.sin(a)
    bx, by = r * k * math.cos(math.pi / n), r * k * math.sin(math.pi / n)
    ex, ey = bx - r, by
    l = math.hypot(ex, ey)
    return -((px - r) * ey - py * ex) / l


# ------------------------------------------------------------------ the kit bakes our fine sphere instead of a melted blob
_fuse0, _cull0 = kit._fuse, kit._cull


def _fuse(parts, tris, painter, radius):
    g = parts[0].get("globe")
    if not g:
        return _fuse0(parts, tris, painter, radius)
    low = parts[0]["ob"]
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=7 if DRAFT else 8, radius=1)
    me = bpy.data.meshes.new("fine")
    bm.to_mesh(me)
    bm.free()
    n = len(me.vertices)
    d = np.empty(n * 3)
    me.vertices.foreach_get("co", d)
    d = d.reshape(n, 3)
    d /= np.linalg.norm(d, axis=1)[:, None]
    p = Paint(d)
    g.paint(p)
    tones.widen(p, g.m.name)
    co = d * (g.shape(d) + p.h)[:, None] + np.array(C)
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    a = kit._attrs(me, n)
    one = np.ones((n, 1))
    a["Col"].data.foreach_set("color", np.hstack([np.clip(p.col, 0, 1), one]).astype(np.float32).ravel())
    a["Col2"].data.foreach_set("color", np.hstack([np.clip(p.col2, 0, 1), one]).astype(np.float32).ravel())
    a["Ts"].data.foreach_set("value", p.ts.astype(np.float32))
    a["Soft"].data.foreach_set("value", one.astype(np.float32).ravel())
    used = sorted(set(p.tex.tolist()))
    slot = np.zeros(len(kit.TEX), dtype=np.int32)
    for i, t in enumerate(used):
        me.materials.append(painter.material(kit.TEX[t]))
        slot[t] = i
    first = np.empty(len(me.polygons), dtype=np.int32)
    me.polygons.foreach_get("loop_start", first)
    vi = np.empty(len(me.loops), dtype=np.int32)
    me.loops.foreach_get("vertex_index", vi)
    me.polygons.foreach_set("material_index", slot[p.tex[vi[first]]])
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    me.update()
    high = bpy.data.objects.new("fine", me)
    bpy.context.scene.collection.objects.link(high)
    if DRAFT:
        bpy.data.objects.remove(low)
        low = high.copy()
        low.data = me.copy()
        bpy.context.scene.collection.objects.link(low)
    else:
        low.data.materials.clear()
        low.data.materials.append(painter.material(kit.TEX[used[0]]))
    return low, high


kit._fuse = _fuse
kit._cull = lambda ob, trees, height: None if DRAFT and len(ob.data.vertices) > 9000 else _cull0(ob, trees, -1)  # -1: planets have no soles


class Globes(kit.Set):
    def _render(self, name, m, height, radius, draft):
        sc = bpy.context.scene
        w = bpy.data.worlds.new("w")
        sc.world = w
        w.color = (0.03, 0.035, 0.09)
        sc.render.engine = "BLENDER_WORKBENCH"
        sh = sc.display.shading
        sh.light, sh.color_type, sh.background_type = "STUDIO", "VERTEX" if draft else "TEXTURE", "WORLD"
        sh.show_shadows, sh.show_specular_highlight, sh.show_backface_culling = False, False, True
        sc.display.render_aa = "8"
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.exposure = 0.85
        for ob in self.final:
            ob.hide_render = False  # the bake hides the low ball
        if draft:
            for ob in self.final:
                if "Col" in ob.data.color_attributes:
                    ob.data.color_attributes.active_color = ob.data.color_attributes["Col"]
        sc.render.resolution_x = sc.render.resolution_y = 560
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        cam.data.type, cam.data.ortho_scale, cam.data.clip_end = "ORTHO", 84, 1000
        sc.collection.objects.link(cam)
        sc.camera = cam
        paths = []
        for i, (lat, lon) in enumerate(((22, 0), (30, 135), (-20, 240))):
            v = Vector(aim(lat, lon))
            cam.location = C + v * 300
            cam.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
            p = os.path.join(self.dir, f"_{name}_{i}.png")
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            paths.append(p)
        kit._tile(paths, 3, os.path.join(self.dir, name + ("_draft" if draft else "") + ".png"))
        for p in paths:
            os.remove(p)


S = Globes("globes_b")


# ------------------------------------------------------------------ the globe
class Globe:
    def __init__(self, m):
        self.m = m
        m.piece("Body", joint=tuple(C))

    def ball(self, paint, shape=None, n=6):
        self.paint = paint
        self.shape = shape or (lambda d: np.full(len(d), R))
        pts, tris = geodesic(n)
        co = pts * self.shape(pts)[:, None]
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in co]
        for t in tris:
            bm.faces.new([vs[i] for i in t])
        self.m._add(bm, C, (0, 0, 0), "#FFFFFF", soft="planet")
        self.parts[-1]["globe"] = self

    @property
    def parts(self):
        return self.m.pieces["Body"]["parts"]

    @contextlib.contextmanager
    def at(self, lat, lon, s=1.0, spin=0.0, sink=0.0, lean=0.0):
        n = len(self.parts)
        yield self.m
        z, y = Vector(aim(lat, lon)), Vector(south(lat, lon))
        r = float(self.shape(np.array([z]))[0])
        x = y.cross(z)
        rot = Matrix((x, y, z)).transposed().to_4x4()
        s *= BIG
        pts = [v.co.copy() for q in self.parts[n:] for v in q["ob"].data.vertices]
        while True:
            mat = Matrix.Translation(C + z * (r - sink * s)) @ rot @ Matrix.Rotation(math.radians(spin), 4, "Z") @ Matrix.Rotation(math.radians(lean), 4, "X") @ Matrix.Scale(s, 4)
            if max((mat @ v - C).length for v in pts) <= LIMIT + 0.2:
                break
            s *= 0.98
        for q in self.parts[n:]:
            q["ob"].data.transform(mat)
            if q["eye"]:
                q["eye"]["c"] = mat @ Vector(q["eye"]["c"])
                q["eye"]["d"] = (mat.to_3x3() @ Vector(q["eye"]["d"])).normalized()

    @contextlib.contextmanager
    def space(self):
        """Built around the ball's centre (rings, orbits)."""
        n = len(self.parts)
        yield self.m
        for q in self.parts[n:]:
            q["ob"].data.transform(Matrix.Translation(C))

    def done(self):
        far = max((v.co - C).length for q in self.parts for v in q["ob"].data.vertices)
        if far > LIMIT + 0.6:
            print(f"KIT NOTE {self.m.name}: sticks out to {far:.1f}")


# ------------------------------------------------------------------ small shapes (few triangles, all closed)
def can(m, r0, r1, z0, z1, color, x=0, y=0, sides=8, **kw):
    kw.setdefault("smooth", False)
    return m.lathe((x, y, 0), [(r0, z0), (r1, z1)], color, sides=sides, **kw)


def cube(m, x, y, z0, z1, sx, sy, color, rot=(0, 0, 0), **kw):
    return m.box((x, y, (z0 + z1) / 2), (sx, sy, z1 - z0), color, rot=rot, bevel=kw.pop("bevel", 0), **kw)


def beam(m, a, b, r0, r1, color, sides=5, **kw):
    return m.tube([a, b], [r0, r1], color, sides=sides, curve=False, **kw)


def blade(m, root, az, L, W, mz, tz, color, thick=0.6, **kw):
    """Leaf or petal of 8 triangles: bends through height mz at half length to tz at the tip."""
    a = math.radians(az)
    u, v, r = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0)), Vector(root)
    c = r + u * L * 0.5 + Vector((0, 0, mz))
    drop = Vector((0, 0, 0.15 * W))
    bm = bmesh.new()
    A, M, P, Q, T, U = (bm.verts.new(x) for x in (r, c, c + v * W / 2 - drop, c - v * W / 2 - drop, r + u * L + Vector((0, 0, tz)), c - drop - Vector((0, 0, thick))))
    for f in ((A, Q, M), (A, M, P), (M, Q, T), (M, T, P), (A, P, U), (A, U, Q), (U, P, T), (U, T, Q)):
        bm.faces.new(f)
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def petals(m, n, z, L, W, mz, tz, color, start=0, **kw):
    for i in range(n):
        blade(m, (0, 0, z), start + 360 * i / n, L, W, mz, tz, color, **kw)


def bead(m, x, y, z, r, color, sides=6, **kw):
    """Small ball of 24 triangles."""
    return m.lathe((x, y, z), [(0, -r), (0.85 * r, -0.5 * r), (0.85 * r, 0.5 * r), (0, r)], color, sides=sides, **kw)


def eyeball(m, z, r, look, iris):
    d = Vector(look).normalized()
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=5 if r < 2 else 6, radius=r)
    bm.transform(d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    m._add(bm, (0, 0, z), (0, 0, 0), "#FFFFFF", tex="eye", c2=iris, eye={"c": Vector((0, 0, z)), "d": d, "size": 0.6, "slit": False, "pupil": kit._lin(kit.INK)})


def dome(m, r, h, color, x=0, y=0, z=0, sides=9, **kw):
    return m.lathe((x, y, z), [(r, 0), (r * 0.82, h * 0.6), (r * 0.4, h * 0.94), (0, h)], color, sides=sides, **kw)


def cut(m, ring, step):
    """Split the last shape every few rings: a long bend in one piece wastes most of the texture."""
    ob = m.pieces["Body"]["parts"][-1]["ob"]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    es = [e for e in bm.edges if e.verts[0].index // ring == e.verts[1].index // ring and (e.verts[0].index // ring) % step == 0 and len(e.link_faces) == 2]
    bmesh.ops.split_edges(bm, edges=es)
    bm.to_mesh(ob.data)
    bm.free()


def bar_ring(m, r0, r1, thick, color, tilt=(0, 0, 0), n=30, z=0.0, wave=0.0, waves=5, **kw):
    """Flat closed ring around the ball."""
    bm = bmesh.new()
    rows = []
    for i in range(n):
        a = 2 * math.pi * i / n
        w = z + wave * math.sin(a * waves)
        rows.append([bm.verts.new((r * math.cos(a), r * math.sin(a), w + h)) for r, h in ((r0, -thick / 2), (r1, -thick / 2), (r1, thick / 2), (r0, thick / 2))])
    for i in range(n):
        a, b = rows[i], rows[(i + 1) % n]
        for j in range(4):
            bm.faces.new((a[j], b[j], b[(j + 1) % 4], a[(j + 1) % 4]))
    m._add(bm, (0, 0, 0), tilt, color, **kw)
    cut(m, 4, 5 if n % 5 == 0 else 4)


def cloud(g, lat, lon, s=1.0, color="#FFFFFF", c2="#BBD4FF", spin=0):
    with g.at(lat, lon, s, spin) as m:
        m.ball((0, 0, 3.4), (4.2, 3.6, 3.2), color, detail=1, c2=c2)
        m.ball((4.6, 0.6, 2.4), (3.4, 2.9, 2.4), color, detail=1, c2=c2)
        m.ball((-4.6, -0.5, 2.3), (3.6, 3.0, 2.4), color, detail=1, c2=c2)


def palm(m, h=7.5, leaf="#3FC04A", leaf2="#13866A", trunk="#B07A42", n=6, L=6.0):
    m.tube([(0, 0, -1), (0.9, 0, h * 0.5), (0.4, 0, h)], [1.1, 0.8, 0.65], trunk, sides=5, curve=False, tex="wood")
    for i in range(n):
        blade(m, (0.4, 0, h), 360 * i / n + 12, L, 2.7, 1.0, -2.0, leaf, c2=leaf2, tex="leaf", ts=2)


def flower(m, h, color, c2, n=7, L=5.4, W=3.7, mid="#FFC62E", stem="#3E9A3A", lift=1.2, mr=2.2):
    beam(m, (0, 0, -1), (0, 0, h), 0.85, 0.75, stem)
    petals(m, n, h, L, W, lift, lift * 0.7, color, c2=c2)
    dome(m, mr, 1.5, mid, z=h - 0.1, sides=7, c2="#E07A1C", tex="scales", ts=2)
    blade(m, (0, 0, h * 0.25), 40, 4, 2.2, 1.6, 1.2, stem, tex="leaf")
    blade(m, (0, 0, h * 0.25), 215, 4, 2.2, 1.6, 1.2, stem, tex="leaf")


def bush(m, r=2.6, color="#4DB53C", c2="#1F7C46"):
    m.ball((r * 0.9, 0.6, r * 0.4), (r, r, r), color, detail=1, c2=c2, tex="scales", ts=1.2)


def gem(m, x, y, r, h, color, c2, lx=0, ly=0, sides=5):
    m.crystal((x, y, -1), r, h + 1, color, rot=(lx, ly, 0), sides=sides, c2=c2)


def crate(m, x, y, s, color="#C58A4A", turn=0, z=-0.6, trim="#8A5426"):
    cube(m, x, y, z, z + s, s, s, color, rot=(0, 0, turn), tex="wood", ts=2)
    cube(m, x, y, z + s * 0.38, z + s * 0.62, s * 1.08, s * 1.08, trim, rot=(0, 0, turn))


def barrel(m, x, y, r, h, color="#A86A38", band="#4A5470"):
    m.lathe((x, y, -0.6), [(r * 0.8, 0), (r, h * 0.33), (r, h * 0.67), (r * 0.8, h)], color, sides=8, smooth=False, tex="wood", ts=2)
    can(m, r * 1.07, r * 1.07, h * 0.4 - 0.6, h * 0.6 - 0.6, band, x, y)


def anchor(m, h=9, color="#5C7CB8"):
    cube(m, 0, 0, -1, h * 0.8, 1.2, 1.2, color, tex="metal")
    cube(m, 0, 0, h * 0.62, h * 0.74, 4.6, 1.1, "#C98A4A", tex="wood")
    m.torus((0, 0, h * 0.88), 1.2, 0.42, color, rot=(90, 0, 0), sides=8, ring=4, tex="metal")
    m.tube([(-4, 0, h * 0.42), (-2.6, 0, h * 0.12), (0, 0, 0), (2.6, 0, h * 0.12), (4, 0, h * 0.42)], [0.15, 1.0, 1.1, 1.0, 0.15], color, sides=5, curve=False, tex="metal")


def star_plate(r, k=0.45, n=5):
    return [((r if i % 2 == 0 else r * k) * math.sin(math.pi / n * i), (r if i % 2 == 0 else r * k) * math.cos(math.pi / n * i)) for i in range(n * 2)]


def mushroom(m, h, r, cap, c2, stem="#F4E6D8", spots=1.9, sides=9):
    m.lathe((0, 0, 0), [(r * 0.42, -1), (r * 0.26, h * 0.5), (r * 0.34, h * 0.75)], stem, sides=6, c2="#C9A8D8", tex="skin")
    z = h * 0.55
    m.lathe((0, 0, z), [(r * 0.3, 0.5), (r * 0.97, 0), (r, h * 0.1), (r * 0.8, h * 0.31), (r * 0.42, h * 0.43), (0, h * 0.46)], cap, sides=sides, c2=c2, tex="spots", ts=spots)


def pumpkin(m, r, color="#FF8A2A", c2="#C8361E"):
    n = 10
    bm = bmesh.new()
    rows = []
    for rr, z in ((0.45, -0.1), (1.0, 0.35), (0.95, 0.85), (0.4, 1.2)):
        rows.append([bm.verts.new((r * rr * (1 if i % 2 else 0.84) * math.cos(2 * math.pi * i / n), r * rr * (1 if i % 2 else 0.84) * math.sin(2 * math.pi * i / n), r * z)) for i in range(n)])
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    m._add(bm, (0, 0, -0.4), (0, 0, 0), color, c2=c2, tex="stripes", ts=0.7)
    beam(m, (0, 0, r), (0.8, 0, r * 1.6), 0.75, 0.5, "#5FA83A")


def flame(m, x, y, z, s):
    m.lathe((x, y, z), [(0.6 * s, 0), (1.1 * s, 0.9 * s), (0.5 * s, 2.0 * s), (0, 3.2 * s)], "#FF9A1E", sides=5, smooth=False, tex="glow", c2="#FF3A1E")
    m.lathe((x + 0.7 * s, y, z), [(0.4 * s, 0), (0.6 * s, 0.6 * s), (0, 2 * s)], "#FFE14A", sides=4, smooth=False, tex="glow")


def gear(m, r, thick, color, teeth=8, hole="#FF5A2A", loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    out = []
    for i in range(teeth):
        for k, f in ((-0.32, 0.8), (-0.2, 1), (0.2, 1), (0.32, 0.8)):
            a = 2 * math.pi * (i + k) / teeth
            out.append((r * f * math.sin(a), r * f * math.cos(a)))
    m.plate(loc, out, thick, color, rot=rot, tex="metal", **kw)
    m.cyl(loc, r * 0.36, thick * 1.35, hole, rot=(rot[0] + 90, rot[1], rot[2]), sides=8, bevel=0, tex="glow", smooth=False)


# ================================================================== the planets
