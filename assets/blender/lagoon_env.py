"""Lagoon world kit: a bright holiday beach. Warm rippled sand below, candy striped parasols, surfboards,
bamboo and beach huts above. White, hot pink, yellow and turquoise only ever sit on things you can stand on or bump into."""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from kit import INK, shade
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

rad = math.radians
S = kit.Set("lagoon_env")
LIGHT = {"h": None}


# ---------------------------------------------------------------------- kit adjustments
class FlatPainter(kit.Painter):
    """Stacking models set LIGHT["h"] so no dark foot shows at every joint."""

    def __init__(self, radius, height):
        super().__init__(radius, LIGHT["h"] or height)
        LIGHT["h"] = None


def _closed_tree(ob, plain=kit._tree):
    """Open sheets have no inside, so they must never hide other faces."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    shut = all(e.is_manifold for e in bm.edges)
    bm.free()
    return plain(ob) if shut else BVHTree.FromPolygons([(0, 0, -999), (1, 0, -999), (0, 1, -999)], [(0, 1, 2)])


def _cull(ob, trees, height):
    """Like the kit's, but faces marked drop = 1 (ends nobody sees, needed only to close the shape) go too."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    lay = bm.faces.layers.int.get("drop")
    buried = {v: any(kit._inside(t, v.co) for t in trees) for v in bm.verts}
    dead = []
    for f in bm.faces:
        sole = f.normal.z < -0.96 and max(v.co.z for v in f.verts) < height * 0.03
        if (lay and f[lay]) or sole or (all(buried[v] for v in f.verts) and all(any(kit._inside(t, p) for t in trees) for p in kit._samples(f))):
            dead.append(f)
    if len(dead) < len(bm.faces):
        bmesh.ops.delete(bm, geom=dead, context="FACES")
    if lay:
        bm.faces.layers.int.remove(lay)
    bm.to_mesh(ob.data)
    bm.free()


kit.Painter, kit._tree, kit._cull = FlatPainter, _closed_tree, _cull


# ---------------------------------------------------------------------- helpers
def last(m):
    return m.pieces[m.current]["parts"][-1]["ob"].data


def count(m):
    return len(m.pieces[m.current]["parts"])


def tilt(m, first, M):
    """Transform every part of the current piece added since index first."""
    for q in m.pieces[m.current]["parts"][first:]:
        q["ob"].data.transform(M)


def turn(x=0, y=0, z=0, at=(0, 0, 0)):
    return Matrix.Translation(at) @ Matrix.Rotation(rad(z), 4, "Z") @ Matrix.Rotation(rad(y), 4, "Y") @ Matrix.Rotation(rad(x), 4, "X")


def aim(d):
    return tuple(math.degrees(a) for a in Vector(d).to_track_quat("Z", "Y").to_euler())


def mesh(m, vs, fs, color, loc=(0, 0, 0), rot=(0, 0, 0), hidden=(), **kw):
    kw.setdefault("smooth", False)
    bm = bmesh.new()
    vv = [bm.verts.new(v) for v in vs]
    lay = bm.faces.layers.int.new("drop")
    for k, f in enumerate(fs):
        f = list(dict.fromkeys(f))
        if len(f) >= 3:
            bm.faces.new([vv[i] for i in f])[lay] = int(k in hidden)
    m._add(bm, loc, rot, color, **kw)


def loft(m, rings, color, caps=(True, True), **kw):
    """Closed skin over rings of points (all the same length, or one point = a tip). caps False = that end is never seen."""
    vs, start, fs = [], [], []
    for r in rings:
        start.append(len(vs))
        vs += [tuple(p) for p in r]
    n = max(len(r) for r in rings)
    for k in range(len(rings) - 1):
        a, b, na, nb = start[k], start[k + 1], len(rings[k]), len(rings[k + 1])
        for i in range(n):
            j = (i + 1) % n
            fs.append([a + i % na, a + j % na, b + j % nb, b + i % nb])
    hidden = []
    for end, show in ((0, caps[0]), (-1, caps[1])):
        if len(rings[end]) > 2:
            if not show:
                hidden.append(len(fs))
            f = [start[end] + i for i in range(len(rings[end]))]
            fs.append(f[::-1] if end == 0 else f)
    mesh(m, vs, fs, color, hidden=hidden, **kw)


