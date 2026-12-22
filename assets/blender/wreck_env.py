"""Wreck world kit: a stormy shipwreck beach. Grey damp sand below; silver driftwood, tarred hull timber,
torn red sails, rope, iron and spilled gold above. Colder and darker than the Lagoon, with lantern light as the accent."""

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
S = kit.Set("wreck_env")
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


SAND, SAND2 = "#B39A6E", "#7E6E5C"
DRIFT = ("#B9C8D0", "#A3B5C2", "#C9D4D4", "#94A8B8")
DRIFT2 = "#5D6C8A"
HULL, HULL2 = "#8A5640", "#432740"
KEG, KEG2 = "#C0703E", "#6C2F2E"
IRON, IRON2 = "#5C6C92", "#2E3358"
RED, RED2 = "#E0463C", "#8E1C40"
SAIL, SAIL2 = "#FAEFD2", "#CDAA86"
GOLD, GOLD2 = "#FFCB38", "#D8741C"
ROPE, ROPE2 = "#E6C07A", "#94602F"
WEED, WEED2 = "#4DA87A", "#1D5E60"
LAMP = "#FFE27A"


def clip(poly, x0, x1):
    """Part of a convex outline between two x values."""
    for lim, s in ((x0, 1), (x1, -1)):
        out = []
        for a, b in zip(poly, poly[1:] + poly[:1]):
            da, db = (a[0] - lim) * s, (b[0] - lim) * s
            if da >= 0:
                out.append(a)
            if (da < 0) != (db < 0):
                t = da / (da - db)
                out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        poly = out
    return poly


def lantern(m, x, y, z, k=1.0):
    """Ship's lantern, 2 k tall."""
    turned(m, (x, y, z), [(0.62 * k, 0), (0.5 * k, 0.3 * k)], IRON, sides=6, caps=(False, True), tex="metal", c2=IRON2)
    turned(m, (x, y, z), [(0.42 * k, 0.28 * k), (0.48 * k, 0.8 * k), (0.4 * k, 1.25 * k)], LAMP, sides=6, caps=(False, False), tex="glow")
    turned(m, (x, y, z), [(0.66 * k, 1.2 * k), (0.0, 2.0 * k)], RED, sides=6, tex="metal", c2=RED2)


def skull(m, z, k, color=SAIL, dark=RED2, y=0.0):
    """Friendly skull and crossbones painted on a deck, facing -Y at the top."""
    for s in (-1, 1):
        a = rad(33 * s)
        R = lambda px, py: (k * (px * math.cos(a) - py * math.sin(a)), y + k * (px * math.sin(a) + py * math.cos(a)))
        decal(m, [R(*p) for p in ((-1.75, -0.16), (-2.05, -0.42), (-2.3, -0.12), (-2.3, 0.12), (-2.05, 0.42), (-1.75, 0.16), (1.75, 0.16), (2.05, 0.42), (2.3, 0.12), (2.3, -0.12), (2.05, -0.42), (1.75, -0.16))], z + 0.01 * s, color, tex="bone", c2=SAIL2)
    decal(m, [(k * px, y + k * py) for px, py in ((-0.5, 1.0), (-0.55, 0.5), (-1.05, 0.2), (-1.1, -0.5), (-0.6, -1.05), (0.6, -1.05), (1.1, -0.5), (1.05, 0.2), (0.55, 0.5), (0.5, 1.0))], z + 0.04, color, tex="bone", c2=SAIL2)
    for s in (-1, 1):
        decal(m, ngon(7, 0.32 * k, 10, s * 0.45 * k, y - 0.2 * k), z + 0.07, dark)
    decal(m, [(-0.13 * k, y + 0.38 * k), (0, y + 0.12 * k), (0.13 * k, y + 0.38 * k)], z + 0.07, dark)


def keg(m, M, r, h, n=10, open_top=False):
    """Barrel standing at the origin of M: staves in two shades, iron hoops."""
    first, o = count(m), ngon(n, 1.0)
    q = [(0.8, 0), (0.88, 0.12), (0.97, 0.3), (1.0, 0.5), (0.97, 0.7), (0.88, 0.88), (0.8, 1.0)]
    R = lambda i, j: [at(scaled(o, q[k][0] * r), q[k][1] * h) for k in range(i, j + 1)]
    for i, j, c in ((0, 1, 0), (1, 2, 1), (2, 4, 0), (4, 5, 1), (5, 6, 0)):
        skin(m, R(i, j), [(IRON, IRON2)] if c else [(KEG, KEG2), ("#A95C36", KEG2)], 1, tex="metal" if c else "wood", ts=0.8)
    if open_top:
        skin(m, [at(scaled(o, 0.8 * r), h), at(scaled(o, 0.68 * r), h), at(scaled(o, 0.7 * r), h * 0.85)], [(KEG, KEG2)], 1, tex="wood")
    else:
        decal(m, scaled(o, 0.8 * r), h, "#D08A52", tex="wood", c2=KEG2)
        decal(m, scaled(o, 0.8 * r), 0, "#D08A52", want=(0, 0, -1), tex="wood", c2=KEG2)
    tilt(m, first, M)


def weed(m, x, y, z, w, L, d=1, s=1):
    """Wet seaweed hanging down a wall that faces d * Y."""
    m.plate((x, y, z), [(-w / 2, 0), (-w * 0.35, -L * 0.45), (-w * 0.55, -L * 0.72), (0.1 * s, -L), (w * 0.4, -L * 0.6), (w * 0.5, 0)], 0.16, WEED, tex="leaf", c2=WEED2)


