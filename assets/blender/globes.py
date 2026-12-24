"""Little toy planets, one per world (Worlds.luau): Globe<World.id>.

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


S = Globes("globes")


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
@S.model(tris=2200, res=1024)
def GlobeGardens(m):
    g = Globe(m)

    def paint(p):
        p.base("#4FAE3E", "#2B8A48", "skin", 1.6)
        p.layer(p.noise(2.6, 3) * 30 - 3, "#7BD04A", "#46A83E", soft=1.2)
        p.layer(p.tufts(170, 2), "#2F8C40", soft=0.25)
        p.layer(p.tufts(120, 9), "#A6E85C", soft=0.25)
        p.layer(p.discs([(8, 22, 15), (-2, 36, 9), (20, 170, 14), (-40, -110, 15), (-62, 60, 13)], 5), "#3FB4F0", "#2478D8", "plain", up=-0.7, rim="#F2DFA0", rimw=2.4)
        x, y = p.flat(0, -60, 25)
        p.layer(3.2 - np.abs(x + 9 * np.sin(np.radians(y * 3.2))), "#E0B070", "#B87A44", "stone", 3, rim="#3C8A34", rimw=1, only=smooth(70 - np.abs(y), 0, 4))
        i, e = p.cells(scattered(150, 4))
        dots = p.disc(0, 0, -200)
        for k, c in enumerate(("#FFFFFF", "#FF8AC8", "#FFE04A")):
            pts = scattered(150, 4)[k * 14 : k * 14 + 14]
            dots = 2.2 - np.degrees(np.arccos(np.clip(p.d @ pts.T, -1, 1))).min(1)
            p.layer(dots, c, soft=0.4)

    g.ball(paint)
    with g.at(86, 0) as m:
        flower(m, 6.4, "#FFC62E", "#FF8A1E", n=10, L=8.2, W=4.0, mid="#8A4A22", mr=3.4, lift=1.4)
    for lat, lon, h, c, c2 in ((26, -48, 6.6, "#FFFFFF", "#C8D4FF"), (12, 100, 7, "#FF7AC0", "#C83AA8"), (30, 165, 6.6, "#6AB8FF", "#3A6AF0"), (-32, 40, 6.6, "#FFFFFF", "#C8D4FF"), (-22, -140, 7, "#FF7AC0", "#C83AA8"), (-80, 0, 7, "#FFFFFF", "#C8D4FF")):
        with g.at(lat, lon) as m:
            flower(m, h, c, c2, n=6)
    for lat, lon in ((-8, -88), (-28, 165)):  # flower pots
        with g.at(lat, lon) as m:
            m.lathe((0, 0, 0), [(2.4, -1), (3.4, 4), (4, 4), (4, 5.4), (0.5, 5)], "#D9784A", sides=8, smooth=False, c2="#A84A30")
            m.ball((0, 0, 6), 3.3, "#58BF42", detail=1, c2="#1F7C46", tex="scales", ts=1.2)
    with g.at(-6, 58, spin=-30) as m:  # picket fence
        for x in (-4.8, -1.6, 1.6, 4.8):
            m.plate((x, 0, 0), [(-1.1, -1.4), (1.1, -1.4), (1.1, 4), (0, 5.4), (-1.1, 4)], 0.8, "#6FB7F2", tex="wood")
        cube(m, 0, -0.6, 1.4, 2.4, 11.5, 0.7, "#D9ECFF")
    for lat, lon, r in ((42, 60, 3), (-12, -28, 2.8), (50, -120, 3.2), (-48, 110, 3.2)):
        with g.at(lat, lon) as m:
            can(m, 1.0, 0.8, -1, 4, "#A8703E", sides=5, tex="wood")
            m.ball((0, 0, 4.8), (3.6, 3.6, 3.4), "#58BF42", detail=1, c2="#1F7C46", tex="scales", ts=1.2)
            bush(m, 2.0)
    cloud(g, 38, 20, 0.62, spin=20)
    cloud(g, 10, -165, 0.75, spin=-20)
    g.done()


@S.model(tris=2200, res=1024)
def GlobeSands(m):
    g = Globe(m)

    def paint(p):
        p.base("#E0A04C", "#C07A34", "plain", 2)
        w = np.sin(np.radians(p.lat * 9 + 40 * p.noise(1.8, 2) + 30 * np.sin(np.radians(p.lon * 2))))
        p.layer(w * 5 - 1, "#F2BC66", "#D08A3E", soft=2.5, up=0.4)
        p.layer(p.discs([(-4, 24, 13), (0, 40, 8), (-30, -150, 13)], 4), "#22C2C8", "#1478B8", up=-0.6, rim="#5DB84A", rimw=3)
        for la, lo in ((22, -70), (-38, 80), (30, 150)):  # paved squares with a sun
            x, y = p.flat(la, lo, 20)
            q = np.maximum(np.abs(x), np.abs(y))
            p.layer(13 - q, "#F6DDA0", "#D8A85C", "brick", 2.2, up=0.4, rim="#A8662E", rimw=1)
            p.layer(1.0 - np.abs(q - 11), "#1FA79C", soft=0.4)
            p.layer(star_field(x, y, 8, 0.6, 8), "#2A56C8", soft=0.4)

    g.ball(paint)
    with g.at(84, 0, sink=2.6) as m:
        for r, z, c in ((13, 0, "#E8B868"), (9.7, 2.9, "#F2C878"), (6.4, 5.8, "#FFD98C")):
            m.lathe((0, 0, z), [(r, -1.4), (r * 0.8, 2.9)], c, rot=(0, 0, 45), sides=4, smooth=False, c2="#B87838", tex="brick", ts=2)
        m.lathe((0, 0, 8.5), [(4.4, 0), (4.4, 0.5), (0, 4)], "#FFC02E", rot=(0, 0, 45), sides=4, smooth=False, c2="#E0862A", tex="metal")
        m.plate((0, 8.2, 0), [(-2, -0.6), (2, -0.6), (1.6, 3.2), (-1.6, 3.2)], 2.4, "#1FA79C")
        m.plate((0, 8.5, 0), [(-1.2, -0.6), (1.2, -0.6), (0.9, 2.4), (-0.9, 2.4)], 2.4, "#5A3018")
    for lat, lon, s in ((-14, -12, 1), (40, 172, 1), (-34, -150, 1), (14, 96, 0.9), (-40, 52, 0.9)):  # cacti
        with g.at(lat, lon, s, spin=lon) as m:
            m.tube([(0, 0, -1), (0, 0, 6.4), (0, 0, 7.6)], [1.5, 1.5, 0.7], "#3FB45A", sides=7, curve=False, c2="#1E7C5C", tex="shell", ts=1.5)
            for q, z in ((1, 2.4), (-1, 3.4)):
                m.tube([(q, 0, z), (q * 3, 0, z + 0.3), (q * 3.1, 0, z + 2.8)], [0.9, 1, 0.7], "#3FB45A", sides=5, curve=False, c2="#1E7C5C")
            m.cone((0, 0, 8), 1, 1.4, "#FF5AA0", sides=5)
    for lat, lon in ((14, 58), (-36, 20), (28, -150)):
        with g.at(lat, lon, spin=lon) as m:
            palm(m)
    for lat, lon in ((16, -98), (-8, 122)):  # obelisks
        with g.at(lat, lon) as m:
            cube(m, 0, 0, -1, 1.2, 5, 5, "#D8A050", tex="brick")
            m.lathe((0, 0, 1), [(2.4, 0), (1.7, 5.6), (0, 7.8)], "#F2C878", rot=(0, 0, 45), sides=4, smooth=False, c2="#C08A40", tex="stone", ts=2)
            cube(m, 0, 0, 3, 4.4, 3.6, 3.6, "#1FA79C")
    for lat, lon, s in ((2, -48, 0.55), (-50, -60, 0.7), (-14, 172, 0.7)):
        with g.at(lat, lon, spin=20) as m:
            m.lathe((0, 0, 0), [(9 * s, -1.2), (0, 9.5 * s)], "#EDBE6C", sides=4, smooth=False, c2="#B87838", tex="brick", ts=2)
    for lat, lon in ((36, 28), (-28, 130), (-74, 30)):  # pots
        with g.at(lat, lon) as m:
            m.lathe((0, 0, 0), [(1.4, -1), (3, 2), (2.4, 4.4), (1.2, 5.4), (2, 6.4)], "#2F6AD8", sides=8, c2="#1C3C98")
            m.lathe((0, 0, 0), [(3.05, 1.7), (3.15, 2.3), (2.9, 3)], "#FFD04A", sides=8)
            m.lathe((4, 1, 0), [(1, -1), (2.2, 1.4), (0.9, 3.4), (1.5, 4)], "#E0683A", sides=7)
    for lat, lon in ((-20, -108), (48, 100)):  # broken columns
        with g.at(lat, lon) as m:
            can(m, 2.6, 2.6, -1, 1, "#D8A050")
            can(m, 1.9, 1.8, 1, 6, "#F6DDA0", c2="#C89850", tex="stone")
            can(m, 2.7, 2.7, 6, 7.4, "#1FA79C")
    g.done()


@S.model(tris=2200, res=1024)
def GlobeShroom(m):
    g = Globe(m)
    craters = [(6, 10, 13), (-24, -34, 10), (24, -70, 9), (-10, 95, 12), (30, 150, 11), (-30, 175, 13), (-55, 60, 12), (-60, -100, 13), (42, 60, 7), (-8, -125, 9)]

    def paint(p):
        p.base("#7A4EC0", "#4A2A98", "skin", 2)
        p.layer(p.noise(2.4, 5) * 30 - 5, "#9A66DC", "#6A3CB8", soft=2)
        c = p.discs(craters, 1.5)
        p.layer(c + 2, "#B88CF0", "#8A58D0", up=0.9, soft=0.8)
        p.layer(c, "#3FE0D0", "#1E8CC8", "goo", 2.4, up=-1.8, soft=0.8)
        pts = scattered(90, 8)
        dots = 1.5 - np.degrees(np.arccos(np.clip(p.d @ pts.T, -1, 1))).min(1)
        p.layer(dots, "#FFB0F4", soft=0.5, only=(c < -3).astype(float))

    g.ball(paint)
    M, T, Y, W = ("#F04AC8", "#FFE8FA"), ("#28C8E8", "#E8FFFF"), ("#FFB03A", "#FFF6D0"), ("#F2E4FF", "#C04AE8")
    for lat, lon, h, r, (c, c2) in (
        (88, 0, 10, 13, M), (22, 48, 9, 7.5, T), (14, -44, 8.6, 6.4, Y), (4, 90, 9, 8, M), (10, -100, 9, 8, W), (26, 128, 8.6, 6.6, Y), (12, 175, 9, 8, T), (-34, 14, 8.6, 6.4, W),
        (-34, -72, 9, 7.6, T), (-30, 120, 9, 7.2, W), (-34, -140, 9, 7.4, M), (-84, 0, 9, 8.6, Y),
    ):
        with g.at(lat, lon, sink=1.4 if lat > 80 else 0.2) as m:
            mushroom(m, h, r, c, c2)
    for lat, lon, s in ((34, 18, 1), (-6, 44, 1), (40, -150, 1), (-14, -160, 1), (-10, -72, 0.9)):  # baby mushrooms
        with g.at(lat, lon, s) as m:
            for x, y, h, r in ((0, 0, 4.4, 2.6), (2.8, 1.4, 3, 1.9)):
                can(m, 0.8, 0.7, -1, h * 0.7, "#F4E6D8", x, y, 5)
                m.lathe((x, y, h * 0.55), [(r, 0), (r * 0.7, h * 0.35), (0, h * 0.5)], "#A8F05A", sides=6, c2="#38C878", tex="glow")
    g.done()


@S.model(tris=2200, res=1024)
def GlobeDocks(m):
    g = Globe(m)

    def paint(p):
        p.base("#3E9CCB", "#2470A8", "plain", 2)
        p.layer(np.sin(np.radians(p.lat * 12 + 50 * p.noise(2, 3))) * 4 - 2.8, "#66BCE0", soft=0.8)
        i, e = p.cells(scattered(46, 3))
        floe = np.isin(i, np.arange(0, 46, 2))
        p.layer(np.where(floe, e - 1.6, -e - 1.6) + p.noise(6, 4) * 1.2, "#D4F0FA", "#8CC8E8", "crystal", 1.5, up=0.7, rim="#1F6498", rimw=1.4)
        p.layer(p.drips(52, 4, 14, 13), "#FFFFFF", "#C4DCF8", "plain", up=0.9, rim="#7CC0E8", rimw=1.4)
        p.layer(-58 - p.lat + p.noise(4, 6) * 7, "#FFFFFF", "#C4DCF8", "plain", up=0.9, rim="#7CC0E8", rimw=1.4)

    g.ball(paint)
    with g.at(88, 0, sink=1.4) as m:  # lighthouse
        m.lathe((0, 0, 0), [(7, -1), (5.4, 1.6), (3.4, 2.2)], "#CFEAF8", sides=8, smooth=False, c2="#8CC8E8", tex="crystal")
        for i, (r0, r1) in enumerate(((3.2, 2.9), (2.9, 2.6), (2.6, 2.3))):
            can(m, r0, r1, 2 + i * 1.7, 3.7 + i * 1.7, "#E83A3A" if i % 2 == 0 else "#FFFFFF")
        can(m, 3.1, 3.1, 7.1, 7.6, "#FFFFFF")
        can(m, 1.6, 1.6, 7.6, 9.3, "#FFE76A", tex="glow", sides=6)
        can(m, 2.4, 0, 9.3, 11, "#E83A3A")
    for lat, lon, s in ((24, 60, 1), (-14, -88, 1.05), (20, 172, 1.1), (-40, 120, 1), (-30, -20, 0.8), (-82, 90, 1)):  # icebergs
        with g.at(lat, lon, s, spin=lon) as m:
            m.lathe((0, 0, 0), [(4.8, -1), (4, 2.5), (1.6, 6), (0, 8)], "#9ADCF6", sides=6, smooth=False, c2="#4AA0E0", tex="crystal")
            m.lathe((3.4, 1.6, 0), [(3, -1), (2.2, 2), (0, 4.6)], "#E8F8FF", sides=5, smooth=False, c2="#9AD0F0", tex="crystal")
    for lat, lon, sp in ((4, 26, 25), (-6, -150, 100)):  # piers
        with g.at(lat, lon, spin=sp) as m:
            for x in (-3.9, -1.3, 1.3, 3.9):
                cube(m, x, 0, 1.6, 2.6, 2.3, 9, "#C08048", tex="wood", ts=2)
            for x, y in ((-4, -4), (4, -4), (-4, 4), (4, 4)):
                can(m, 0.8, 0.8, -1.6, 4, "#8A5230", x, y, 6, tex="wood")
            crate(m, -1.6, -1.6, 3.4, "#E84A3E", 10, 2.4, "#FFFFFF")
            barrel(m, 2, 2, 1.5, 3.2, "#2F62B8", "#FFD04A") if lon > 0 else None
    for lat, lon, sp in ((14, -36, 30), (-32, 60, -20)):  # boats
        with g.at(lat, lon, spin=sp, sink=0.2) as m:
            m.lathe((0, 0, 0), [(1.8, -1), (3.4, 2.2), (2.9, 2.2), (1.8, 1)], "#E8463A", sides=8, smooth=False, tex="wood")
            m.pieces["Body"]["parts"][-1]["ob"].data.transform(Matrix.Diagonal((1.0, 1.7, 1, 1)))
            beam(m, (0, 0, 0), (0, 0, 8), 0.45, 0.4, "#8A5230")
            m.plate((0, 0, 0), [(0.3, 2.8), (4.4, 2.8), (0.3, 7.8)], 0.6, "#FFF4DC", rot=(0, 0, 90), tex="cloth")
    for lat, lon in ((30, 118), (0, 84), (-34, -120)):  # buoys
        with g.at(lat, lon, lean=8) as m:
            m.lathe((0, 0, 0), [(2, -1.2), (3, 0.6), (2.4, 2)], "#E83A3A", sides=8, smooth=False)
            can(m, 1.6, 0.8, 2, 5.6, "#FFD04A", sides=6)
            m.ball((0, 0, 6.2), 1.1, "#FF5A3A", detail=1, tex="glow")
    with g.at(34, -110) as m:
        anchor(m, 8.4)
    cloud(g, 30, -165 + 100, 0.62)
    cloud(g, -8, 142, 0.62)
    g.done()


@S.model(tris=2200, res=1024)
def GlobeCandy(m):
    g = Globe(m)

    def paint(p):
        p.base("#F27AB4", "#D84A96", "plain", 2)
        tw = np.radians(p.lon * 5 + p.lat * 4)
        p.layer(np.sin(tw) * 9 - 1, "#FFA6CE", "#F070B0", soft=1)
        for la, lo, r in ((0, -34, 15), (-18, 78, 15), (14, 160, 15), (-34, -130, 15)):  # peppermint swirls
            x, y = p.flat(la, lo)
            q, a = np.hypot(x, y), np.degrees(np.arctan2(y, x))
            p.layer(r - q, "#FFFFFF", "#F8C8E0", up=0.6, rim="#2CC8B4", rimw=2)
            p.layer(np.sin(np.radians(a * 6 + q * 9)) * 4, "#F0386A", "#C81E60", soft=0.6, only=smooth(r - 1 - q, -0.4, 0.4))
        p.layer(p.drips(50, 2, 20, 12), "#FFF6EA", "#F2CFE0", up=1.0, rim="#D04A90", rimw=1.2)
        sp = scattered(230, 2)
        near = np.degrees(np.arccos(np.clip(p.d @ sp.T, -1, 1)))
        k = near.argmin(1)
        for j, c in enumerate(("#2CD0BC", "#FFD23A", "#F0386A", "#8A6AF0")):
            p.layer(np.where(k % 4 == j, 1.25 - near.min(1), -9), c, soft=0.35, only=(p.lat > 46).astype(float))

    g.ball(paint)
    with g.at(88, 0, sink=1) as m:  # cupcake
        m.lathe((0, 0, 0), [(5, -1), (6.4, 3.4)], "#2CC8B4", sides=10, smooth=False, tex="stripes")
        m.lathe((0, 0, 3.4), [(7, 0), (6.6, 1.6), (4.8, 1.9), (4.4, 3.4), (2.6, 3.6), (0, 5.6)], "#FF86C0", sides=10, c2="#E04A9A")
        m.ball((0, 0, 8.6), 1.6, "#F0243E", detail=1)
    for lat, lon, c, c2 in ((20, 40, "#FFD23A", "#FF7A3A"), (8, -96, "#2CD0BC", "#FFFFFF"), (-34, 150, "#F0386A", "#FFFFFF"), (28, 118, "#8A6AF0", "#FFFFFF"), (-44, 22, "#FFD23A", "#FF7A3A")):  # lollipops
        with g.at(lat, lon, spin=lon) as m:
            beam(m, (0, 0, -1), (0, 0, 4), 0.6, 0.6, "#FFFFFF")
            m.cyl((0, 0, 5.2), 3.6, 1.8, c, rot=(90, 0, 0), sides=10, c2=c2, tex="stripes", bevel=0.5, ts=1.6)
    for lat, lon, sp in ((-8, 26, 0), (18, -150, 60), (-24, -84, 200), (-14, 112, 90)):  # canes
        with g.at(lat, lon, spin=sp) as m:
            m.tube([(0, 0, -1), (0, 0, 5.6), (1, 0, 7.6), (3, 0, 7.8), (4, 0, 6)], 1.25, "#FFFFFF", sides=6, curve=False, c2="#F0263E", tex="stripes", ts=2.6)
    for lat, lon, c in ((-32, -26, "#6ADB4A"), (30, -58, "#FFB02E"), (2, 62, "#8A6AF0"), (-6, -170, "#2CD0BC"), (-62, 90, "#FFB02E"), (-60, -100, "#F0386A"), (36, 178, "#6ADB4A")):  # gumdrops
        with g.at(lat, lon) as m:
            m.lathe((0, 0, 0), [(3.4, -1), (3.2, 1.6), (2.2, 4), (0, 5)], c, sides=8, tex="skin", c2=shade(c, 1.6))
    with g.at(-86, 0) as m:  # donut
        m.torus((0, 0, 1.6), 5, 2.4, "#E8A858", sides=12, ring=6)
        m.torus((0, 0, 2.2), 5, 2.4, "#FF7AB8", sides=12, ring=6, tex="spots", c2="#FFF6EA", ts=3)
    g.done()


def tower(m, x, y, w, h, body, glow, top, bands=3, d=None):
    d = d or w
    cube(m, x, y, -1.4, h, w, d, body, c2="#2A1A78", tex="metal")
    for i in range(bands):
        z = h * (i + 0.7) / (bands + 0.6)
        cube(m, x, y, z, z + 0.75, w + 0.3, d + 0.3, glow, tex="glow")
    cube(m, x, y, h - 0.1, h + 0.7, w + 0.7, d + 0.7, top)


@S.model(tris=2200, res=1024)
def GlobeNeon(m):
    g = Globe(m)

    def paint(p):
        p.base("#3E3490", "#261C68", "metal", 2)
        i, k, e = p.grid(5)
        rnd = np.random.default_rng(5).random(200)
        p.layer(np.where(rnd[i] < 0.3, e - 2.4, -9), "#5A48C8", "#3A2A98", up=0.5, soft=0.4)
        p.layer(np.where(rnd[i] > 0.8, e - 2.4, -9), "#7A3AC8", "#4A2098", up=0.5, soft=0.4)
        p.layer(1.1 - e, "#1E1650", soft=0.4)
        p.layer(0.42 - e, "#2AE4FF", "#2AE4FF", "glow", soft=0.25)
        # lit windows
        i2, k2, e2 = p.grid(25)
        r2 = np.random.default_rng(6).random(4000)
        for lo, hi, c in ((0.0, 0.1, "#FFC83A"), (0.1, 0.17, "#FF4FD8"), (0.17, 0.22, "#2AE4FF")):
            p.layer(np.where((r2[i2] >= lo) & (r2[i2] < hi), e2 - 0.75, -9), c, c, "glow", soft=0.2, only=(e > 3).astype(float))

    g.ball(paint)
    P, V, B = "#6A4AE0", "#8A3AD8", "#4454D8"
    CY, MG, YL = "#2AE4FF", "#FF4FD8", "#FFD03A"
    with g.at(88, 0, sink=0.6) as m:
        tower(m, 0, 0, 6, 8.2, P, CY, MG, 4)
        tower(m, -6, 1, 4.6, 5, V, YL, CY, 2)
        tower(m, 5.8, -1, 4.6, 6, B, MG, YL, 2)
        beam(m, (0, 0, 8), (0, 0, 10), 0.6, 0.3, YL, sides=4)
    for lat, lon, sp, a in ((20, 46, 10, (V, YL, CY)), (16, -52, 30, (B, MG, CY)), (4, 92, 0, (P, CY, YL)), (0, -94, 45, (V, CY, MG)), (24, 140, 20, (B, YL, MG)), (18, -140, 0, (P, MG, CY)), (-34, 24, 15, (P, CY, MG)), (-36, -60, 40, (V, YL, CY)), (-34, 105, 5, (B, MG, YL)), (-30, 180, 25, (V, CY, YL)), (-84, 0, 0, (P, MG, CY))):
        with g.at(lat, lon, spin=sp) as m:
            tower(m, -1.6, 0, 4.6, 7.8, *a, bands=3)
            tower(m, 3, 0.6, 3.8, 5, a[0], a[2], a[1], bands=2)
    with g.at(8, -14, spin=0, lean=-34) as m:  # star sign
        cube(m, 0, 0, -3, 4, 1.4, 1.4, "#5A48C8")
        m.plate((0, 0, 4), [(-5.4, -3), (5.4, -3), (5.4, 3), (-5.4, 3)], 1.2, MG, tex="glow")
        m.plate((0, 0.25, 4), [(-4.8, -2.4), (4.8, -2.4), (4.8, 2.4), (-4.8, 2.4)], 1.2, "#2A1C78")
        m.plate((0, 0.5, 4), star_plate(2.3), 1.2, YL, tex="glow")
    for lat, lon in ((-6, 38), (-12, 142), (-14, -122)):
        with g.at(lat, lon) as m:
            palm(m, 6.6, "#2AE4D8", "#2A7AE8", "#FF4FD8", 5, 5)
    g.done()


@S.model(tris=2200, res=1024)
def GlobeHoney(m):
    g = Globe(m)
    comb, _ = geodesic(4)

    def paint(p):
        p.base("#FFC23E", "#E8901E", "plain", 2)
        i, e = p.cells(comb)
        r = np.random.default_rng(4).random(len(comb))[i]
        p.layer(e - 1.5, "#C87414", "#9A4A10", up=-1.4, soft=0.5)
        p.layer(np.where(r < 0.42, e - 2.0, -9), "#FF9E14", "#F07A08", "goo", 2.4, up=1.1, soft=0.4)
        p.layer(np.where(r > 0.78, e - 1.7, -9), "#FFE9A8", "#F2C45C", up=1.7, soft=0.5)
        p.layer(p.drips(46, 6, 30, 11), "#FFAC14", "#F27E0A", "goo", 1.8, up=1.0, rim="#B85C0C", rimw=1.2, soft=0.7)

    g.ball(paint)
    with g.at(88, 0, sink=1.2) as m:  # skep hive
        r = [6.4, 6.9, 6.2, 5.0, 3.3]
        prof = []
        for i, a in enumerate(r):
            prof += [(a - 0.6, i * 1.9 - 0.2), (a, i * 1.9 + 0.9)]
        m.lathe((0, 0, 0), prof + [(0, 10)], "#F2C050", sides=11, c2="#C8842A", tex="cloth", ts=1.2)
        m.cyl((0, 6.2, 3), 1.9, 2, "#5A2E12", rot=(80, 0, 0), sides=8, bevel=0, smooth=False)
    for lat, lon, sp in ((18, 52, 0), (-10, -88, 20), (22, 170, 50), (-38, 100, 0), (-40, -30, 30), (26, -46, 10)):  # wax columns
        with g.at(lat, lon, spin=sp) as m:
            for x, y, h, c in ((0, 0, 7.4, "#FFD566"), (3.9, 2.2, 5, "#FFB52E"), (-0.1, 4.5, 3.4, "#FFE9A8")):
                can(m, 2.5, 2.4, -1.4, h, c, x, y, 6, c2="#E08A1C", rot=(0, 0, 30))
                can(m, 1.6, 1.6, h, h + 0.35, "#D87A10", x, y, 6)
    for lat, lon in ((0, 16), (10, 112), (-6, 146), (-82, 0)):  # jars
        with g.at(lat, lon) as m:
            m.lathe((0, 0, 0), [(3.2, -1), (3.4, 4), (2.4, 5)], "#FFA41C", sides=9, c2="#F07A08", tex="goo", ts=2)
            can(m, 3.5, 3.5, 1.2, 3, "#FFF4D8", sides=9)
            can(m, 2.8, 2.8, 5, 6.6, "#E8483A", sides=9)
    for lat, lon, sp in ((20, -112, 60), (-20, 50, -30)):  # honey dippers
        with g.at(lat, lon, spin=sp, lean=14) as m:
            beam(m, (0, 0, -1), (0, 0, 5), 0.7, 0.7, "#B8743A", tex="wood")
            m.lathe((0, 0, 4), [(1, 0), (2.3, 0.9), (1.5, 1.4), (2.6, 2.1), (1.6, 2.7), (2.1, 3.5), (0, 4.4)], "#D8924A", sides=8, tex="wood")
    for lat, lon, c, c2 in ((-16, -46, "#FFFFFF", "#D0D8FF"), (-20, -140, "#FFFFFF", "#D0D8FF")):
        with g.at(lat, lon) as m:
            flower(m, 5, c, c2, 6, 4, 2.7)
    g.done()


def grave(m, w=4.4, h=6, color="#B4A4DC"):
    cube(m, 0, 0, -1, 0.8, w + 2, 3.4, "#7A68B0", tex="stone")
    m.plate((0, 0, 0), [(-w / 2, 0.5), (w / 2, 0.5), (w / 2, h * 0.66), (w * 0.3, h * 0.92), (0, h), (-w * 0.3, h * 0.92), (-w / 2, h * 0.66)], 1.6, color, c2="#7A68B0", tex="stone", ts=2)
    cube(m, 0, 0, h * 0.36, h * 0.8, 0.7, 2.0, "#4A3A80")
    cube(m, 0, 0, h * 0.56, h * 0.67, 2.2, 2.0, "#4A3A80")


def dead_tree(m, bark="#9A84D0", c2="#5A4498", h=8):
    m.tube([(0, 0, -1), (0.8, 0, h * 0.35), (-0.3, 0, h * 0.65), (1.4, 0, h)], [1.7, 1.1, 0.8, 0.1], bark, sides=6, curve=False, c2=c2, tex="wood")
    beam(m, (0.4, 0, h * 0.42), (4.6, 0.8, h * 0.8), 0.8, 0.1, bark, c2=c2, tex="wood")
    beam(m, (0, 0, h * 0.55), (-4.2, -0.8, h * 0.9), 0.8, 0.1, bark, c2=c2, tex="wood")
    beam(m, (2.6, 0.4, h * 0.6), (3.2, 2.6, h * 0.95), 0.5, 0.1, bark, sides=4, c2=c2)


@S.model(tris=2200, res=1024)
def GlobeHollow(m):
    g = Globe(m)

    def paint(p):
        p.base("#6350AE", "#41307E", "plain", 2)
        p.layer(p.noise(2.4, 9) * 30 - 6, "#8570CC", "#5846A0", "stone", 2.4, up=0.5, rim="#33245E", rimw=1.2, soft=0.7)
        p.layer(p.noise(3.2, 17) * 30 - 12, "#8ACB3E", "#4A9A48", "skin", 1.6, up=0.4, soft=0.7, rim="#33245E", rimw=1)
        for la, lo, r in ((2, 14, 15), (-20, 150, 15), (10, -120, 13)):  # crescent moons
            a = p.disc(la, lo, r)
            b = p.disc(la + r * 0.3, lo + r * 0.45, r * 0.8)
            p.layer(a, "#A794E0", "#7A68B8", "stone", 2.5, up=0.4, rim="#33245E", rimw=1.4)
            p.layer(np.minimum(a - 2, -b), "#FFC83A", "#F09020", soft=0.4)

    g.ball(paint)
    with g.at(88, 0, sink=1) as m:  # crooked house
        m.box((0, 0, 2.4), (8, 7, 6.6), "#A08CD8", bevel=0, taper=1.18, c2="#6A54A8", tex="wood")
        m.lathe((0, 0, 5.4), [(8.4, 0), (5, 2.6), (0, 5.6)], "#3A7AA8", rot=(0, 0, 45), sides=4, smooth=False, c2="#244A80", tex="scales", ts=1.6)
        m.plate((0, 3.7, 0), [(-1.4, 0.4), (1.4, 0.4), (1.4, 3), (0, 4.2), (-1.4, 3)], 1, "#A6F03A", tex="glow")
        for x in (-4.3, 4.3):
            cube(m, x, 0, 2.2, 4.4, 1.0, 2.4, "#FFC83A", tex="glow")
        cube(m, 4, -1.5, 6, 9.6, 1.8, 1.8, "#7A68B0", tex="stone")
    for lat, lon in ((18, 58), (4, -92), (22, 168), (-40, -20), (-34, 100)):
        with g.at(lat, lon, spin=lon) as m:
            dead_tree(m)
    for lat, lon, sp in ((22, -46, 10), (-4, 92, -20), (-24, 34, 12), (-10, -150, 0), (30, 115, 20), (-80, 0, 0)):
        with g.at(lat, lon, spin=sp, lean=5) as m:
            grave(m)
    for lat, lon, r, c, c2 in ((-12, -22, 3.8, "#FF8A2A", "#D0401E"), (36, 22, 3, "#FFE8C8", "#E0A870"), (-32, -72, 4.2, "#FF8A2A", "#D0401E"), (2, 126, 4, "#FF8A2A", "#D0401E"), (-38, 170, 4, "#FFE8C8", "#E0A870"), (38, -130, 3.6, "#FF8A2A", "#D0401E")):
        with g.at(lat, lon) as m:
            pumpkin(m, r, c, c2)
    cloud(g, 10, -64, 0.55, "#C8A8FF", "#7A58D8")
    cloud(g, -14, 62, 0.6, "#C8A8FF", "#7A58D8")
    g.done()


@S.model(tris=2200, res=1024)
def GlobeLagoon(m):
    g = Globe(m)
    isles = [(70, 0, 27), (4, -30, 15), (10, 62, 17), (16, 150, 19), (-30, 20, 12), (-20, -100, 18), (-44, 100, 17), (-72, -60, 18), (24, -140, 12), (-24, 170, 11)]

    def paint(p):
        p.base("#1FB4C8", "#1484B8", "plain", 2)
        f = p.discs(isles, 5, 3.4, 5)
        p.layer(np.sin(np.radians(p.lat * 14 + 90 * p.noise(1.8, 3))) * 4 - 3.3, "#4AD4DC", soft=0.7)
        p.layer(f + 9, "#3FDCCB", "#28BCC0", soft=2.5)
        p.layer(f + 3.2 + p.noise(9, 4) * 1.4, "#FFFFFF", soft=0.5)
        p.layer(f + 1.5, "#C8925A", soft=0.5)
        p.layer(f, "#FFDF98", "#EDB868", "plain", 3, up=0.9, soft=0.6)
        p.layer(f - 6 + p.noise(5, 8) * 4, "#6CCB4A", "#2FA05A", "skin", 1.6, up=0.3, soft=0.7)

    g.ball(paint)
    with g.at(86, 0, sink=1) as m:  # tiki hut
        for x, y in ((-3.4, -3.4), (3.4, -3.4), (-3.4, 3.4), (3.4, 3.4)):
            can(m, 0.8, 0.8, -1.2, 5, "#B07A42", x, y, 5, tex="wood")
        cube(m, 0, 0, 0.6, 2.4, 6.4, 6.4, "#D89A56", tex="wood")
        m.lathe((0, 0, 4.2), [(7.6, 0), (4.2, 2.4), (4.6, 2.4), (0, 5.8)], "#F2C458", sides=8, smooth=False, c2="#B8782C", tex="fur", ts=2)
    for lat, lon, h in ((66, 62, 6.8), (64, -70, 6.8), (12, 66, 7.4), (18, 148, 7.4), (-18, -98, 7.4), (-46, 104, 7.2), (-72, -50, 7)):
        with g.at(lat, lon, spin=lon) as m:
            palm(m, h, n=6)
    for lat, lon, c, c2, sp in ((4, -22, "#FF5A6A", "#FFF4DC", 10), (10, 160, "#FFC83A", "#FF6A3A", 40), (-26, -106, "#8A6AF0", "#FFF4DC", -20)):  # surfboards
        with g.at(lat, lon, spin=sp, lean=-8) as m:
            m.plate((0, 0, 0), [(-1.2, -1.5), (1.2, -1.5), (2, 2), (1.8, 5.4), (0, 8.4), (-1.8, 5.4), (-2, 2)], 0.9, c, tex="stripes", c2=c2, ts=1.4)
    for lat, lon in ((8, -38), (-28, 164)):  # umbrella
        with g.at(lat, lon, lean=12) as m:
            beam(m, (0, 0, -1), (0, 0, 6), 0.5, 0.5, "#FFFFFF")
            m.lathe((0, 0, 4.4), [(5, 0), (3.6, 1.8), (0, 3)], "#FF5A5A", sides=8, smooth=False, c2="#FFFFFF", tex="stripes", ts=2.2)
    with g.at(-30, 20) as m:  # beach ball
        m.ball((0, 0, 3), 3.8, "#FFFFFF", detail=2, c2="#FF7A2E", tex="stripes", ts=1.5)
    for lat, lon in ((4, 52), (26, -142)):  # tiki heads
        with g.at(lat, lon) as m:
            m.box((0, 0, 3), (4.6, 4, 8), "#B8743A", bevel=0, taper=1.15, c2="#7A4420", tex="wood")
            cube(m, 0, 2.2, 4, 5.2, 4, 0.8, "#2CD0BC")
            cube(m, 0, 2, 1, 2.4, 3, 1, "#FFF4DC")
            petals(m, 5, 7, 3.4, 1.8, 1.4, 1.6, "#5CC84A", tex="leaf")
    for lat, lon, c in ((-14, 40, "#FF7A4A"), (34, 10, "#FF5A8A"), (-40, -10, "#FF7A4A")):  # starfish
        with g.at(lat, lon) as m:
            petals(m, 5, 0.6, 4, 2.4, 0.7, -0.4, c, start=lon, c2="#FFD23A", thick=1)
    cloud(g, 30, -98, 0.7)
    cloud(g, -8, 112, 0.7)
    g.done()


@S.model(tris=2200, res=1024)
def GlobeDiner(m):
    """The planet is a burger."""
    g = Globe(m)

    def shape(d):
        lat = np.degrees(np.arcsin(np.clip(d[:, 2], -1, 1)))
        lon = np.arctan2(-d[:, 0], d[:, 1])
        r = np.full(len(d), R)
        r += 2.2 * np.exp(-(((lat - 1) / 5.5) ** 2)) * (1 + 0.7 * np.sin(lon * 9))  # lettuce frill
        r += 1.6 * np.exp(-(((lat + 16) / 6) ** 2))  # patty
        r -= 1.6 * np.exp(-(((lat - 11) / 3.5) ** 2)) + 1.4 * np.exp(-(((lat + 27) / 3.5) ** 2))
        return r

    def paint(p):
        o = np.radians(p.lon)
        n = p.noise(5, 3)
        p.base("#F0A048", "#C86A28", "plain", 1.6)  # bun
        p.layer(p.lat - 44, "#E08A34", "#B85A20", soft=16)
        p.layer(12 - p.lat + n, "#F04A38", "#C02A2E", "plain", soft=0.5)  # tomato
        p.layer(8 - p.lat + 3 * np.sin(o * 9 + 1) + n, "#7ED04A", "#3C9A3C", "skin", 1.2, soft=0.5, rim="#C8F080", rimw=1)
        p.layer(-6 - p.lat + 2 * np.sin(o * 9), "#7A4228", "#4C2418", "skin", 1.2, soft=0.5)  # patty
        saw = np.abs(((p.lon / 45) % 1) - 0.5) * 2
        p.layer(np.minimum(-3 - p.lat + 2 * np.sin(o * 9), p.lat + 8 + saw * 13), "#FFC42E", "#F09A1E", "plain", 1.6, soft=0.5, up=0.8, rim="#5A2C18", rimw=0.8)
        p.layer(-25 - p.lat + n, "#FFF0C8", "#E8C080", "plain", 1.6, soft=0.5)
        p.layer(-29 - p.lat + n, "#F0A048", "#C86A28", soft=0.8)
        i, k, e = p.grid(12)  # chequered paper under the bun
        edge = -56 - p.lat + np.abs(((p.lon / 20) % 1) - 0.5) * 8
        p.layer(edge, "#FFF4DC", "#E8D0A8", "cloth", 2, up=0.8, rim="#A85A24", rimw=1)
        p.layer(np.where(k == 1, e, -e), "#22A89C", "#147A78", soft=0.3, only=smooth(edge, 0.3, 1))
        q = scattered(260, 3)
        q = q[q[:, 2] > 0.42]
        t = np.cross(q, (0.3, 0.2, 0.9))
        t /= np.linalg.norm(t, axis=1)[:, None]
        c = p.d @ q.T
        along = p.d @ t.T
        dist = np.sqrt(np.maximum(0, 2 - 2 * c) + 0 * along - 0.72 * along**2)
        p.layer(1.5 - np.degrees(np.where(c > 0.5, dist, 9)).min(1), "#FFF2CC", "#E8C88C", up=0.6, soft=0.35)

    g.ball(paint, shape)
    with g.at(88, 0) as m:  # olive on a stick with a flag
        beam(m, (0, 0, -1), (0, 0, 8.4), 0.6, 0.5, "#E8C080", tex="wood")
        m.ball((0, 0, 1.8), (2.8, 2.8, 2.4), "#8CBF3A", detail=1, c2="#4E8A2E")
        m.plate((0, 0, 0), [(0.3, 4.4), (6.6, 5.2), (4.8, 6.4), (6.6, 7.6), (0.3, 8.2)], 0.7, "#E8362E", tex="cloth")
    for lat, lon, sp in ((26, 48, 0), (30, -130, 30), (-46, -30, 10)):  # fries
        with g.at(lat, lon, spin=sp) as m:
            m.box((0, 0, 1.4), (5.4, 3.6, 5), "#E8362E", bevel=0, taper=1.25)
            cube(m, 0, 2.05, 0.6, 2.8, 2.4, 0.6, "#FFD03A", rot=(-8, 0, 0))
            for i, (x, y, h) in enumerate(((-2.2, 0.5, 6.6), (-0.8, -0.6, 7.8), (0.7, 0.6, 7), (2.2, -0.3, 7.9), (0.2, -1.2, 6.2))):
                cube(m, x, y, 2.4, h, 1.15, 1.15, "#FFD658", rot=(0, (i - 2) * 4, 0), c2="#F0A030")
    for lat, lon, c in ((24, -52, "#E8362E"), (-40, 90, "#FFC62E"), (32, 150, "#FFC62E"), (-46, -150, "#E8362E")):  # sauce bottles
        with g.at(lat, lon) as m:
            m.lathe((0, 0, 0), [(2.6, -1), (2.7, 4), (1.4, 5.6), (1.3, 6.2), (0.35, 8.6)], c, sides=8, smooth=False)
            can(m, 2.8, 2.8, 1, 3, "#FFF4DC")
    for lat, lon, sp in ((30, 104, 0), (-44, 32, 0), (28, -10, 0)):  # soda cups
        with g.at(lat, lon) as m:
            m.lathe((0, 0, 0), [(2.3, -1), (3, 5)], "#FFF4DC", sides=9, smooth=False, c2="#E8362E", tex="stripes", ts=2.4)
            can(m, 3.3, 3.3, 5, 5.8, "#22A89C", sides=9)
            beam(m, (0.6, 0, 5), (1.4, 0, 8.6), 0.5, 0.5, "#E8362E")
    for lat, lon, sp in ((22, -94, 0), (-44, 150, 60), (-48, -92, 30)):  # donuts standing on edge
        with g.at(lat, lon, spin=sp) as m:
            m.torus((0, 0, 3), 3, 1.7, "#E8A858", rot=(90, 0, 0), sides=10, ring=5)
            m.torus((0, 0.35, 3), 3, 1.65, "#FF7AB8", rot=(90, 0, 0), sides=10, ring=5, c2="#FFF6EA", tex="spots", ts=4)
    with g.at(-88, 0) as m:  # hot dog
        m.ball((0, 0, 1.2), (7, 3.4, 2.6), "#F0B060", detail=1)
        m.ball((0, 0, 3.4), (7.6, 1.6, 1.7), "#D84A34", detail=1)
    g.done()


def rib(m, x, h, w, color="#FBEFCB"):
    for s in (-1, 1):
        m.tube([(x, s * 0.6, -1), (x, s * w, h * 0.45), (x, s * w * 0.8, h * 0.85), (x, s * w * 0.25, h)], [1.0, 1.0, 0.8, 0.12], color, sides=5, curve=False, c2="#D8B47C", tex="bone")


def bone(m, a, b, r, color="#FBEFCB"):
    beam(m, a, b, r, r, color, sides=6, c2="#D8B47C", tex="bone")
    d = (Vector(b) - Vector(a)).normalized()
    o = d.orthogonal().normalized() * r * 1.1
    for p in (a, b):
        for s in (-1, 1):
            m.ball(Vector(p) + o * s, r * 1.5, color, detail=1, c2="#D8B47C", tex="bone")


@S.model(tris=2300, res=1024)
def GlobeBone(m):
    g = Globe(m)

    def paint(p):
        p.base("#B8583A", "#8A3A30", "plain", 1.6)
        t = p.lat + 7 * p.noise(1.6, 3)
        for k, c in ((0, "#D87A48"), (1, "#E8A064"), (2, "#9A4234")):
            p.layer(np.sin(np.radians(t * 10 + k * 120)) * 6 - 3.6, c, soft=0.8, up=0.35)
        crack = np.abs(p.noise(1.5, 12, 2)) * 60
        p.layer(4.2 - crack, "#7A2E30", "#4E1C28", "stone", 2, up=-1.2, rim="#F0B878", rimw=1.4)
        p.layer(1.2 - crack, "#34B8AC", "#1E7C98", soft=0.6)
        p.layer(p.discs([(4, 6, 13), (-32, 95, 13), (20, 165, 13), (-28, -110, 12)], 6, 4, 8), "#F2C88A", "#D09A5C", soft=0.8, up=0.4)

    g.ball(paint)
    with g.at(84, 0, sink=0.6) as m:  # friendly dinosaur skull
        m.box((0, -1.6, 3.6), (9.4, 8.4, 8), "#FFF2D0", bevel=1.6, taper=0.86, c2="#DDB880", tex="bone")
        m.box((0, 5.6, 2.2), (7, 8.6, 5), "#FFF2D0", bevel=1.2, taper=0.8, c2="#DDB880", tex="bone")
        for s in (-1, 1):
            m.ball((s * 3.4, 1.4, 5.8), (1.9, 1.5, 1.9), "#4A2438", detail=1)
            m.ball((s * 1.4, 9.2, 4.2), (0.7, 0.9, 0.7), "#4A2438", detail=1)
            m.lathe((s * 3.6, -4.4, 6), [(1.4, 0), (0, 4.6)], "#FF9A4A", rot=(30, s * 24, 0), sides=5, smooth=False)
        for x in (-2.6, -0.9, 0.9, 2.6):
            m.cone((x, 9.0, 0.2), 0.8, 2.4, "#FFFFFF", rot=(180, 0, 0), sides=4)
    for i in range(5):  # rib cage over the front
        with g.at(6 + i * 0.5, -46 + i * 11.5, spin=0) as m:
            rib(m, 0, 8.2 - abs(i - 1.6), 5.4 - abs(i - 2) * 0.5)
    for i in range(6):  # its spine
        with g.at(6, -58 + i * 14) as m:
            cube(m, 0, 0, -0.8, 1.6, 4.4, 2.6, "#FBEFCB", tex="bone", c2="#D8B47C")
    for i in range(3):
        with g.at(18, 150 + i * 16) as m:
            rib(m, 0, 8 - i, 5 - i * 0.6)
    for lat, lon, s in ((16, 92, 1.0), (-10, -92, 1.1), (26, -130, 1), (-38, 44, 0.9), (-36, 150, 1), (-80, -60, 1.1)):  # table rocks
        with g.at(lat, lon, s, spin=lon) as m:
            m.lathe((0, 0, 0), [(4.8, -1), (3.6, 2.6), (4.2, 3), (3.4, 6), (3.9, 6.3), (3.5, 7.6)], "#C8643E", sides=7, smooth=False, c2="#8A3A30", tex="stone", ts=1.6)
            can(m, 3.55, 3.4, 7.4, 7.9, "#F0A868", sides=7)
    with g.at(-26, -40, spin=30) as m:
        bone(m, (-4, 0, 0.4), (3.6, 0, 6.6), 0.95)
    with g.at(-10, 118, spin=80) as m:
        bone(m, (-4, 0, 0.4), (3.6, 0, 6.6), 0.95)
    for lat, lon in ((38, 48), (-12, 66), (4, -152), (-44, -100)):  # aloe
        with g.at(lat, lon) as m:
            petals(m, 6, -0.4, 4.4, 2, 3.4, 5.4, "#2FC0A0", c2="#17808C", tex="leaf")
    g.done()


@S.model(tris=2300, res=1024)
def GlobeGlacier(m):
    g = Globe(m)

    def paint(p):
        p.base("#4A9CE4", "#2A62C8", "crystal", 1.5)
        i, e = p.cells(scattered(70, 7))
        r = np.random.default_rng(3).random(70)[i]
        p.layer(np.where(r < 0.35, e, -9), "#7CC8F8", "#3A84E0", soft=0.3)
        p.layer(np.where(r > 0.72, e, -9), "#3478D8", "#3A48C0", soft=0.3)
        p.layer(0.8 - e, "#C8F2FF", soft=0.4, up=-0.5)
        p.layer(p.noise(2.0, 21) * 30 - 9, "#FFFFFF", "#C8DCFC", "plain", up=0.9, soft=0.7, rim="#8CC8F4", rimw=1.4)
        p.layer(p.lat - 58 + p.noise(4, 5) * 9, "#FFFFFF", "#C8DCFC", "plain", up=0.9, soft=0.7, rim="#8CC8F4", rimw=1.4)

    g.ball(paint)
    A, B, V, G = ("#5CD0FF", "#2A6AF0"), ("#C0F0FF", "#5AA8F0"), ("#B08AFF", "#6A3AE0"), ("#6AF0D0", "#1EA0C8")
    with g.at(87, 0, sink=0.8) as m:
        gem(m, 0, 0, 3.8, 10, *A, sides=6)
        gem(m, 4.4, 1, 2.6, 7.6, *V, ly=18)
        gem(m, -4.2, 1.4, 2.6, 7, *B, ly=-20)
        gem(m, 0.4, 4.6, 2.2, 5.4, *G, lx=-24)
        gem(m, 0, -4.4, 2.4, 6.6, *B, lx=20)
    k = 0
    for lat, lon, s in ((24, 44, 1), (18, -50, 1.05), (-4, 86, 1.1), (4, -94, 1.1), (24, 128, 1), (20, -148, 1.05), (-30, 10, 1), (-34, -52, 1.05), (-34, 62, 0.95), (-12, 170, 1.1), (-40, 125, 1.05), (-42, -120, 1.1), (-86, 0, 1.1)):
        c = (A, V, B, G)
        with g.at(lat, lon, s, spin=lon * 3) as m:
            gem(m, 0, 0, 2.5, 7.4, *c[k % 4])
            gem(m, 2.8, 0.6, 1.8, 5.2, *c[(k + 1) % 4], ly=24)
            gem(m, -2.2, 1.4, 1.7, 4.4, *c[(k + 2) % 4], ly=-26)
        k += 1
    with g.space() as m:  # aurora
        bar_ring(m, 35.8, 36.4, 5.0, "#4AF0B0", tilt=(24, 14, 0), n=30, wave=2.0, waves=5, c2="#2AB8F0", tex="glow")
        bar_ring(m, 36.0, 36.6, 2.4, "#A070FF", tilt=(24, 14, 0), n=30, z=3.4, wave=2.0, waves=5, tex="glow")
    g.done()


@S.model(tris=2300, res=1024)
def GlobeMolten(m):
    g = Globe(m)

    def paint(p):
        p.base("#5E4454", "#3A2838", "stone", 2.2)
        i, e = p.cells(scattered(60, 11))
        e = e + p.noise(7, 3) * 0.9
        r = np.random.default_rng(3).random(60)[i]
        p.layer(np.where(r < 0.35, e, -9), "#74545C", "#4A3040", soft=0.3)
        wide = 1.0 + 1.6 * smooth(p.noise(1.8, 6), -0.1, 0.5)
        p.layer(wide + 1.4 - e, "#2E1C2A", up=-0.6, soft=0.5)
        p.layer(wide - e, "#FF7A1E", "#FF4A14", "glow", soft=0.4, up=-0.6)
        p.layer(wide * 0.45 - e, "#FFD84A", soft=0.4)
        p.layer(p.discs([(-6, 24, 12), (-30, -90, 13), (14, 150, 13)], 4), "#FF8A1E", "#FFD84A", "lava", 1.6, up=-0.8, rim="#2E1C2A", rimw=2)

    g.ball(paint)
    with g.at(88, 0, sink=1) as m:  # the keep
        cube(m, 0, 0, -1, 5, 9, 9, "#8A90AC", c2="#565A80", tex="brick", ts=2)
        cube(m, 0, 0, 5, 6.2, 10, 10, "#6A7098", tex="stone")
        for x in (-4.8, 4.8):
            for y in (-4.8, 4.8):
                can(m, 2.2, 2.1, -1.6, 7, "#9AA0BC", x, y, 7, c2="#5A6088", tex="stone")
                can(m, 2.8, 0, 6.9, 9.6, "#E8362E", x, y, 7)
        cube(m, 0, 0, 5, 8.6, 4.6, 4.6, "#9AA0BC", tex="brick")
        m.lathe((0, 0, 8.6), [(4, 0), (0, 2.4)], "#FFC02E", rot=(0, 0, 45), sides=4, smooth=False)
        m.plate((0, 4.6, 0), [(-1.8, 0), (1.8, 0), (1.8, 2.6), (0, 4), (-1.8, 2.6)], 0.8, "#FF8A1E", tex="glow")
    for lat, lon, s in ((16, 56, 1), (2, -92, 1.15), (-30, 160, 1.1), (-40, 60, 1)):  # volcanoes
        with g.at(lat, lon, s) as m:
            m.lathe((0, 0, 0), [(6.6, -1.4), (4, 3), (2.4, 7), (1.5, 6)], "#6A4A56", sides=8, smooth=False, c2="#FF6A1E", tex="lava", ts=1.5)
            can(m, 1.95, 1.95, 5.8, 6.5, "#FFC83A", tex="glow", sides=6)
            for a in (40, 170, 290):
                m.box((math.cos(math.radians(a)) * 3.3, math.sin(math.radians(a)) * 3.3, 4), (4.8, 1.4, 1.0), "#FF7A1E", rot=(0, 60, a), bevel=0, tex="glow")
    for lat, lon in ((22, -42), (24, 112), (20, -150), (-34, -30), (-20, 108), (-46, -140), (-84, 0)):  # basalt
        with g.at(lat, lon, spin=lon) as m:
            for x, y, h, c in ((0, 0, 7.4, "#7C82A4"), (3.6, 1, 5, "#646A90"), (-1.4, 3.6, 3.6, "#8E94B4"), (-3, -1.4, 5.6, "#6C7298")):
                can(m, 2.2, 2.0, -1.2, h, c, x, y, 6, c2="#44486C", tex="stone")
    for lat, lon in ((-2, -44), (0, 84), (32, 176), (-26, 22), (-8, -128)):  # braziers
        with g.at(lat, lon) as m:
            m.lathe((0, 0, 0), [(1.6, -1), (1, 2.4), (2.9, 4), (3, 4.8), (1, 4.2)], "#FFC02E", sides=7, smooth=False, c2="#C87A1E", tex="metal")
            flame(m, 0, 0, 4, 1.25)
    g.done()


@S.model(tris=2300, res=1024)
def GlobeCocoa(m):
    """A round chocolate bar, half out of its gold foil."""
    g = Globe(m)

    def torn(lon):
        return -20 + 7 * np.abs(((lon / 24) % 1) - 0.5) * 2 + 5 * np.sin(np.radians(lon * 2 + 40))

    def shape(d):
        lat = np.degrees(np.arcsin(np.clip(d[:, 2], -1, 1)))
        lon = np.degrees(np.arctan2(-d[:, 0], d[:, 1]))
        return R + 1.1 * smooth(torn(lon) - lat, -1, 5)

    def paint(p):
        i, k, e = p.grid(5)
        r = np.random.default_rng(8).random(200)[i]
        p.base("#5E2E1A", "#3E1A12", "plain", 1.6)
        p.layer(e - 0.9, "#8A4A28", "#62301C", up=0.8, soft=0.5)
        p.layer(e - 3.4, "#9C5830", "#74391F", up=0.6, soft=0.5)
        p.layer(np.where(r < 0.16, e - 0.9, -9), "#FBE8C8", "#E8C08C", soft=0.5)
        p.layer(np.where((r > 0.16) & (r < 0.28), e - 0.9, -9), "#D08A4A", "#A8602C", soft=0.5)
        p.layer(p.drips(50, 3, 30, 10), "#FFA832", "#E87A18", "goo", 1.6, up=1.0, rim="#4A2012", rimw=1.2, soft=0.7)  # caramel
        f = torn(p.lon) - p.lat
        p.layer(f, "#22B0A8", "#14708C", "plain", 2, soft=0.5, rim="#3A1810", rimw=1.6)
        a = np.sin(np.radians(p.lon * 14 + p.lat * 3 + 60 * p.noise(3, 4)))
        p.layer(a * 5 - 1.5, "#4AD8C8", soft=2.5, only=smooth(f, 0, 1))
        p.layer(np.minimum(f, 5 - f), "#FFE08A", "#F0A83A", "metal", 2, soft=0.5, only=smooth(f, 0, 1))
        p.layer(3 - np.abs(p.lat + 52), "#FFD04A", soft=0.5)

    g.ball(paint, shape)
    with g.at(88, 0, sink=0.8) as m:  # mug of cocoa
        m.lathe((0, 0, 0), [(5, -1.2), (5.8, 7), (5, 7), (4.8, 6)], "#E8483A", sides=11, smooth=False, c2="#B02A34")
        can(m, 5.9, 6.0, 3, 4.6, "#FFF4DC", sides=11)
        can(m, 5.1, 5.1, 5.6, 6.3, "#8A4A28", sides=11)
        m.torus((6.4, 0, 3.4), 2.4, 0.8, "#E8483A", rot=(90, 0, 0), sides=8, ring=5)
        for x, y in ((-1.8, 0.8), (1.6, 1.4), (0.2, -1.8)):
            cube(m, x, y, 5.6, 8.4, 2.6, 2.6, "#FFFFFF", rot=(10, 12, x * 20), bevel=0.4, c2="#F8D0D8")
    for lat, lon, sp in ((22, 50, 0), (24, -118, 40), (4, 150, 20), (-44, -40, 0)):  # wafers
        with g.at(lat, lon, spin=sp, lean=10) as m:
            for z, c in ((-1.1, "#F0BE6C"), (0, "#7A3E22"), (1.1, "#F0BE6C")):
                m.box((0, z, 3), (5, 1.1, 9.4), c, bevel=0, c2="#C08038", tex="scales" if z else "plain", ts=1.4)
    for lat, lon, c, d in ((12, 14, "#7A3E22", "#FBE8C8"), (30, -36, "#FBE8C8", "#8A4A28"), (0, 86, "#8A4A28", "#FFA832"), (4, -88, "#7A3E22", "#FBE8C8"), (28, 104, "#FBE8C8", "#FF7AB0"), (30, 170, "#7A3E22", "#FFA832"), (0, -150, "#FBE8C8", "#8A4A28")):  # pralines
        with g.at(lat, lon, spin=lon) as m:
            m.lathe((0, 0, 0), [(3.8, -1), (3.9, 1.4), (2.8, 4.2), (0, 5)], c, sides=9, c2=shade(c, 0.7))
            m.tube([(-3, -1, 3.2), (-1, 1.2, 4.9), (1, -1.2, 4.9), (3, 1, 3.2)], 0.6, d, sides=4, curve=False)
    for lat, lon, sp in ((2, -46, 30), (16, 128, -30), (-42, 60, 0), (-46, 150, 60)):  # cocoa pods
        with g.at(lat, lon, spin=sp) as m:
            m.lathe((0, 0, 2.2), [(0, -5.6), (2, -3.4), (3, 0), (2, 3.4), (0, 5.6)], "#FF8A2E", rot=(0, 72, 0), sides=7, smooth=False, c2="#D84A28")
            blade(m, (-3.4, 0, 3.6), 150, 4.4, 2.6, 2, 1.8, "#58B83E", tex="leaf")
    for lat, lon in ((-46, 8), (-40, 110), (-40, -90), (-44, -140)):  # foil sweets
        with g.at(lat, lon, spin=lon) as m:
            m.ball((0, 0, 2.6), 3, "#FFD04A", detail=1, c2="#E8902A", tex="metal")
            for s in (0, 180):
                m.lathe((0, 0, 2.6), [(0.6, 2.4), (2.4, 5.4), (0.5, 4.8)], "#FF5A6A", rot=(0, 90 + s, 0), sides=6, smooth=False)
    with g.at(-90, 0) as m:  # twisted end of the foil
        m.lathe((0, 0, 0), [(6, -1.6), (1.8, 2), (6, 7.2), (1, 5)], "#FFD04A", sides=9, smooth=False, c2="#E8902A", tex="metal")
    g.done()


def pixels(m, rows, s, color, thick=1.6, z=0.0):
    """Rows of a pixel picture, longest runs as single boxes."""
    for j, row in enumerate(reversed(rows)):
        i = 0
        while i < len(row):
            if row[i] == "#":
                k = i
                while k < len(row) and row[k] == "#":
                    k += 1
                cube(m, ((i + k) / 2 - len(row) / 2) * s, 0, z + j * s, z + (j + 1) * s, (k - i) * s, thick, color, tex="glow")
                i = k
            i += 1


@S.model(tris=2300, res=1024)
def GlobeArcade(m):
    g = Globe(m)

    def paint(p):
        p.base("#33388C", "#22205E", "plain", 1.6)
        i, k, e = p.grid(8)
        p.layer(np.where(k == 1, e, -e), "#3E48A8", soft=0.3)
        i, k, e = p.grid(16)
        blot = p.noise(1.9, 14, 2)
        cell = np.zeros(16 * 16 * 6)
        cnt = np.zeros_like(cell)
        np.add.at(cell, i, blot)
        np.add.at(cnt, i, 1)
        v = (cell / np.maximum(cnt, 1))[i]  # whole pixels only
        p.layer(np.where(v > 0.2, 1, -1), "#22C8F0", "#1E88D8", soft=0.3, up=0.6)
        p.layer(np.where(v > 0.36, 1, -1), "#B8F8FF", "#6AD8F8", soft=0.3, up=0.3)
        p.layer(np.where(v < -0.26, 1, -1), "#FF4F9A", "#C82A98", soft=0.3, up=0.6)
        p.layer(np.where(v < -0.42, 1, -1), "#FFD03A", "#FF9A2A", soft=0.3, up=0.3)
        p.layer(0.28 - e, "#22205E", soft=0.2)

    g.ball(paint)
    with g.at(88, 0, sink=1.2) as m:  # joystick
        m.box((0, 0, 0.8), (15, 11, 4.4), "#4454D8", bevel=0.9, taper=0.88, c2="#2A2C98")
        can(m, 2.6, 1.8, 3, 4, "#1E1C50")
        beam(m, (0, 0, 3), (0, 0, 7.6), 0.9, 0.9, "#D8DCF8", tex="metal", sides=6)
        m.lathe((0, 0, 8.4), [(0, -2.5), (1.6, -1.9), (2.5, 0), (1.8, 1.7), (0, 2.5)], "#FF3A4A", sides=11)
        for x, y, c in ((5, 2.4, "#FFD03A"), (5, -1.2, "#4AE86A"), (-5, 2.4, "#FF4F9A"), (-5, -1.2, "#22C8F0")):
            can(m, 1.2, 1.1, 2.8, 3.9, c, x, y, 7)
    for lat, lon, c in ((14, 26, "#FF3A4A"), (12, -34, "#FFD03A"), (8, 88, "#4AE86A"), (20, -160, "#FF4F9A"), (-36, -20, "#4AE86A"), (-80, 90, "#FFD03A")):  # bumpers
        with g.at(lat, lon) as m:
            can(m, 3.2, 2.6, -1.2, 3, "#FFFFFF", sides=8, c2="#A8B0E8")
            m.lathe((0, 0, 3), [(4.4, 0), (4.5, 1), (3.2, 2.2), (0, 2.6)], c, sides=9, c2=shade(c, 0.6))
            can(m, 1.8, 1.6, 5, 5.9, "#FFFFFF", sides=8, tex="glow")
    for lat, lon, sp, c in ((4, -92, 0, "#8A4AE8"), (24, 126, 20, "#E83A5A"), (-38, 40, 0, "#8A4AE8"), (-34, -130, 0, "#E83A5A")):  # cabinets
        with g.at(lat, lon, spin=sp) as m:
            for q in ([(-3, -1.4), (3, -1.4), (3, 2.8), (1.4, 3.4), (0.6, 6), (2, 6.6), (2, 8.2), (-3, 8.2)],):
                m.plate((0, 0, 0), q, 5, c, rot=(0, 0, 90))
            m.box((0, 1.05, 4.7), (4, 0.6, 2.6), "#6AF0FF", rot=(17, 0, 0), bevel=0, tex="glow")
            cube(m, 0, 1.7, 6.7, 8, 4.4, 1, "#FFD03A", tex="glow")
            cube(m, 0, 2.3, 2.6, 3.5, 4.2, 1.6, "#22C8F0")
    for lat, lon, sp in ((26, 62, 0), (-10, 60, 60), (24, -80, 30), (-10, 158, 0), (-34, 84, 30)):  # tokens
        with g.at(lat, lon, spin=sp) as m:
            m.cyl((0, 0, 3.2), 3.8, 1.4, "#FFC02E", rot=(90, 0, 0), sides=10, bevel=0, smooth=False, tex="metal", c2="#D87A1E")
            m.plate((0, 0, 3.2), star_plate(2.4), 2, "#FFF0A0")
    with g.at(-14, 4, lean=-20) as m:
        pixels(m, (".##.##.", "#######", "#######", ".#####.", "..###..", "...#..."), 1.15, "#FF3A6A", 1.8, z=-0.4)
    with g.at(-2, -128, spin=0) as m:
        pixels(m, (".##.##.", "#######", "#######", ".#####.", "..###..", "...#..."), 1.2, "#FF3A6A", 1.8, z=-0.4)
    with g.space() as m:  # pinball rail
        bar_ring(m, 36.0, 37.6, 1.6, "#D8DCF8", tilt=(62, 20, 0), n=28, tex="metal", c2="#8A90D0", smooth=False)
    g.done()


def coral(m, color, c2, h=8):
    m.tube([(0, 0, -1), (0.3, 0, h * 0.45), (-0.4, 0, h)], [1.5, 1.1, 0.8], color, sides=6, curve=False, c2=c2, tex="skin")
    for a, z, l in ((20, 0.25, 3.6), (150, 0.35, 3.4), (265, 0.3, 3.2)):
        u = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        b = Vector((0, 0, h * z))
        m.tube([b, b + u * l + Vector((0, 0, 1)), b + u * l * 1.15 + Vector((0, 0, h * 0.42))], [0.95, 0.9, 0.7], color, sides=5, curve=False, c2=c2, tex="skin")


def kelp(m, color="#3FBF6A", c2="#157A6A", h=8):
    for x, y, k, s in ((0, 0, 1, 1), (2, 0.8, 0.75, -1), (-1.8, 0.6, 0.62, 1)):
        m.tube([(x, y, -1), (x + s, y, h * k * 0.35), (x - s * 0.8, y, h * k * 0.7), (x + s * 0.5, y, h * k)], [0.9, 1.0, 0.85, 0.1], color, sides=4, curve=False, c2=c2, tex="leaf")


@S.model(tris=2300, res=1024)
def GlobeReef(m):
    g = Globe(m)

    def paint(p):
        p.base("#1E86A8", "#145C8C", "plain", 1.8)
        x = np.sin(np.radians(p.lat * 11 + 110 * p.noise(1.5, 4, 2)))
        p.layer(x * 6 - 2.4, "#28A0BC", "#1874A0", soft=0.8, up=0.3)
        i, e = p.cells(scattered(120, 5))
        c = p.noise(1.8, 10) * 30
        p.layer(c - 6, "#48C8B8", "#1E8C98", "stone", 2.4, up=0.8, soft=0.7, rim="#0F4A74", rimw=1.4)
        p.layer(p.noise(1.9, 31) * 30 - 10, "#F0D49A", "#D0A468", "plain", up=0.5, soft=0.7, rim="#0F4A74", rimw=1.2)
        q = 2.2 - np.degrees(np.arccos(np.clip(p.d @ scattered(60, 9).T, -1, 1))).min(1)
        p.layer(q, "#8AF0F0", soft=0.4)
        for la, lo, c in ((30, 20, "#FF7AA8"), (-22, 20, "#FFB03A"), (-30, 95, "#B070F0"), (30, 135, "#FF7A4A"), (-20, -70, "#FF7AA8"), (0, -120, "#B070F0"), (-10, 170, "#FFB03A")):  # brain coral
            f = p.disc(la, lo, 8.5, 3, 5)
            p.layer(f, c, up=0.8, soft=0.5, rim="#0F4A74", rimw=1.4)
            p.layer(np.minimum(f - 0.8, 0.9 - np.abs(p.noise(9, 5, 1)) * 5), shade(c, 1.5), soft=0.4)

    g.ball(paint)
    O, PK, PU, YE = ("#FF7A3A", "#D8402E"), ("#FF6AA0", "#C8348A"), ("#9A5AE8", "#5A2AB0"), ("#FFD03A", "#F0902A")
    with g.at(88, 0, sink=0.8) as m:  # giant shell with a pearl
        for s, t in ((1, -58), (-1, 14)):
            n = 9
            out = [(math.sin(math.radians(-90 + 180 * i / (n - 1))) * (8.4 if i % 2 == 0 else 7.6), math.cos(math.radians(-90 + 180 * i / (n - 1))) * (8.8 if i % 2 == 0 else 8)) for i in range(n)]
            m.plate((0, -3.6, 1.0), [(-2, -1)] + out + [(2, -1)], 1.6, "#C070F0" if s > 0 else "#FFF0F8", rot=(-78 if s > 0 else 16, 0, 0), c2="#7A3AC8" if s > 0 else "#E070B8", tex="shell", ts=1.4)
        m.ball((0, 2, 3.8), 2.7, "#FFFFFF", detail=2, c2="#FFC8E8")
    for lat, lon, (c, c2) in ((18, 44, PK), (2, -90, O), (22, 160, PK), (-36, -18, YE), (24, -132, YE)):
        with g.at(lat, lon, spin=lon) as m:
            coral(m, c, c2)
    for lat, lon in ((16, -44), (2, 92), (-60, -140)):  # tube sponges
        with g.at(lat, lon, spin=lon) as m:
            for x, y, h, r, t in ((0, 0, 7.6, 1.8, 0), (3, 0.6, 5.2, 1.5, 14), (-2.6, 1.6, 4, 1.4, -14)):
                m.lathe((x, y, 0), [(r * 0.8, -1.2), (r, h * 0.7), (r * 1.3, h), (r * 0.7, h), (r * 0.5, h - 1)], "#8A54E0", rot=(0, t, 0), sides=6, smooth=False, c2="#4AE0E0", tex="spots", ts=3)
    for lat, lon in ((-6, 20), (28, 100), (-20, 58), (-40, 178)):
        with g.at(lat, lon, spin=lon * 2) as m:
            kelp(m, h=7.6)
    for lat, lon, (c, c2) in ((8, -14, O), (-14, -54, PK), (-8, 126, YE), (-46, 70, O)):  # starfish
        with g.at(lat, lon) as m:
            petals(m, 5, 0.8, 4.6, 2.8, 0.7, -0.6, c, start=lon, c2=c2, thick=1.2)
    for lat, lon, s in ((38, 30, 1), (-24, 92, 1), (-22, -88, 1), (-8, -150, 1)):  # bubbles
        with g.at(lat, lon, s) as m:
            bead(m, 0, 0, 1.6, 2.6, "#B8F8FF", 8, tex="glow")
            bead(m, 2.4, 0.8, 4.2, 1.9, "#D8FCFF", 7, tex="glow")
            bead(m, 0.6, 0.2, 6.8, 1.4, "#B8F8FF", tex="glow")
    g.done()


@S.model(tris=2300, res=1024)
def GlobePicnic(m):
    g = Globe(m)

    def paint(p):
        p.base("#5AB04C", "#328A4C", "skin", 1.6)
        p.layer(p.noise(2.6, 5) * 30 - 4, "#80CC50", "#4CA84A", soft=1.2)
        p.layer(p.tufts(190, 2), "#328C44", soft=0.25)
        for la, lo, a, sp in ((62, 0, 52, 0), (-48, 130, 34, 30)):  # chequered blankets
            x, y = p.flat(la, lo, 45 + sp)
            q = np.maximum(np.abs(x), np.abs(y)) + 1.6 * np.sin(np.radians((x - y) * 9))
            f = a - q
            p.layer(f, "#FFF6E8", "#F0D0C8", "cloth", 2.4, up=0.9, soft=0.5, rim="#2C7040", rimw=1.4)
            s, o = 8.6, smooth(f, 0, 0.8)
            sx, sy = np.sin(np.radians(x * 180 / s)), np.sin(np.radians(y * 180 / s))
            p.layer(sx * 3, "#F58A80", soft=0.3, only=o)
            p.layer(sy * 3, "#F58A80", soft=0.3, only=o)
            p.layer(np.minimum(sx, sy) * 3, "#E2382E", soft=0.3, only=o)
            p.layer(1.7 - f, "#E2382E", soft=0.3, only=o)
        pts = scattered(120, 6)
        for k, c in enumerate(("#FFFFFF", "#FFE04A")):
            p.layer(1.5 - np.degrees(np.arccos(np.clip(p.d @ pts[k * 30 : k * 30 + 30].T, -1, 1))).min(1), c, soft=0.4, only=(p.col[:, 0] < p.col[:, 1]).astype(float))

    g.ball(paint)
    with g.at(86, 0, sink=1) as m:  # basket
        m.box((0, 0, 2), (13, 9, 6.4), "#D89A50", bevel=0, taper=1.12, c2="#9A5E28", tex="scales", ts=1.8)
        cube(m, 0, 0, 4.6, 5.8, 15.2, 10.8, "#B8763A", tex="wood")
        m.box((-3.4, 0, 6.2), (7, 9.2, 0.8), "#E8AC60", rot=(0, 10, 0), bevel=0, tex="wood")
        m.tube([(0, -5, 3.6), (0, -4, 8.4), (0, 0, 10.2), (0, 4, 8.4), (0, 5, 3.6)], 0.8, "#B8763A", sides=5, curve=False, tex="wood")
        m.ball((3.6, 1.6, 6.4), 2.1, "#E8362E", detail=1)
        m.ball((3.6, -2, 6.4), 2.1, "#8AD04A", detail=1)
    for lat, lon, c, lid in ((34, 38, "#E8305A", "#FFF6E8"), (4, -94, "#FF9A1E", "#E2382E"), (18, 156, "#7A3AC0", "#FFD03A"), (-46, 24, "#E8305A", "#FFF6E8")):  # jam jars
        with g.at(lat, lon) as m:
            m.lathe((0, 0, 0), [(3.2, -1), (3.4, 4), (2.5, 5)], c, sides=9, c2=shade(c, 0.6), tex="goo", ts=2)
            can(m, 3.5, 3.5, 1.2, 3.2, "#FFF6E8", sides=9)
            can(m, 3, 3, 5, 6.6, lid, sides=9)
    for lat, lon, k, sp in ((14, 90, 0, 0), (12, -48, 1, 10), (-30, -140, 0, 40), (-20, 96, 1, 0)):  # fork, spoon
        with g.at(lat, lon, spin=sp) as m:
            cube(m, 0, 0, -1.4, 4.6, 1.3, 1.0, "#D8E2F4", tex="metal")
            if k:
                m.ball((0, 0, 6.2), (2.3, 0.9, 2.9), "#D8E2F4", detail=1, tex="metal")
            else:
                cube(m, 0, 0, 4.4, 5.8, 4.6, 1.0, "#D8E2F4", tex="metal")
                for x in (-1.8, 0, 1.8):
                    cube(m, x, 0, 5.6, 9, 1.0, 1.0, "#D8E2F4", tex="metal")
    for lat, lon, sp in ((8, 22, 20), (-34, -60, 0), (30, -150, 50)):  # watermelon
        with g.at(lat, lon, spin=sp) as m:
            for r, t, c in ((6, 2.6, "#2F9A48"), (5.3, 2.8, "#E8F8C8"), (4.8, 3.0, "#FF4A5A")):
                m.plate((0, 0, 5.4), [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in range(180, 361, 30)], t, c)
    for lat, lon, sp in ((24, -96, 0), (-14, 46, 20), (0, 124, 60), (-78, -90, 0)):  # sandwiches
        with g.at(lat, lon, spin=sp) as m:
            tri = [(-4.6, -1), (4.6, -1), (0, 6.4)]
            for y, t, k, c in ((-1.8, 1.4, 1, "#F6D8A0"), (-0.8, 0.8, 1.14, "#6CC84A"), (0, 0.9, 1.05, "#FFC42E"), (0.8, 0.8, 1.1, "#F04A38"), (1.8, 1.4, 1, "#F6D8A0")):
                m.plate((0, y, 0), [(a * k, b * k) for a, b in tri], t, c)
    for lat, lon in ((-10, -14), (-20, -100), (-2, 180), (-34, 64), (-40, 170), (4, 62)):
        with g.at(lat, lon) as m:
            flower(m, 5.4, "#FFFFFF", "#C8D4FF", 7, 4.2, 2.3)
    g.done()


@S.model(tris=2300, res=1024)
def GlobeSwamp(m):
    g = Globe(m)

    def paint(p):
        p.base("#4F7E46", "#2C5644", "skin", 1.6)
        p.layer(p.noise(2.8, 4) * 30 - 5, "#70A048", "#407446", soft=1)
        p.layer(p.tufts(170, 2), "#2C5038", soft=0.25)
        p.layer(p.tufts(110, 9), "#9CC850", soft=0.25)
        f = np.maximum(p.discs([(0, 6, 17), (-22, -72, 14), (12, 92, 13), (0, 170, 16), (-52, 60, 15), (-58, -140, 15), (30, -120, 10)], 7, 3, 2), p.noise(1.7, 8) * 30 - 13)
        p.layer(f, "#9BE03E", "#4CB04A", "goo", 1.8, up=-0.9, soft=0.6, rim="#2A3A34", rimw=2)
        p.layer(np.minimum(f - 4, np.sin(np.radians(f * 60)) * 3), "#C6F86A", soft=0.6)

    g.ball(paint)
    with g.at(86, 0, sink=0.8) as m:  # witch hut
        for x, y in ((-3.4, -3), (3.4, -3), (-3.4, 3), (3.4, 3)):
            beam(m, (x * 1.3, y * 1.3, -1.6), (x, y, 2.4), 0.8, 0.8, "#7A5A44", tex="wood")
        m.box((0, 0, 4), (8, 7, 4.6), "#9A7050", bevel=0, taper=1.12, c2="#5C3E38", tex="wood", ts=2)
        m.tube([(0, 0, 5.6), (0.4, 0, 7.8), (2, 0, 9.8), (4.4, 0, 9.6)], [7, 3.4, 1.4, 0.1], "#8A4AD0", sides=7, curve=False, smooth=False, c2="#542A98", tex="cloth")
        cube(m, 0, 3.6, 2.6, 5, 2.4, 0.8, "#FFC83A", tex="glow")
        cube(m, 4.2, 0, 3.4, 5, 0.8, 2, "#FFC83A", tex="glow")
    for lat, lon in ((22, 48), (4, -100), (24, 160), (-34, 20), (-36, -170)):
        with g.at(lat, lon, spin=lon) as m:
            dead_tree(m, "#8A6A54", "#4E3A40")
            m.lathe((4.4, 0.8, 0), [(0.7, 3.2), (1.3, 3.8), (1.3, 5.4), (0.4, 6.4)], "#FFD03A", sides=4, smooth=False, tex="glow")
            m.lathe((-1.4, -0.4, 5.6), [(1.2, 0), (3, 1), (1.6, 2.6), (0, 3)], "#6CB850", sides=6, c2="#2E7450", tex="leaf")
    for lat, lon in ((-2, -40), (-4, 128), (-80, 0)):  # cauldrons
        with g.at(lat, lon) as m:
            m.lathe((0, 0, 0), [(2, -1), (4.2, 1.6), (3.1, 4.4), (3.9, 5.4), (2.8, 5.2)], "#54487C", sides=8, smooth=False, c2="#322850", tex="metal")
            m.lathe((0, 0, 4.4), [(3.3, 0), (2.2, 1.4), (0, 1.8)], "#B8FF4A", sides=8, tex="glow")
            bead(m, 1.4, 0.6, 6.4, 1.4, "#D8FF8A", tex="glow")
    for lat, lon, r in ((-4, 2, 4.8), (6, 16, 3.8), (-24, -70, 4.8), (12, 94, 4.8), (2, 172, 5))[1:]:  # lily pads
        with g.at(lat, lon, spin=lon) as m:
            pts = [(0, 0)] + [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for a in range(20, 341, 40)]
            m.plate((0, 0, 0.6), pts, 1.2, "#2FA060", rot=(90, 0, 0), c2="#1C6E58", tex="leaf")
            petals(m, 5, 0.9, 2.9, 2.0, 1.2, 2.0, "#FF8AD8", c2="#C84AC0")
    for lat, lon, c in ((14, 72, "#C05AF0"), (-30, 104, "#FF6A4A"), (-28, -120, "#C05AF0")):
        with g.at(lat, lon) as m:
            mushroom(m, 6.4, 3.8, c, "#FFF4D0", spots=2.4, sides=7)
    g.done()


@S.model(tris=2300, res=1024)
def GlobeWreck(m):
    g = Globe(m)

    def paint(p):
        p.base("#2A96B8", "#1C6A9C", "plain", 2)
        p.layer(np.sin(np.radians(p.lat * 13 + 90 * p.noise(1.8, 3))) * 4 - 3, "#4AB4CC", soft=0.7)
        f = p.noise(1.35, 23, 3) * 40 + 5 + 10 * smooth(p.lat, 40, 75)
        p.layer(f + 6, "#48C8C8", soft=2)
        p.layer(f + 2.6 + p.noise(8, 2), "#FFFFFF", soft=0.5)
        p.layer(f + 1.2, "#8A6438", soft=0.5)
        p.layer(f, "#E0BC7C", "#B88E54", "plain", 2.4, up=0.9, soft=0.6)
        p.layer(np.minimum(f - 4, np.sin(np.radians(p.lon * 10 + p.lat * 16 + 60 * p.noise(2, 7))) * 4 - 2.6), "#C8A060", soft=0.8)
        for la, lo in ((14, -8), (-22, 118), (-10, -160)):  # X marks the spot, with a dotted trail
            x, y = p.flat(la, lo, 20)
            b = np.minimum(np.abs(x - y), np.abs(x + y)) / 1.414
            p.layer(np.minimum(1.5 - b, 7 - np.hypot(x, y)), "#E2382E", "#A81E2E", soft=0.4)
            trail = np.minimum(0.8 - np.abs(x - 3 * np.sin(np.radians(y * 9))), np.sin(np.radians(y * 72)) * 2)
            p.layer(np.minimum(trail, np.minimum(y - 9, 34 - y)), "#8A4A2E", soft=0.4)

    g.ball(paint)

    def hull(m, L, W, H, cut):
        """Half ship: bow rising out of the ground, open end closed with planks."""
        rows = []
        bm = bmesh.new()
        for t in (0, 0.35, 0.7, 1.0):
            w = W * (1 - t**2.2 * 0.92)
            z = H * (0.62 + 0.38 * t * t)
            y = L * t
            rows.append([bm.verts.new(v) for v in ((-w, y, z), (-w * 0.82, y, z * 0.35), (-w * 0.25, y, -2.2), (w * 0.25, y, -2.2), (w * 0.82, y, z * 0.35), (w, y, z))])
        for a, b in zip(rows, rows[1:]):
            for i in range(6):
                j = (i + 1) % 6
                bm.faces.new((a[i], a[j], b[j], b[i]))
        bm.faces.new(rows[0])
        bm.faces.new(rows[-1])
        m._add(bm, (0, -L * 0.45, 0), (cut, 0, 0), "#B06A38", c2="#6E3A24", tex="wood", ts=1.6, smooth=False)

    with g.at(84, 0, spin=-62) as m:
        hull(m, 21, 5.6, 6.0, 6)
        beam(m, (0, -3, 2), (0, -5.4, 10), 0.9, 0.6, "#8A5230", tex="wood", sides=6)
        m.plate((0, -5, 6.8), [(-5.6, -3), (5.6, -2.4), (4.4, 2.6), (-4.4, 2.6)], 0.8, "#FFF2D8", rot=(-16, 0, 0), c2="#D8B890", tex="cloth")
        m.plate((0, -4.55, 6.8), star_plate(1.9), 0.8, "#E2482E", rot=(-16, 0, 0))
        beam(m, (0, 9, 6.4), (0, 14.6, 7), 0.8, 0.3, "#8A5230", tex="wood")
    for lat, lon, sp in ((10, 94, 20), (-6, -86, 0), (16, 178, 60), (-46, 40, 0)):  # masts with sails
        with g.at(lat, lon, spin=sp, lean=10) as m:
            beam(m, (0, 0, -1.4), (0, 0, 9), 0.9, 0.6, "#8A5230", tex="wood")
            beam(m, (-4.6, 0, 7.6), (4.6, 0, 7.6), 0.55, 0.55, "#8A5230", tex="wood")
            m.plate((0, 0.7, 0), [(-4.2, 7.6), (-4.6, 3), (-1.5, 3.8), (0.8, 2.6), (4.6, 3.4), (4.2, 7.6)], 0.8, "#FFF2D8" if lon != -86 else "#E86A4A", c2="#D8B890", tex="cloth")
    for lat, lon, sp in ((14, 34, 20), (18, -128, 50), (-30, 88, 10), (-28, -30, 35)):  # crates and barrels
        with g.at(lat, lon, spin=sp) as m:
            crate(m, -1.6, 0, 5, turn=10)
            crate(m, 0, 0, 3, "#E0A458", 30, 4.2)
            barrel(m, 4, 1.4, 1.9, 5)
    for lat, lon, sp in ((2, -40, 10), (24, 130, 0), (-34, 150, 40), (-30, -130, 0)):
        with g.at(lat, lon, spin=sp, lean=14) as m:
            anchor(m, 8.8, "#6A88C8")
    for lat, lon, sp in ((-10, 8, 0), (-6, 124, 30), (-82, 0, 0)):  # treasure
        with g.at(lat, lon, spin=sp) as m:
            cube(m, 0, 0, -1, 2.6, 7, 4.8, "#B8622E", tex="wood")
            cube(m, 0, 0, 0.6, 1.4, 7.3, 5.1, "#FFC83A")
            m.lathe((0, 0, 2.2), [(4.2, 0), (2.4, 1.6), (0, 2.4)], "#FFD84A", sides=8, smooth=False, c2="#F0982A", tex="scales", ts=2.5)
            m.box((0, -2.8, 4.6), (7, 1.6, 5), "#D07A3A", rot=(14, 0, 0), bevel=0, tex="wood")
    for lat, lon in ((36, 80), (6, -158), (30, -76)):
        with g.at(lat, lon, spin=lon) as m:
            palm(m, 7.2, n=5)
    g.done()


@S.model(tris=2300, res=1024)
def GlobeSundae(m):
    """A giant scoop on a waffle cone."""
    g = Globe(m)

    def shape(d):
        z = d[:, 2]
        c = np.sqrt(np.clip(1 - z * z, 0, 1))
        cone = 40.0 / np.maximum(1e-3, -z + c * (40 - 14.8) / 24.3)  # line from (0, -40) to (24.3, -14.8)
        lat = np.degrees(np.arcsin(np.clip(z, -1, 1)))
        lon = np.arctan2(-d[:, 0], d[:, 1])
        r = np.where(lat < -31.3, np.minimum(cone, 40), R)
        return r + 1.9 * np.exp(-(((lat + 27 + 2 * np.sin(lon * 7)) / 5.0) ** 2))  # skirt of the scoop

    def paint(p):
        n = p.noise(3, 4)
        o = np.radians(p.lon)
        p.base("#FFA8CC", "#F078B0", "plain", 1.8)
        p.layer(p.noise(2.2, 6) * 30 - 8, "#FFD0E2", "#FFA0C8", soft=2)
        p.layer(-3 - p.lat + 5 * np.sin(o * 3) + n * 5, "#FFF2D8", "#F2D0A8", soft=1)
        p.layer(-19 - p.lat + 4 * np.sin(o * 4 + 1) + n * 4, "#8CE8D0", "#48C0B0", soft=1)
        p.layer(-32 - p.lat + 2 * np.sin(o * 7), "#F2B25C", "#C87A34", "plain", 2, soft=0.5, rim="#9A5628", rimw=1.4)
        a, b = np.sin(o * 9 + np.radians(p.lat * 7)), np.sin(o * 9 - np.radians(p.lat * 7))
        w = smooth(-34 - p.lat + 2 * np.sin(o * 7), 0, 1)
        p.layer((0.24 - np.minimum(np.abs(a), np.abs(b))) * 10, "#B86A2C", soft=0.6, up=-0.7, only=w)
        f = p.drips(40, 7, 32, 11)
        p.layer(f, "#7A3E26", "#4E2218", "goo", 1.4, up=1.1, soft=0.7, rim="#D8609C", rimw=1)
        sp = scattered(330, 2)
        near = np.degrees(np.arccos(np.clip(p.d @ sp.T, -1, 1)))
        k = near.argmin(1)
        for j, c in enumerate(("#2CD0BC", "#FFD23A", "#FF5A8A", "#FFFFFF")):
            p.layer(np.where(k % 4 == j, 1.35 - near.min(1), -9), c, soft=0.35, only=smooth(f, 2, 3))

    g.ball(paint, shape)
    with g.at(88, 0, sink=1) as m:  # cream and cherry
        m.lathe((0, 0, 0), [(8.4, -0.6), (8.2, 1.4), (6, 2), (5.8, 3.4), (3.6, 4), (3.2, 5), (0, 6)], "#FFFFFF", sides=11, c2="#FFD0E4")
        m.ball((0, 0, 6.6), 2.6, "#F0243E", detail=2, c2="#A8103A")
        m.tube([(0, 0, 8.6), (0.6, 0, 9.4), (2.2, 0, 9.8)], [0.4, 0.4, 0.35], "#5C9A3A", sides=4, curve=False)
    for lat, lon, c, c2 in ((20, 60, "#FFF2D8", "#F2D0A8"), (6, -92, "#8CE8D0", "#48C0B0"), (18, 158, "#B8784A", "#7A4228"), (-6, 100, "#FF8ABC", "#E0509A"), (2, -20, "#8CE8D0", "#48C0B0"), (20, -140, "#FF8ABC", "#E0509A"), (-14, 40, "#C8A0F8", "#8A60D8"), (-10, 175, "#FFF2D8", "#F2D0A8")):  # scoop mountains
        with g.at(lat, lon) as m:
            m.lathe((0, 0, 0), [(5.4, -1), (5.6, 0.4), (4.6, 0.8), (4.5, 3.4), (2.9, 6), (0, 7.2)], c, sides=9, c2=c2)
            m.ball((0, 0, 7.4), 1.3, "#F0243E", detail=1)
    for lat, lon, sp in ((30, 20, 10), (14, -58, -30), (30, 110, 40), (-8, -124, 0), (-12, 72, 20)):  # wafer rolls
        with g.at(lat, lon, spin=sp, lean=16) as m:
            for x, h in ((0, 8), (2.5, 6.4)):
                can(m, 1.2, 1.2, -1.4, h, "#F2B25C", x, 0, 7, c2="#8A4A28", tex="stripes", ts=3)
    for lat, lon, sp in ((36, -96, 20), (-6, -54, 0), (32, 176, 0), (-8, 134, 50)):  # wafer fans
        with g.at(lat, lon, spin=sp) as m:
            m.plate((0, 0, 0), [(-1.2, -1.4), (1.2, -1.4), (4.8, 5.6), (2.6, 7.6), (0, 8.2), (-2.6, 7.6), (-4.8, 5.6)], 1.1, "#F8C878", c2="#C87A34", tex="scales", ts=1.6)
    g.done()


@S.model(tris=2300, res=1024)
def GlobeForge(m):
    g = Globe(m)

    def paint(p):
        p.base("#4A3C58", "#2C2238", "plain", 1.4)
        i, k, e = p.grid(4)
        r = np.random.default_rng(12).random(100)[i]
        p.layer(np.where(r < 0.4, e, -9), "#5E4C74", "#3A2C50", soft=0.3)
        p.layer(np.where(r > 0.75, e, -9), "#3E3254", "#261C38", soft=0.3)
        i2, k2, e2 = p.grid(2)
        hot = (e < e2 + 1e-6) & (e2 < 3)
        p.layer(1.5 - e, "#F0B030", "#B8701C", "metal", 2, soft=0.35, up=0.4)
        p.layer(3.4 - e2, "#F0B030", "#B8701C", "metal", 2, soft=0.35, up=0.5)
        p.layer(2.3 - e2, "#E8301E", "#FF7A1E", "glow", soft=0.35, up=-1.2)
        p.layer(1.0 - e2 + p.noise(6, 3), "#FFA02E", soft=0.5)

    g.ball(paint)
    GO, G2 = "#FFC02E", "#C0741C"
    with g.at(88, 0, sink=1.2) as m:  # anvil and hammer
        m.box((0, 0, 0.6), (10, 7.4, 4), "#8088B0", bevel=0, taper=0.7, c2="#4A5080", tex="metal")
        cube(m, 0, 0, 2.4, 4.6, 5.4, 4, "#8088B0", c2="#4A5080", tex="metal")
        m.box((0, 0, 6), (12, 6.4, 3), "#A0A8D0", bevel=0.5, c2="#5A6090", tex="metal")
        m.lathe((-6, 0, 6.2), [(1.5, 0), (0, 5)], "#A0A8D0", rot=(0, -90, 0), sides=6, smooth=False, tex="metal")
        m.box((2, 0, 8.7), (4, 5.6, 2.6), GO, rot=(0, 0, 18), bevel=0.4, c2=G2, tex="metal")
        beam(m, (2, 0, 8.7), (8.6, 2.4, 8.8), 0.7, 0.6, "#A85A34", tex="wood")
    with g.space() as m:  # gear belt
        n, bm, rows = 40, bmesh.new(), []
        for i in range(n):
            a = 2 * math.pi * i / n
            r = 37.6 if i % 4 in (0, 1) else 34.4
            rows.append([bm.verts.new((q * math.cos(a), q * math.sin(a), z)) for q, z in ((R - 1, -2.6), (r, -2), (r, 2), (R - 1, 2.6))])
        for i in range(n):
            a, b = rows[i], rows[(i + 1) % n]
            for j in range(4):
                bm.faces.new((a[j], b[j], b[(j + 1) % 4], a[(j + 1) % 4]))
        m._add(bm, (0, 0, 0), (12, -8, 0), GO, c2=G2, tex="metal", smooth=False)
        cut(m, 4, 5)
    for lat, lon, sp in ((32, 40, 10), (34, -140, 40), (-36, -50, 70), (-34, 130, 0), (36, -60, 80)):  # half sunk gears
        with g.at(lat, lon, spin=sp) as m:
            gear(m, 6, 1.8, "#C8D0F0" if lat > 0 else GO, 8, loc=(0, 0, 2), c2="#6A70A0" if lat > 0 else G2)
    for lat, lon in ((34, 96), (-28, 14), (30, 172), (-34, -120), (-36, 76)):  # chimneys
        with g.at(lat, lon) as m:
            m.lathe((0, 0, 0), [(3.6, -1.2), (2.4, 6.6), (3, 6.8), (3, 8), (1.6, 7.6)], "#B8463A", sides=8, smooth=False, c2="#742A34", tex="brick", ts=2)
            flame(m, 0, 0, 7, 0.6)
            can(m, 3.1, 3.0, 1.6, 2.8, GO, tex="metal")
    for lat, lon, sp in ((24, 4, 0), (-28, -90, 30), (-32, 176, 0), (30, -98, 0)):  # gold bars
        with g.at(lat, lon, spin=sp) as m:
            for x, y, z in ((-2.4, 0, 0.6), (2.4, 0, 0.6), (0, 0, 2.9)):
                m.box((x, y, z), (4.4, 7, 2.6), "#FFD24A", bevel=0, taper=(0.7, 0.86), c2="#F0902A", tex="metal")
    with g.at(-88, 0) as m:  # sword
        m.plate((0, 0, 0), [(-1.3, -1), (1.3, -1), (1.3, 5.6), (0, 8.2), (-1.3, 5.6)], 1, "#D0D8F8", tex="metal")
        cube(m, 0, 0, 0.4, 1.8, 7, 1.8, GO)
    g.done()


def column(m, h, x=0, y=0, r=1.5, cap=True):
    cube(m, x, y, -1.2, 0.6, r * 2.7, r * 2.7, "#DCE8F8", c2="#8AB0DC", tex="stone")
    can(m, r, r * 0.88, 0.6, h, "#F4F6FF", x, y, 7, c2="#9AB8E4", tex="stone", ts=2)
    if cap:
        cube(m, x, y, h, h + 1.2, r * 2.8, r * 2.8, "#FFD45A")


@S.model(tris=2300, res=1024)
def GlobeSunken(m):
    g = Globe(m)

    def paint(p):
        p.base("#2C68AC", "#1C468C", "plain", 1.8)
        p.layer(np.sin(np.radians(p.lat * 9 + 120 * p.noise(1.5, 4, 2))) * 6 - 3, "#3A80C4", soft=1.2)
        i, k, e = p.grid(14)
        pave = p.discs([(74, 0, 30), (2, 8, 17), (0, 100, 17), (6, -110, 17), (-10, 172, 18), (-50, -40, 17), (-54, 80, 17)], 5, 4, 6)
        r = np.random.default_rng(2).random(14 * 14 * 6)[i]
        p.layer(pave, "#1C3C7C", up=0.5, soft=0.6)
        for lo, hi, c in ((0, 0.45, "#8CC0E8"), (0.45, 0.75, "#C8E4F4"), (0.75, 0.9, "#30B8C0"), (0.9, 1.01, "#FFD04A")):
            p.layer(np.where((r >= lo) & (r < hi), np.minimum(e - 0.45, pave - 1.4), -9), c, soft=0.3, up=0.4)
        for la, lo in ((2, 8), (0, 100), (6, -110), (-10, 172)):
            x, y = p.flat(la, lo)
            p.layer(11 - np.hypot(x, y), "#1C3C7C", soft=0.4)
            p.layer(10 - np.hypot(x, y), "#EAF4FC", "#A8CCEC", soft=0.4)
            p.layer(star_field(x, y, 9.4, 0.5, 8), "#22A8B8", soft=0.4)
            p.layer(3 - np.hypot(x, y), "#FFD04A", soft=0.4)
        p.layer(np.minimum(p.noise(2.4, 40) * 30 - 10, -pave - 2), "#2FA88C", "#1A7078", "skin", 1.6, soft=0.7, up=0.4)

    g.ball(paint)
    with g.at(88, 0, sink=1.6) as m:  # domed temple
        can(m, 9, 8.6, -1.4, 1.4, "#DCE8F8", sides=10, c2="#8AB0DC", tex="stone")
        for i in range(6):
            a = math.radians(60 * i + 30)
            can(m, 1.0, 0.9, 1.3, 5.8, "#FFFFFF", 6 * math.cos(a), 6 * math.sin(a), 6, c2="#9AB8E4")
        can(m, 2.6, 2.6, 1.3, 5.8, "#8AF0F8", tex="glow", sides=7)
        can(m, 7.6, 7.6, 5.8, 7, "#FFD45A", sides=10)
        m.lathe((0, 0, 7), [(6.6, 0), (5.6, 2), (3, 3.6), (0, 4.2)], "#28B4C0", sides=10, c2="#1A78A8", tex="scales", ts=1.8)
    for lat, lon, h, h2 in ((24, 44, 7, 4.2), (14, -52, 7.2, 3), (-16, 88 - 40, 6.6, 4), (18, 134, 7.2, 5), (-24, -90, 7.2, 3.6), (-30, 130, 7, 4.4)):
        with g.at(lat, lon, spin=lon) as m:
            column(m, h, -2.4)
            column(m, h2, 2.8, 0.6, cap=False)
    for lat, lon, sp in ((4, 80, 0), (12, -150, 30), (-40, 8, 0)):  # arches
        with g.at(lat, lon, spin=sp) as m:
            out = [(-5.4, -1.4), (-5.4, 4), (-3.6, 7), (0, 8.4), (3.6, 7), (5.4, 4), (5.4, -1.4), (3, -1.4), (3, 3.4), (1.8, 5), (0, 5.8), (-1.8, 5), (-3, 3.4), (-3, -1.4)]
            m.plate((0, 0, 0), out, 2.8, "#E8F0FC", c2="#8AB0DC", tex="stone", ts=1.8)
            m.plate((0, 0, 0), [(-1, 5.4), (1, 5.4), (1.5, 8.8), (-1.5, 8.8)], 3.4, "#FFD45A")
    for lat, lon in ((-14, -20), (26, 88), (-6, 142), (-40, -140), (-82, 0), (26, -100)):  # pearls in shells
        with g.at(lat, lon) as m:
            petals(m, 7, 0, 5.2, 3.4, 1.4, 3.2, "#FF8AC0", c2="#B84AB8", thick=0.9)
            m.ball((0, 0, 2.4), 2.3, "#F0FFFF", detail=1, c2="#A8E8FF", tex="glow")
    for lat, lon in ((-6, 26), (4, -80), (-34, 66), (-30, -56), (-34, 172)):
        with g.at(lat, lon, spin=lon * 2) as m:
            kelp(m, "#3FD08A", "#178A78", 7.8)
    g.done()


@S.model(tris=2300, res=1024)
def GlobeJungle(m):
    g = Globe(m)

    def paint(p):
        p.base("#22887A", "#14586A", "skin", 1.5)
        p.layer(p.noise(2.4, 5) * 30 - 5, "#34AC8A", "#1C7A78", soft=1, up=0.4)
        p.layer(p.tufts(200, 6, 1.2), "#48D0A0", soft=0.25)
        f = p.noise(1.9, 15) * 30 - 10
        p.layer(f, "#7A3AC0", "#4A1E90", "skin", 2, soft=0.6, up=0.5, rim="#0E4A54", rimw=1.4)
        pts = scattered(80, 3)
        near = np.degrees(np.arccos(np.clip(p.d @ pts.T, -1, 1)))
        k = near.argmin(1)
        rad = 1.6 + 1.6 * np.random.default_rng(1).random(80)[k]
        q = rad - near.min(1)
        p.layer(q + 1.1, "#0E4A54", soft=0.4)
        p.layer(np.where(k % 2 == 0, q, -9), "#B8FF4A", "#5CE05A", "glow", soft=0.4)
        p.layer(np.where(k % 2 == 1, q, -9), "#FF6AE0", "#C83AD0", "glow", soft=0.4)

    g.ball(paint)
    with g.space() as m:  # vine winding around the ball, ending in a curl above the pole
        pts, rad = [], []
        for i in range(28):
            t = i / 27
            lat = -62 + 132 * t
            a = aim(lat, -150 + 720 * t)
            pts.append(tuple(a * (R + 0.6 + 0.8 * math.sin(i * 1.3))))
            rad.append(2.2 - 0.9 * t if i else 0.3)
        m.tube(pts, rad, "#5AD84A", sides=5, curve=False, c2="#1E9A6A", tex="scales", ts=2)
        cut(m, 5, 4)
    with g.at(86, 0, sink=0.6) as m:  # hero: eyeball flower
        beam(m, (0, 0, -1), (0, 0, 3), 1.8, 1.5, "#3FB85A")
        petals(m, 8, 2.4, 10, 5, 2.2, 2.6, "#FF5AC8", c2="#A02AC0", thick=0.9)
        eyeball(m, 5, 4, (0, 0.75, 0.66), "#8AE82A")
    for lat, lon, c in ((14, 40, "#FF9A2E"), (0, -92, "#FF5AC8"), (18, 164, "#FF9A2E"), (-40, 60, "#FF5AC8"), (-40, -130, "#FF9A2E")):
        with g.at(lat, lon) as m:
            beam(m, (0, 0, -1), (0, 0, 3), 1.0, 0.9, "#3FB85A")
            petals(m, 6, 2.2, 5.6, 3.4, 1.4, 1.8, c, c2="#C82A7A", thick=0.7)
            eyeball(m, 4.8, 2.6, (0, 0.35, 1), "#3A8AF0")
    for lat, lon in ((26, -48), (8, 96), (24, -150), (-32, 0), (-24, 140), (-60, -90)):  # giant leaves
        with g.at(lat, lon) as m:
            petals(m, 5, -0.6, 8, 4.4, 5.6, 5.0, "#26C8A8", start=lon, c2="#14788C", tex="leaf", thick=0.7)
    for lat, lon in ((2, 14), (30, 84), (-12, -46), (-10, 62), (-6, 170)):  # glowing pods
        with g.at(lat, lon, spin=lon) as m:
            m.tube([(0, 0, -1), (0.6, 0, 3.4), (2.6, 0, 5.8), (4.4, 0, 5)], [0.9, 0.7, 0.55, 0.5], "#3FB85A", sides=5, curve=False)
            m.lathe((4.4, 0, 3), [(0, -2.2), (1.6, -1), (1.7, 0.6), (0.5, 2.2)], "#FFE84A", sides=7, tex="glow", c2="#FF9A2E")
    g.done()


@S.model(tris=2300, res=1024)
def GlobeStation(m):
    g = Globe(m)

    def paint(p):
        p.base("#E4E8F8", "#A8B0D8", "plain", 1.8)
        pts, _ = geodesic(3)
        i, e = p.cells(pts)
        r = np.random.default_rng(6).random(len(pts))[i]
        p.layer(np.where(r < 0.22, e, -9), "#FF8A2E", "#D85A1E", soft=0.3)
        p.layer(np.where((r > 0.22) & (r < 0.45), e, -9), "#6A76A8", "#444C80", "metal", soft=0.3)
        p.layer(np.where((r > 0.45) & (r < 0.58), e, -9), "#C0C8EC", soft=0.3)
        p.layer(np.abs(e - 3.2) * -1 + 0.35, "#9AA4D0", soft=0.25)
        p.layer(0.75 - e, "#343C68", soft=0.3, up=-0.6)
        near = np.degrees(np.arccos(np.clip(p.d @ pts.T, -1, 1))).min(1)
        p.layer(np.where((r > 0.8), 4.6 - near, -9), "#343C68", soft=0.3)
        p.layer(np.where((r > 0.8), 3.6 - near, -9), "#4AE0FF", "#2A9AF0", "glow", soft=0.3)
        t = np.abs(p.lat)  # equator trench
        p.layer(8 - t, "#3A4270", "#262C54", "metal", 2, soft=0.4, up=-0.9, rim="#FF8A2E", rimw=1.6)
        p.layer(np.minimum(1.4 - t, np.sin(np.radians(p.lon * 24)) * 3 + 0.6), "#FFD84A", "#FFD84A", "glow", soft=0.3)
        p.layer(np.minimum(1 - np.abs(t - 5), np.sin(np.radians(p.lon * 12)) * 3), "#4AE0FF", "#4AE0FF", "glow", soft=0.3)

    g.ball(paint)
    W, O, N = "#F4F6FF", "#FF8A2E", "#5A66A0"
    with g.at(86, 0, sink=0.8) as m:  # big dish
        can(m, 4.6, 3.6, -1, 1.6, N, sides=8, tex="metal")
        can(m, 1.6, 1.4, 1.5, 4.4, O, sides=7)
        m.lathe((0, 0.6, 4), [(1.2, 0), (5, 1.4), (7.8, 4.2), (7.2, 4.4), (4.4, 2.4), (0, 1.4)], W, rot=(-24, 0, 0), sides=12, c2="#A8B0D8")
        beam(m, (0, 1.2, 5), (0, 3.2, 9), 0.5, 0.4, O)
        m.ball((0, 3.2, 9), 1.1, "#FF4A5A", detail=1, tex="glow")
    for lon in (90, -90):  # solar wings
        with g.at(16, lon) as m:
            can(m, 2, 1.7, -1, 3, N, sides=7, tex="metal")
            beam(m, (0, 0, 2), (0, 0, 8.6), 0.7, 0.7, O)
            for s in (-1, 1):
                cube(m, s * 5.4, 0, 3, 8.6, 8.4, 0.8, W)
                cube(m, s * 5.4, 0, 3.5, 8.1, 7.6, 1.1, "#2F5CE0", c2="#1C2C98", tex="metal")
                cube(m, s * 5.4, 0, 5.5, 6.0, 8.0, 1.3, W)
                cube(m, s * 5.4, 0, 3.2, 8.4, 0.5, 1.3, W)
    for lat, lon in ((30, 40), (28, -44), (30, 150), (-32, 0), (-34, -100), (-34, 120), (-88, 0)):  # modules
        with g.at(lat, lon) as m:
            can(m, 4.2, 4.2, -1.2, 1.2, N, sides=10, tex="metal")
            m.lathe((0, 0, 0), [(3.4, 1), (3.4, 4.6), (2.2, 6), (0, 6.4)], W, sides=9, c2="#A8B0D8")
            can(m, 3.55, 3.55, 2.4, 3.4, O, sides=10)
            can(m, 1.0, 0.9, 6, 7, "#4AE0FF", sides=6, tex="glow")
    for lat, lon in ((22, 4), (34, -130), (-30, 60), (-28, 170)):  # antennas
        with g.at(lat, lon) as m:
            can(m, 2.4, 1.6, -1, 1.6, O, sides=6)
            beam(m, (0, 0, 1), (0, 0, 8), 0.55, 0.4, W)
            cube(m, 0, 0, 4, 4.8, 4.4, 0.8, W)
            cube(m, 0, 0, 5.8, 6.5, 2.8, 0.8, W)
            bead(m, 0, 0, 7.8, 1.2, "#FF4A5A", tex="glow")
    for lat, lon, sp in ((-20, 32, 20), (24, 112, 60), (-22, -140, 0), (20, 184, 90)):  # cables
        with g.at(lat, lon, spin=sp) as m:
            m.tube([(-5, 0, -1.4), (-3.6, 0, 2.4), (0, 0, 3.6), (3.6, 0, 2.4), (5, 0, -1.4)], 1.0, "#FFC83A", sides=5, curve=False)
    g.done()


@S.model(tris=2300, res=1024)
def GlobeCosmos(m):
    g = Globe(m)
    craters = [(8, 18, 14), (26, -34, 9), (-22, -18, 11), (-14, 66, 11), (20, 90, 9), (24, 150, 14), (-20, 130, 12), (6, -90, 13), (-26, -130, 14), (30, -140, 9), (-58, 30, 14), (-60, -90, 12), (50, 50, 8)]

    def paint(p):
        p.base("#8A78C8", "#5A4798", "skin", 1.8)
        p.layer(p.noise(2, 5) * 30 - 5, "#A894E0", "#7460B4", soft=2)
        p.layer(p.noise(2, 25) * 30 - 9, "#6C58AC", soft=2)
        c = p.discs(craters, 1.6)
        p.layer(c + 2.4, "#C4B4F4", "#9A84D8", up=1.0, soft=0.8)
        p.layer(c, "#58469A", "#3C2C78", up=-2.0, soft=0.8)
        goo = p.discs([craters[i][:2] + (craters[i][2] - 4,) for i in (0, 3, 5, 7, 8, 10)], 2)
        p.layer(goo, "#9CF23F", "#2CC87A", "goo", 1.8, soft=0.5, up=0.4)
        small = 1.8 - np.degrees(np.arccos(np.clip(p.d @ scattered(60, 7).T, -1, 1))).min(1)
        p.layer(small, "#58469A", soft=0.4, up=-0.5, only=(c < -4).astype(float))

    g.ball(paint)
    with g.space() as m:  # rings
        bar_ring(m, 32.6, 35.8, 0.9, "#2AD8FF", tilt=(-20, 16, 0), n=32, c2="#2A7AF0", tex="shell")
        bar_ring(m, 36.4, 40.0, 0.9, "#FF4FB0", tilt=(-20, 16, 0), n=32, c2="#9A3AE0", tex="shell")
    with g.at(86, 0, sink=0.6) as m:  # rocket
        for a in (90, 210, 330):
            m.plate((0, 0, 0), [(1.6, -1.4), (5.4, -1.4), (5, 1), (2, 4.4)], 1, "#FF3BA2", rot=(0, 0, a))
        m.lathe((0, 0, 0), [(1.8, -0.4), (3, 3), (2.7, 6), (1.6, 8)], "#F4F0FF", sides=9, c2="#A8A0E8")
        m.lathe((0, 0, 7.6), [(1.9, 0), (0, 2.8)], "#FF3BA2", sides=9)
        m.cyl((0, 2.7, 4.6), 1.3, 1, "#2AD8FF", rot=(84, 0, 0), sides=8, bevel=0, tex="glow", smooth=False)
        can(m, 3.1, 3.1, 2.2, 3, "#FFC928", sides=9)
    CY, MG, VI = ("#25DBFF", "#1C6BE8"), ("#FF3BA2", "#9A1FC4"), ("#9A6AFF", "#4A20C0")
    k = 0
    for lat, lon in ((34, 34), (-4, -46), (34, 108), (2, 178), (-40, 60), (-42, -30), (36, -110), (-40, 150), (-88, 0)):
        c = (CY, MG, VI)
        with g.at(lat, lon, spin=lon * 2) as m:
            gem(m, 0, 0, 2.3, 7.2, *c[k % 3])
            gem(m, 2.6, 0.8, 1.7, 5, *c[(k + 1) % 3], ly=22)
            gem(m, -2.2, 0.8, 1.5, 4, *c[(k + 2) % 3], ly=-24)
        k += 1
    for lat, lon, sp in ((36, -66, 0), (-34, 100, 40), (-44, -140, 0)):  # dishes
        with g.at(lat, lon, spin=sp) as m:
            can(m, 2, 1.2, -1, 3.4, "#6A3FD6", sides=7)
            m.lathe((0, 0.4, 3), [(0.9, 0), (3.6, 1.6), (4.6, 3.6), (4.1, 3.6), (2.6, 2), (0, 1.4)], "#F4F0FF", rot=(-30, 0, 0), sides=10, c2="#A8A0E8")
            beam(m, (0, 0.8, 4), (0, 2.6, 7), 0.4, 0.35, "#FFC928")
    for lat, lon in ((-34, 16), (36, 168)):  # flags
        with g.at(lat, lon) as m:
            beam(m, (0, 0, -1), (0, 0, 8.4), 0.5, 0.45, "#F4F0FF")
            m.plate((0, 0, 0), [(0.3, 4.6), (5.8, 4.6), (4.6, 6.4), (5.8, 8.2), (0.3, 8.2)], 0.7, "#FFC928", c2="#FF7A2E", tex="cloth")
    g.done()


# ------------------------------------------------------------------ houses with painted windows
kit.TEX.append("windows")
_material0 = kit.Painter.material


def _material(self, tex):
    """"windows": the plain paint, but walls get rows of lit and dark windows and roofs get the second colour.
    The point attribute Win holds (column, row, 0) on walls and z = 1 on roofs, where the first two run -1..1."""
    if tex != "windows" or tex in self.cache:
        return _material0(self, tex)
    mat = _material0(self, "plain").copy()
    nt = mat.node_tree
    L = nt.links.new
    col, col2, win = (nt.nodes.new("ShaderNodeAttribute") for _ in range(3))
    col.attribute_name, col2.attribute_name, win.attribute_name = "Col", "Col2", "Win"
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    L(win.outputs["Vector"], sep.inputs[0])

    def m(op, a, b):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, x in enumerate((a, b)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L(x, n.inputs[i])
        return n.outputs[0]

    def pick(f, a, b):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        cs = [s for s in n.inputs if s.type == "RGBA"]
        L(f, n.inputs[0])
        for s, x in zip(cs, (a, b)):
            if isinstance(x, str):
                s.default_value = (*kit._lin(x), 1)
            else:
                L(x, s)
        return next(s for s in n.outputs if s.type == "RGBA")

    u, v, roof = sep.outputs
    fu, fv = m("FRACT", u, 0), m("FRACT", v, 0)
    hole = m("MULTIPLY", m("MULTIPLY", m("GREATER_THAN", fu, 0.2), m("LESS_THAN", fu, 0.8)), m("MULTIPLY", m("GREATER_THAN", fv, 0.2), m("LESS_THAN", fv, 0.78)))
    hole = m("MULTIPLY", hole, m("LESS_THAN", roof, 0.5))
    cell = nt.nodes.new("ShaderNodeCombineXYZ")
    L(m("FLOOR", u, 0), cell.inputs[0])
    L(m("FLOOR", v, 0), cell.inputs[1])
    rnd = nt.nodes.new("ShaderNodeTexWhiteNoise")
    L(cell.outputs[0], rnd.inputs[0])
    r = rnd.outputs["Value"]
    glass = pick(m("GREATER_THAN", r, 0.34), "#2B2F66", pick(m("GREATER_THAN", r, 0.88), "#FFE27A", "#8AF4FF"))
    au, av = m("ABSOLUTE", u, 0), m("ABSOLUTE", v, 0)
    top = pick(m("GREATER_THAN", m("MAXIMUM", au, av), 0.78), col2.outputs["Color"], col.outputs["Color"])  # parapet
    hatch = m("MAXIMUM", m("ABSOLUTE", m("SUBTRACT", u, 0.32), 0), m("MULTIPLY", m("ABSOLUTE", m("ADD", v, 0.35), 0), 1.4))
    top = pick(m("LESS_THAN", hatch, 0.26), top, "#4A4668")
    top = pick(m("LESS_THAN", hatch, 0.17), top, "#FFE27A")  # skylight
    wall = pick(m("GREATER_THAN", roof, 0.5), pick(hole, col.outputs["Color"], glass), top)
    old = next(n for n in nt.nodes if n.type == "ATTRIBUTE" and n.attribute_name == "Col" and n != col)
    for l in list(old.outputs["Color"].links):
        L(wall, l.to_socket)
    self.cache[tex] = mat
    return mat


kit.Painter.material = _material


def house(m, x, y, z0, z1, sx, sy, color, roof, seed=0, pane=1.75, taper=1.0):
    """Tower block of 10 visible triangles with painted windows about pane studs wide."""
    bm = bmesh.new()
    win = bm.verts.layers.float_vector.new("Win")
    a, b, c, d = sx / 2, sy / 2, sx / 2 * taper, sy / 2 * taper
    lo, hi = [(-a, -b), (a, -b), (a, b), (-a, b)], [(-c, -d), (c, -d), (c, d), (-c, d)]
    rows = max(1, round((z1 - max(z0, 0)) / (pane * 1.1)))
    below = (max(z0, 0) - z0) / ((z1 - max(z0, 0)) / rows)
    for i in range(4):
        j = (i + 1) % 4
        cols = max(1, round((sx if i % 2 == 0 else sy) / pane))
        k = seed * 40 + i * 9 + 5
        f = []
        for (px, py), z, u, v in ((lo[i], z0, 0, -below), (lo[j], z0, cols, -below), (hi[j], z1, cols, rows), (hi[i], z1, 0, rows)):
            q = bm.verts.new((px + x, py + y, z))
            q[win] = (k + u, v + 20, 0)
            f.append(q)
        bm.faces.new(f)
    f = []
    for px, py in hi:
        q = bm.verts.new((px + x, py + y, z1))
        q[win] = (px / c, py / d, 1)
        f.append(q)
    bm.faces.new(f)
    bm.faces.new([bm.verts.new((px + x, py + y, z0)) for px, py in lo])  # floor: closes it for the kit's inside test
    n = len(m.pieces["Body"]["parts"])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, c2=roof, tex="windows", smooth=False)
    # _add cannot orient an open box for sure: walls must look away from its axis, the roof up
    me = m.pieces["Body"]["parts"][n]["ob"].data
    for g in me.polygons:
        w = g.center - Vector((x, y, g.center.z))
        if (w.dot(g.normal) if abs(g.normal.z) < 0.7 else g.normal.z * (g.center.z - (z0 + z1) / 2)) < 0:
            g.flip()
    me.update()


@S.model(tris=2500, res=1024)
def GlobeHub(m):
    """The hub: a crowded rooftop city full of tiny monsters, with the round plaza, portal and shops on top."""
    g = Globe(m)
    rng = np.random.default_rng(5)
    rows = [(46, 11, 0), (22.5, 14, 9), (-1, 15, 0), (-24.5, 14, 11), (-48, 10, 0), (-71, 5, 12)]
    MON = ("#7BE04A", "#FF5A8A", "#FFC62E", "#3AD8E8", "#B070FF", "#FF7A2E")

    def paint(p):
        p.base("#343C74", "#262C5A", "plain", 1.6)  # navy streets
        p.layer(p.lat - 57, "#F2D9A8", "#D8B078", soft=0.4)
        for la, n, off in rows:  # pavement under every block, dashes between the rows
            if n > 1:
                w = (p.lon - off + 180 / n) % (360 / n) - 180 / n
                q = np.maximum(np.abs(w) * np.cos(np.radians(la)), np.abs(p.lat - la))
                p.layer(8.2 - q, "#E8C898", "#C89A68", soft=0.3, up=0.5)
            y = np.abs(p.lat - la + 11.75)
            p.layer(np.minimum(0.4 - y, np.sin(np.radians(p.lon * round(60 * math.cos(math.radians(la - 11.75))))) * 2), "#FFE08A", soft=0.2)
        pts = scattered(400, 3)  # the horde: dots with two eyes
        q = p.d @ pts.T
        k = q.argmax(1)
        z = pts[k]
        x = np.cross(np.array((0, 0, 1.0)), z)
        x /= np.linalg.norm(x, axis=1)[:, None] + 1e-6
        y = np.cross(z, x)
        u, v = np.degrees((p.d * x).sum(1)), np.degrees((p.d * y).sum(1))
        low = smooth(54 - p.lat, 0, 1)
        r = 2.3 + 0.7 * np.random.default_rng(1).random(400)[k]
        for i, c in enumerate(MON):
            p.layer(np.where(k % 6 == i, r - np.hypot(u, v), -9), c, soft=0.2, up=0.4, only=low)
        e = np.hypot(np.abs(u) - 0.95, v - 0.5)
        p.layer(0.85 - e, "#FFFFFF", soft=0.12, only=low)
        p.layer(0.42 - e, "#1B1830", soft=0.1, only=low)

    g.ball(paint, n=5)
    with g.at(90, 0) as m:  # plaza
        can(m, 12.6, 12.6, -4.2, 0.9, "#FF8A3A", sides=17, c2="#C8502A")
        can(m, 12.0, 12.0, 0.4, 1.5, "#FFF0CC", sides=17, c2="#E8C48C", tex="stone", ts=1.2)
        can(m, 4.8, 4.6, 1.2, 1.9, "#FF8A3A", y=2.4, sides=14)
        can(m, 3.9, 3.8, 1.2, 2.2, "#2FC0B0", y=2.4, sides=14)
        m.plate((0, 2.4, 1.75), star_plate(3.2), 1.3, "#FFD84A", rot=(90, 0, 0))
        m.torus((0, -7, 5.2), 4.5, 1.0, "#FFC62E", rot=(90, 0, 0), sides=13, ring=4, c2="#F08A2A")  # portal
        m.cyl((0, -7, 5.2), 4.3, 0.7, "#8A5CFF", rot=(90, 0, 0), sides=13, bevel=0, tex="glow", smooth=False)
        m.cyl((0, -7, 5.2), 2.4, 1.1, "#7CF4FF", rot=(90, 0, 0), sides=10, bevel=0, tex="glow", smooth=False)
        cube(m, 0, -7, 1, 2.2, 7, 2.6, "#E8623A")
        for a, c in ((-68, "#F0384A"), (-112, "#2FB87A"), (68, "#FFB02E"), (112, "#B050E8")):  # shops
            x, y = 9.2 * math.sin(math.radians(a)), -9.2 * math.cos(math.radians(a))
            turn = math.degrees(math.atan2(y, x)) + 90  # the counter looks at the middle
            u, w = Vector((-x, -y, 0)).normalized(), Vector((y, -x, 0)).normalized()
            cube(m, x, y, 1, 4.4, 4.2, 2.4, "#FFF4DC", rot=(0, 0, turn))
            for i in (-1, 0, 1):  # striped awning
                q = Vector((x, y, 0)) + w * i * 1.6 + u * 0.7
                m.box((q.x, q.y, 4.7), (1.6, 3.8, 0.7), c if i else "#FFFFFF", rot=(-16, 0, turn), bevel=0)
    pal = (("#F8E2B8", "#E8744A"), ("#F0744A", "#FFE0A8"), ("#F25A70", "#FFD0B8"), ("#FFB83A", "#E8623A"), ("#32B8A6", "#F8E2B8"), ("#A860D8", "#FFC8E8"), ("#FFF0D8", "#32B8A6"), ("#E89A5A", "#8A4A6A"))
    k = 0
    for la, n, off in rows:
        for i in range(n):
            k += 1
            lon = off + 360 * i / n
            c, roof = pal[(k * 3 + int(rng.integers(3))) % 8]
            f = rng.random()
            top = {46: 3.4}.get(la, 4.4) + rng.random() * (1.4 if la == 46 else 4.2)
            sx, sy = 5.5 + rng.random() * 1.3, 5.5 + rng.random() * 1.3
            with g.at(la, lon) as m:
                if k % 11 == 4:  # square with a big monster
                    c = MON[k % 6]
                    m.lathe((0, 0, 0), [(3.0, -1.2), (3.2, 1.8), (2.1, 4.4), (0, 5.2)], c, sides=7, c2=shade(c, 1.45), tex="spots", ts=2)
                    eyeball(m, 4.6, 1.9, (0, 0.6, 1), "#3A2A6B")
                    continue
                if f < 0.34 and la != 46:  # stepped tower
                    house(m, 0, 0, -1.3, top * 0.62, sx + 0.4, sy + 0.4, c, roof, k)
                    house(m, 0.3, 0, top * 0.62 - 0.15, min(8.6, top * 1.12), sx * 0.62, sy * 0.62, c, roof, k + 200)
                    top = min(8.6, top * 1.12)
                else:
                    house(m, 0, 0, -1.3, top, sx, sy, c, roof, k)
                    if la == 46:
                        continue
                    if k % 4 == 0:  # water tower
                        can(m, 1.5, 1.6, top - 0.1, top + 1.7, "#B8683A", 0.6, -0.6, 6, tex="wood", ts=3)
                        can(m, 1.9, 0, top + 1.7, top + 2.8, "#5A3A50", 0.6, -0.6, 6)
                        continue
                    if k % 7 == 3:  # billboard
                        b = MON[(k // 7) % 6]
                        cube(m, 0, -0.4, top - 0.2, top + 1.2, 1.2, 1.2, "#5A3A50")
                        q = (0, 0, top + 1.6)
                        m.box(q, (6.4, 1.0, 4.0), "#FFF4DC", rot=(42, 0, 0), bevel=0)
                        m.box(q, (5.6, 1.3, 3.2), b, rot=(42, 0, 0), bevel=0, tex="glow")
                        m.plate(q, star_plate(1.45), 1.6, "#FFFFFF", rot=(42, 0, 0), tex="glow")
                        continue
                if k % 3 == 1:  # antenna with a lamp
                    m.lathe((-1, 0.6, top - 0.1), [(0.7, 0), (0, 3.4)], "#FF4A5A", sides=4, smooth=False, tex="glow")
    g.done()


S.run()
