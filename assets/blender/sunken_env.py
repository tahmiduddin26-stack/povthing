"""Sunken world kit: a drowned antique city. Deep blue mosaic paving below; warm white marble, gold, terracotta mosaics,
turquoise domes and glowing pearls above, all of it slowly taken over by kelp."""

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
S = kit.Set("sunken_env")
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


MARB, MARB2 = "#FBF3E4", "#BFA9CC"
MARBD, MARBD2 = "#E2D6DA", "#9A86BC"
GOLD, GOLD2 = "#FFCC3E", "#D9761E"
TERRA, TERRA2 = "#F07048", "#B4304A"
AQUA, AQUA2 = "#35CFC2", "#1A7FB0"
DEEP, DEEP2 = "#2C4FA8", "#1C2C74"
KELP, KELP2 = "#4CC46A", "#127A70"
PEARL, PEARL2 = "#FFE3F4", "#C79BFF"
CYAN = "#7DF6FF"


def dome(m, p, r, h, sides=8, col=(AQUA, AQUA2), alt=("#5FE3D0", AQUA2), tip=True):
    """Striped turquoise dome with a gold ball on top."""
    o = ngon(sides, 1.0, 180 / sides)
    first = count(m)
    skin(m, [at(scaled(o, r * k), h * z) for k, z in ((1, 0), (0.9, 0.42), (0.55, 0.82), (0.004, 1.0))], [col, alt], 1, tex="scales", ts=1.6)
    if tip:
        turned(m, (0, 0, h * 0.94), [(r * 0.2, 0), (r * 0.26, r * 0.25), (0, r * 0.7)], GOLD, sides=4, caps=(False, True), tex="metal", c2=GOLD2)
    tilt(m, first, Matrix.Translation(p))


def kelp(m, p, h, w, yaw=0, seed=1, color=KELP, c2=KELP2, n=6):
    """Wavy ribbon of seaweed growing up from p."""
    q, rings = random.Random(seed), []
    d = Vector((math.cos(rad(yaw)), math.sin(rad(yaw)), 0))
    s = Vector((-d.y, d.x, 0))
    ph = q.uniform(0, 6)
    mid = lambda t: Vector(p) + Vector((0, 0, h * t)) + d * (math.sin(t * 8 + ph) - math.sin(ph)) * w * 0.8 * min(1, t * 2) + s * math.sin(t * 5 + ph) * 0.2
    for i in range(n):
        t = i / n
        k = w * (0.7 + 0.45 * math.sin(math.pi * t)) * (1 if i % 2 else 0.8)
        c = mid(t)
        rings.append([tuple(c + d * k), tuple(c + s * 0.11), tuple(c - d * k), tuple(c - s * 0.11)])
    rings.append([tuple(mid(1.0))])
    loft(m, rings, color, caps=(False, True), tex="leaf", c2=c2)


def pillar(m, p, r, h, color=MARB, c2=MARB2, sides=8, cap=True, broken=0.0, M=None):
    """Antique column; broken = how far its top slants."""
    first = count(m)
    o = ngon(sides, 1.0, 180 / sides)
    skin(m, [at(scaled(o, r * 1.25), 0), at(scaled(o, r * 1.25), r * 0.35), at(scaled(o, r), r * 0.5)], [(GOLD, GOLD2)], 1, tex="metal")
    top = [(x * r * 0.9, y * r * 0.9, h + broken * (x + 0.4 * math.sin(i * 2.3))) for i, (x, y) in enumerate(o)]
    skin(m, [at(scaled(o, r), r * 0.5), top], [(color, c2), (MARBD, MARBD2)], 1, tex="stone")
    if cap:
        block(m, (0, 0, h + r * 0.22), (r * 2.7, r * 2.7, r * 0.5), GOLD, ch=0, tex="metal", c2=GOLD2)
    else:
        flat(m, top, MARBD, tex="stone", c2=MARBD2)
    tilt(m, first, M or Matrix.Translation(p))


def clipconv(poly, cell):
    """Part of a polygon inside an anticlockwise convex cell."""
    for a, b in zip(cell, cell[1:] + cell[:1]):
        nx, ny = -(b[1] - a[1]), b[0] - a[0]
        f = lambda p: (p[0] - a[0]) * nx + (p[1] - a[1]) * ny
        out = []
        for p, q in zip(poly, poly[1:] + poly[:1]):
            dp, dq = f(p), f(q)
            if dp >= 0:
                out.append(p)
            if (dp < 0) != (dq < 0):
                t = dp / (dp - dq)
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        poly = out
        if len(poly) < 3:
            return []
    return [p for i, p in enumerate(poly) if math.dist(p, poly[i - 1]) > 0.03]


def rubble(m, r, h, n=9, seed=1, sy=1.0, cx=0.0, cy=0.0):
    mound(m, r, h, "#4C86BC", "#2C5C9C", n=n, seed=seed, sy=sy, cx=cx, cy=cy, tex="stone")