# ---------------------------------------------------------------------- ground
@S.model(tris=300, res=1024)
def WreckTile(m):
    """Damp grey sand with faint wet patches, driftwood bits and pebbles. The edges stay plain, so any edge meets any other."""
    m.piece("Body")
    block(m, (0, 0, 0.99), (32, 32, 1.98), "#918470", ch=0, tex="skin", c2="#857966", ts=3)
    decal(m, rect(-16, 16, -16, 16), 2.0, "#918470", tex="skin", c2="#857966", ts=3)  # own sheet: no painted highlight along the seams
    for i, (x, y, rx, ry, a) in enumerate(((-4.6, 5.8, 10.2, 5.6, 24), (8.6, -7.4, 6.4, 4.2, -38), (-9.6, -9.6, 4.6, 2.8, 12), (10.8, 9.8, 3.6, 2.4, 65))):
        for k, c in enumerate(("#8E816E", "#8B7F6C", "#887C6A")):  # damp patches fade in three faint steps
            decal(m, blob(x, y, rx * (1 - 0.2 * k), ry * (1 - 0.2 * k), 12, i + 3, 0.2, a), 2.02 + 0.02 * k, c, tex="skin", c2="#817664", ts=3)
    lit, dark = ("#968975", "#918470"), ("#887C69", "#847865")
    for x, y, L, a, w in ((-9.5, 10.5, 9, 12, 1.0), (11.2, 6.0, 7, 20, 0.9), (-2.5, 4.2, 9, 6, 1.0), (6.4, -1.8, 9, 10, 1.0), (10.6, -9.4, 7, -12, 0.9), (-10.4, -11.2, 7, 14, 0.9), (1.6, -11.8, 7, 6, 0.8)):
        c, s = math.cos(rad(a)), math.sin(rad(a))  # short wind ripples, evenly spread
        ridge(m, [(x + u * L * c - v * s, y + u * L * s + v * c) for u, v in ((-0.5, 0), (0, 0.7), (0.5, -0.1))], w, 0.14, 2.06, lit, dark, tex="skin", ts=3)
    for x, y, L, a in ((-13.0, 13.0, 2.6, 24), (1.0, -7.6, 2.2, -35), (13.0, 1.6, 2.4, 70)):
        block(m, (x, y, 2.06), (L, 0.7, 0.26), "#85908F", ch=0, rot=(0, 0, a), tex="wood", c2="#667078", ts=3)
    for x, y, r in ((-12.6, -3.4, 0.36), (4.0, 5.4, 0.32), (12.6, 12.8, 0.34), (-1.4, 13.0, 0.3), (6.0, -13.2, 0.36), (-13.0, -13.4, 0.3)):
        bead(m, (x, y, 2.04), r, "#7F8488", h=0.6, sides=5, tex="stone", c2="#686F78", ts=4)