def skin(m, rings, cols, per=1, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Open striped skin over anticlockwise rings: outside from bottom to top, then down the inside.
    cols = [(color, c2), ...], per = points per stripe."""
    kw.setdefault("smooth", False)
    n = len(rings[0])
    R = Euler([rad(a) for a in rot]).to_matrix()
    for ci, (c, c2) in enumerate(cols):
        bm = bmesh.new()
        rows = [[bm.verts.new(p) for p in r] for r in rings]
        for a, b in zip(rows, rows[1:]):
            for i in range(n):
                if (i // per) % len(cols) == ci:
                    j = (i + 1) % n
                    bm.faces.new(list(dict.fromkeys((a[i], a[j], b[j], b[i]))))
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.normal_update()
        want = [R @ f.normal for f in bm.faces]
        m._add(bm, loc, rot, c, c2=c2, **kw)
        me = last(m)
        b = bmesh.new()
        b.from_mesh(me)
        b.normal_update()
        for f, w in zip(b.faces, want):
            if f.normal.dot(w) < 0:
                f.normal_flip()
        b.to_mesh(me)
        b.free()


def flat(m, pts, color, want=(0, 0, 1), **kw):
    """One painted polygon facing want."""
    mesh(m, pts, [list(range(len(pts)))], color, **kw)
    face(m, want)


def face(m, want):
    """Turn every face of the last part towards want."""
    bm = bmesh.new()
    bm.from_mesh(last(m))
    bm.normal_update()
    for f in bm.faces:
        if f.normal.dot(Vector(want)) < 0:
            f.normal_flip()
    bm.to_mesh(last(m))
    bm.free()


def at(poly, z):
    return [(x, y, z) for x, y in poly]


def decal(m, poly, z, color, **kw):
    flat(m, at(poly, z), color, **kw)


def inset(poly, d):
    """Move every side of an anticlockwise outline inwards by d (one number, or one per side)."""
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


def ngon(n, r, spin=0.0, cx=0.0, cy=0.0, ry=None):
    return [(cx + r * math.cos(2 * math.pi * i / n + rad(spin)), cy + (ry or r) * math.sin(2 * math.pi * i / n + rad(spin))) for i in range(n)]


def scaled(poly, k):
    return [(x * k, y * k) for x, y in poly]


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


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


def lobes(n, R, depth=0.1, k=3, square=0.0, phase=0.5):
    """Scalloped outline: n rounded lobes of k points. square = 0 round, 3 to 5 = rounded square."""
    pts = []
    for i in range(n * k):
        a, t = 2 * math.pi * (i / k + phase) / n, (i % k) / k
        r = R * (1 - depth * (1 - math.sin(math.pi * t)))
        if square:
            r /= (abs(math.cos(a)) ** square + abs(math.sin(a)) ** square) ** (1 / square)
        pts.append((math.cos(a) * r, math.sin(a) * r))
    return pts


def prism(m, poly, z0, z1, color, ch=0.0, foot=0.0, bottom=True, **kw):
    """Upright slab with this outline. ch = chamfer around the top, foot = how far the bottom is pulled in."""
    rings = [at(inset(poly, foot) if foot else poly, z0)]
    rings += [at(poly, z1 - ch), at(inset(poly, ch), z1)] if ch else [at(poly, z1)]
    loft(m, rings, color, caps=(bottom, True), **kw)


def block(m, c, s, color, ch=0.09, rot=(0, 0, 0), **kw):
    """Box with only its top edges chamfered (20 triangles). ch=0 = plain box (12)."""
    x, y, z = s[0] / 2, s[1] / 2, s[2] / 2
    prism(m, rect(-x, x, -y, y), -z, z, color, ch=ch, loc=c, rot=rot, **kw)


def turned(m, loc, prof, color, sides=8, rot=(0, 0, 0), caps=(True, True), spin=0.0, **kw):
    """Closed lathe: prof = (radius, z) from bottom to top, radius 0 = tip."""
    loft(m, [at(ngon(sides, r, spin), z) if r > 1e-3 else [(0, 0, z)] for r, z in prof], color, caps=caps, loc=loc, rot=rot, **kw)


def deck(m, outline, z, bands, hub=None, **kw):
    """Level standing surface of inlaid colours that never overlap.
    bands = [(outer k, inner k, [(color, c2), ...], points per colour)], hub = (k, color, c2)."""
    for ko, ki, cols, per in bands:
        skin(m, [at(scaled(outline, ko), z), at(scaled(outline, ki), z)], cols, per, **kw)
    if hub:
        decal(m, scaled(outline, hub[0]), z, hub[1], c2=hub[2], **kw)


def orb(m, loc, r, color, u=8, v=6, rot=(0, 0, 0), **kw):
    r = (r, r, r) if not hasattr(r, "__len__") else r
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1)
    bmesh.ops.scale(bm, vec=r, verts=bm.verts)
    m._add(bm, loc, rot, color, **kw)


def ball(m, loc, r, cols, u=12, v=5, per=2, rot=(0, 0, 0), **kw):
    """Beach ball: striped from pole to pole."""
    rings = [at(ngon(u, max(r * math.sin(math.pi * i / v), 0.02)), -r * math.cos(math.pi * i / v)) for i in range(v + 1)]
    skin(m, rings, cols, per, loc=loc, rot=rot, **kw)


def bead(m, p, r, color, n=(0, 0, 1), h=0.5, sides=6, tex="glow", **kw):
    """Low cone stuck on a surface: dot, pebble, rivet, barnacle."""
    n = Vector(n).normalized()
    q = n.to_track_quat("Z", "Y").to_matrix()
    ring = [tuple(q @ Vector((r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), -r * 0.2)) + Vector(p)) for i in range(sides)]
    loft(m, [ring, [tuple(Vector(p) + n * r * h)]], color, caps=(False, False), tex=tex, **kw)


def rope(m, pts, radii, color, sides=6, steps=2, caps=(True, True), **kw):
    """Smooth tube through points. The ring frame is carried along, so bends do not pinch. Radius 0 = pointed end."""
    pts = [Vector(p) for p in pts]
    radii = [radii] * len(pts) if not hasattr(radii, "__len__") else list(radii)
    P, R = [], []
    for i in range(len(pts) - 1):
        p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for k in range(steps):
            t = k / steps
            P.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t**3))
            R.append(radii[i] + (radii[i + 1] - radii[i]) * t)
    P.append(pts[-1])
    R.append(radii[-1])
    rings, x = [], None
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        if x is None:
            x = d.cross(Vector((0.013, 0.021, 1)))
        x = (x - d * x.dot(d)).normalized()
        y = d.cross(x)
        rings.append([tuple(p)] if R[i] < 0.02 else [tuple(p + (x * math.cos(2 * math.pi * j / sides) + y * math.sin(2 * math.pi * j / sides)) * R[i]) for j in range(sides)])
    loft(m, rings, color, caps=caps, **kw)


def ringarc(m, R, r, a0, a1, segs, z, color, ring=6, squash=1.0, **kw):
    """Piece of a lying torus, for striped rings."""
    rings = []
    for i in range(segs + 1):
        a = rad(a0 + (a1 - a0) * i / segs)
        rings.append([((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), z + r * squash * math.sin(b)) for b in (2 * math.pi * (j + 0.5) / ring for j in range(ring))])
    loft(m, rings, color, caps=(False, False), **kw)


def star(m, p, r, h, color, spin=0, n=5, inner=0.42, up=(0, 0, 1), **kw):
    """Raised star or starfish lying on a surface."""
    q = Vector(up).normalized().to_track_quat("Z", "Y").to_matrix()
    T = lambda x, y, z: tuple(q @ Vector((x, y, z)) + Vector(p))
    ring = [T(math.cos(a) * k, math.sin(a) * k, 0) for a, k in ((rad(spin) + math.pi * i / n, r if i % 2 == 0 else r * inner) for i in range(2 * n))]
    loft(m, [ring, [T(0, 0, h)]], color, caps=(False, False), **kw)


def starpts(n, r0, r1, spin=90.0, cx=0.0, cy=0.0):
    return [(cx + (r0 if i % 2 == 0 else r1) * math.cos(math.pi * i / n + rad(spin)), cy + (r0 if i % 2 == 0 else r1) * math.sin(math.pi * i / n + rad(spin))) for i in range(2 * n)]


def chevron(x, y, w, h, t, d=1):
    """Arrow head pointing along d * X."""
    p = [(x + d * h / 2, y), (x - d * h / 2, y + w / 2), (x - d * (h / 2 + t), y + w / 2), (x + d * (h / 2 - t), y), (x - d * (h / 2 + t), y - w / 2), (x - d * h / 2, y - w / 2)]
    return p if d < 0 else p[::-1]


def mound(m, r, h, color, c2, n=9, cx=0.0, cy=0.0, sy=1.0, seed=1, **kw):
    """Heap of sand or rock to stand things in."""
    o = blob(0, 0, r, r * sy, n, seed, 0.07)
    move = lambda k, z: [(x * k + cx, y * k + cy, z) for x, y in o]
    kw.setdefault("tex", "bone")
    loft(m, [move(1, 0), move(0.82, h * 0.6), move(0.42, h)], color, caps=(False, True), c2=c2, **kw)


def ridge(m, pts, w, h, z, lit, dark, **kw):
    """Low ripple along pts (x, y), pointed at both ends: a bright and a dark slope."""
    P = [Vector(p) for p in pts]
    pts = []
    for i in range(len(P) - 1):  # smooth bends
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        pts += [p1, (p1 + p2) * 0.5625 - (p0 + p3) * 0.0625]
    pts = [tuple(p) for p in pts + [P[-1]]]
    L, C, R, n = [], [], [], len(pts)
    for i, p in enumerate(pts):
        a, b = Vector(pts[max(i - 1, 0)]), Vector(pts[min(i + 1, n - 1)])
        d = (b - a).normalized()
        k = w * math.sin(math.pi * i / (n - 1)) if 0 < i < n - 1 else 0.02
        L.append((p[0] - d.y * k, p[1] + d.x * k, z - 0.01))
        C.append((p[0], p[1], z + (h if 0 < i < n - 1 else 0)))
        R.append((p[0] + d.y * k * 0.6, p[1] - d.x * k * 0.6, z - 0.01))
    for a, b, (c, c2) in ((L, C, lit), (C, R, dark)):
        mesh(m, a + b, [[i, i + 1, n + i + 1, n + i] for i in range(n - 1)], c, c2=c2, **{**kw, "smooth": True})
        face(m, (0, 0, 1))


def leaf(m, base, yaw, L, W, lift, droop, color, c2, n=4, prof=(0.35, 1.0, 0.95, 0.6), fold=0.35, **kw):
    """Arching leaf, closed on both sides: 8 tris a step."""
    d, s = Vector((math.cos(rad(yaw)), math.sin(rad(yaw)), 0)), Vector((-math.sin(rad(yaw)), math.cos(rad(yaw)), 0))
    rings, up = [], Vector((0, 0, 1))
    for i in range(n):
        t = i / n
        c = Vector(base) + d * L * t * (1 - 0.18 * t * droop / L) + up * (lift * math.sin(math.pi * t * 0.8) - droop * t * t)
        w = W * prof[i]
        rings.append([tuple(c + s * w - up * w * fold), tuple(c), tuple(c - s * w - up * w * fold), tuple(c - up * (0.12 + w * fold * 0.9))][::-1])
    rings.append([tuple(Vector(base) + d * L * (1 - 0.18 * droop / L) + up * (lift * math.sin(math.pi * 0.8) - droop))])
    kw.setdefault("tex", "leaf")
    loft(m, rings, color, c2=c2, **kw)


def cloth(m, rows, off, color, **kw):
    """Closed thin sheet over a grid of points. off = thickness vector."""
    n, k = len(rows[0]), len(rows)
    vs = [tuple(p) for r in rows for p in r]
    N = len(vs)
    vs += [tuple(Vector(p) + Vector(off)) for p in vs]
    fs = []
    for a in range(k - 1):
        for b in range(n - 1):
            q = [a * n + b, a * n + b + 1, (a + 1) * n + b + 1, (a + 1) * n + b]
            fs += [q, [i + N for i in q[::-1]]]
    rim = [i for i in range(n)] + [a * n + n - 1 for a in range(1, k)] + [(k - 1) * n + b for b in range(n - 2, -1, -1)] + [a * n for a in range(k - 2, 0, -1)]
    fs += [[p, q, q + N, p + N] for p, q in zip(rim, rim[1:] + rim[:1])]
    mesh(m, vs, fs, color, **kw)


def shards(outline, seeds, gap):
    """Cut a convex outline into one cell per seed (Voronoi), leaving a gap between the cells."""
    cells = []
    for i, s in enumerate(seeds):
        poly = [Vector(p) for p in outline]
        for j, t in enumerate(seeds):
            if i == j:
                continue
            nrm = (Vector(t) - Vector(s)).normalized()
            d = nrm.dot((Vector(s) + Vector(t)) / 2) - gap / 2
            new = []
            for a, b in zip(poly, poly[1:] + poly[:1]):
                da, db = nrm.dot(a) - d, nrm.dot(b) - d
                if da <= 0:
                    new.append(a)
                if (da < 0) != (db < 0):
                    new.append(a + (b - a) * (da / (da - db)))
            poly = new
            if len(poly) < 3:
                break
        cells.append([tuple(p) for k, p in enumerate(poly) if (p - poly[k - 1]).length > 0.18])
    return cells


SAND, SAND2 = "#F0CB82", "#D39A54"
WHITE, WHITE2 = "#FFF9EE", "#CFE6EE"
TURQ, TURQ2 = "#2FD3D0", "#1490BE"
PINK, PINK2 = "#FF5A92", "#C8267E"
YEL, YEL2 = "#FFD23A", "#F08A1E"
ORANGE, ORANGE2 = "#FF8A35", "#DE4428"
LIME, LIME2 = "#5CCB45", "#17884E"
BAMBOO, BAMBOO2 = "#F2D467", "#B98A2C"
WOOD, WOOD2 = "#C88448", "#7C4022"


# ---------------------------------------------------------------------- ground
@S.model(tris=300, res=1024)
def LagoonTile(m):
    """Calm golden sand with wind ripples, evenly sprinkled. Everything stays off the edges, so any edge meets any other."""
    m.piece("Body")
    block(m, (0, 0, 0.99), (32, 32, 1.98), "#D8B06A", ch=0, tex="bone", c2="#CBA05C", ts=3)
    decal(m, rect(-16, 16, -16, 16), 2.0, "#D8B06A", tex="bone", c2="#CBA05C", ts=3)  # own sheet: no painted highlight along the seams
    lit, dark = ("#DBB46E", "#D8B06A"), ("#D0A764", "#CBA260")
    for x, y, L, a, w in ((-9.5, 10.5, 9, 12, 1.0), (3.5, 11.8, 8, -14, 0.9), (11.2, 6.0, 7, 20, 0.9), (-2.5, 4.2, 9, 6, 1.0), (-11.2, 0.6, 7, -16, 0.9), (6.4, -1.8, 9, 10, 1.0), (-4.6, -5.6, 8, -8, 0.9), (10.6, -9.4, 7, -12, 0.9), (-10.4, -11.2, 7, 14, 0.9), (1.6, -11.8, 7, 6, 0.8)):
        c, s = math.cos(rad(a)), math.sin(rad(a))  # short wind ripples, evenly spread
        ridge(m, [(x + u * L * c - v * s, y + u * L * s + v * c) for u, v in ((-0.5, 0), (0, 0.7), (0.5, -0.1))], w * 1.5, 0.12, 2.0, lit, dark, tex="bone", ts=3)
    for x, y, r, spin, c, c2 in ((-5.6, 13.6, 0.8, 20, "#D98C62", "#BE6E50"), (13.0, -2.4, 0.7, 50, "#DA95A0", "#BC7488")):
        star(m, (x, y, 2.0), r, 0.2, c, spin=spin, tex="spots", c2=c2, ts=5)
    for x, y, r in ((8.4, 9.2, 0.3), (-13.4, 5.6, 0.34), (-7.4, -1.8, 0.28), (2.2, 1.0, 0.3), (5.6, -7.2, 0.34), (-13.0, -6.4, 0.28), (12.8, 13.2, 0.3), (-2.8, -14.0, 0.32)):
        bead(m, (x, y, 2.0), r, "#EBD8B4", h=0.6, sides=5, tex="shell", c2="#D9A98C")


@S.model(tris=500)
def LagoonWall(m):
    """Row of striped beach huts, one third of the wall each, so copies carry the row on."""
    m.piece("Body")
    block(m, (0, 0, 0.45), (16, 5, 0.9), "#EFC98A", ch=0, tex="wood", c2="#B97E46", ts=2)
    huts = [(-5.333, PINK, PINK2), (0.0, YEL, YEL2), (5.333, TURQ, TURQ2)]
    for k, (cx, c, c2) in enumerate(huts):
        w, e, p, y = 2.42, 5.6, 8.35, 1.95
        front = [(cx - w, 0.9), (cx + w, 0.9), (cx + w, e), (cx, p), (cx - w, e)]
        loft(m, [[(x, -y, z) for x, z in front], [(x, y, z) for x, z in front]], WHITE, tex="wood", c2=WHITE2, ts=2)
        roof = [(cx - 2.66, 5.5), (cx, 8.55), (cx + 2.66, 5.5), (cx + 2.66, 5.95), (cx, 9.0), (cx - 2.66, 5.95)]
        loft(m, [[(x, -2.5, z) for x, z in roof], [(x, 2.5, z) for x, z in roof]], c, tex="wood", c2=c2, ts=1.6)
        for s in (-1, 1):  # white bands down both slopes
            for a in (-1.5, 0.35):
                flat(m, [(cx, a, 9.03), (cx + s * 2.66, a, 5.98), (cx + s * 2.66, a + 1.0, 5.98), (cx, a + 1.0, 9.03)], WHITE, want=(s, 0, 1), tex="wood", c2=WHITE2, ts=2)
            x0, x1 = sorted((s * 2.42, s * 1.75))
            top = lambda x: p - abs(x) * (p - e) / w
            flat(m, [(cx + x0, y + 0.04, 0.9), (cx + x1, y + 0.04, 0.9), (cx + x1, y + 0.04, top(x1)), (cx + x0, y + 0.04, top(x0))], c, want=(0, 1, 0), tex="wood", c2=c2, ts=2)
        door = [(cx - 1.1, 0.9), (cx + 1.1, 0.9), (cx + 1.1, 4.3), (cx + 0.7, 4.9), (cx - 0.7, 4.9), (cx - 1.1, 4.3)]
        loft(m, [[(x, 1.9, z) for x, z in door], [(x, 2.15, z) for x, z in door]], c, caps=(False, True), tex="wood", c2=c2, ts=1.5)
        bead(m, (cx + 0.7, 2.16, 2.8), 0.2, WHITE, n=(0, 1, 0), h=0.8, sides=5)
        if k == 1:
            star(m, (cx, 1.98, 6.4), 0.95, 0.3, PINK, spin=90, up=(0, 1, 0), tex="skin", c2=PINK2)
        else:
            flat(m, [(cx + a, 2.0, 6.25 + b) for a, b in ngon(8, 0.72)], c, want=(0, 1, 0), tex="wood", c2=c2)
            flat(m, [(cx + a, 2.04, 6.25 + b) for a, b in ngon(8, 0.46)], "#2B6E9E", want=(0, 1, 0), tex="glow")
    loft(m, [[(x, 1.9, 0), (x, 2.45, h), (x, 2.75, h * 0.7), (x, d, 0)][::-1] for x, h, d in ((-8, 0.55, 2.9), (-4.6, 1.0, 3.1), (-1.4, 0.45, 2.85), (2.3, 1.1, 3.1), (5.2, 0.5, 2.9), (8, 0.55, 2.9))], SAND, caps=(False, False), tex="bone", c2=SAND2, ts=2)


# ---------------------------------------------------------------------- platforms
@S.model(tris=500)
def LagoonCap(m):
    """Giant beach parasol pulled flat: pink and white wedges with a scalloped valance."""
    m.piece("Body")
    o = lobes(8, 6.1, 0.0, k=2, square=4.0, phase=0)
    cols = [(PINK, PINK2), (WHITE, "#FFC9DA")]
    prism(m, ngon(10, 4.5), 0, 1.6, BAMBOO, tex="wood", c2=BAMBOO2)
    fr = lobes(16, 6.1, 0.0, k=2, square=4.0, phase=0)
    low = [(x * 0.995, y * 0.995, 1.75 if i % 4 in (1, 3) else (2.15 if i % 4 == 0 else 1.55)) for i, (x, y) in enumerate(fr)]
    skin(m, [at(scaled(fr, 0.9), 2.1), low], [("#E9A2B6", "#A84A86")], 1, tex="cloth")
    skin(m, [low, at(fr, 2.62), at(scaled(fr, 0.95), 3.0)], cols, 4, tex="cloth")
    c = ngon(32, 1.0)
    skin(m, [at(scaled(fr, 0.95), 3.0), at(scaled(c, 1.7), 3.0)], cols, 4, tex="cloth")
    skin(m, [at(ngon(16, 1.7), 3.0), at(ngon(16, 0.9), 3.0)], [(YEL, YEL2)], 1, tex="cloth")
    decal(m, ngon(16, 0.9), 3.0, WHITE, tex="cloth", c2=YEL)
    skin(m, [at(scaled(ngon(10, 1), 4.3), 1.3), at(scaled(ngon(10, 1), 5.6), 2.2)], [("#E9A2B6", "#A84A86")], 1, tex="cloth")


@S.model(tris=250)
def LagoonColumn(m):
    """Bundle of giant bamboo tied with rope."""
    LIGHT["h"] = 0.01
    m.piece("Body")
    o = lobes(8, 4.4, 0.2, k=3)
    skin(m, [at(o, 0), at(o, 2.35), at(scaled(o, 1.05), 2.6), at(o, 2.85), at(o, 8)], [(BAMBOO, BAMBOO2), ("#C9DB5C", "#6E9A34"), (BAMBOO, "#C8983A")], 3, tex="wood", ts=0.8)
    decal(m, o, 8, BAMBOO, tex="wood", c2=BAMBOO2)
    b = ngon(8, 4.7, 22.5)
    skin(m, [at(scaled(b, 0.9), 5.0), at(b, 5.15), at(b, 6.25), at(scaled(b, 0.9), 6.4)], [(ORANGE, ORANGE2)], 1, tex="cloth")


@S.model(tris=800, res=1024)
def LagoonTower(m):
    """Tiki bar deck: turquoise planks with a hibiscus, thatch skirt, bamboo walls, a pineapple on every corner."""
    m.piece("Body")
    o = lobes(16, 5.9, 0.1, k=2, square=6)
    skin(m, [at(o, 0), at(o, 4.6)], [(BAMBOO, BAMBOO2), ("#E2BD52", "#A87A28")], 2, tex="wood")
    b = lobes(8, 6.15, 0, k=2, square=6)
    skin(m, [at(scaled(b, 0.9), 1.3), at(b, 1.4), at(b, 2.2), at(scaled(b, 0.9), 2.3)], [(PINK, PINK2)], 1, tex="cloth")
    t = lobes(16, 7.0, 0, k=2, square=6, phase=0)
    tip = [(x * (1.03 if i % 2 else 0.99), y * (1.03 if i % 2 else 0.99), 2.7 if i % 2 else 3.9) for i, (x, y) in enumerate(t)]
    skin(m, [at(scaled(t, 0.84), 4.4), tip], [("#B98A3C", "#7C5426")], 1, tex="fur")
    skin(m, [tip, at(scaled(t, 0.97), 5.3)], [("#F4CE62", "#CB8B2E")], 1, tex="fur", ts=1.2)
    decal(m, rect(-6.8, 6.8, -6.6, 6.6), 5.45, "#1A7F9C", tex="wood", c2=TURQ2)  # seen through the gaps
    q, w = random.Random(4), 14 / 8
    for i in range(8):
        c, c2 = ((TURQ, TURQ2), ("#7FEADD", "#2BB3C4"))[i % 2]
        block(m, (-7 + w * (i + 0.5), 0, 5.6), (w - 0.1, 13.5 + q.uniform(0, 0.5), 0.8), c, tex="wood", c2=c2, ts=1.2)
    for i in range(5):
        a = rad(90 + 72 * i)
        R = lambda x, y: (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))
        decal(m, [R(*p) for p in ((0.4, 0), (1.7, -1.25), (3.1, -1.3), (3.75, -0.3), (3.6, 0.5), (3.0, 1.25), (1.7, 1.15))], 6.04 + 0.012 * i, PINK if i % 2 else "#FF77A6", tex="skin", c2=PINK2)
    decal(m, ngon(8, 0.95), 6.13, YEL, tex="skin", c2=YEL2)
    for sx, sy in ((-1, 1), (1, -1), (1, 1), (-1, -1)):
        x, y = sx * 6.0, sy * 6.0
        orb(m, (x, y, 6.75), (0.8, 0.8, 1.0), YEL, u=7, v=4, tex="scales", c2=ORANGE2, ts=2.2)
        for k in range(3):
            a = rad(120 * k + 30)
            m.cone((x + math.cos(a) * 0.3, y + math.sin(a) * 0.3, 8.0), 0.34, 1.1, LIME, rot=aim((math.cos(a) * 0.5, math.sin(a) * 0.5, 1)), sides=4, smooth=False, tex="leaf", c2=LIME2)


@S.model(tris=500)
def LagoonBouncer(m):
    """Swim ring with a beach ball bulging out of it."""
    m.piece("Body")
    for i in range(8):
        c, c2 = ((TURQ, TURQ2), (WHITE, WHITE2))[i % 2]
        ringarc(m, 3.0, 1.0, i * 45, i * 45 + 45, 2, 0.95, c, ring=7, squash=0.95, tex="skin", c2=c2, smooth=True)
    decal(m, ngon(10, 2.5), 0.3, "#1D78A6", tex="goo", c2="#145A8C")
    m.piece("Extra", joint=(0, 0, 0.6))
    o = ngon(12, 1.0)
    cols = [(PINK, PINK2), (WHITE, WHITE2), (YEL, YEL2), (WHITE, WHITE2), ("#5C8CFF", "#3A48D8"), (WHITE, WHITE2)]
    skin(m, [at(scaled(o, k), z) for k, z in ((1.9, 0.6), (2.35, 1.5), (2.3, 2.2), (1.95, 2.75), (1.5, 3.0))], cols, 2, tex="skin")
    deck(m, o, 3.0, [(1.5, 0.5, cols, 2)], hub=(0.5, ORANGE, ORANGE2), tex="skin")
    decal(m, scaled(o, 1.9)[::-1], 0.6, WHITE)
    last(m).flip_normals()


def boardpts(L, W, n=5):
    """Surfboard outline along +X, pointed nose, rounded tail, anticlockwise."""
    half = [(-0.5, 0.17), (-0.44, 0.32), (-0.2, 0.46), (0.08, 0.5), (0.3, 0.38), (0.43, 0.2)]
    return [(x * L, -y * W) for x, y in half] + [(0.5 * L, 0)] + [(x * L, y * W) for x, y in half[::-1]]


@S.model(tris=400)
def LagoonMover(m):
    """Three surfboards lashed to bamboo poles, arrows both ways."""
    m.piece("Body")
    looks = [(YEL, YEL2, PINK), (WHITE, WHITE2, TURQ), (ORANGE, ORANGE2, WHITE)]
    for i, (c, c2, s) in enumerate(looks):
        y, d = (i - 1) * 2.67, (1, -1, 1)[i]
        o = [(x * d, yy * d + y) for x, yy in boardpts(12, 2.62)]
        loft(m, [at(inset(o, 0.3), 1.1), at(o, 1.55), at(inset(o, 0.12), 2.0)], c, caps=(False, True), tex="skin", c2=c2)
        z = 2.03
        for e in (-1, 1):
            decal(m, chevron(e * 3.5, y, 1.7, 1.0, 0.6, e), z, s, tex="skin")
            decal(m, chevron(e * 2.1, y, 1.7, 1.0, 0.6, e), z, s, tex="skin")
        decal(m, rect(-0.9, 0.9, y - 1.2, y + 1.2), z, s, tex="skin")
    for x in (-3.0, 3.0):
        turned(m, (x, 0, 0.62), [(0.6, -3.9), (0.6, 3.9)], BAMBOO, sides=7, rot=(90, 0, 0), tex="wood", c2=BAMBOO2)
        for y in (-1.33, 1.33):
            block(m, (x, y, 1.5), (0.7, 0.5, 0.75), WOOD, ch=0, tex="cloth", c2=WOOD2)


@S.model(tris=350)
def LagoonCrumble(m):
    """Giant sun-bleached sand dollar, split in pieces."""
    m.piece("Body")
    o = lobes(12, 4.0, 0.0, k=1, square=3.2)
    seeds = [(0.2, 0.3), (2.6, 1.9), (0.1, 3.0), (-2.5, 2.1), (-3.0, -0.8), (-1.5, -2.8), (1.5, -2.6), (3.1, -0.6)]
    for i, cell in enumerate(shards(o, seeds, 0.36)):
        c, c2 = (("#FFD7CE", "#F08C96"), ("#FFC2BC", "#E0708C"), ("#FFE9DC", "#F4A09A"))[i % 3]
        z = 2.0 - (0.0, 0.05, 0.0, 0.07, 0.03, 0.0, 0.06, 0.0)[i]
        loft(m, [at(cell, 0.7 + 0.12 * (i % 3)), at(cell, z - 0.2), at(inset(cell, 0.16), z)], c, tex="stone", c2=c2, ts=1.2)
    k = ngon(9, 3.3)
    loft(m, [at(scaled(k, 0.8), 0), at(scaled(k, 1.08), 1.2)], "#B5486A", tex="bone", c2="#7A2458")
    for x, y in ((2.8, 2.8), (-2.8, 2.7), (-2.8, -2.7), (2.8, -2.7)):
        turned(m, (x, y, 0), [(0.7, 0), (0.45, 1.0)], SAND, sides=6, tex="bone", c2=SAND2)


@S.model(tris=800)
def LagoonCannon(m):
    """Giant sand bucket on a beach cart with orange slice wheels. Aims forward and up."""
    m.piece("Body")
    block(m, (0, -0.4, 1.4), (4.9, 6.6, 1.0), TURQ, tex="wood", c2=TURQ2)
    for s in (-1, 1):
        cheek = [(-3.2, 1.2), (2.7, 1.2), (2.9, 2.3), (1.0, 4.1), (-1.0, 4.1), (-3.0, 2.4)]
        m.plate((s * 2.7, 0, 0), cheek, 0.6, WHITE, rot=(0, 0, 90), tex="wood", c2=WHITE2)
        turned(m, (s * 2.75, 0.1, 3.4), [(0.62, -0.5), (0.62, 0.5)], YEL, sides=8, rot=(0, 90, 0), tex="metal", c2=YEL2)
        for y, R in ((1.9, 1.75), (-2.3, 1.5)):
            wx = s * 3.35
            turned(m, (wx, y, R), [(R, -0.35), (R, 0.35)], ORANGE, sides=12, rot=(0, 90, 0), tex="skin", c2=ORANGE2)
            f = lambda r, k=0: [(wx + s * (0.38 + k), y + a, R + b) for a, b in ngon(12, r)]
            flat(m, f(R * 0.88), "#FFF0CC", want=(s, 0, 0), tex="skin", c2=YEL)
            P = f(R * 0.78, 0.03)
            mesh(m, sum(([(wx + s * 0.41, y + (P[j][1] - y) * 0.12 + (P[(j + 1) % 12][1] - y) * 0.12, R + (P[j][2] - R) * 0.12 + (P[(j + 1) % 12][2] - R) * 0.12), P[j], P[(j + 1) % 12]] for j in range(0, 12, 2)), []), [[3 * j, 3 * j + 1, 3 * j + 2] for j in range(6)], "#FF9E3D", tex="skin", c2=ORANGE)
            face(m, (s, 0, 0))
    m.piece("Head", joint=(0, 0.1, 3.4))
    J, rot = (0, 0.1, 3.4), (-42, 0, 0)
    c = ngon(16, 1.0)
    R = lambda *q: [at(scaled(c, r), z) for r, z in q]
    decal(m, scaled(c, 1.5)[::-1], -2.3, PINK, loc=J, rot=rot, want=(0, -1, -1), tex="skin", c2=PINK2)
    skin(m, R((1.5, -2.3), (1.98, 0.2)), [(PINK, PINK2), ("#FF86AE", PINK)], 2, loc=J, rot=rot, tex="skin")
    skin(m, R((1.98, 0.2), (2.18, 1.3)), [(WHITE, WHITE2)], 1, loc=J, rot=rot, tex="skin")
    skin(m, R((2.18, 1.3), (2.42, 2.6)), [(PINK, PINK2), ("#FF86AE", PINK)], 2, loc=J, rot=rot, tex="skin")
    skin(m, R((2.4, 2.5), (2.85, 2.7), (2.85, 3.15), (2.3, 3.2)), [(YEL, YEL2)], 1, loc=J, rot=rot, tex="skin")
    skin(m, R((2.3, 3.2), (1.75, 0.2)), [("#D83C86", "#8E1E74")], 1, loc=J, rot=rot, tex="skin")
    decal(m, scaled(c, 1.77), 0.25, SAND, loc=J, rot=rot, want=(0, 1, 1), tex="bone", c2=SAND2)
    first = count(m)
    star(m, (0, -2.12, 0.75), 0.9, 0.25, YEL, spin=90, up=(0, -1, 0.15), tex="skin", c2=YEL2)
    rope(m, [(-2.75, 0, 2.6), (-2.7, -1.6, 1.7), (0, -3.1, 0.9), (2.7, -1.6, 1.7), (2.75, 0, 2.6)], 0.22, WHITE, sides=5, tex="skin", c2=WHITE2)
    tilt(m, first, turn(x=-42, at=J))


# ---------------------------------------------------------------------- props
@S.model(tris=500)
def LagoonPropPalm(m):
    """Leaning coconut palm."""
    m.piece("Body")
    P = [(-1.1, 0, 0.2), (-0.95, 0, 1.7), (-0.6, 0, 3.2), (-0.1, 0.05, 4.7), (0.4, 0.1, 6.2), (0.85, 0.15, 7.6), (1.15, 0.2, 9.0)]
    rings = []
    for i, p in enumerate(P):
        r = 0.95 - i * 0.07
        t = (i - 2.5) * 0.02 + 0.05
        ring = lambda q, dz: [(p[0] + x, p[1] + y, p[2] + dz - x * 0.25) for x, y in ngon(7, q)]
        rings += [ring(r * 1.08, 0), ring(r * 0.8, 0.02)] if 0 < i < 6 else [ring(r, 0)]
    loft(m, rings, "#D9A25E", tex="wood", c2="#8C5530", ts=0.8)
    top = (1.15, 0.2, 9.0)
    for i in range(8):
        leaf(m, (top[0], top[1], top[2] + 0.1 * (i % 2)), 45 * i + 12, (5.6, 4.8)[i % 2], 0.92, 1.9 if i % 2 else 1.3, 2.2 if i % 2 else 3.0, (LIME, "#86DE4C")[i % 2], LIME2, prof=(0.3, 1.0, 1.0, 0.65), ts=1.1)
    for a in (40, 160, 280):
        orb(m, (top[0] + 0.72 * math.cos(rad(a)), top[1] + 0.72 * math.sin(rad(a)), 8.5), 0.56, "#A0612F", u=6, v=4, tex="fur", c2="#5E3018")
    mound(m, 2.6, 0.9, SAND, SAND2, cx=-0.6)


@S.model(tris=500)
def LagoonPropTiki(m):
    """Carved smiling tiki post with a leaf crown and a flower garland."""
    m.piece("Body")
    o = lobes(8, 1.0, 0.0, k=1, square=3.4)
    R = lambda *q: [at(scaled(o, r), z) for r, z in q]
    loft(m, R((1.55, 0.2), (1.75, 1.0), (1.6, 1.9)), WOOD, caps=(False, False), tex="wood", c2=WOOD2)
    loft(m, R((1.5, 1.8), (1.95, 2.3), (2.0, 4.6), (1.85, 5.4), (1.6, 5.7)), "#DB9A55", tex="wood", c2=WOOD2)
    loft(m, R((1.55, 5.6), (1.9, 5.9), (1.75, 6.5)), TURQ, tex="wood", c2=TURQ2)
    m.plate((0, 1.95, 0), [(-1.55, 5.05), (-0.9, 5.4), (0, 5.1), (0.9, 5.4), (1.55, 5.05), (0.9, 5.05), (0, 4.75), (-0.9, 5.05)], 0.45, WOOD, tex="wood", c2=WOOD2)
    m.box((0, 2.1, 3.95), (0.75, 0.8, 1.1), WOOD, bevel=0, taper=0.7, tex="wood", c2=WOOD2)
    for s in (-1, 1):
        m.plate((s * 0.95, 2.0, 4.0), [(-0.55, 0), (-0.38, 0.55), (0, 0.78), (0.38, 0.55), (0.55, 0), (0.3, 0), (0.18, 0.3), (0, 0.42), (-0.18, 0.3), (-0.3, 0)], 0.25, WHITE, tex="skin", c2=WHITE2)
    m.plate((0, 1.95, 0), [(-1.35, 3.35), (-0.9, 2.5), (0.9, 2.5), (1.35, 3.35), (0.6, 3.1), (-0.6, 3.1)], 0.4, "#8E2F4A", tex="skin", c2="#5E1E3E")
    for x in (-0.6, 0, 0.6):
        m.box((x, 2.17, 2.85), (0.45, 0.16, 0.42), WHITE, bevel=0, tex="skin", c2=WHITE2)
    for i in range(7):
        a = 360 * i / 7 + 12
        leaf(m, (0.7 * math.cos(rad(a)), 0.7 * math.sin(rad(a)), 6.3), a, 1.7, 0.55, 1.4, 0.9, (LIME, "#86DE4C")[i % 2], LIME2, n=2, prof=(0.6, 1.0))
    for i in range(10):
        a = rad(36 * i + 18)
        x, y = math.cos(a) * 2.0, math.sin(a) * 2.0
        bead(m, (x, y, 1.95), 0.6, (PINK, YEL)[i % 2], n=(x, y, 1.3), h=0.6, tex="skin", c2=(PINK2, ORANGE)[i % 2])
    mound(m, 2.8, 0.7, SAND, SAND2, seed=4)


@S.model(tris=500)
def LagoonPropSurfboards(m):
    """Three surfboards stuck in the sand, a beach ball beside them."""
    m.piece("Body")
    for (x, y, rz, rx, ry), L, W, c, c2, s in (((-1.9, 0.0, 14, 16, -12), 6.6, 2.1, TURQ, TURQ2, WHITE), ((0.1, -0.5, 0, 14, 0), 8.0, 2.4, PINK, PINK2, YEL), ((2.1, 0.1, -14, 16, 12), 6.2, 2.1, YEL, YEL2, "#4C7CF0")):
        first = count(m)
        o = [(a, b + L / 2 - 0.4) for b, a in boardpts(L, W)][::-1]
        face = lambda poly, y: [(a, y, b) for a, b in poly]
        loft(m, [face(inset(o, 0.18), -0.2), face(o, 0.0), face(inset(o, 0.18), 0.2)], c, tex="skin", c2=c2)
        f = lambda pts: flat(m, [(a, 0.23, b) for a, b in pts], s, want=(0, 1, 0), tex="skin")
        f([(-0.16, 0.9), (0.16, 0.9), (0.16, L - 1.6), (0, L - 1.1), (-0.16, L - 1.6)])
        h = L * 0.52
        f([(-W * 0.44, h - 0.5), (-0.3, h - 0.1), (-0.3, h + 0.6), (-W * 0.44, h + 0.2)])
        f([(W * 0.44, h - 0.5), (0.3, h - 0.1), (0.3, h + 0.6), (W * 0.44, h + 0.2)])
        tilt(m, first, turn(rx, ry, rz, (x, y, 0.1)))
    mound(m, 3.6, 0.95, SAND, SAND2, n=10, sy=0.7)
    ball(m, (1.6, 2.1, 1.15), 1.1, [(PINK, PINK2), (WHITE, WHITE2), (YEL, YEL2), (WHITE, WHITE2), (TURQ, TURQ2), (WHITE, WHITE2)], rot=(-35, 20, 0), tex="skin")
    star(m, (-1.4, 1.9, 0.5), 0.8, 0.25, ORANGE, spin=20, up=(-0.1, 0.5, 1), tex="spots", c2=ORANGE2)


@S.model(tris=500)
def LagoonPropSandcastle(m):
    """Sandcastle with a moat, shells and flags."""
    m.piece("Body")
    sand, sand2 = "#FFDC90", "#DD9C50"
    w = blob(0, 0, 3.9, 3.7, 12, 3, 0.05)
    loft(m, [at(w, 0), at(inset(w, 0.15), 0.45), at(inset(w, 0.8), 0.45)], SAND, caps=(False, False), tex="bone", c2=SAND2)
    decal(m, inset(w, 0.7), 0.35, TURQ, tex="goo", c2=TURQ2)
    prism(m, rect(-1.9, 1.9, -1.9, 1.9), 0.2, 2.1, sand, foot=-0.25, tex="bone", c2=sand2)
    turned(m, (0, 0, 2.0), [(1.4, 0), (1.2, 1.7), (1.5, 1.8), (1.45, 2.3)], sand, sides=8, spin=22, caps=(False, True), tex="bone", c2=sand2)
    turned(m, (0, 0, 4.2), [(1.35, 0), (0, 1.5)], PINK, sides=8, tex="shell", c2=PINK2)
    for i, (sx, sy) in enumerate(((-1, 1), (1, 1), (1, -1), (-1, -1))):
        x, y = sx * 1.95, sy * 1.95
        turned(m, (x, y, 0.2), [(1.05, 0), (0.82, 2.2), (1.05, 2.3), (1.0, 2.75)], sand, sides=7, caps=(False, True), tex="bone", c2=sand2)
        c, c2 = ((TURQ, TURQ2), (YEL, YEL2))[i % 2]
        turned(m, (x, y, 2.9), [(0.95, 0), (0, 1.1)], c, sides=7, tex="shell", c2=c2)
    flat(m, [(-0.6, 2.18, 0.3), (0.6, 2.18, 0.3), (0.6, 2.05, 1.2), (0, 2.0, 1.7), (-0.6, 2.05, 1.2)], "#9A5A34", want=(0, 1, 0), tex="wood", c2="#5E3018")
    block(m, (0, 2.9, 0.5), (1.1, 1.7, 0.2), WOOD, ch=0, tex="wood", c2=WOOD2)
    m.box((0, 0, 6.05), (0.14, 0.14, 1.3), WHITE, bevel=0)
    m.plate((0.6, 0, 6.35), [(-0.6, 0.35), (0.65, 0), (-0.6, -0.35)], 0.12, ORANGE, tex="cloth", c2=ORANGE2)
    star(m, (2.05, 0, 1.2), 0.55, 0.2, ORANGE, up=(1, 0, 0.1), tex="spots", c2=ORANGE2)


@S.model(tris=500)
def LagoonPropLounger(m):
    """Striped deckchair with a coconut drink and flippers."""
    m.piece("Body")
    prof = [(-2.3, 3.7), (-1.6, 2.4), (-0.7, 1.3), (0.3, 0.95), (1.4, 1.25), (2.4, 1.75)]
    for i in range(5):
        c, c2 = ((PINK, PINK2), (WHITE, "#FFC9DA"))[i % 2]
        x0, x1 = -1.5 + 0.6 * i, -0.9 + 0.6 * i
        cloth(m, [[(x0, y, z), (x1, y, z)] for y, z in prof], (0, -0.06, -0.14), c, tex="cloth", c2=c2)
    for s in (-1, 1):
        x = s * 1.72
        rope(m, [(x, -2.7, 4.2), (x, 1.5, 0.1)], 0.2, WOOD, sides=4, steps=1, tex="wood", c2=WOOD2)
        rope(m, [(x * 1.02, 2.7, 1.95), (x * 1.02, -1.9, 0.1)], 0.2, WOOD, sides=4, steps=1, tex="wood", c2=WOOD2)
    for y, z in ((-2.45, 3.85), (2.45, 1.75)):
        block(m, (0, y, z), (3.9, 0.36, 0.36), WOOD, ch=0, tex="wood", c2=WOOD2)
    mound(m, 3.5, 0.32, SAND, SAND2, n=10)
    X, Y = 2.85, 1.0
    turned(m, (X, Y, 0.2), [(0.45, 0), (0.85, 0.5), (0.8, 1.05), (0.62, 1.3)], "#8E5530", sides=8, tex="fur", c2="#5E3018")
    decal(m, ngon(8, 0.6, 0, X, Y), 1.53, WHITE, tex="glow")
    rope(m, [(X - 0.1, Y, 1.3), (X - 0.25, Y, 2.4), (X - 0.7, Y, 2.7)], 0.1, PINK, sides=4, steps=1, tex="skin", c2=PINK2)
    m.cone((X + 0.35, Y + 0.1, 2.2), 0.72, 0.4, YEL, sides=8, rot=(-15, 20, 0), smooth=False, tex="cloth", c2=ORANGE)
    rope(m, [(X + 0.2, Y, 1.3), (X + 0.33, Y + 0.08, 2.2)], 0.06, WOOD, sides=4, steps=1)


S.run()