# ---------------------------------------------------------------------- ground
@S.model(tris=300, res=1024)
def SunkenTile(m):
    """City square paving: a mosaic wheel in the middle and a quarter of one in every corner, so four tiles complete it.
    Every quarter turn looks the same, so any edge meets any other."""
    m.piece("Body")
    slab, slab2 = "#2C639C", "#24528A"
    block(m, (0, 0, 0.95), (32, 32, 1.9), "#1C3F74", ch=0, tex="plain")
    arc = lambda cx, cy, r, a0, a1, n: [(cx + r * math.cos(rad(a0 + (a1 - a0) * i / n)), cy + r * math.sin(rad(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    for k in range(4):
        first = count(m)
        g = 0.17 * math.sqrt(2)
        side = arc(-16, -16, 7.0, 45, 0, 4) + arc(16, -16, 7.0, 180, 135, 4)
        side = [(x + (g if x < 0 else -g if x > 0 else 0) if i in (0, 9) else x, y) for i, (x, y) in enumerate(side)]
        ring = arc(0, 0, 9.3, -46.5, -133.5, 6)
        decal(m, side + ring, 2.0, slab, tex="stone", c2=slab2, ts=3)
        decal(m, [(-16, -16)] + arc(-16, -16, 3.6, 0, 90, 3), 2.0, "#3E86B4", tex="skin", c2="#2F6EA6", ts=4)
        for i in range(4):
            a0, a1 = 22.5 * i + 1.2, 22.5 * i + 21.3
            decal(m, arc(-16, -16, 3.95, a0, a1, 1) + arc(-16, -16, 6.65, a1, a0, 1), 2.0, ("#3A7DB0", "#24548E")[i % 2], tex="skin", c2=slab2, ts=4)
        tilt(m, first, turn(z=90 * k))
    for i in range(16):
        a = 22.5 * i
        decal(m, arc(0, 0, 6.2, a + 0.9, a + 21.6, 1) + arc(0, 0, 8.95, a + 21.6, a + 0.9, 1), 2.0, ("#3A7DB0", "#24548E")[i % 2], tex="skin", c2=slab2, ts=4)
    decal(m, ngon(16, 5.8), 2.0, "#285A94", tex="skin", c2="#234E86", ts=4)
    decal(m, starpts(8, 5.2, 2.6, 22.5), 2.04, "#3E86B4", tex="skin", c2="#2F6EA6", ts=4)
    decal(m, ngon(8, 1.7), 2.08, "#54A0C0", tex="skin", c2="#3A82B0", ts=4)


@S.model(tris=500)
def SunkenWall(m):
    """City arcade: three niches with glowing pearls under turquoise domes. The section is the same along X."""
    m.piece("Body")
    block(m, (0, 0, 0.5), (16, 5, 1.0), "#7FA6D8", ch=0, tex="stone", c2="#3C64AC", ts=1.6)
    B = 16 / 3
    for i in range(3):
        x0 = -8 + B * i
        cx, r = x0 + B / 2, 1.85
        arch = [(cx - r * math.cos(rad(a)), 3.8 + r * math.sin(rad(a))) for a in range(0, 181, 36)]
        hole = [(cx - r, 1.0)] + arch + [(cx + r, 1.0)]
        flat(m, [(x, 2.1, z) for x, z in [(x0, 1.0)] + hole + [(x0 + B, 1.0), (x0 + B, 6.4), (x0, 6.4)]], MARB, want=(0, 1, 0), tex="brick", c2=MARB2, ts=1.6)
        mesh(m, [(x, y, z) for x, z in hole for y in (2.1, 0.5)], [[2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2] for k in range(7)], TERRA, tex="skin", c2=TERRA2)
        me, c = last(m), Vector((cx, 1.2, 3.2))
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.normal_update()
        for f in bm.faces:
            if f.normal.dot(c - f.calc_center_median()) < 0:
                f.normal_flip()
        bm.to_mesh(me)
        bm.free()
        flat(m, [(x, 0.5, z) for x, z in hole], DEEP, want=(0, 1, 0), tex="goo", c2=DEEP2, ts=1.6)
        turned(m, (cx, 1.7, 1.0), [(0.75, 0), (0.5, 0.35), (0.85, 1.1)], GOLD, sides=5, caps=(False, True), tex="metal", c2=GOLD2)
        orb(m, (cx, 1.7, 2.95), 0.95, PEARL, u=7, v=4, tex="glow", smooth=True)
        dome(m, (cx, 0, 7.05), 2.15, 1.55, sides=8)
    flat(m, [(-8, -2.1, 1), (8, -2.1, 1), (8, -2.1, 6.4), (-8, -2.1, 6.4)], MARB, want=(0, -1, 0), tex="brick", c2=MARB2, ts=1.6)
    for x in (-8, 8):
        flat(m, [(x, -2.1, 1), (x, 2.1, 1), (x, 2.1, 6.4), (x, -2.1, 6.4)], MARBD, want=(x, 0, 0), tex="brick", c2=MARBD2)
    block(m, (0, 0, 6.75), (16, 4.9, 0.7), MARB, ch=0, tex="stone", c2=MARB2, ts=1.6)
    for s in (-1, 1):
        flat(m, [(-8, s * 2.48, 6.45), (8, s * 2.48, 6.45), (8, s * 2.48, 6.95), (-8, s * 2.48, 6.95)], GOLD, want=(0, s, 0), tex="metal", c2=GOLD2, ts=1.6)
    kelp(m, (-2.7, 2.65, 0), 5.0, 0.45, 0, 1, n=5)
    kelp(m, (3.1, 2.6, 0), 3.4, 0.4, 0, 5, "#8E6BE8", "#4A2FA8", n=5)


# ---------------------------------------------------------------------- platforms
@S.model(tris=500)
def SunkenCap(m):
    """Marble capital with gold scrolls; a sun mosaic on its flat top."""
    m.piece("Body")
    side = [(-4.9, -6), (-1.7, -6), (1.7, -6), (4.9, -6)]
    P = [(x * c - y * s, x * s + y * c) for c, s in ((1, 0), (0, 1), (-1, 0), (0, -1)) for x, y in side]
    c = ngon(16, 1.0, 236.25)
    skin(m, [at(scaled(c, 4.4), 0), at(scaled(c, 4.7), 0.5), at(scaled(c, 5.5), 1.65)], [(MARB, MARB2), (MARBD, MARBD2)], 1, tex="stone")
    skin(m, [at(scaled(c, 5.2), 1.7), at(scaled(P, 0.97), 1.7), at(P, 1.9), at(P, 2.75), at(scaled(P, 0.96), 3.0)], [(MARB, MARB2)], 1, tex="stone")
    deck(m, P, 3.0, [(0.96, 0.87, [(GOLD, GOLD2)], 1), (0.87, 0.72, [(TERRA, TERRA2), (MARB, MARB2)], 1)], tex="skin")
    q = c
    skin(m, [at(scaled(P, 0.72), 3.0), at(scaled(q, 3.4), 3.0)], [(MARB, MARB2)], 1, tex="stone")
    skin(m, [at(scaled(q, 3.4), 3.0), at(scaled(q, 1.6), 3.0)], [(AQUA, AQUA2), (MARB, "#A9DDE4")], 1, tex="skin")
    decal(m, scaled(q, 1.6), 3.0, GOLD, tex="metal", c2=GOLD2)
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        d = Vector((sx, sy, 0)).normalized()
        turned(m, tuple(d * 6.4 + Vector((0, 0, 1.55))), [(0.95, -1.2), (1.1, 0.25), (0.45, 0.4)], GOLD, sides=8, rot=aim(d), caps=(False, True), tex="shell", c2=GOLD2, ts=2.5)


@S.model(tris=250)
def SunkenColumn(m):
    """Fluted marble drum with a mosaic belt."""
    LIGHT["h"] = 0.01
    m.piece("Body")
    o = lobes(12, 4.3, 0.1, k=2)
    skin(m, [at(o, 0.6), at(o, 7.4)], [(MARB, MARB2), (MARBD, MARBD2)], 1, tex="stone")
    b = ngon(12, 4.5, 15)
    skin(m, [at(b, 0), at(b, 0.6), at(scaled(b, 0.86), 0.62)], [(GOLD, GOLD2)], 1, tex="metal")
    skin(m, [at(scaled(b, 0.86), 7.38), at(b, 7.4), at(b, 8)], [(GOLD, GOLD2)], 1, tex="metal")
    decal(m, b, 8, MARB, tex="stone", c2=MARB2)
    skin(m, [at(scaled(b, 0.9), 3.2), at(b, 3.25), at(b, 4.75), at(scaled(b, 0.9), 4.8)], [(TERRA, TERRA2), (AQUA, AQUA2)], 1, tex="skin")


@S.model(tris=800, res=1024)
def SunkenTower(m):
    """Small temple: corner columns, glowing doorways, mosaic roof terrace with a turquoise dome on each corner."""
    m.piece("Body")
    sq = lambda r, k: [(-r, -r + k), (-r + k, -r), (r - k, -r), (r, -r + k), (r, r - k), (r - k, r), (-r + k, r), (-r, r - k)]
    loft(m, [at(sq(6.6, 0.7), 0), at(sq(6.6, 0.7), 0.7)], MARBD, tex="stone", c2=MARBD2)
    prism(m, rect(-4.9, 4.9, -4.9, 4.9), 0.6, 4.5, DEEP, bottom=False, tex="brick", c2=DEEP2)
    for k in range(4):
        first = count(m)
        door = [(-1.5, 0.7), (1.5, 0.7), (1.5, 2.6), (1.05, 3.5), (0, 3.9), (-1.05, 3.5), (-1.5, 2.6)]
        fr = [(-2.0, 0.7), (2.0, 0.7), (2.0, 2.7), (1.4, 3.9), (0, 4.35), (-1.4, 3.9), (-2.0, 2.7)]
        flat(m, [(x, 4.98, z) for x, z in fr], TERRA, want=(0, 1, 0), tex="skin", c2=TERRA2)
        flat(m, [(x, 5.03, z) for x, z in door], CYAN, want=(0, 1, 0), tex="glow")
        tilt(m, first, turn(z=90 * k))
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        o = ngon(8, 1.0, 22.5)
        skin(m, [at([(sx * 5.25 + x * r, sy * 5.25 + y * r) for x, y in o], z) for r, z in ((1.15, 0.7), (0.95, 1.1), (0.88, 4.4))], [(MARB, MARB2), (MARBD, MARBD2)], 1, tex="stone")
        dome(m, (sx * 5.7, sy * 5.7, 5.98), 1.0, 0.95, sides=7)
    loft(m, [at(sq(6.4, 0.8), 4.3), at(sq(6.4, 0.8), 4.95)], GOLD, tex="metal", c2=GOLD2)
    T = sq(7.0, 1.0)
    skin(m, [at(scaled(T, 0.88), 4.95), at(T, 5.05), at(T, 5.8), at(scaled(T, 0.97), 6.0)], [(MARB, MARB2)], 1, tex="stone")
    P = lobes(16, 7.0, 0.0, k=2, square=12, phase=0)
    q = ngon(32, 1.0)
    top = scaled(T, 0.97)
    decal(m, top, 6.0, MARB, tex="stone", c2=MARB2)
    e = [(4.5, -6.3), (4.5, -5.7), (-4.5, -5.7), (-4.5, -6.3)]
    for k in range(4):
        R = lambda p: (p[0] * math.cos(rad(90 * k)) - p[1] * math.sin(rad(90 * k)), p[0] * math.sin(rad(90 * k)) + p[1] * math.cos(rad(90 * k)))
        for i in range(6):
            x = -4.5 + 1.5 * i
            decal(m, [R(p) for p in rect(x + 0.06, x + 1.44, -6.4, -5.5)], 6.03, (TERRA, AQUA)[i % 2], tex="skin", c2=(TERRA2, AQUA2)[i % 2])
    q = ngon(24, 1.0)
    skin(m, [at(scaled(q, 4.6), 6.03), at(scaled(q, 3.9), 6.03)], [(GOLD, GOLD2)], 1, tex="metal")
    skin(m, [at(scaled(q, 3.9), 6.03), at(scaled(q, 1.7), 6.03)], [(DEEP, DEEP2), ("#4F8BE0", DEEP)], 2, tex="skin")
    decal(m, scaled(q[::2], 1.7), 6.03, "#FFF0C0", tex="skin", c2=GOLD)
    decal(m, starpts(8, 3.5, 1.4, 0), 6.07, GOLD, tex="metal", c2=GOLD2)


@S.model(tris=500)
def SunkenBouncer(m):
    """Marble fountain bowl with a giant pearl bouncing in it."""
    m.piece("Body")
    o = lobes(8, 3.95, 0.09, k=2)
    skin(m, [at(scaled(o, k), z) for k, z in ((0.72, 0), (0.78, 0.45), (0.98, 1.05), (1.0, 1.55))], [(MARB, MARB2), (MARBD, MARBD2)], 2, tex="stone")
    skin(m, [at(scaled(o, k), z) for k, z in ((1.0, 1.55), (0.97, 1.85), (0.82, 1.85), (0.78, 1.3))], [(GOLD, GOLD2)], 1, tex="metal")
    decal(m, scaled(o, 0.8), 1.35, AQUA, tex="goo", c2=AQUA2)
    for i in range(8):
        a = rad(45 * i + 45)
        bead(m, (math.cos(a) * 3.62, math.sin(a) * 3.62, 1.2), 0.38, TERRA, n=(math.cos(a), math.sin(a), 0.1), h=0.6, tex="skin", c2=TERRA2)
    m.piece("Extra", joint=(0, 0, 0.9))
    c = ngon(16, 1.0)
    skin(m, [at(scaled(c, r), z) for r, z in ((1.9, 0.9), (2.6, 1.6), (2.7, 2.1), (2.45, 2.65), (1.95, 3.0))], [(PEARL, PEARL2)], 1, tex="goo", smooth=True)
    decal(m, scaled(c, 1.9), 0.9, PEARL2, want=(0, 0, -1))
    skin(m, [at(scaled(c, 1.95), 3.0), at(scaled(c, 1.45), 3.0)], [(CYAN, AQUA)], 1, tex="glow")
    decal(m, scaled(c, 1.45), 3.0, "#FFF6FF", tex="skin", c2=PEARL)
    decal(m, starpts(5, 1.2, 0.52), 3.03, GOLD, tex="metal", c2=GOLD2)


@S.model(tris=400)
def SunkenMover(m):
    """Mosaic slab on golden chariot wheels, arrows both ways."""
    m.piece("Body")
    o = [(-6, -2.9), (-5.4, -3.5), (5.4, -3.5), (6, -2.9), (6, 2.9), (5.4, 3.5), (-5.4, 3.5), (-6, 2.9)]
    loft(m, [at(inset(o, 0.4), 1.0), at(o, 1.25), at(o, 1.85), at(inset(o, 0.15), 2.0)], MARB, tex="stone", c2=MARB2)
    f = inset(o, 0.55)
    decal(m, f, 2.03, TERRA, tex="skin", c2=TERRA2)
    decal(m, rect(-4.95, 4.95, -2.45, 2.45), 2.06, AQUA, tex="goo", c2=AQUA2)
    for e in (-1, 1):
        for x in (1.55, 3.3):
            decal(m, chevron(e * x, 0, 3.4, 1.7, 0.85, e), 2.09, "#FFF6E4", tex="skin", c2=GOLD)
    decal(m, starpts(4, 1.1, 0.45, 0), 2.09, GOLD, tex="metal", c2=GOLD2)
    for sx in (-1, 1):
        turned(m, (sx * 3.6, 0, 0.98), [(0.32, -3.7), (0.32, 3.7)], MARBD, sides=5, rot=(90, 0, 0), caps=(False, False), tex="stone", c2=MARBD2)
        for sy in (-1, 1):
            c = (sx * 3.6, sy * 3.72, 0.98)
            turned(m, c, [(0.98, -0.24), (0.98, 0.24)], GOLD, sides=10, rot=(90, 0, 0), tex="metal", c2=GOLD2)
            flat(m, [(c[0] + a, c[1] + sy * 0.27, c[2] + b) for a, b in ngon(8, 0.68, 22.5)], DEEP, want=(0, sy, 0), tex="skin", c2=DEEP2)
            flat(m, [(c[0] + a, c[1] + sy * 0.3, c[2] + b) for a, b in starpts(4, 0.72, 0.2)], GOLD, want=(0, sy, 0), tex="metal", c2=GOLD2)


@S.model(tris=350)
def SunkenCrumble(m):
    """Mosaic floor that has cracked into loose pieces."""
    m.piece("Body")
    o = [(-4, -3.2), (-3.2, -4), (3.2, -4), (4, -3.2), (4, 3.2), (3.2, 4), (-3.2, 4), (-4, 3.2)]
    seeds = [(0.4, -0.2), (2.8, 2.0), (0.1, 2.9), (-2.6, 2.0), (-2.7, -1.2), (-0.8, -3.0), (2.5, -2.3)]
    cells = shards(o, seeds, 0.42)
    for i, cell in enumerate(cells):
        c, c2 = ((MARB, MARB2), (MARBD, MARBD2))[i % 2]
        loft(m, [at(inset(cell, 0.25), 0.75 + 0.15 * (i % 3)), at(cell, 1.75), at(inset(cell, 0.12), 2.0)], c, tex="stone", c2=c2, ts=1.2)
        for k in range(8):
            a, b = rad(45 * k), rad(45 * k + 45)
            wedge = [(2.0 * math.cos(a), 2.0 * math.sin(a)), (3.1 * math.cos(a), 3.1 * math.sin(a)), (3.1 * math.cos(b), 3.1 * math.sin(b)), (2.0 * math.cos(b), 2.0 * math.sin(b))]
            p = clipconv(wedge, inset(cell, 0.16))
            if len(p) > 2 and abs(sum(u[0] * v[1] - v[0] * u[1] for u, v in zip(p, p[1:] + p[:1]))) > 0.25:
                decal(m, p, 2.03, (TERRA, AQUA)[k % 2], tex="skin", c2=(TERRA2, AQUA2)[k % 2])
    decal(m, starpts(5, 1.35, 0.6, 80, 0.35, -0.2), 2.03, GOLD, tex="metal", c2=GOLD2)
    k = ngon(9, 3.2)
    loft(m, [at(scaled(k, 0.9), 0), at(scaled(k, 1.05), 1.1)], DEEP, tex="stone", c2=DEEP2)


@S.model(tris=800)
def SunkenCannon(m):
    """Huge painted amphora on a marble chariot. Aims forward and up."""
    m.piece("Body")
    block(m, (0, -0.5, 1.35), (4.7, 6.4, 1.0), MARB, ch=0.2, tex="stone", c2=MARB2)
    block(m, (0, -0.5, 0.62), (4.0, 5.4, 0.7), GOLD, ch=0, tex="metal", c2=GOLD2)
    for s in (-1, 1):
        cheek = [(-3.5, 1.2), (2.7, 1.2), (2.9, 2.2), (1.4, 3.0), (0.9, 4.1), (-0.9, 4.1), (-1.6, 2.9), (-3.4, 2.4)]
        m.plate((s * 2.7, 0, 0), cheek, 0.6, MARB, rot=(0, 0, 90), tex="stone", c2=MARB2)
        turned(m, (s * 2.85, 0.1, 3.4), [(0.6, -0.5), (0.6, 0.5)], GOLD, sides=8, rot=(0, 90, 0), tex="metal", c2=GOLD2)
        for y, R in ((1.5, 1.8), (-2.6, 1.25)):
            wx = s * 3.35
            turned(m, (wx, y, R), [(R, -0.3), (R, 0.3)], GOLD, sides=12, rot=(0, 90, 0), tex="metal", c2=GOLD2)
            flat(m, [(wx + s * 0.33, y + a, R + b) for a, b in ngon(12, R * 0.74)], DEEP, want=(s, 0, 0), tex="skin", c2=DEEP2)
            flat(m, [(wx + s * 0.37, y + a, R + b) for a, b in starpts(6, R * 0.8, R * 0.24)], GOLD, want=(s, 0, 0), tex="metal", c2=GOLD2)
            bead(m, (wx + s * 0.38, y, R), 0.32 * R, TERRA, n=(s, 0, 0), h=0.5, tex="skin", c2=TERRA2)
    m.piece("Head", joint=(0, 0.1, 3.4))
    J, rot = (0, 0.1, 3.4), (-42, 0, 0)
    K = dict(loc=J, rot=rot)
    c = ngon(16, 1.0)
    R = lambda *q: [at(scaled(c, r), z) for r, z in q]
    decal(m, scaled(c, 1.1), -2.6, GOLD, want=(0, -1, -1), tex="metal", c2=GOLD2, **K)
    skin(m, R((1.1, -2.6), (1.0, -2.3), (1.75, -1.5)), [(GOLD, GOLD2)], 1, tex="metal", **K)
    skin(m, R((1.75, -1.5), (2.2, -0.6)), [(TERRA, TERRA2)], 1, tex="skin", **K)
    skin(m, R((2.2, -0.6), (2.28, 0.5)), [(MARB, MARB2), (AQUA, AQUA2)], 1, tex="skin", **K)
    skin(m, R((2.28, 0.5), (2.12, 1.3), (1.98, 2.0)), [(TERRA, TERRA2)], 1, tex="skin", **K)
    skin(m, R((1.98, 2.0), (2.05, 2.5), (2.65, 2.75), (2.65, 3.15), (2.1, 3.2)), [(GOLD, GOLD2)], 1, tex="metal", **K)
    skin(m, R((2.1, 3.2), (1.75, 2.3), (1.75, 0.3)), [("#4A3A9C", DEEP2)], 1, tex="skin", **K)
    decal(m, scaled(c, 1.77), 0.35, CYAN, want=(0, 1, 1), tex="glow", **K)
    first = count(m)
    rope(m, [(0, -1.95, 1.9), (0, -3.0, 1.6), (0, -2.9, 0.3), (0, -2.15, -0.3)], 0.3, GOLD, sides=5, tex="metal", c2=GOLD2)
    tilt(m, first, turn(x=-42, at=J))


# ---------------------------------------------------------------------- props
@S.model(tris=500)
def SunkenPropPillars(m):
    """Last corner of a temple: a tall column with a piece of its roof, a snapped one, a fallen drum."""
    m.piece("Body")
    rubble(m, 3.6, 0.9, n=10, sy=0.8)
    pillar(m, (-1.2, -0.3, 0.6), 0.95, 8.4)
    pillar(m, (1.8, -0.2, 0.4), 0.95, 4.6, cap=False, broken=0.6)
    first = count(m)
    prof = [(-1.6, 0), (1.7, 0), (2.3, 0.55), (1.9, 0.85), (2.4, 1.2), (-1.6, 1.2)]
    loft(m, [[(x, -1.25, z) for x, z in prof], [(x, 1.25, z) for x, z in prof]], MARB, tex="stone", c2=MARB2)
    gab = [(-1.75, 1.2), (2.2, 1.2), (1.2, 1.75), (0.95, 1.6), (0.1, 2.15), (-1.75, 1.45)]
    loft(m, [[(x, -1.4, z) for x, z in gab], [(x, 1.4, z) for x, z in gab]], TERRA, tex="scales", c2=TERRA2)
    tilt(m, first, Matrix.Translation((-1.2, -0.3, 9.45)))
    turned(m, (0.6, 2.0, 0.95), [(0.8, -1.0), (0.8, 0.9)], MARBD, sides=8, rot=(90, 0, 65), tex="stone", c2=MARBD2)
    kelp(m, (-2.6, 0.7, 0.4), 5.2, 0.5, 20, 1)
    kelp(m, (2.9, 0.9, 0.3), 3.6, 0.45, -30, 4, "#8E6BE8", "#4A2FA8")
    kelp(m, (-0.1, 0.9, 0.6), 3.0, 0.42, 10, 7, n=5)


@S.model(tris=500)
def SunkenPropShrine(m):
    """Round shrine with a glowing pearl under a turquoise dome."""
    m.piece("Body")
    o = ngon(10, 1.0)
    for r, z0, z1, c, c2 in ((3.2, 0, 0.55, MARBD, MARBD2), (2.65, 0.5, 1.05, MARB, MARB2)):
        loft(m, [at(scaled(o, r), z0), at(scaled(o, r), z1)], c, caps=(False, True), tex="stone", c2=c2)
    for i in range(5):
        a = rad(72 * i + 18)
        p = (2.05 * math.cos(a), 2.05 * math.sin(a), 1.0)
        turned(m, p, [(0.42, 0), (0.3, 0.3), (0.3, 3.4)], MARB, sides=6, caps=(False, False), tex="stone", c2=MARB2)
    loft(m, [at(scaled(o, 2.3), 4.3), at(scaled(o, 2.75), 4.5), at(scaled(o, 2.75), 5.1), at(scaled(o, 2.5), 5.1)], GOLD, tex="metal", c2=GOLD2)
    dome(m, (0, 0, 5.05), 2.5, 2.3, sides=10)
    turned(m, (0, 0, 1.0), [(0.7, 0), (0.45, 0.4), (0.8, 0.95)], GOLD, sides=7, caps=(False, True), tex="metal", c2=GOLD2)
    orb(m, (0, 0, 2.75), 1.0, PEARL, u=8, v=5, tex="glow", smooth=True)
    kelp(m, (2.7, 1.5, 0), 4.2, 0.45, 60, 3)
    kelp(m, (-2.9, 0.9, 0), 2.8, 0.4, 100, 8, n=5)


@S.model(tris=500)
def SunkenPropTrident(m):
    """The sea king's golden trident, stuck in a broken mosaic floor."""
    m.piece("Body")
    first = count(m)
    rope(m, [(0, 0, 0.2), (0, 0, 5.4)], [0.32, 0.32], GOLD, sides=7, steps=1, tex="metal", c2=GOLD2)
    turned(m, (0, 0, 2.6), [(0.42, 0), (0.42, 1.2)], TERRA, sides=7, tex="cloth", c2=TERRA2)
    turned(m, (0, 0, 4.75), [(0.35, 0), (0.75, 0.4), (0.35, 0.8)], AQUA, sides=6, tex="crystal", c2=AQUA2)
    fork = [(-1.9, 5.7), (-1.2, 5.15), (1.2, 5.15), (1.9, 5.7), (2.0, 7.3), (2.45, 7.3), (1.75, 8.7), (1.05, 7.3), (1.4, 7.3), (1.25, 6.1), (0.35, 6.0), (0.35, 8.0), (0.85, 8.0), (0, 9.7),
            (-0.85, 8.0), (-0.35, 8.0), (-0.35, 6.0), (-1.25, 6.1), (-1.4, 7.3), (-1.05, 7.3), (-1.75, 8.7), (-2.45, 7.3), (-2.0, 7.3)]
    m.plate((0, 0, 0), fork, 0.6, GOLD, tex="metal", c2=GOLD2)
    tilt(m, first, turn(14, -9, 0, (0.2, -0.3, 0)))
    rubble(m, 3.0, 0.85, seed=5)
    for x, y, r, a, b, c in ((-1.5, 1.6, 1.15, -22, 12, (AQUA, AQUA2)), (1.5, 1.5, 1.0, -18, -16, (TERRA, TERRA2))):
        first = count(m)
        q = blob(0, 0, r, r * 0.85, 6, 9, 0.15)
        prism(m, q, -0.5, 0.3, MARB, tex="stone", c2=MARB2)
        decal(m, scaled(q, 0.68), 0.33, c[0], tex="skin", c2=c[1])
        tilt(m, first, turn(a, b, 0, (x, y, 0.75)))
    kelp(m, (2.2, -0.6, 0.4), 4.4, 0.48, 40, 2)
    kelp(m, (-2.3, -0.4, 0.4), 3.2, 0.42, -20, 6, "#8E6BE8", "#4A2FA8", n=5)
    orb(m, (0.15, 2.3, 0.65), 0.5, PEARL, u=6, v=4, tex="glow")


@S.model(tris=500)
def SunkenPropClam(m):
    """Giant clam holding a glowing pearl on a velvet mantle."""
    m.piece("Body")
    n = 5

    def fan(M, bulge, col, inner):
        """Half shell: hinge at the origin, ribs running to +Y, bulging towards -Z. Outside and inside."""
        first, N = count(m), 2 * n
        P = lambda i, k, z: (math.sin(rad(-75 + 150 * i / N)) * 3.1 * k * (1 if i % 2 else 0.88), math.cos(rad(-75 + 150 * i / N)) * 3.1 * k * (1 if i % 2 else 0.88), z)
        rows = [[(0, -0.25, 0)] * (N + 1), [P(i, 0.6, -bulge * (0.25 if i in (0, N) else 1.0 if i % 2 else 0.8)) for i in range(N + 1)], [P(i, 1, 0) for i in range(N + 1)]]
        ins = [[(0, -0.25, 0)] * (N + 1), [P(i, 0.6, -bulge * (0.25 if i in (0, N) else 0.55)) for i in range(N + 1)], [P(i, 1, 0) for i in range(N + 1)]]
        for R, (c, c2), up in ((rows, col, -1), (ins, inner, 1)):
            vs = [p for r in R for p in r]
            W = N + 1
            mesh(m, vs, [[a * W + i, a * W + i + 1, (a + 1) * W + i + 1, (a + 1) * W + i] if a else [i, W + i + 1, W + i] for a in range(2) for i in range(N)], c, tex="shell" if up < 0 else "skin", c2=c2)
            face(m, (0, 0.05, up))
        tilt(m, first, M)

    fan(turn(z=0, at=(0, -1.4, 1.5)), 1.35, ("#8FD8F0", "#4A62C8"), ("#FF8FC4", "#B03CC0"))
    fan(turn(x=68, at=(0, -1.45, 1.6)) @ turn(y=180), 1.3, ("#8FD8F0", "#4A62C8"), ("#FFC4E2", "#D468C8"))
    turned(m, (0, -1.5, 1.55), [(0.36, -1.0), (0.36, 1.0)], GOLD, sides=6, rot=(0, 90, 0), tex="metal", c2=GOLD2)
    orb(m, (0, 0.35, 1.85), 1.05, "#FFF2FC", u=10, v=6, tex="glow", smooth=True)
    rubble(m, 3.5, 0.75, n=10, seed=2, sy=0.9)
    kelp(m, (-2.7, -1.3, 0.2), 3.4, 0.42, 30, 5)
    kelp(m, (2.8, -1.1, 0.2), 2.6, 0.4, -30, 9, n=5)
    for x, y, r in ((1.9, 2.3, 0.35), (2.5, 1.7, 0.26)):
        orb(m, (x, y, 0.5), r, PEARL, u=6, v=4, tex="glow")


@S.model(tris=500)
def SunkenPropStatue(m):
    """Fallen marble head of a sleeping sea queen, half buried, gold laurels in her hair."""
    m.piece("Body")
    first = count(m)
    o = lobes(12, 1.0, 0, k=1)
    R = lambda *q: [[(x * rx, y * ry + dy, z) for x, y in o] for rx, ry, dy, z in q]
    loft(m, R((0.75, 0.7, 0.55, 0.0), (1.3, 1.25, 0.25, 0.7), (1.62, 1.6, 0, 1.9), (1.68, 1.65, 0, 2.9)), MARB, caps=(True, False), tex="skin", c2=MARBD)
    loft(m, R((1.82, 1.72, -0.12, 2.6), (1.95, 1.85, -0.15, 3.3), (1.55, 1.55, -0.2, 4.2), (0.7, 0.8, -0.3, 4.75)), AQUA, tex="fur", c2=AQUA2)
    for s in (-1, 1):  # hair falling beside the face
        rope(m, [(s * 1.6, 0.5, 3.0), (s * 1.95, 0.25, 1.9), (s * 1.75, 0.1, 0.8), (s * 2.1, 0.3, -0.1)], [0.6, 0.62, 0.55, 0.3], AQUA, sides=6, steps=1, tex="fur", c2=AQUA2)
        m.plate((s * 0.68, 1.56, 1.95), [(-0.42, 0.16), (-0.2, -0.06), (0.2, -0.06), (0.42, 0.16), (0.2, -0.26), (-0.2, -0.26)], 0.22, DEEP, rot=(0, 0, -14 * s), tex="skin", c2=DEEP2)
        bead(m, (s * 0.95, 1.3, 1.35), 0.32, "#FFB0A8", n=(s * 0.5, 1, -0.1), h=0.25, tex="skin", c2=TERRA)
        for i in range(4):
            a = rad(90 - s * (16 + 30 * i))
            p = Vector((math.cos(a) * 1.93, math.sin(a) * 1.83 - 0.12, 3.2))
            d = Vector((s * 0.5, 0.15, 1))
            q = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
            f2 = count(m)
            loft(m, [[(-0.3, 0, 0.45), (0, 0.15, 0.4), (0.3, 0, 0.45), (0, -0.15, 0.4)][::-1], [(0, 0, 1.15)]], GOLD, tex="metal", c2=GOLD2)
            loft(m, [[(0, 0, 0)], [(-0.3, 0, 0.45), (0, 0.15, 0.4), (0.3, 0, 0.45), (0, -0.15, 0.4)][::-1]], GOLD, caps=(True, False), tex="metal", c2=GOLD2)
            tilt(m, f2, Matrix.Translation(p) @ Matrix.Rotation(a - rad(90), 4, "Z") @ q)
    loft(m, [[(-0.16, 1.5, 2.25), (0.16, 1.5, 2.25), (0, 1.68, 2.2)], [(-0.3, 1.45, 1.35), (0.3, 1.45, 1.35), (0, 1.98, 1.42)]], MARB, tex="skin", c2=MARBD)
    m.plate((0, 1.42, 0.92), [(-0.42, 0.08), (-0.15, 0.16), (0, 0.1), (0.15, 0.16), (0.42, 0.08), (0.18, -0.14), (-0.18, -0.14)], 0.36, TERRA, tex="skin", c2=TERRA2)
    turned(m, (0, 1.72, 3.35), [(0.42, -0.1), (0.36, 0.18)], CYAN, sides=6, rot=(-80, 0, 0), tex="glow")
    tilt(m, first, turn(24, 14, -8, (0, 0.1, 0.55)))
    rubble(m, 3.4, 1.05, n=10, seed=3)
    kelp(m, (2.6, -0.5, 0.4), 3.8, 0.45, 30, 2)
    kelp(m, (-2.7, 0.4, 0.4), 2.6, 0.4, -30, 6, "#8E6BE8", "#4A2FA8", n=5)


S.run()