@S.model(tris=500)
def WreckWall(m):
    """Side of a stranded galleon: tarred planks, red gun ports, a broken rail with a sail caught on it.
    The section is the same along X, so copies make one long ship."""
    m.piece("Body")
    prof = [(1.5, 0), (2.0, 1.3), (2.35, 2.6), (2.4, 3.9), (2.2, 5.2), (2.0, 6.3)]
    looks = [("#5E7E78", "#2F4A5C"), (HULL, HULL2), ("#9C6448", HULL2), (HULL, HULL2), ("#9C6448", HULL2)]

    def band(rows, c, c2, tex="wood"):
        for s in (1, -1):
            mesh(m, [(x, s * y, z) for y, z in rows for x in (-8, 8)], [[2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2] for i in range(len(rows) - 1)], c, tex=tex, c2=c2, ts=1.6)
            face(m, (0, s, 0))

    for (a, b), (c, c2) in zip(zip(prof, prof[1:]), looks):
        band([(a[0] + 0.07, a[1]), (b[0] + 0.02, b[1] - 0.1), (b[0] - 0.12, b[1])], c, c2)
    band([(2.0, 6.2), (2.65, 6.2), (2.65, 6.75)], RED, RED2)
    for x in (-8, 8):
        flat(m, [(x, y + 0.07, z) for y, z in prof] + [(x, -y - 0.07, z) for y, z in prof[::-1]], HULL2, want=(x, 0, 0), tex="wood")
        flat(m, [(x, -2.65, 6.2), (x, 2.65, 6.2), (x, 2.65, 6.75), (x, -2.65, 6.75)], RED2, want=(x, 0, 0), tex="wood")
    for i in range(3):
        y0, y1 = -2.65 + 5.3 * i / 3, -2.65 + 5.3 * (i + 1) / 3
        flat(m, [(-8, y0, 6.75), (8, y0, 6.75), (8, y1, 6.75), (-8, y1, 6.75)], RED if i != 1 else DRIFT[1], tex="wood", c2=RED2 if i != 1 else DRIFT2, ts=1.6)
    for x in (-7.2, -4.4, -1.6, 4.4, 7.2):  # balusters, one broken off
        turned(m, (x, 0, 6.7), [(0.35, 0), (0.5, 0.5), (0.3, 1.5)], DRIFT[2], sides=6, caps=(False, False), tex="wood", c2=DRIFT2)
    m.cone((1.5, 0, 7.1), 0.4, 0.9, DRIFT[3], sides=5, smooth=False, tex="wood", c2=DRIFT2)
    loft(m, [[(-8, y, z) for y, z in ((-0.7, 8.1), (0.7, 8.1), (0.7, 8.6), (-0.7, 8.6))], [(-0.4, y, z) for y, z in ((-0.7, 8.1), (0.7, 8.1), (0.4, 8.6), (-0.7, 8.6))], [(0.5, -0.4, 8.3)]], HULL, tex="wood", c2=HULL2)
    loft(m, [[(8, y, z) for y, z in ((0.7, 8.1), (-0.7, 8.1), (-0.7, 8.6), (0.7, 8.6))], [(3.4, y, z) for y, z in ((0.7, 8.1), (-0.7, 8.1), (-0.7, 8.6), (0.4, 8.6))], [(2.3, 0.4, 8.25)]], HULL, tex="wood", c2=HULL2)
    for x in (-5.333, 0, 5.333):
        block(m, (x, 2.22, 4.0), (2.1, 0.5, 2.0), RED, ch=0, tex="wood", c2=RED2)
        flat(m, [(x + a, 2.5, 4.0 + b) for a, b in rect(-0.78, 0.78, -0.75, 0.75)], "#2A1C3A", want=(0, 1, 0), tex="plain")
        turned(m, (x, 2.3, 4.0), [(0.5, 0), (0.7, 1.2)], GOLD, sides=7, rot=(-90, 0, 0), caps=(False, True), tex="metal", c2=GOLD2)
        flat(m, [(x + a, 3.52, 4.0 + b) for a, b in ngon(7, 0.45)], "#2A1C3A", want=(0, 1, 0), tex="plain")
    for i in range(4):  # sail caught on the rail
        c, c2 = ((SAIL, SAIL2), (RED, RED2))[i % 2]
        x0, x1 = 3.7 + i * 0.95, 4.65 + i * 0.95
        low = lambda x: 3.9 + 0.9 * math.sin(x * 2.1)
        cloth(m, [[(x, -0.95, 7.9) for x in (x0, x1)], [(x, 0.4, 8.85) for x in (x0, x1)], [(x, 2.75, 6.9) for x in (x0, x1)], [(x0, 2.95, low(x0) + 1.6), (x1, 2.95, low(x1) + 1.6)]], (0, 0.05, 0.1), c, tex="cloth", c2=c2)
    weed(m, -6.9, 2.75, 6.3, 0.8, 2.6)
    weed(m, -2.7, 2.75, 6.3, 0.9, 3.2, s=-1)
    loft(m, [[(x, 1.4, 0), (x, 2.1, h), (x, 2.5, h * 0.7), (x, d, 0)][::-1] for x, h, d in ((-8, 0.6, 2.8), (-4, 1.4, 3.1), (0, 0.5, 2.7), (4, 1.2, 3.1), (8, 0.6, 2.8))], SAND, caps=(False, False), tex="skin", c2=SAND2, ts=2)


# ---------------------------------------------------------------------- platforms
@S.model(tris=500)
def WreckCap(m):
    """Deck hatch: silver driftwood planks in a red frame with gold corners."""
    m.piece("Body")
    o = [(-6, -5.2), (-5.2, -6), (5.2, -6), (6, -5.2), (6, 5.2), (5.2, 6), (-5.2, 6), (-6, 5.2)]
    loft(m, [at(ngon(8, 4.7, 202.5), 0), at(scaled(o, 0.86), 1.52)], HULL, tex="wood", c2=HULL2)
    skin(m, [at(scaled(o, 0.84), 1.5), at(scaled(o, 0.98), 1.5), at(o, 1.7), at(o, 2.8), at(inset(o, 0.2), 3.0), at(inset(o, 1.0), 3.0), at(inset(o, 1.05), 2.8)], [(RED, RED2)], 1, tex="wood")
    d = inset(o, 1.0)
    decal(m, d, 2.82, "#3A3352", tex="plain")
    w = 10 / 7
    for i in range(7):
        x0 = -5 + w * i
        p = clip(d, x0 + 0.07, x0 + w - 0.07)
        p = [(x, max(-4.93, min(4.93, y))) for x, y in p]
        decal(m, p, 3.0, DRIFT[(i * 3) % 4], tex="wood", c2=DRIFT2)
        for y in (-3.9, 3.9):
            decal(m, ngon(5, 0.2, 0, x0 + w / 2, y), 3.03, IRON2)
    for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        q = [(5.2, 6.12), (6.12, 5.2), (6.12, 3.2), (5.0, 3.2), (5.0, 5.0), (3.2, 5.0), (3.2, 6.12)]
        prism(m, [(x * sx, y * sy) for x, y in q][:: -1 if sx * sy > 0 else 1], 1.55, 3.05, GOLD, bottom=False, tex="metal", c2=GOLD2)
        bead(m, (sx * 5.45, sy * 5.45, 3.05), 0.36, "#FFE9A0", tex="metal", c2=GOLD)
    for x, w_, L, s in ((-1.8, 0.9, 1.7, 1), (1.4, 0.8, 1.3, -1)):
        weed(m, x, 6.05, 2.6, w_, L, s=s)


@S.model(tris=250)
def WreckColumn(m):
    """Giant barrel. Stacks end on end."""
    LIGHT["h"] = 0.01
    m.piece("Body")
    o = ngon(12, 1.0, 15)
    q = [(4.0, 0), (4.05, 0.75), (4.35, 2.2), (4.45, 3.0), (4.5, 4.0), (4.45, 5.0), (4.35, 5.8), (4.05, 7.25), (4.0, 8)]
    R = lambda i, j: [at(scaled(o, q[k][0]), q[k][1]) for k in range(i, j + 1)]
    for i, j, hoop in ((0, 1, 1), (1, 2, 0), (2, 3, 1), (3, 5, 0), (5, 6, 1), (6, 7, 0), (7, 8, 1)):
        skin(m, [at(scaled(o, r), z) for (r, z) in q[i : j + 1]], [(IRON, IRON2)] if hoop else [(KEG, KEG2), ("#A4583A", KEG2)], 1, tex="metal" if hoop else "wood")
    decal(m, scaled(o, 4.1), 8, "#CB834C", tex="wood", c2=KEG2)
    for a, z in ((75, 3.95), (195, 3.95), (315, 3.95)):
        d = (math.cos(rad(a)), math.sin(rad(a)), 0)
        bead(m, (d[0] * 4.3, d[1] * 4.3, z), 0.7, GOLD, n=d, h=0.5, tex="metal", c2=GOLD2)


@S.model(tris=800, res=1024)
def WreckTower(m):
    """Giant ship's wheel lying flat on a hull drum, lanterns on its corner handles."""
    m.piece("Body")
    o = lobes(16, 6.25, 0.0, k=1, square=4.0, phase=0)
    P = lambda k: scaled(o, k)
    skin(m, [at(P(0.74), 0), at(P(0.86), 1.9), at(P(0.92), 3.4)], [(HULL, HULL2), ("#9C6448", HULL2)], 1, tex="wood")
    skin(m, [at(P(0.92), 3.4), at(P(0.97), 3.45), at(P(0.97), 4.3), at(P(0.9), 4.3)], [(IRON, IRON2)], 1, tex="metal")
    skin(m, [at(P(0.9), 4.7), at(P(1.0), 4.8), at(P(1.02), 5.75), at(P(0.98), 6.0), at(P(0.8), 6.0)], [(RED, RED2)], 1, tex="wood")
    skin(m, [at(P(0.88), 4.25), at(P(0.9), 4.72)], [(HULL2, INK)], 1, tex="wood")
    deck(m, o, 6.0, [(0.8, 0.3, [(DRIFT[0], DRIFT2), (DRIFT[1], DRIFT2)], 1)], tex="wood")
    c = ngon(16, 1.0)
    decal(m, scaled(c, 2.3), 6.04, RED, tex="wood", c2=RED2)
    decal(m, scaled(c, 1.75), 6.08, GOLD, tex="metal", c2=GOLD2)
    decal(m, starpts(4, 1.4, 0.55, 45), 6.12, SAIL, tex="bone", c2=SAIL2)
    for i in range(8):
        a = rad(45 * i)
        d, n = Vector((math.cos(a), math.sin(a))), Vector((-math.sin(a), math.cos(a)))
        far = 6.25 * (0.8 if i % 2 == 0 else 0.8 * 2**0.25)
        decal(m, [tuple(d * r + n * w) for r, w in ((2.0, -0.5), (far + 0.1, -0.42), (far + 0.1, 0.42), (2.0, 0.5))], 6.03, KEG, tex="wood", c2=KEG2)
        e = 6.25 * (1.0 if i % 2 == 0 else 2**0.25)
        r = 0.55 if i % 2 == 0 else 0.7
        turned(m, (d.x * e, d.y * e, 5.3), [(r * 0.7, -0.5), (r, 0.15 if i % 2 == 0 else 0.5), (r * 0.8, 0.72 if i % 2 == 0 else 1.1)], KEG, sides=7 if i % 2 else 5, rot=aim((d.x, d.y, 0)), caps=(False, True), tex="wood", c2=KEG2)
        if i % 2:
            lantern(m, d.x * 6.75, d.y * 6.75, 5.98, 0.95)
        elif i % 4 == 2:
            weed(m, *(0, 0, 0), 1.0, 1.9, s=1)
            tilt(m, count(m) - 1, turn(z=45 * i - 90, at=(d.x * 6.28 + n.x * 1.6, d.y * 6.28 + n.y * 1.6, 5.4)))


@S.model(tris=500)
def WreckBouncer(m):
    """Coil of ship's rope with a tight red sail cushion."""
    m.piece("Body")
    for z, R, c in ((0.62, 3.25, ROPE), (1.55, 3.05, "#D9AE66")):
        for i in range(2):
            ringarc(m, R, 0.72, i * 180, i * 180 + 180, 6, z, c, ring=6, squash=0.86, tex="cloth", c2=ROPE2, ts=0.5)
    decal(m, ngon(10, 2.8), 0.35, "#4A3040", tex="wood", c2="#2C1C34")
    for a in (90, 210, 330):
        block(m, (3.15 * math.cos(rad(a)), 3.15 * math.sin(rad(a)), 1.15), (1.75, 0.65, 2.45), IRON, ch=0.25, rot=(0, 0, a), tex="metal", c2=IRON2)
    m.piece("Extra", joint=(0, 0, 0.7))
    o = ngon(14, 1.0)
    skin(m, [at(scaled(o, r), z) for r, z in ((1.9, 0.7), (2.35, 1.7), (2.55, 2.45))], [(SAIL, SAIL2), (RED, RED2)], 1, tex="cloth")
    skin(m, [at(scaled(o, r), z) for r, z in ((2.55, 2.45), (2.35, 2.95), (0.01, 3.0))], [(RED, RED2)], 1, tex="cloth")
    decal(m, scaled(o, 1.9), 0.7, SAIL2, want=(0, 0, -1))
    skull(m, 3.02, 0.82, y=0.05)


@S.model(tris=400)
def WreckMover(m):
    """Raft of driftwood planks on two barrels, a red arrow painted both ways."""
    m.piece("Body")
    q = random.Random(6)
    for i in range(5):
        w, y = 1.6, -3.2 + 1.6 * i
        a, b = 6 - q.uniform(0, 0.7), 6 - q.uniform(0, 0.7)
        block(m, ((a - b) / 2, y, 1.72), (a + b, w - 0.12, 0.56), DRIFT[(i * 3) % 4], ch=0.1, tex="wood", c2=DRIFT2)
    decal(m, rect(-5, 5, -3.8, 3.8), 1.5, "#3A3352")
    for s in (-1, 1):
        o = ngon(8, 1.0)
        prof = [(-3.7, 0.62), (-2.6, 0.72), (0, 0.76), (2.6, 0.72), (3.7, 0.62)]
        T = lambda y, r: [(s * 3.9 + a * r, y, 0.76 + b * r) for a, b in o][::-1]
        loft(m, [T(*p) for p in prof], KEG, tex="wood", c2=KEG2)
        for y in (-2.4, 2.4):
            loft(m, [T(y - 0.25, 0.78), T(y + 0.25, 0.78)], IRON, tex="metal", c2=IRON2)
        block(m, (s * 5.0, 0, 1.96), (0.42, 8.0, 0.2), ROPE, ch=0, tex="cloth", c2=ROPE2)
    decal(m, [(4.4, 0), (2.4, 2.1), (2.4, 0.75), (-2.4, 0.75), (-2.4, 2.1), (-4.4, 0), (-2.4, -2.1), (-2.4, -0.75), (2.4, -0.75), (2.4, -2.1)], 2.03, RED, tex="wood", c2=RED2)


@S.model(tris=350)
def WreckCrumble(m):
    """Rotten deck boards, snapped and full of gaps, on two old beams."""
    m.piece("Body")
    w = 1.6
    cuts = [(1.1, 0.8), (-1.5, 0.7), (0.5, 1.1), (2.2, 0.6), (-0.7, 0.9)]
    for i, (cut, gap) in enumerate(cuts):
        x0, x1 = -4 + w * i + 0.08, -4 + w * (i + 1) - 0.08
        t = [x0 + (x1 - x0) * k / 4 for k in range(5)]
        z = (0.0, 0.55, -0.15, 0.6, 0.1)
        c, c2 = (("#C6D0B0", "#6F7F74"), ("#AFBFA8", "#5F7272"), ("#D5D8BC", "#7C8874"))[i % 3]
        hi, lo = 4 - (i * 7 % 3) * 0.18, -4 + (i * 5 % 3) * 0.2
        prism(m, [(x1, hi), (x0, hi)] + [(a, cut + gap / 2 + b) for a, b in zip(t, z)], 1.35, 2.0, c, tex="wood", c2=c2)
        prism(m, [(x0, lo), (x1, lo)] + [(a, cut - gap / 2 + b * 0.8 - 0.1) for a, b in zip(t, z)][::-1], 1.35, 2.0, c, tex="wood", c2=c2)
        for y in (-2.9, 2.9):
            decal(m, ngon(5, 0.17, 0, (x0 + x1) / 2 + 0.3, y), 2.03, "#C25A34")
        a, y = (x0 + x1) / 2, cut + 1.6 if cut < 1 else cut - 2.9  # long split
        decal(m, [(a - 0.35, y + 0.9), (a - 0.12, y + 0.1), (a - 0.3, y - 0.9), (a + 0.06, y + 0.05)], 2.03, "#4A4452")
    for y in (-2.9, 2.9):
        block(m, (0, y, 0.92), (7.4, 0.95, 0.82), HULL, ch=0, tex="wood", c2=HULL2)
        for x in (-3, 3):
            block(m, (x, y, 0.3), (1.0, 1.1, 0.6), "#7D8796", ch=0, tex="stone", c2="#4A526C")
    decal(m, ngon(10, 3.6), 0.12, "#4B3A4C", tex="skin", c2="#33283E")


@S.model(tris=800)
def WreckCannon(m):
    """Powder keg turned cannon on a driftwood carriage with ship's wheels. Aims forward and up."""
    m.piece("Body")
    block(m, (0, -0.5, 1.4), (4.9, 6.2, 0.95), DRIFT[1], tex="wood", c2=DRIFT2)
    for s in (-1, 1):
        cheek = [(-3.5, 1.2), (2.7, 1.2), (2.9, 2.4), (1.2, 4.1), (-1.0, 4.1), (-1.0, 3.3), (-2.2, 3.3), (-2.2, 2.4), (-3.5, 2.4)]
        m.plate((s * 2.75, 0, 0), cheek, 0.6, DRIFT[2], rot=(0, 0, 90), tex="wood", c2=DRIFT2)
        turned(m, (s * 2.85, 0.1, 3.4), [(0.6, -0.5), (0.6, 0.5)], GOLD, sides=8, rot=(0, 90, 0), tex="metal", c2=GOLD2)
        for y, R, sp in ((1.7, 1.45, 0), (-2.5, 1.25, 20)):
            wx = s * 3.35
            turned(m, (wx, y, R + 0.5), [(R, -0.28), (R, 0.28)], RED, sides=12, rot=(0, 90, 0), tex="wood", c2=RED2)
            flat(m, [(wx + s * 0.31, y + a, R + 0.5 + b) for a, b in ngon(12, R * 0.72)], "#43304C", want=(s, 0, 0), tex="wood", c2="#2C1C34")
            for k in range(3):
                m.box((wx + s * 0.1, y, R + 0.5), (0.62, 0.34, 2 * (R + 0.42)), KEG, rot=(60 * k + sp, 0, 0), bevel=0, tex="wood", c2=KEG2)
            bead(m, (wx + s * 0.4, y, R + 0.5), 0.5, GOLD, n=(s, 0, 0), h=0.5, tex="metal", c2=GOLD2)
    m.piece("Head", joint=(0, 0.1, 3.4))
    J, rot = (0, 0.1, 3.4), (-42, 0, 0)
    c = ngon(14, 1.0)
    R = lambda *q: [at(scaled(c, r), z) for r, z in q]
    K = dict(loc=J, rot=rot)
    decal(m, scaled(c, 1.75), -2.4, KEG, want=(0, -1, -1), tex="wood", c2=KEG2, **K)
    wood, iron = [(KEG, KEG2), ("#A95C36", KEG2)], [(IRON, IRON2)]
    for q, w in (((1.75, -2.4), (2.06, -1.6)), 1), (((2.06, -1.6), (2.18, -0.9)), 0), (((2.18, -0.9), (2.28, 0.2), (2.24, 1.0)), 1), (((2.24, 1.0), (2.17, 1.7)), 0), (((2.17, 1.7), (2.05, 2.5)), 1), (((2.05, 2.5), (2.6, 2.6), (2.6, 3.15), (2.05, 3.2)), 2):
        skin(m, R(*q), wood if w == 1 else iron if w == 0 else [(GOLD, GOLD2)], 1, tex="wood" if w == 1 else "metal", **K)
    skin(m, R((2.05, 3.2), (1.75, 0.3)), [("#5E3650", "#33203E")], 1, tex="wood", **K)
    decal(m, scaled(c, 1.78), 0.35, "#FF8A2E", want=(0, 1, 1), tex="lava", c2=LAMP, **K)
    first = count(m)
    rope(m, [(0, 0, -2.4), (0.1, -0.1, -3.0), (0.6, 0.3, -3.4)], [0.2, 0.18, 0.16], SAIL, sides=5, steps=1, tex="cloth", c2=SAIL2)
    star(m, (0.6, 0.3, -3.45), 0.5, 0.3, "#FFB02E", up=(0.4, 0.2, -1), n=5, tex="glow")
    tilt(m, first, turn(x=-42, at=J))


# ---------------------------------------------------------------------- props
@S.model(tris=500)
def WreckPropMast(m):
    """Snapped mast leaning in the sand: crow's nest, torn striped sail, ragged flag."""
    m.piece("Body")
    first = count(m)
    turned(m, (0, 0, -0.3), [(0.72, 0), (0.55, 6), (0.42, 11.2), (0.0, 12.2)], KEG, sides=7, tex="wood", c2=KEG2)
    turned(m, (0, 0, 1.6), [(0.8, 0), (0.78, 0.7)], ROPE, sides=7, tex="cloth", c2=ROPE2)
    turned(m, (0, 0, 9.2), [(0.7, 0), (1.35, 0.35), (1.5, 1.5), (1.25, 1.5), (1.15, 0.6)], HULL, sides=8, tex="wood", c2=HULL2)
    turned(m, (0, 0, 9.2), [(1.52, 0.8), (1.58, 1.2)], GOLD, sides=8, tex="metal", c2=GOLD2)
    for z, L in ((8.6, 3.4), (3.4, 2.9)):
        loft(m, [[(x, 0.55 + a * r, z + b * r) for a, b in ngon(6, 1)] for x, r in ((-L, 0.2), (0, 0.33), (L, 0.2))], DRIFT[1], tex="wood", c2=DRIFT2)
    n = 5
    low = [4.6, 3.6, 5.2, 3.4, 4.2, 3.7]
    for i in range(n):
        c, c2 = ((SAIL, SAIL2), (RED, RED2))[i % 2]
        x = [-3.0 + 1.2 * k for k in (i, i + 1)]
        by = lambda a: 1.6 - abs(a) * 0.18
        cloth(m, [[(a, 0.9, 8.45) for a in x], [(a * 0.98, by(a), 6.7) for a in x], [(x[0] * 0.95, by(x[0]) - 0.1, low[i]), (x[1] * 0.95, by(x[1]) - 0.1, low[i + 1])]], (0, 0.14, 0), c, tex="cloth", c2=c2)
    m.plate((1.1, 0, 11.3), [(-1.1, 0.45), (0.3, 0.5), (1.3, 0.15), (0.6, -0.05), (1.2, -0.5), (-1.1, -0.4)], 0.14, RED, tex="cloth", c2=RED2)
    tilt(m, first, turn(x=9, y=9, z=0))
    mound(m, 2.6, 1.0, SAND, SAND2, tex="skin")
    keg(m, turn(y=84, z=35, at=(-2.0, 1.7, 0.75)), 0.8, 1.9, n=7)


@S.model(tris=500)
def WreckPropRibs(m):
    """Ribs and keel of a small ship rising out of the sand."""
    m.piece("Body")
    for k, (y, w, h) in enumerate(((-3.6, 1.9, 4.6), (-1.8, 2.6, 5.6), (0.0, 2.9, 5.2), (1.8, 2.6, 4.6), (3.4, 1.7, 4.0))):
        for s in (-1, 1):
            hh = h * (0.55 if (k, s) in ((2, 1), (3, -1)) else 1)
            pts = [(s * 0.2, y, 0.55), (s * w * 0.85, y, 1.4), (s * w, y, 3.2 if hh > 3.2 else 2.1), (s * w * (0.88 if hh > 3.2 else 1), y, hh if hh > 3.2 else 2.9)]
            loft(m, [[(x - s * 0.3 * t, y - 0.36 * t, z + 0.3 * t), (x + s * 0.3 * t, y - 0.36 * t, z - 0.25 * t), (x + s * 0.3 * t, y + 0.36 * t, z - 0.25 * t), (x - s * 0.3 * t, y + 0.36 * t, z + 0.3 * t)] for (x, y, z), t in zip(pts, (1.1, 1.05, 0.9, 0.7))], DRIFT[(k + (s > 0)) % 4], caps=(False, True), tex="wood", c2=DRIFT2)
    loft(m, [[(x * r, y, z + zz) for x, zz in ((-0.45, -0.5), (0.45, -0.5), (0.45, 0.45), (-0.45, 0.45))] for y, z, r in ((-4.6, 1.6, 0.9), (-3.4, 0.6, 1), (3.4, 0.6, 1), (4.6, 1.8, 0.9), (5.3, 4.0, 0.8))], HULL, tex="wood", c2=HULL2)
    for z, y0, y1, dx in ((1.75, -4.0, 2.4, 2.78), (2.85, -4.1, 0.9, 2.98)):  # planks still nailed on
        loft(m, [[(dx * f + a, y, z + b) for a, b in ((0, -0.42), (0.28, -0.42), (0.28, 0.42), (0, 0.42))] for y, f in ((y0, 0.74), (-1.8, 0.98), (min(0.4, y1), 1.04), (y1, 1.0 if y1 > 1 else 1.04))], "#9C6448", tex="wood", c2=HULL2)
    o = blob(0, 0, 3.7, 5.4, 11, 5, 0.06)
    loft(m, [at(o, 0), at(scaled(o, 0.84), 0.6), at(scaled(o, 0.5), 0.75)], SAND, caps=(False, True), tex="skin", c2=SAND2)
    lantern(m, 0, 4.95, 4.1, 0.8)
    star(m, (0.9, 2.6, 0.72), 0.75, 0.25, RED, spin=20, tex="spots", c2=RED2)


@S.model(tris=500)
def WreckPropAnchor(m):
    """Big rusty anchor with its chain, dug into the sand."""
    m.piece("Body")
    st, ru = "#7F93BE", "#C8501E"
    first = count(m)
    m.box((0, 0, 4.0), (0.95, 0.8, 6.0), st, bevel=0.15, taper=0.8, tex="bone", c2=ru, ts=0.8)
    m.torus((0, 0, 7.55), 0.8, 0.25, st, rot=(90, 0, 0), sides=9, ring=4, tex="bone", c2=ru, smooth=False)
    for s in (-1, 1):
        m.box((s * 1.25, 0, 6.2), (2.1, 0.6, 0.65), KEG, bevel=0, tex="wood", c2=KEG2)
        m.box((s * 2.2, 0, 6.2), (0.45, 0.82, 0.9), GOLD, bevel=0.1, tex="metal", c2=GOLD2)
        m.plate((0, 0, 0), [(s * 3.2, 4.3), (s * 3.55, 3.0), (s * 3.45, 2.0), (s * 2.6, 2.3), (s * 1.6, 2.7)], 0.95, st, tex="bone", c2=ru, ts=0.8)
    rope(m, [(-2.75, 0, 2.8), (-2.2, 0, 1.6), (0, 0, 0.8), (2.2, 0, 1.6), (2.75, 0, 2.8)], [0.32, 0.48, 0.68, 0.48, 0.32], st, smooth=False, tex="bone", c2=ru, ts=0.8)
    tilt(m, first, turn(20, -10, -8, (0.5, 0.4, 0.05)))
    mound(m, 3.2, 1.1, SAND, SAND2, sy=0.92, tex="skin")
    path = [(-0.75, -2.15, 7.1), (-1.25, -1.9, 5.9), (-1.75, -1.5, 4.6), (-2.05, -1.0, 3.2), (-2.2, -0.2, 2.0), (-2.3, 0.9, 1.05), (-1.7, 2.1, 0.7)]
    for i, (a, b) in enumerate(zip(path, path[1:])):
        a, b = Vector(a), Vector(b)
        d = b - a
        q = d.normalized().to_track_quat("Z", "Y").to_matrix() @ Matrix.Rotation(rad(90 * (i % 2)), 3, "Z")
        L = d.length / 2 + 0.17
        c = (a + b) / 2
        out = [(0.34, 0, -L * 0.6), (0.34, 0, L * 0.6), (0, 0, L), (-0.34, 0, L * 0.6), (-0.34, 0, -L * 0.6), (0, 0, -L)]
        loft(m, [[tuple(c + q @ Vector((x * k, w, z * k))) for x, _, z in out] for w, k in ((-0.15, 0.8), (0, 1.12), (0.15, 0.8))], GOLD if i % 2 else "#E9A93A", tex="metal", c2=GOLD2)


@S.model(tris=500)
def WreckPropTreasure(m):
    """Open treasure chest, gold spilling over the front."""
    m.piece("Body")
    first = count(m)
    prism(m, rect(-2.2, 2.2, -1.35, 1.35), 0.1, 2.0, KEG, foot=0.15, tex="wood", c2=KEG2)
    for x in (-1.95, 0, 1.95):
        block(m, (x, 0, 1.08), (0.5, 2.95, 2.0), IRON, ch=0, tex="metal", c2=IRON2)
    arc = [(1.45 * math.cos(rad(a)), 1.25 * math.sin(rad(a))) for a in range(0, 181, 36)]
    T = lambda y, z: (y * 0.35 - z * 0.94 - 0.95, y * 0.94 + z * 0.35 + 3.08)
    for x0, x1, c, c2, k, tex in ((-2.25, 2.25, KEG, KEG2, 1, "wood"), (-2.3, -1.75, IRON, IRON2, 1.06, "metal"), (1.75, 2.3, IRON, IRON2, 1.06, "metal")):
        loft(m, [[(x, *T(y * k, z * k)) for y, z in arc][::-1] for x in (x0, x1)], c, tex=tex, c2=c2)
    flat(m, [(x, *T(y, -0.03)) for x, y in rect(-1.95, 1.95, -1.15, 1.15)], RED2, want=(0, 1, 0.3), tex="cloth", c2="#5A1236")
    h = ngon(9, 1.0)
    loft(m, [[(x * 1.95 * k, y * 1.2 * k + dy, z) for x, y in h] for k, z, dy in ((1, 1.8, 0), (0.85, 2.35, 0), (0.4, 2.75, -0.1))], GOLD, tex="scales", c2=GOLD2, ts=2.2)
    block(m, (0, 1.5, 1.55), (0.95, 0.3, 1.0), GOLD, ch=0.1, tex="metal", c2=GOLD2)
    flat(m, [(a, 1.67, 1.5 + b) for a, b in ngon(6, 0.2)], INK, want=(0, 1, 0))
    m.crystal((-1.1, 0.3, 2.1), 0.36, 1.0, "#4FE0E8", c2="#2470D0", rot=(-20, -20, 0), sides=5)
    m.crystal((1.15, 0.4, 2.1), 0.34, 0.95, "#FF5C9C", c2="#A01C7C", rot=(-20, 25, 0), sides=5)
    turned(m, (0.1, 0.1, 2.6), [(0.55, 0), (0.62, 0.35)], GOLD, sides=8, tex="metal", c2=GOLD2)
    for k in range(4):
        a = rad(90 * k + 45)
        m.cone((0.1 + 0.48 * math.cos(a), 0.1 + 0.48 * math.sin(a), 3.15), 0.24, 0.5, GOLD, sides=4, smooth=False, tex="metal", c2=GOLD2)
    tilt(m, first, turn(4, 3, 8, (0, -0.5, 0.35)))
    mound(m, 3.6, 0.65, SAND, SAND2, n=10, sy=0.85, tex="skin")
    q = random.Random(3)
    for x, y, z in ((-1.4, 1.9, 0.62), (-0.5, 2.2, 0.55), (0.6, 2.0, 0.62), (1.6, 2.0, 0.55), (2.5, 1.2, 0.45), (0.2, 2.75, 0.4)):
        turned(m, (x, y, z), [(0.42, -0.08), (0.42, 0.1)], GOLD, sides=7, rot=(q.uniform(-25, 5), q.uniform(-18, 18), 0), tex="metal", c2=GOLD2)


@S.model(tris=500)
def WreckPropCrates(m):
    """Washed-up cargo: crates, a keg and a burning lantern."""
    m.piece("Body")

    def crate(c, s, a, col, col2, trim):
        first = count(m)
        block(m, (0, 0, s / 2), (s * 0.92, s * 0.92, s * 0.96), col, ch=0, tex="wood", c2=col2)
        for x in (-1, 1):
            for y in (-1, 1):
                block(m, (x * s * 0.43, y * s * 0.43, s / 2), (s * 0.16, s * 0.16, s), trim, ch=0, tex="wood", c2=col2)
        for z in (0.08, 0.92):
            for k in (0, 1):
                for y in (-1, 1):
                    p = (0, y * s * 0.45, z * s) if k else (y * s * 0.45, 0, z * s)
                    block(m, p, (s * 0.72, s * 0.13, s * 0.15) if k else (s * 0.13, s * 0.72, s * 0.15), trim, ch=0, tex="wood", c2=col2)
        tilt(m, first, turn(z=a, at=c))

    crate((-0.8, -0.4, 0.15), 3.0, 12, DRIFT[1], DRIFT2, DRIFT[2])
    crate((-0.6, -0.5, 3.12), 2.0, -20, RED, RED2, "#F0705A")
    keg(m, turn(z=10, at=(1.95, 0.5, 0.2)), 1.05, 2.5, n=8)
    lantern(m, 1.95, 0.5, 2.68, 0.95)
    mound(m, 3.4, 0.5, SAND, SAND2, tex="skin", n=10, sy=0.9)


S.run()
