"""Climbable centrepieces, set a: one giant toy per planet, about 44 x 44 and up to 26 high. stand() marks the flat tops;

py -3 run.py check_landmarks_a.py measures them on the finished mesh and writes src/shared/Landmarks/<Id>.luau."""

import contextlib
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

import kit
from kit import shade

INK_ = "#141830"
LIGHT = {"h": None}


class FlatPainter(kit.Painter):
    """LIGHT["h"] = 0.01 paints even light from top to bottom, for things that tile or get tinted."""

    def __init__(self, radius, height):
        super().__init__(radius, LIGHT["h"] or height)


def _closed_tree(ob, plain=kit._tree):
    """Open sheets have no inside, so they must never hide other faces."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    shut = all(e.is_manifold for e in bm.edges)
    bm.free()
    return plain(ob) if shut else BVHTree.FromPolygons([(0, 0, -999), (1, 0, -999), (0, 1, -999)], [(0, 1, 2)])


kit.Painter, kit._tree = FlatPainter, _closed_tree


# ---------------------------------------------------------------------- helpers
def rad(a):
    return math.radians(a)


def rect(w, d, x=0.0, y=0.0):
    """Counter-clockwise rectangle centred on x, y."""
    return [(x - w / 2, y - d / 2), (x + w / 2, y - d / 2), (x + w / 2, y + d / 2), (x - w / 2, y + d / 2)]


def octo(w, cut, d=None, x=0.0, y=0.0):
    """Rectangle with cut corners (8 points, counter-clockwise, starting on the front-left of the -Y side)."""
    a, b = w / 2, (d or w) / 2
    c = cut
    return [(x + p, y + q) for p, q in ((-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c))]


def ngon(n, r, x=0.0, y=0.0, turn=0.0):
    return [(x + r * math.cos(rad(turn + 360 * i / n)), y + r * math.sin(rad(turn + 360 * i / n))) for i in range(n)]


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
        # line through b + n0 * d0 along e0 meets the line through b + n1 * d1 along e1
        q = (n1 * d[i]) - (n0 * d[i - 1])
        t = (q.x * e1.y - q.y * e1.x) / det
        out.append(tuple(b + n0 * d[i - 1] + e0 * t))
    return out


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


def chunk(m, poly, z0, z1, color, ch=0.15, drop=None, **kw):
    """Slab with a sloped rim. drop = height of the slope (None = all the way down, cheapest)."""
    poly = ccw(poly)
    levels = [(poly, z0), (inset(poly, ch), z1)] if drop is None else [(poly, z0), (poly, z1 - drop), (inset(poly, ch), z1)]
    return loft(m, levels, color, **kw)


def hoop(m, loop, color, **kw):
    """Closed ring: loop = [(polygon, z), ...] goes once round the cross-section."""
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for x, y in poly] for poly, z in loop]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    loc, rot = kw.pop("loc", (0, 0, 0)), kw.pop("rot", (0, 0, 0))
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def rim(m, outer, inner, z0, z1, color, ch=0.15, **kw):
    """Flat-topped frame between two outlines."""
    return hoop(m, [(outer, z0), (outer, z1 - ch), (inset(outer, ch), z1), (inner, z1), (inner, z0)], color, **kw)


def bar(m, a, b, w, color, sides=4, **kw):
    """Straight square bar from a to b."""
    kw.setdefault("tex", "metal")
    kw.setdefault("smooth", False)
    return m.tube([a, b], [w / 2, w / 2] if not hasattr(w, "__len__") else [w[0] / 2, w[1] / 2], color, sides=sides, curve=False, **kw)


def pool(seed, n, r, rough=0.18, x=0.0, y=0.0, sx=1.0, sy=1.0):
    """Wobbly blob outline."""
    rnd = random.Random(seed)
    return [(x + math.cos(2 * math.pi * i / n) * r * sx * (1 + rnd.uniform(-rough, rough)), y + math.sin(2 * math.pi * i / n) * r * sy * (1 + rnd.uniform(-rough, rough))) for i in range(n)]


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


def ccw(pts):
    pts = [tuple(p) for p in pts]
    return pts if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1])) > 0 else pts[::-1]


def turned(pts, deg, x=0.0, y=0.0, k=1.0):
    """Scale, turn, then shift an outline."""
    c, s = math.cos(rad(deg)) * k, math.sin(rad(deg)) * k
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in pts]


def polar(r, deg, x=0.0, y=0.0):
    return (x + r * math.cos(rad(deg)), y + r * math.sin(rad(deg)))


def face_up(m):
    """Open sheets have no inside, so turn every face of the last part upwards by hand."""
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


@contextlib.contextmanager
def on_wall(m, az, p):
    """Draw flat things on an upright face. az = where the face looks (0 = +X, 90 = +Y). Local x = viewer's right, local y = up."""
    with moved(m, loc=p, rot=(90, 0, az + 90)):
        yield


def chevron(x, y, w, d, t, az=90):
    """Arrow head outline centred on x, y, pointing to az. w = width, d = depth of the point, t = thickness."""
    p = [(-w / 2, -d / 2 - t / 2), (0, d / 2 - t / 2), (w / 2, -d / 2 - t / 2), (w / 2, -d / 2 + t / 2), (0, d / 2 + t / 2), (-w / 2, -d / 2 + t / 2)]
    return turned(p, az - 90, x, y)


def star(n, r, r2, x=0.0, y=0.0, turn=90.0):
    return [polar(r if i % 2 == 0 else r2, turn + 180 * i / n, x, y) for i in range(2 * n)]


S = kit.Set("landmarks_a")
STEPS_DIR = os.path.join(kit.OUT, "_steps_landmarks_a")

# patterns are scaled to the model size, and these are ten times bigger than a prop: finer everywhere
_plain_add = kit.Model._add


def _fine_add(self, bm, loc, rot, color, tex="plain", c2=None, ts=1.0, **kw):
    return _plain_add(self, bm, loc, rot, color, tex=tex, c2=c2, ts=ts * 2.6, **kw)


kit.Model._add = _fine_add


def landmark(tris=5000):
    """Register a model and save the standing tops it declares with stand(): check_landmarks_a.py measures them on the mesh."""

    def deco(fn):
        def build(m):
            m.steps, m.blocks, m.ramps = [], [], []
            fn(m)
            os.makedirs(STEPS_DIR, exist_ok=True)
            with open(os.path.join(STEPS_DIR, fn.__name__ + ".json"), "w") as f:
                json.dump({"steps": m.steps, "blocks": m.blocks, "ramps": m.ramps}, f)

        build.__name__ = fn.__name__
        S.model(tris=tris, res=1024)(build)
        return fn

    return deco


def stand(m, x, y, top, hx, hy=None, bottom=0):
    """A flat top players stand on: centre, height, half sizes (Blender axes). bottom = underside of a top on a thin stalk."""
    m.steps.append([round(v, 2) for v in (x, y, top, hx, hy or hx, bottom)])


def stand_round(m, x, y, top, r, bottom=0):
    """Round top: one square inside, or two crossed rectangles when it is big."""
    if r < 7.4:
        stand(m, x, y, top, r * 0.7, None, bottom)
    else:
        a, b = r * 0.88, max(r * 0.44, 3.5)
        stand(m, x, y, top, a, b, bottom)
        stand(m, x, y, top, b, a, bottom)


def block(m, x, y, bottom, top, hx, hy=None):
    """Solid part that is no step: walls, stalks, a face. Kept a little inside the mesh."""
    m.blocks.append([round(v, 2) for v in (x, y, bottom, top, hx, hy or hx)])


def slab(m, x0, x1, y0, y1, z0, z1, color, ch=0.3, drop=0.4, **kw):
    """Box from corner to corner with a sloped upper edge."""
    if ch:
        return chunk(m, rect(x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2), z0, z1, color, ch=ch, drop=drop, **kw)
    p = rect(x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2)
    return loft(m, [(p, z0), (p, z1)], color, **kw)


def drum(m, x, y, prof, color, sides=14, **kw):
    """Lathe standing at x, y with hard facets. prof = (radius, z)."""
    kw.setdefault("smooth", False)
    return m.lathe((x, y, 0), prof, color, sides=sides, **kw)


def dots(m, pts, z, r, color, n=8, **kw):
    for i, (x, y) in enumerate(pts):
        decal(m, ngon(n, r * (1 - 0.18 * (i % 3)), x, y, 10 * i), z, color, **kw)


def lump(m, seed, x, y, r, h, color, n=16, sx=1.0, sy=1.0, **kw):
    """Low mound."""
    p = pool(seed, max(n, 16), r, 0.055, x, y, sx, sy)
    return loft(m, [(p, 0), (inset(p, r * 0.12), h * 0.6), (inset(p, r * 0.4), h)], color, **kw)


# ====================================================================== GARDENS
def leaf_step(m, x, y, top, r, az, stem=True):
    """Big flat leaf on a fat stalk. az = where the tip points."""
    G, G2 = "#A6E34E", "#4DB53C"
    if stem:
        drum(m, x, y, [(3.6, 0), (2.7, 1.2), (2.3, top * 0.55), (3.2, top - 1.6), (4.3, top - 0.6)], "#4FAE3E", 10, tex="stripes", c2="#2C8A4A", ts=0.8)
    shape = [(-1.0, 0.0), (-1.12, 0.45), (-0.78, 0.86), (-0.2, 1.0), (0.42, 0.88), (0.92, 0.5), (1.32, 0.0), (0.92, -0.5), (0.42, -0.88), (-0.2, -1.0), (-0.78, -0.86), (-1.12, -0.45)]
    p = turned(shape, az, x, y, r)
    loft(m, [(turned(shape, az, x, y, r * 0.76), top - 1.1), (p, top - 0.45), (inset(p, 0.25), top)], G2, tex="leaf", c2="#2C8A4A", ts=0.7)
    decal(m, inset(p, 0.45), top + 0.03, G, tex="skin", c2="#86D13E")
    d = lambda t, s=0.0: turned([(t, s)], az, x, y, r)[0]
    ribbon(m, [d(-0.8), d(0.2), d(1.1)], [0.7, 0.55, 0.15], top + 0.06, "#E2FF9E", tex="plain")
    for t in (-0.55, -0.05, 0.45):
        for s in (-1, 1):
            ribbon(m, [d(t), d(t + 0.32, s * 0.5 * (1 - 0.3 * abs(t)))], [0.42, 0.14], top + 0.06, "#E2FF9E", tex="plain")


def daisy(m, x, y, z, r, petal="#FFFFFF", tilt=(0, 0), n=8):
    with moved(m, loc=(x, y, z), rot=(tilt[0], tilt[1], 0)):
        for i in range(n):
            p = turned([(0.2, -0.12), (0.7, -0.27), (1.0, 0.0), (0.7, 0.27), (0.2, 0.12)], 360 * i / n, 0, 0, r)
            loft(m, [(p, 0), (inset(p, 0.05 * r), 0.14 * r)], petal, tex="plain", c2="#D8D4F0")
        m.lathe((0, 0, 0), [(0.32 * r, 0), (0.32 * r, 0.18 * r), (0.18 * r, 0.3 * r)], "#FFD23C", sides=7, smooth=False, tex="skin", c2="#F58A1E")


@landmark()
def LandmarkGardens(m):
    """Giant watering can. Leaves climb round it in a spiral, a pot stair goes up behind."""
    CLAY, CLAY2, CREAM = "#FF9A66", "#D9463C", "#FFF2D4"
    SKY, SKY2 = "#5DBEFF", "#3B72E6"
    m.piece("Body")
    cy = -3
    for s, x, y, r in ((1, -1, -2, 13), (2, 9, 9, 8), (3, -10, 7, 9), (4, -8, -13.4, 7.5), (5, 14, -8, 6)):
        lump(m, s, x, y, r, 1.0, "#8C5140", 10, tex="stone", c2="#5E3040", ts=1.5)
    # the can
    drum(m, 0, cy, [(9.6, 0), (9.6, 1.6), (9.0, 1.9), (8.6, 17.6), (9.3, 18.0), (9.3, 20.5), (8.8, 21.0)], SKY, 16, tex="metal", c2=SKY2)
    drum(m, 0, cy, [(9.25, 4.6), (9.25, 7.0)], CREAM, 16, tex="skin", c2="#F2BE8E")
    drum(m, 0, cy, [(9.0, 13.6), (9.0, 14.6)], CREAM, 16, tex="skin", c2="#F2BE8E")
    decal(m, ngon(16, 8.2, 0, cy), 21.03, "#2F86E8", tex="goo", c2="#2563C9", ts=0.8)
    for r, a0 in ((6.4, 20), (4.4, 140), (6.6, 200), (3.0, 290)):
        ribbon(m, [polar(r, a0 + t, 0, cy) for t in (0, 22, 44, 66)], [0.1, 0.55, 0.55, 0.1], 21.06, "#BFEFFF", tex="plain")
    for i in range(5):  # daisies painted round the belly
        a = 11.25 + 45 * i
        with on_wall(m, a, polar(8.63, a, 0, cy) + (10.4,)):
            for k in range(6):
                decal(m, turned([(0.3, -0.25), (1.2, -0.45), (1.6, 0), (1.2, 0.45), (0.3, 0.25)], 60 * k), 0.12, "#FFFFFF", tex="plain")
            decal(m, ngon(7, 0.6), 0.16, "#FFD23C", tex="plain")
    # spout and rose
    sp = [Vector(p) for p in ((7.5, -2, 4.0), (11.4, -1.0, 9.5), (14.4, 0.0, 15.0), (16.2, 0.7, 18.6))]
    m.tube(sp, [2.7, 2.2, 1.7, 1.5], SKY, sides=10, tex="metal", c2=SKY2)
    m.lathe(sp[2] - Vector((0.3, 0, 0.6)), [(2.0, -0.5), (2.2, 0), (2.0, 0.5)], CREAM, rot=(0, 30, 15), sides=10, smooth=False, tex="skin", c2="#F2BE8E")
    d = Vector((0.75, 0.25, 0.62)).normalized()
    e = tuple(math.degrees(q) for q in d.to_track_quat("Z", "Y").to_euler())
    m.lathe(sp[3], [(1.4, -0.3), (3.4, 2.2), (3.5, 2.9), (3.1, 3.2)], "#FF9FCB", rot=e, sides=12, smooth=False, tex="metal", c2="#E0489C")
    with moved(m, loc=sp[3], rot=e):
        dots(m, [polar(q, a) for q, n in ((2.1, 7), (0.01, 1)) for a in [360 * i / n for i in range(n)]], 3.26, 0.5, "#8C2A6A", 6, tex="plain")
    # handle at the back
    m.tube([(6.2, -8.6, 17.4), (12, -13.6, 19.0), (15.4, -16.6, 14.0), (13.4, -15.2, 7.0), (6.6, -9.4, 4.2)], 1.15, "#FFD23C", sides=8, tex="skin", c2="#F58A1E")

    def pot(x, y, r, h, seed):
        drum(m, x, y, [(r * 0.98, 0), (r * 0.8, h - 1.95), (r, h - 1.95), (r, h - 0.3), (r - 0.3, h)], CLAY, 14, tex="skin", c2=CLAY2, ts=0.8)
        decal(m, ngon(14, r - 0.75, x, y), h + 0.03, "#FFD9A8", tex="skin", c2="#FFB681")
        dots(m, [polar(r * 0.55, 60 * i + 20 * seed, x, y) for i in range(6)], h + 0.06, 0.62, CLAY2, 7, tex="plain")
        decal(m, ngon(9, 1.1, x, y), h + 0.06, CLAY2, tex="plain")

    pot(15.2, 13.2, 5.8, 5, 1)
    leaf_step(m, 3.8, 14.0, 9, 5.4, 85)
    leaf_step(m, -8.8, 11.2, 13, 5.4, 110)
    leaf_step(m, -15.4, 0.2, 17, 5.4, 190)
    pot(-13.6, -13.4, 5.8, 7, 2)
    leaf_step(m, -1.2, -17.0, 14, 5.2, 0)
    stand_round(m, 15.2, 13.2, 5, 5.3)
    for x, y, t in ((3.8, 14.0, 9), (-8.8, 11.2, 13), (-15.4, 0.2, 17), (-1.2, -17.0, 14)):
        stand(m, x, y, t, 3.55, None, t - 1)
        block(m, x, y, 0, t - 1, 1.8)
    stand_round(m, -13.6, -13.4, 7, 5.3)
    stand_round(m, 0, cy, 21, 8.7)
    # flower bed
    for x, y, h, r, c in ((9.5, 6.6, 3.4, 1.9, "#FFFFFF"), (-3.4, 7.9, 3.0, 1.7, "#FF9FCB"), (18.6, 5.2, 2.6, 1.7, "#FFFFFF"), (-18.6, 8.6, 3.2, 1.8, "#FF9FCB"), (9.6, -17.6, 3.0, 1.9, "#FFFFFF"), (-18.8, -5.6, 3.0, 1.8, "#FFB52E")):
        bar(m, (x, y, 0.3), (x, y, h), 0.55, "#4FAE3E", sides=5, tex="leaf", c2="#2C8A4A")
        daisy(m, x, y, h, r, c, (-12, 8))
    for i in range(3):  # water drops under the rose
        m.lathe((18.8 - 0.3 * i, 3.6 + 1.4 * i - 1.6, 15 - 3.2 * i), [(0, -0.9), (0.75, -0.2), (0.5, 0.45), (0, 1.3)], "#58C4FF", sides=7, tex="glow")


# ====================================================================== SANDS
@landmark()
def LandmarkSands(m):
    """Half-buried sphinx. Up the paws, over the shoulders or haunches onto the back, then on the crown."""
    STONE, STONE2 = "#F2D08F", "#DB8F52"
    BLOCK, BLOCK2 = "#E0AC68", "#B4623E"
    GOLD, GOLD2 = "#FFB92B", "#D8561E"
    TURQ, TURQ2 = "#22CFC0", "#1377B4"
    LAPIS, LAPIS2 = "#3266EA", "#3426A0"
    br = dict(tex="brick", c2=BLOCK2, ts=0.75)
    top_ = dict(tex="stone", c2=STONE2, ts=1.0)
    m.piece("Body")
    block(m, 0, 8.6, 12.6, 19.8, 3.8, 1.9)  # face
    block(m, 0, 3.0, 9.6, 21, 6.6, 4.8)  # head cloth
    block(m, 0, 5.0, 0, 9, 5.4, 1.2)
    block(m, -18.9, 7.6, 0, 13, 1.2)
    for s, x, y, r, h, sx, sy in ((1, 0, -10, 19, 2.4, 1.0, 0.6), (2, 15, -3, 7, 3.4, 0.85, 1.3), (3, -15.5, -1, 6.6, 3.0, 0.9, 1.4), (4, 0, 9, 13, 1.0, 1.4, 0.8)):
        lump(m, s, x, y, r, h, "#D99A54", 12, sx, sy, tex="skin", c2="#C07A3A", ts=1.4)

    def top_plate(x0, x1, y0, y1, z, line=TURQ):
        """Pale paving with a coloured line round it: here you can stand."""
        p = rect(x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2)
        decal(m, inset(p, 0.45), z + 0.03, line, tex="plain", c2=line)
        decal(m, inset(p, 0.95), z + 0.06, "#FBE3AE", tex="stone", c2="#E3AC68")

    # lion body
    slab(m, -8, 8, -19.5, 4, 0, 13, BLOCK, 0.8, 0.8, **br)
    top_plate(-7.2, 7.2, -18.7, -2.6, 13)
    stand(m, 0, -10.6, 13, 6.8, 7.7)
    for s in (-1, 1):
        chunk(m, octo(8.8, 1.3, 13, s * 11.9, -13.2), 0, 8, BLOCK, ch=0.7, drop=0.7, **br)
        top_plate(s * 11.8 - 3.9 + (0.3 if s < 0 else 0.1), s * 11.8 + 3.9 - (0.3 if s > 0 else 0.1), -17.6, -8.8, 8)
        stand(m, s * 11.8, -13.2, 8, 3.5, 4.2)
        slab(m, s * 12.2 - 4.1, s * 12.2 + 4.1, -1.5, 7.4, 0, 10, BLOCK, 0.6, 0.6, **br)
        top_plate(s * 12.2 - 3.7, s * 12.2 + 3.7, -1.1, 7.0, 10)
        stand(m, s * 12.2, 3.0, 10, 3.5, 3.9)
        # paws with toes
        slab(m, s * 11.1 - 4.2, s * 11.1 + 4.2, 7, 19.5, 0, 5, STONE, 0.6, 0.6, **top_)
        top_plate(s * 11.1 - 3.7, s * 11.1 + 3.7, 7.6, 18.6, 5, LAPIS)
        stand(m, s * 11.1, 13.2, 5, 3.5, 5.3)
        for k in (-1, 0, 1):
            m.box((s * 11.1 + k * 2.75, 19.6, 1.9), (2.35, 3.6, 3.8), STONE, bevel=0.7, **top_)
            m.box((s * 11.1 + k * 2.75, 21.4, 1.1), (0.9, 0.9, 1.3), "#FFF3D2", bevel=0.25, tex="bone")
    # altar between the paws and the door in the chest
    slab(m, -5.4, 5.4, 6, 21, 0, 1.6, BLOCK, 0.3, 0.3, **br)
    slab(m, -4.4, 4.4, 10.6, 19.8, 1.5, 3.4, STONE, 0.3, 0.3, **top_)
    top_plate(-4.2, 4.2, 10.8, 19.6, 3.4, GOLD)
    decal(m, star(8, 2.6, 1.5, 0, 15.2), 3.5, GOLD, tex="plain")
    decal(m, ngon(10, 1.0, 0, 15.2), 3.52, LAPIS, tex="plain")
    stand(m, 0, 15.6, 3.4, 3.6, 3.8)
    slab(m, -5.6, 5.6, 3.5, 6.4, 0, 9.2, STONE, 0.4, 0.4, **top_)
    with on_wall(m, 90, (0, 6.44, 0)):
        decal(m, [(-2.3, 1.6), (2.3, 1.6), (1.9, 7.2), (-1.9, 7.2)], 0, GOLD, tex="plain")
        decal(m, [(-1.7, 1.6), (1.7, 1.6), (1.4, 6.6), (-1.4, 6.6)], 0.04, "#5BFFE4", tex="glow")
    # head: nemes cloth flares down to the shoulders
    P = lambda w, d, y: octo(w, 1.6, d, 0, y)
    loft(m, [(P(15.0, 10.5, 2.6), 9.5), (P(16.2, 11.0, 2.6), 13.2), (P(14.6, 11.6, 3.0), 19.0), (P(13.6, 11.6, 3.0), 21.4), (P(12.8, 10.8, 3.0), 22)], GOLD, tex="skin", c2=GOLD2)
    q = P(12.8, 10.8, 3.0)
    decal(m, inset(q, 0.3), 22.03, LAPIS, tex="plain")
    decal(m, inset(q, 0.9), 22.06, "#FBE3AE", tex="stone", c2="#E3AC68")
    decal(m, star(8, 3.9, 2.3, 0, 3), 22.09, GOLD, tex="plain")
    decal(m, ngon(12, 1.7, 0, 3), 22.12, TURQ, tex="plain")
    stand(m, 0, 3.0, 22, 5.6, 4.6)
    # lapis stripes on the cloth, front lappets and sides
    for s in (-1, 1):
        for k in range(5):
            z = 11.0 + 1.75 * k
            w = 8.0 if z > 13 else 7.6
            m.box((s * (w - 0.35 - 0.12 * k), 2.9, z), (0.9, 8.4 + 0.12 * k, 0.8), LAPIS, bevel=0.15, tex="skin", c2=LAPIS2)
            m.box((s * 5.6, 8.35, z), (3.2, 0.9, 0.8), LAPIS, bevel=0.15, tex="skin", c2=LAPIS2)
    # face
    loft(m, [(octo(7.0, 1.2, 4.0, 0, 8.6), 12.4), (octo(8.4, 1.2, 4.6, 0, 8.6), 14.6), (octo(8.6, 1.2, 4.2, 0, 8.4), 20.0)], "#F0BE78", tex="skin", c2="#E0A05E", ts=0.8)
    slab(m, -5.2, 5.2, 8.2, 11.0, 19.4, 20.9, LAPIS, 0.2, 0.3, tex="skin", c2=LAPIS2)
    m.lathe((0, 11.0, 20.6), [(0.7, -0.8), (0.95, 0.6), (0.5, 1.6), (0.75, 2.4), (0, 3.2)], GOLD, sides=6, smooth=False, tex="metal", c2=GOLD2)
    with on_wall(m, 90, (0, 10.96, 0)):
        for s in (-1, 1):
            decal(m, turned([(-1.45, 0.05), (-0.6, 0.85), (0.6, 0.8), (1.5, -0.1), (0.5, -0.65), (-0.7, -0.6)], 0, s * 2.15, 17.4), 0.05, "#3A1E50", tex="plain")
            decal(m, turned([(-1.05, 0.05), (-0.45, 0.55), (0.45, 0.52), (1.05, -0.05), (0.4, -0.4), (-0.5, -0.38)], 0, s * 2.15, 17.4), 0.09, "#FFFFFF", tex="plain")
            decal(m, ngon(8, 0.44, s * 2.15 - 0.1, 17.45), 0.13, TURQ2, tex="plain")
            decal(m, rect(2.6, 0.45, s * 2.15, 18.75), 0.05, "#3A1E50", tex="plain")
        decal(m, [(-1.6, 14.4), (0, 14.0), (1.6, 14.4), (1.2, 14.95), (-1.2, 14.95)], 0.05, "#A2433A", tex="plain")
    m.box((0, 11.1, 16.1), (1.5, 1.3, 2.4), "#F0BE78", bevel=0.35, taper=(0.55, 0.7), tex="skin", c2="#E0A05E", ts=0.8)
    m.lathe((0, 10.4, 12.9), [(0.95, 0), (1.1, -1.8), (0.6, -2.6)], TURQ, sides=6, smooth=False, tex="stripes", c2=LAPIS, ts=2.2)
    # tail, obelisk
    m.tube([(-3, -19, 2.0), (3, -21.2, 2.2), (9, -21.0, 3.0), (14, -20.6, 6.2), (15.4, -20.6, 9.4)], [1.2, 1.2, 1.1, 1.0, 0.9], BLOCK, sides=7, tex="skin", c2=BLOCK2)
    m.lathe((15.5, -20.6, 9.0), [(0.9, 0), (1.7, 1.2), (0, 3.6)], LAPIS, sides=7, smooth=False, tex="skin", c2=LAPIS2)
    ox, oy = -18.9, 7.6
    chunk(m, rect(5.4, 5.4, ox, oy), 0, 1.6, BLOCK, ch=0.3, drop=0.3, **br)
    loft(m, [(rect(3.8, 3.8, ox, oy), 1.5), (rect(2.6, 2.6, ox, oy), 13.5)], STONE, **top_)
    loft(m, [(rect(2.9, 2.9, ox, oy), 13.4), (rect(0.1, 0.1, ox, oy), 16.4)], TURQ, tex="crystal", c2=TURQ2)
    loft(m, [(rect(3.75, 3.75, ox, oy), 6.0), (rect(3.55, 3.55, ox, oy), 7.6)], LAPIS, tex="skin", c2=LAPIS2)


# ====================================================================== SHROOM
def toadstool(m, x, y, top, r, cap, cap2, stem="#EADCF4", stem2="#B79AD8", sides=14, fat=0.5, flat=0.8):
    drum(m, x, y, [(r * fat * 1.25, 0), (r * fat, 1.4), (r * fat * 0.86, top - 3.0), (r * fat * 1.1, top - 1.9)], stem, 10, smooth=True, tex="wood", c2=stem2, ts=0.7)
    drum(m, x, y, [(r * 0.45, top - 2.6), (r * 0.92, top - 2.3)], "#FFE3F2", sides, tex="shell", c2="#D88CC8", ts=1.4)
    drum(m, x, y, [(r * 0.9, top - 2.5), (r, top - 1.7), (r * 0.98, top - 0.8), (r * flat, top)], cap, sides, smooth=False, tex="skin", c2=cap2, ts=0.8)


@landmark()
def LandmarkShroom(m):
    """Gnome house in a colossal toadstool. Its smaller neighbours and a fallen giant make two crooked ways up."""
    CREAM = "#FFF4DE"
    m.piece("Body")
    block(m, 3, -7, 0, 16.5, 4.4)
    block(m, -15.4, 14.4, 0, 9.5, 1.6, 4.4)  # cap of the fallen one
    for s, x, y, r in ((1, 2, -7, 14), (2, -9, 9, 11), (3, 14, 9, 7), (4, -14, -9, 7)):
        lump(m, s, x, y, r, 1.1, "#6F4AA8", 11, tex="skin", c2="#4A2C80", ts=1.5)
    cx, cy = 3, -7
    # the house
    drum(m, cx, cy, [(8.4, 0), (7.2, 1.6), (6.4, 8), (6.2, 13), (7.2, 16.5)], "#F1E4F6", 14, smooth=True, tex="wood", c2="#B79AD8", ts=0.8)
    drum(m, cx, cy, [(5.5, 14.6), (10.6, 16.6)], "#FFE3F2", 18, tex="shell", c2="#D88CC8", ts=1.6)
    drum(m, cx, cy, [(10.2, 16.2), (11.1, 17.4), (11.3, 19.0), (10.7, 21.4), (9.4, 23.3), (8.6, 24)], "#FF4FA8", 18, tex="skin", c2="#C3228E", ts=0.8)
    decal(m, ngon(18, 8.2, cx, cy), 24.03, "#FF7CC0", tex="skin", c2="#F0509E")
    dots(m, [polar(5.6, 60 * i + 15, cx, cy) for i in range(6)] + [(cx, cy)], 24.06, 1.75, CREAM, 10, tex="skin", c2="#FFD6E8")
    for i in range(9):  # raised spots on the slope of the cap
        a = 40 * i + 8
        with moved(m, loc=polar(10.65, a, cx, cy) + (20.3,), rot=(0, 0, a)):
            with moved(m, rot=(0, 66, 0)):
                m.lathe((0, 0, 0), [(1.7 - 0.45 * (i % 2), -0.4), (1.5 - 0.45 * (i % 2), 0.3)], CREAM, sides=9, smooth=False, tex="skin", c2="#FFD6E8")
    stand_round(m, cx, cy, 24, 8.5, 16.5)
    # door, windows, lamp
    with moved(m, loc=(cx - 0.6, cy + 6.6, 0), rot=(0, 0, 4)):
        m.plate((0, 0, 1.2), [(-2.6, 0), (2.6, 0), (2.6, 4.6), (1.6, 6.4), (0, 7.1), (-1.6, 6.4), (-2.6, 4.6)], 1.6, "#FFB52E", tex="wood", c2="#D9702A", ts=0.6)
        m.plate((0, 0.35, 1.2), [(-1.9, 0), (1.9, 0), (1.9, 4.3), (1.1, 5.8), (0, 6.3), (-1.1, 5.8), (-1.9, 4.3)], 1.6, "#25B9B0", tex="wood", c2="#1377A4", ts=0.6)
        m.ball((1.2, 1.35, 4.0), 0.35, "#FFE36A", detail=1, tex="glow")
        slab(m, -3.2, 3.2, 0, 3.4, 0, 1.3, "#C9B4EE", 0.25, 0.3, tex="stone", c2="#8A6CC8")
    for a, z in ((35, 9.5), (150, 9.0), (270, 10.0), (90, 12.2)):
        with on_wall(m, a, polar(6.3, a, cx, cy) + (z,)):
            m.lathe((0, 0, 0.0), [(1.75, -0.3), (1.6, 0.55)], "#FFB52E", sides=10, smooth=False, tex="wood", c2="#D9702A", ts=0.6)
            decal(m, ngon(10, 1.2), 0.6, "#FFF07A", tex="glow")
            decal(m, rect(2.4, 0.28), 0.64, "#C25A20", tex="plain")
            decal(m, rect(0.28, 2.4), 0.64, "#C25A20", tex="plain")
    # the fallen giant: walk along its trunk
    prof = [(3.7 * math.cos(rad(a)), 3.9 + 3.6 * math.sin(rad(a))) for a in (45, 135, 180, 225, 315, 360)]
    prof[0], prof[1] = (3.7, 6.9), (-3.7, 6.9)
    prof[2], prof[5] = (-4.5, 4.6), (4.5, 4.6)
    ly = 14.4
    bm = bmesh.new()
    a, b = [[bm.verts.new((x, ly + k * y, z)) for y, z in prof] for x, k in ((-12.5, 1.0), (4.8, 1.0))]
    for i in range(6):
        bm.faces.new((a[i], a[(i + 1) % 6], b[(i + 1) % 6], b[i]))
    bm.faces.new(a)
    bm.faces.new(b)
    m._add(bm, (0, 0, 0), (0, 0, 0), "#EADCF4", smooth=False, tex="skin", c2="#B79AD8", ts=1.0)
    decal(m, rect(16.6, 6.6, -3.9, ly), 6.93, "#FFF2FF", tex="skin", c2="#DCC4F0")
    for x in (-9.6, -5.8, -2.0, 1.8):
        decal(m, turned(rect(0.4, 6.0), 8, x, ly), 6.96, "#C3A4E4", tex="plain")
    stand(m, -4.4, ly, 6.9, 7.6, 3.5)
    m.lathe((5.0, ly, 3.9), [(3.4, -0.4), (3.0, 0.4), (1.2, 0.6)], "#C9A8E8", rot=(0, 90, 0), sides=9, smooth=False, tex="shell", c2="#8E62C8", ts=2)
    m.lathe((-13.4, ly, 5.4), [(7.0, 0.3), (7.4, -0.6), (6.6, -2.8), (4.2, -4.8), (0, -5.6)], "#FFC53A", rot=(0, 90, 0), sides=14, smooth=False, tex="spots", c2=CREAM, ts=0.55)
    m.lathe((-12.9, ly, 5.4), [(6.9, 0.0), (3.4, 0.8)], "#FFE9C4", rot=(0, 90, 0), sides=14, smooth=False, tex="shell", c2="#E0A060", ts=1.5)
    # neighbours
    for x, y, t, r, c, c2, d in ((14.6, 13.4, 6, 5.6, "#FF8A3C", "#DB3F48", "#FFE9C4"), (16.8, 3.0, 15, 5.3, "#37D8B4", "#148FB0", "#D8FFF0"),
                                 (-16.2, 0.4, 13, 5.4, "#37D8B4", "#148FB0", "#D8FFF0"), (-14.8, -12.8, 18, 5.4, "#FF8A3C", "#DB3F48", "#FFE9C4")):
        toadstool(m, x, y, t, r, c, c2, flat=0.96)
        decal(m, ngon(14, r * 0.9, x, y), t + 0.03, shade(c, 1.35), tex="skin", c2=c)
        dots(m, [polar(r * 0.55, 72 * i + 10, x, y) for i in range(5)] + [(x, y)], t + 0.06, 0.95, d, 8, tex="plain")
        stand(m, x, y, t, max(3.5, r * 0.66), None, t - 2.4)
        block(m, x, y, 0, t - 2.4, r * 0.28)
    # babies and spores
    for x, y, h, r, c, c2 in ((9.2, 7.4, 3.0, 1.8, "#FF4FA8", "#C3228E"), (11.6, 5.6, 2.2, 1.4, "#FFC53A", "#E0702A"), (-6.4, 5.8, 3.4, 1.9, "#37D8B4", "#148FB0"), (-9.8, 3.4, 2.2, 1.3, "#FF4FA8", "#C3228E"),
                              (13.6, -15.4, 3.6, 2.2, "#FFC53A", "#E0702A"), (17.0, -12.6, 2.4, 1.5, "#37D8B4", "#148FB0"), (-5.6, -17.6, 3.2, 2.0, "#37D8B4", "#148FB0"), (20.0, 8.4, 2.6, 1.6, "#FF4FA8", "#C3228E")):
        drum(m, x, y, [(r * 0.55, 0), (r * 0.36, h)], "#F1E4F6", 6, tex="skin", c2="#B79AD8")
        drum(m, x, y, [(r * 0.8, h - 0.4), (r, h), (r * 0.7, h + r * 0.55), (0, h + r * 0.8)], c, 8, smooth=True, tex="spots", c2=CREAM, ts=1.6)


# ====================================================================== DOCKS
def windows(m, az, p, cols, rows, w, h, dx, dz, colors, frame=None, seed=1, skip=0.0, tex="glow"):
    """Grid of lit windows on an upright wall. p = middle of the lowest row."""
    rnd = random.Random(seed)
    with on_wall(m, az, p):
        for i in range(cols):
            for j in range(rows):
                x, y = (i - (cols - 1) / 2) * dx, j * dz
                if frame:
                    decal(m, rect(w + 0.5, h + 0.5, x, y), 0.03, frame, tex="plain")
                off = rnd.random() < skip
                decal(m, rect(w, h, x, y), 0.07, colors[-1] if off else rnd.choice(colors[:-1] or colors), tex="plain" if off else tex)


@landmark()
def LandmarkDocks(m):
    """Icebreaker with its bow through the ice, beside a pier with containers and a harbour crane."""
    SNOW, SNOW2, ICE, ICE2 = "#EEF7FF", "#BBD8F4", "#8ADCEC", "#2B7FC4"
    NAVY, NAVY2, RED, RED2 = "#35589E", "#1E2C66", "#E8453C", "#9A1C3A"
    YEL, YEL2, WOOD, WOOD2 = "#F7C330", "#DE7A1C", "#D59C5E", "#8A4A28"
    STEEL, STEEL2 = "#93A7BE", "#4B5F8C"
    m.piece("Body")
    block(m, -11, 14.8, 0, 15.4, 2.2, 1.2)  # bow
    block(m, -11, -17.4, 0, 10.9, 6.2, 1.8)
    block(m, -11, -18.2, 10.9, 21, 1.2)
    lump(m, 2, -11, 3, 13.0, 1.0, SNOW, 14, 0.8, 1.5, tex="skin", c2=SNOW2)
    sx = -11
    hull = [(-7.4, -20), (7.4, -20), (8.4, -14), (8.6, 4), (7.2, 11), (4.2, 16.5), (0, 21.2), (-4.2, 16.5), (-7.2, 11), (-8.6, 4), (-8.4, -14)]

    def H(k, dy=0.0, nose=0.0):
        return [(sx + x * k, y * (0.94 + 0.06 * k) + dy - (nose if y > 12 else nose * 0.5 if y > 8 else 0)) for x, y in hull]

    loft(m, [(H(0.62, 0, 4.0), 0), (H(0.78, 0, 2.4), 3.0)], RED, tex="metal", c2=RED2)
    loft(m, [(H(0.78, 0, 2.4), 2.9), (H(0.80, 0, 2.2), 3.7)], SNOW, tex="skin", c2=SNOW2)
    loft(m, [(H(0.80, 0, 2.2), 3.6), (H(0.97, 0, 0.6), 10.2), (H(1.0), 11.0)], NAVY, tex="metal", c2=NAVY2)
    # forecastle
    fc = [(sx + x, y) for x, y in ((-8.6, 4), (8.6, 4), (7.4, 11), (4.4, 16.7), (0, 21.6), (-4.4, 16.7), (-7.4, 11))]
    loft(m, [(inset(fc, 0.35), 10.6), (fc, 15.0), (fc, 15.7), (inset(fc, 0.3), 16.0)], RED, tex="metal", c2=RED2)
    decal(m, inset(fc, 0.8), 16.03, WOOD, tex="wood", c2=WOOD2, ts=0.7)
    decal(m, star(5, 3.2, 1.4, sx, 9.2), 16.06, SNOW, tex="plain")
    dk = [(sx - 8.0, -19.4), (sx + 8.0, -19.4), (sx + 8.0, 4), (sx - 8.0, 4)]
    decal(m, dk, 11.03, WOOD, tex="wood", c2=WOOD2, ts=0.7)
    for i in range(6):
        decal(m, rect(0.16, 11.6, sx - 6.5 + 2.6 * i, -1.7), 11.05, WOOD2, tex="plain")
    for x in (-8.25, 8.25):
        slab(m, sx + x - 0.3, sx + x + 0.3, -19, 4, 10.9, 12.0, SNOW, 0.1, 0.15, tex="skin", c2=SNOW2)
    stand(m, sx, 9.2, 16, 5.2, 4.6)
    stand(m, sx, -1.6, 11, 7.2, 5.2)
    # wheelhouse and funnel
    slab(m, sx - 6.6, sx + 6.6, -15.6, -7.4, 10.8, 18.6, SNOW, 0.2, 0.3, tex="metal", c2=SNOW2)
    slab(m, sx - 7.2, sx + 7.2, -16.0, -7.0, 18.5, 20, RED, 0.35, 0.4, tex="metal", c2=RED2)
    decal(m, rect(13.0, 7.6, sx, -11.5), 20.03, "#F4FAFF", tex="skin", c2=SNOW2)
    decal(m, rect(11.8, 6.4, sx, -11.5), 20.06, ICE, tex="crystal", c2=ICE2)
    decal(m, chevron(sx, -11.8, 4.6, 1.8, 1.3), 20.09, YEL, tex="plain")
    stand(m, sx, -11.5, 20, 6.2, 3.7)
    windows(m, 90, (sx, -7.36, 16.0), 4, 1, 2.3, 2.0, 3.0, 1, ["#FFEC94", "#FFEC94"], NAVY)
    windows(m, 0, (sx + 6.64, -11.5, 16.0), 2, 1, 2.3, 2.0, 3.4, 1, ["#FFEC94", "#FFEC94"], NAVY)
    windows(m, 180, (sx - 6.64, -11.5, 16.0), 2, 1, 2.3, 2.0, 3.4, 1, ["#FFEC94", "#FFEC94"], NAVY)
    with on_wall(m, 90, (sx, -7.36, 10.9)):
        decal(m, rect(2.4, 3.4, 0, 1.7), 0.04, YEL2, tex="plain")
    drum(m, sx, -18.2, [(1.9, 10.8), (1.7, 18.4), (1.7, 21.4), (1.2, 21.4), (1.2, 20.6)], YEL, 10, tex="metal", c2=YEL2)
    drum(m, sx, -18.2, [(1.85, 17.4), (1.85, 19.0)], NAVY, 10, tex="metal", c2=NAVY2)
    # portholes, anchors
    for s in (-1, 1):
        for y in (-15, -10, -5, 0):
            m.lathe((sx + s * 8.0, y, 7.6), [(1.0, -0.5), (0.95, 0.35), (0.6, 0.35), (0.6, 0.2)], SNOW, rot=(0, 90 * s, 0), sides=8, smooth=False, tex="metal", c2=SNOW2)
            m.cyl((sx + s * 8.25, y, 7.6), 0.62, 0.2, "#FFEC94", rot=(0, 90, 0), sides=8, bevel=0, tex="glow")
        with moved(m, loc=(sx + s * 5.4, 13.6, 9.6), rot=(0, 0, -52 * s)):
            m.plate((0, 0.4, 0), [(-0.35, 1.8), (0.35, 1.8), (0.35, -1.4), (1.5, -0.7), (1.7, -1.4), (0, -2.6), (-1.7, -1.4), (-1.5, -0.7), (-0.35, -1.4)], 0.6, YEL, tex="metal", c2=YEL2)
    for i, (x, y, r, h, a) in enumerate(((-19.5, 12.5, 2.4, 4.2, 20), (-14.5, 19.0, 2.2, 3.4, -15), (-5.2, 19.2, 2.4, 3.8, 25), (-1.4, 14.4, 2.0, 3.0, -20), (-20.6, 4.0, 1.8, 3.2, 10), (-20.0, -9.0, 2.2, 3.8, -12))):
        with moved(m, loc=(x, y, 0), rot=(12, a, 40 * i)):  # floes pushed up by the bow
            loft(m, [(pool(i, 6, r, 0.2), -0.6), (pool(i, 6, r * 0.55, 0.2), h)], ICE, tex="crystal", c2=ICE2)
    # pier
    slab(m, 3.2, 22, -21, 20.6, 0, 1.4, WOOD, 0.2, 0.3, tex="wood", c2=WOOD2, ts=0.8)
    for y in (-20, -10, 0, 10, 20):
        for x in (3.4, 21.8):
            drum(m, x, y, [(0.95, 0), (0.95, 2.4), (0.7, 2.7)], "#A9663A", 7, tex="wood", c2=WOOD2)

    def container(x0, x1, y0, y1, z0, z1, c, c2, lid):
        slab(m, x0, x1, y0, y1, z0, z1, c, 0.15, 0.2, tex="metal", c2=c2)
        n = int((x1 - x0) / 1.5)
        for az, p, k in ((90, (0, y1), n), (-90, (0, y0), n)):
            with on_wall(m, az, ((x0 + x1) / 2, p[1], 0)):
                for i in range(k):
                    decal(m, rect(0.62, z1 - z0 - 1.6, (i - (k - 1) / 2) * 1.5, (z0 + z1) / 2), 0.05, c2, tex="metal", c2=shade(c2, 0.8))
        for az, x in ((0, x1), (180, x0)):
            with on_wall(m, az, (x, (y0 + y1) / 2, 0)):
                for s in (-1, 1):
                    decal(m, rect((y1 - y0) / 2 - 0.8, z1 - z0 - 1.4, s * (y1 - y0) / 4, (z0 + z1) / 2), 0.05, c2, tex="metal", c2=shade(c2, 0.8))
                    decal(m, rect(0.3, z1 - z0 - 1.8, s * 0.8, (z0 + z1) / 2), 0.1, SNOW, tex="plain")
        for x in (x0 + 0.35, x1 - 0.35):
            for y in (y0 + 0.35, y1 - 0.35):
                slab(m, x - 0.45, x + 0.45, y - 0.45, y + 0.45, z0, z1 - 0.05, STEEL, 0, tex="metal", c2=STEEL2)
        if lid:
            p = rect(x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2)
            decal(m, inset(p, 0.8), z1 + 0.03, SNOW, tex="plain")
            decal(m, inset(p, 1.15), z1 + 0.06, lid, tex="metal", c2=shade(lid, 0.85), ts=0.7)

    container(5.0, 20.6, 10.0, 18.6, 1.3, 7.5, "#F08A30", "#B84A20", "#FFB765")
    decal(m, chevron(12.8, 14.3, 3.8, 2.2, 1.3, 270), 7.6, SNOW, tex="plain")
    stand(m, 12.8, 14.3, 7.5, 7.2, 3.8)
    container(5.0, 20.6, -4.2, 4.6, 1.3, 8.5, "#2E9C94", "#1B6478", None)
    container(5.0, 20.6, -4.0, 4.4, 8.4, 15.5, "#4A78D0", "#2A3F92", "#8FB8FF")
    decal(m, chevron(12.8, 0.2, 3.8, 2.2, 1.3, 270), 15.6, SNOW, tex="plain")
    stand(m, 12.8, 0.2, 15.5, 7.2, 3.7)
    # crate stair between pier and ship
    slab(m, -2.5, 5.2, 3.1, 10.9, 0, 5.5, "#C98A4C", 0.3, 0.3, tex="wood", c2=WOOD2)
    decal(m, rect(6.8, 6.8, 1.35, 7), 5.53, "#EBC08A", tex="wood", c2="#C98A4C", ts=0.7)
    for a in (45, -45):
        decal(m, turned(rect(8.4, 0.8), a, 1.35, 7), 5.56 + a * 0.0002, "#A9663A", tex="plain")
    stand(m, 1.35, 7.0, 5.5, 3.5)
    # crane
    tx, ty = 13, -13.2
    for x in (-1, 1):
        for y in (-1, 1):
            slab(m, tx + x * 3.6 - 0.7, tx + x * 3.6 + 0.7, ty + y * 3.6 - 0.7, ty + y * 3.6 + 0.7, 0, 22, YEL, 0, tex="metal", c2=YEL2)
    slab(m, tx - 2.9, tx + 2.9, ty - 2.9, ty + 2.9, 1.2, 22, NAVY, 0, tex="metal", c2=NAVY2)
    for k in range(3):
        z = 1.6 + 6.6 * k
        for az in (0, 90, 180, 270):
            with moved(m, loc=(tx, ty, 0), rot=(0, 0, az)):
                bar(m, (3.6, -3.2, z), (3.6, 3.2, z + 6.6), 0.75, YEL, c2=YEL2)
                bar(m, (3.6, 3.2, z), (3.6, -3.2, z + 6.6), 0.75, YEL, c2=YEL2)
    slab(m, tx - 4.8, tx + 4.8, ty - 4.8, ty + 4.8, 21.8, 24, RED, 0.35, 0.4, tex="metal", c2=RED2)
    q = rect(9.6, 9.6, tx, ty)
    decal(m, inset(q, 0.8), 24.03, SNOW, tex="plain")
    decal(m, inset(q, 1.2), 24.06, "#FFD65A", tex="metal", c2=YEL2, ts=0.7)
    decal(m, star(5, 3.0, 1.3, tx, ty), 24.09, NAVY, tex="plain")
    stand(m, tx, ty, 24, 4.2, None, 21.8)
    block(m, tx, ty, 0, 21.8, 3.6)
    block(m, tx, ty + 5.4, 16.8, 20.2, 2.0, 1.6)
    d = Vector((sx - tx, 0.5 - ty, 0)).normalized()
    side = Vector((-d.y, d.x, 0))
    at = lambda t, s, z: Vector((tx, ty, z)) + d * t + side * s
    L = 25.5
    for s in (-1, 1):
        bar(m, at(3, s * 1.5, 21.3), at(L, s * 1.0, 21.3), 0.7, YEL, c2=YEL2)
        for i in range(6):
            a, b = 5 + 3.4 * i, 5 + 3.4 * (i + 1)
            bar(m, at(a, s * 1.35, 21.3), at((a + b) / 2, 0, 23.3), 0.42, YEL, c2=YEL2)
            bar(m, at((a + b) / 2, 0, 23.3), at(b, s * 1.3, 21.3), 0.42, YEL, c2=YEL2)
    bar(m, at(3, 0, 23.4), at(L, 0, 23.2), 0.7, YEL, c2=YEL2)
    with moved(m, loc=at(L, 0, 22.2), rot=(0, 0, math.degrees(math.atan2(d.y, d.x)))):
        m.box((0, 0, 0), (1.6, 3.4, 2.6), RED, bevel=0.2, tex="metal", c2=RED2)
    with moved(m, loc=at(-7.2, 0, 21.4), rot=(0, 0, math.degrees(math.atan2(d.y, d.x)))):
        m.box((0.6, 0, 0.6), (4.4, 4.2, 3.4), NAVY, bevel=0.3, tex="metal", c2=NAVY2)
    h = at(12.2, 0, 0)  # hook over the gap between ship and pier
    bar(m, (h.x, h.y, 13.6), (h.x, h.y, 21.3), 0.3, "#2A3350", c2=INK_)
    m.box((h.x, h.y, 13.0), (1.7, 1.2, 1.7), YEL, bevel=0.25, tex="metal", c2=YEL2)
    m.tube([(h.x, h.y, 12.4), (h.x + 0.1, h.y, 11.2), (h.x + 1.0, h.y, 10.2), (h.x + 0.2, h.y, 9.2), (h.x - 1.1, h.y, 9.9)], [0.42, 0.42, 0.42, 0.38, 0.2], STEEL, sides=6, tex="metal", c2=STEEL2)
    # driver's cab
    slab(m, tx - 2.2, tx + 2.2, ty + 4.0, ty + 7.2, 16.6, 20.4, RED, 0.3, 0.4, tex="metal", c2=RED2)
    windows(m, 90, (tx, ty + 7.24, 18.6), 2, 1, 1.5, 1.9, 1.95, 1, ["#BFF3FF", "#BFF3FF"], NAVY)
    # snow caps
    for x, y, z, w, l in ((sx - 7.0, -18.4, 11, 1.7, 1.5), (sx + 6.6, -18.4, 11, 1.9, 1.5)):
        m.box((x, y, z + 0.2), (w * 1.7, l * 1.5, 1.0), SNOW, bevel=0.35, tex="skin", c2=SNOW2)


# ====================================================================== CANDY
def wedge_drum(m, x, y, prof, a0, a1, color, n=12, **kw):
    """Piece of cake: solid of revolution between two angles. prof goes from the bottom edge to the top edge."""
    bm = bmesh.new()
    axis = [bm.verts.new((x, y, prof[0][1])), bm.verts.new((x, y, prof[-1][1]))]
    rows = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        rows.append([bm.verts.new(polar(r, a, x, y) + (z,)) for r, z in prof])
    for a, b in zip(rows, rows[1:]):
        for j in range(len(prof) - 1):
            bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
        bm.faces.new((axis[0], b[0], a[0]))
        bm.faces.new((axis[1], a[-1], b[-1]))
    bm.faces.new([axis[0]] + rows[0] + [axis[1]])
    bm.faces.new([axis[1]] + rows[-1][::-1] + [axis[0]])
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


@landmark()
def LandmarkCandy(m):
    """Birthday cake with a slice pulled out, a wafer bridge lined with candy canes and a macaron tower."""
    ICING, ICING2, PINK, PINK2 = "#FFF4E8", "#FFC6DA", "#FF5AA8", "#C21C9A"
    MINT, MINT2, CHOCO, CHOCO2 = "#35D6BC", "#128FBE", "#8E4A2C", "#4A1832"
    CHERRY, CHERRY2, LEMON, LEMON2 = "#F2264C", "#A20A62", "#FFD63A", "#FF8F2A"
    BIS, BIS2, SPONGE, SPONGE2 = "#EDB061", "#C4602F", "#FFDC90", "#F09A55"
    m.piece("Body")
    block(m, -13.0, -1.0, 0, 7.8, 2.9, 3.6)
    block(m, -5, -4.8, 0, 7.8, 3.0)
    block(m, 15.5, -13.2, 0, 23.5, 3.9)
    cx, cy = -5, -5

    def cake(x, y, r, z0, z1, a0, a1, n, cream=PINK, cream2=PINK2):
        h = z1 - z0
        wedge_drum(m, x, y, [(r - 0.35, z0), (r - 0.35, z0 + h * 0.36)], a0, a1, SPONGE, n, tex="skin", c2=SPONGE2)
        wedge_drum(m, x, y, [(r - 0.1, z0 + h * 0.34), (r - 0.1, z0 + h * 0.48)], a0, a1, CHERRY, n, tex="goo", c2=CHERRY2)
        wedge_drum(m, x, y, [(r - 0.35, z0 + h * 0.46), (r - 0.35, z0 + h * 0.84)], a0, a1, SPONGE, n, tex="skin", c2=SPONGE2)
        wedge_drum(m, x, y, [(r, z0 + h * 0.78), (r + 0.15, z1 - 0.5), (r - 0.35, z1)], a0, a1, cream, n, tex="goo", c2=cream2)
        for i in range(n * 2):  # icing running down the side
            a = a0 + (a1 - a0) * (i + 0.5) / (n * 2)
            if i % 2 == 0:
                L = 1.4 + 1.1 * ((i * 7) % 5) / 4
                m.box(polar(r - 0.05, a, x, y) + (z0 + h * 0.8 - L / 2 + 0.3,), (0.7, 1.7, L + 0.6), cream, rot=(0, 0, a), bevel=0.3, tex="goo", c2=cream2)

    # plate
    drum(m, cx, cy, [(13.6, 0), (15.8, 0.9), (15.2, 1.2)], "#BFF4EC", 24, tex="shell", c2=MINT, ts=1.2)
    cake(cx, cy, 14.0, 1.0, 8, 122, 418, 20)
    drum(m, cx, cy, [(4.6, 1), (4.6, 7.9)], SPONGE, 10, tex="skin", c2=SPONGE2)
    decal(m, [polar(12.6, a, cx, cy) for a in range(126, 416, 16)] + [(cx + 0.6, cy + 0.2)], 8.03, ICING, tex="skin", c2=ICING2)
    stand(m, 4.25, -4.9, 8, 3.5)
    # slice
    cake(cx, 4.6, 14.0, 0, 7.4, 57, 123, 5)
    decal(m, [polar(12.6, a, cx, 5.6) for a in range(59, 122, 8)] + [(cx, 5.6)], 7.43, ICING, tex="skin", c2=ICING2)
    decal(m, star(5, 2.7, 1.2, cx, 14.2), 7.46, MINT, tex="plain")
    stand(m, cx, 13.9, 7.4, 3.5)
    # upper tier
    ux, uy = -7.6, -9.2
    cake(ux, uy, 7.8, 7.9, 16, 0, 360, 16, "#FFFFFF", ICING2)
    decal(m, ngon(16, 6.9, ux, uy), 16.03, "#FFB4D6", tex="skin", c2="#FF8CC0")
    for i in range(6):  # peppermint swirl
        a = 60 * i
        decal(m, [polar(0.4, a, ux, uy), polar(3.4, a + 14, ux, uy), polar(5.9, a + 38, ux, uy), polar(5.9, a + 66, ux, uy), polar(3.4, a + 42, ux, uy)], 16.06, "#FFFFFF", tex="plain")
    stand_round(m, ux, uy, 16, 7.0)
    for a in (150, 180, 210, 240, 270, 300):  # candles at the back
        x, y = polar(9.3, a, ux + 0.3, uy + 0.2)
        if math.hypot(x - cx, y - cy) < 13:
            c = (MINT, LEMON, PINK)[int(a / 30) % 3]
            drum(m, x, y, [(0.8, 7.8), (0.8, 18.4)], c, 7, tex="stripes", c2="#FFFFFF", ts=2.5)
            m.lathe((x, y, 18.2), [(0.2, 0), (0.75, 0.9), (0, 2.6)], "#FFE36A", sides=6, tex="glow")
    for a in (128, 150, 172, 38, 52):  # cherries on the big tier
        x, y = polar(11.8, a, cx, cy)
        m.ball((x, y, 8.9), 1.25, CHERRY, detail=1, tex="skin", c2=CHERRY2)
    # wafer bridge from the upper tier
    slab(m, -1.5, 10.4, -16.8, -9.3, 0, 15.2, BIS, 0, tex="brick", c2=BIS2, ts=1.0)
    slab(m, -2.6, 10.8, -17.2, -8.9, 15.1, 16, "#FFE2A8", 0.25, 0.3, tex="skin", c2=BIS)
    decal(m, rect(11.6, 6.9, 4.4, -13.05), 16.03, CHOCO, tex="plain", c2=CHOCO2)
    for i in range(4):
        for j in range(2):
            decal(m, rect(2.5, 2.95, 4.4 + (i - 1.5) * 2.85, -13.05 + (j - 0.5) * 3.35), 16.06, "#FFDFA6", tex="skin", c2="#F2B868")
    stand(m, 3.9, -13.05, 16, 5.1, 3.5)
    for az, y in ((90, -9.3), (-90, -16.8)):
        with on_wall(m, az, (6.3 if az > 0 else 3.6, y, 0)):
            for x in (-1.6, 3.4) if az > 0 else (-3, 2.6):
                decal(m, [(x - 1.7, 0), (x + 1.7, 0), (x + 1.7, 9.6), (x + 1.0, 11.4), (x, 12.0), (x - 1.0, 11.4), (x - 1.7, 9.6)], 0.05, CHOCO, tex="skin", c2=CHOCO2)

    def cane(x, y, z, h, r, az, c=CHERRY):
        dx, dy = math.cos(rad(az)), math.sin(rad(az))
        pts = [(0, 0), (0, h * 0.62), (0.15, h * 0.85), (r, h), (2 * r - 0.1, h * 0.86), (2 * r, h * 0.66)]
        P = [Vector((x + a * dx, y + a * dy, z + b)) for a, b in pts]
        full = []
        for a, b in zip(P, P[1:]):
            k = max(1, round((b - a).length / 1.1))
            full += [a.lerp(b, i / k) for i in range(k)]
        full.append(P[-1])
        for i, (a, b) in enumerate(zip(full, full[1:])):
            e = (b - a).normalized() * 0.12
            m.tube([a - e, b + e], 0.62, "#FFFFFF" if i % 2 else c, sides=5, curve=False, tex="skin", c2=ICING2 if i % 2 else CHERRY2, smooth=True)

    for x in (0.6, 8.6):
        cane(x, -17.6, 10, 12.6, 1.3, -90)
    cane(8.4, -8.4, 7.0, 13.6, 1.4, 90)
    # macaron tower
    tx, ty = 15.6, -13.2
    z = 0
    for i, (c, c2) in enumerate(((MINT, MINT2), (PINK, PINK2), (LEMON, LEMON2), (MINT, MINT2))):
        r = 6.1 - 0.12 * i
        jx = tx + (0.35 if i % 2 else -0.25) * (i < 3)
        drum(m, jx, ty, [(r * 0.86, z), (r, z + 0.7), (r, z + 2.2)], c, 16, tex="skin", c2=c2, ts=0.8)
        drum(m, jx, ty, [(r * 0.93, z + 2.1), (r * 0.93, z + 3.7)], "#FFF4E8", 16, tex="goo", c2="#FFC6DA")
        drum(m, jx, ty, [(r, z + 3.5), (r, z + 5.0), (r * 0.86, z + 6)], c, 16, tex="skin", c2=c2, ts=0.8)
        z += 6
    decal(m, ngon(16, 4.95, tx, ty), 24.03, "#C8FFF2", tex="skin", c2="#8CF0DC")
    decal(m, star(5, 3.7, 1.7, tx, ty), 24.06, CHERRY, tex="plain")
    stand(m, tx, ty, 24, 3.55)
    # chocolate block and cupcake
    slab(m, 11.4, 20.6, -3.4, 5.4, 0, 12, CHOCO, 0.3, 0.4, tex="skin", c2=CHOCO2)
    for az, p in ((90, (16, 5.44, 0)), (0, (20.64, 1, 0)), (180, (11.36, 1, 0))):
        with on_wall(m, az, p):
            for i in (-1, 1):
                for j in range(3):
                    decal(m, rect(3.4, 3.0, i * 2.05, 2.2 + 3.7 * j), 0.05, "#B0663E", tex="skin", c2=CHOCO)
    decal(m, rect(8.0, 7.6, 16, 1), 12.03, "#FFDFA6", tex="plain", c2=BIS)
    for i in (-1, 1):
        for j in (-1, 1):
            decal(m, rect(3.5, 3.3, 16 + i * 1.95, 1 + j * 1.85), 12.06, "#D9884E", tex="skin", c2="#B0603A")
    stand(m, 16, 1, 12, 3.8, 3.6)
    ex, ey = 13.6, 14.2
    drum(m, ex, ey, [(4.2, 0), (5.6, 3.4)], MINT, 18, tex="stripes", c2="#FFFFFF", ts=1.8)
    drum(m, ex, ey, [(6.0, 3.2), (6.4, 4.2), (6.0, 5.4), (5.3, 6)], "#FFB4D6", 18, tex="goo", c2=PINK)
    decal(m, ngon(18, 5.0, ex, ey), 6.03, "#FFD6EA", tex="skin", c2="#FFA6CB")
    rnd = random.Random(5)
    for i in range(16):
        x, y = polar(rnd.uniform(0.8, 4.3), 137.5 * i, ex, ey)
        decal(m, turned(rect(1.1, 0.36), rnd.uniform(0, 180), x, y), 6.06 + i * 0.001, (CHERRY, MINT2, LEMON2, "#FFFFFF")[i % 4], tex="plain")
    stand(m, ex, ey, 6, 3.6)
    for x, y, r, c, c2 in ((5.4, 9.0, 1.7, LEMON, LEMON2), (7.8, 6.8, 1.3, CHERRY, CHERRY2), (-15.6, 11.4, 2.0, MINT, MINT2), (-18.6, 8.8, 1.5, LEMON, LEMON2), (20.0, 9.4, 1.6, PINK, PINK2), (-18.6, -16.6, 1.8, PINK, PINK2)):
        m.lathe((x, y, 0), [(r, 0), (r, r * 0.5), (r * 0.7, r * 1.1), (0, r * 1.35)], c, sides=9, smooth=True, tex="crystal", c2=c2)


# ====================================================================== NEON
@landmark()
def LandmarkNeon(m):
    """Night block: four roofs, a billboard, a water tank and lots of neon."""
    WALL, WALL2, TOP, TOP2 = "#5A4AAC", "#7A2F9A", "#9A8AE6", "#7440CC"
    DARK, DARK2, STEEL, STEEL2 = "#332868", "#4B1F70", "#A9A6DE", "#6A5FC0"
    CYAN, PINK, YEL = "#25E4FF", "#FF35B0", "#FFCF33"
    WIN = ["#FFCF33", "#FFCF33", "#25E4FF", "#FF7AD0", "#2A1F58"]
    m.piece("Body")
    block(m, 17.2, -12.5, 0, 22.8, 3.0, 7.2)
    block(m, -12.6, -14.4, 0, 15.8, 7.7, 5.3)
    block(m, -12.6, -19.2, 17.5, 25.8, 8.3, 0.7)  # billboard
    block(m, -1.6, -15, 0, 6.8, 2.6, 2.1)
    block(m, -1.9, 4.4, 0, 5, 1.3, 1.0)
    block(m, 17.0, -16.4, 22.8, 25, 1.9)

    def house(x0, x1, y0, y1, h, glow, wall=WALL, z0=0.0, sign=None):
        """Building with parapet: neon line, pale roof."""
        p = rect(x1 - x0, y1 - y0, (x0 + x1) / 2, (y0 + y1) / 2)
        loft(m, [(inset(p, -0.5), z0), (inset(p, -0.5), z0 + 1.0), (p, z0 + 1.2), (p, h - 1.4)], wall, tex="metal", c2=WALL2, ts=0.7)
        chunk(m, inset(p, -0.45), h - 1.5, h - 0.75, DARK, ch=0, tex="metal", c2=DARK2)
        chunk(m, inset(p, -0.55), h - 0.8, h - 0.35, glow, ch=0, tex="glow")
        chunk(m, inset(p, -0.3), h - 0.4, h, STEEL, ch=0.12, tex="metal", c2=STEEL2)
        decal(m, inset(p, 0.35), h + 0.03, DARK, tex="plain")
        decal(m, inset(p, 0.65), h + 0.06, TOP, tex="metal", c2=TOP2, ts=0.6)
        for i, (x, y) in enumerate(p):  # glowing corners
            slab(m, x - 0.35, x + 0.35, y - 0.35, y + 0.35, z0 + 1, h - 1.45, glow, 0, tex="glow")

    def bolt(x, y, k, z, c, rot=0):
        decal(m, turned([(0.25, 2.0), (-1.05, -0.25), (-0.15, -0.25), (-0.45, -2.0), (1.05, 0.45), (0.12, 0.45), (0.9, 2.0)], rot, x, y, k), z, c, tex="glow")

    # arcade at the front left
    house(-21, -6, 7, 20, 8, PINK)
    bolt(-13.5, 13.6, 1.9, 8.1, YEL)
    stand(m, -13.5, 13.5, 8, 6.7, 5.7)
    for i in range(8):  # awning
        x = -20.1 + 1.9 * i
        m.box((x, 21.0, 5.0), (1.8, 2.4, 0.5), CYAN if i % 2 else "#FFFFFF", rot=(-24, 0, 0), bevel=0.05, tex="cloth", c2="#1E9DBE" if i % 2 else "#C8C0F0")
    windows(m, 90, (-16.6, 20.05, 2.6), 2, 1, 3.4, 2.6, 4.2, 1, [CYAN, CYAN], DARK)
    with on_wall(m, 90, (-9.0, 20.05, 0)):
        decal(m, rect(3.2, 4.0, 0, 2.2), 0.04, PINK, tex="glow")
        decal(m, rect(2.4, 3.5, 0, 2.0), 0.08, DARK, tex="metal", c2=DARK2)
    windows(m, 180, (-21.05, 13.5, 3.8), 3, 1, 2.0, 2.4, 3.8, 1, WIN, DARK, 3, 0.3)
    # tenement with the billboard
    house(-20.6, -4.6, -20, 6.2, 16, CYAN)
    decal(m, chevron(-12.6, -1.6, 6.0, 2.6, 1.7, 270), 16.1, PINK, tex="glow")
    decal(m, chevron(-12.6, -5.6, 6.0, 2.6, 1.7, 270), 16.1, PINK, tex="glow")
    stand(m, -12.6, -2.1, 16, 7.2, 7.2)
    # cooling unit: half way up to the tower
    slab(m, -13.4, -5.2, -17.8, -9.8, 15.9, 19.6, STEEL, 0.3, 0.4, tex="metal", c2=STEEL2)
    q = rect(8.2, 8.0, -9.3, -13.8)
    decal(m, inset(q, 0.6), 19.63, DARK, tex="plain")
    decal(m, inset(q, 0.9), 19.66, "#C9C4F4", tex="metal", c2=STEEL)
    decal(m, ngon(14, 2.8, -9.3, -13.8), 19.69, CYAN, tex="glow")
    decal(m, ngon(14, 2.4, -9.3, -13.8), 19.72, DARK, tex="plain")
    for i in range(5):
        decal(m, turned([(0.3, -0.2), (2.2, -0.6), (2.3, 0.4), (0.3, 0.3)], 72 * i, -9.3, -13.8), 19.75, STEEL, tex="plain")
    stand(m, -9.3, -13.8, 19.6, 3.7, 3.6)
    for x, y in ((-18.0, -11.0), (-18.0, -15.0)):
        drum(m, x, y, [(1.5, 15.9), (1.5, 17.4), (1.9, 17.5), (1.9, 18.1), (1.0, 18.6)], STEEL, 9, tex="metal", c2=STEEL2)
    windows(m, 90, (-12.6, 6.25, 10.6), 5, 1, 1.8, 2.4, 3.0, 3.6, WIN, DARK, 5, 0.2)
    windows(m, 180, (-20.65, -7, 4.0), 7, 3, 1.8, 2.2, 3.5, 3.9, WIN, DARK, 6, 0.3)
    windows(m, 0, (-4.55, -7, 4.0), 7, 3, 1.8, 2.2, 3.5, 3.9, WIN, DARK, 7, 0.3)
    windows(m, -90, (-12.6, -20.05, 4.0), 4, 3, 1.8, 2.2, 3.5, 3.9, WIN, DARK, 8, 0.3)
    for x in (-18.0, -12.6, -7.2):
        slab(m, x - 0.4, x + 0.4, -19.6, -18.8, 15.8, 18, STEEL, 0, tex="metal", c2=STEEL2)
    slab(m, -21.2, -4.0, -20.0, -18.4, 17.4, 26, DARK, 0.2, 0.3, tex="metal", c2=DARK2)
    with on_wall(m, 90, (-12.6, -18.36, 21.7)):
        decal(m, rect(16.4, 7.8), 0.02, YEL, tex="glow")
        decal(m, rect(15.4, 6.8), 0.06, "#8A2BD8", tex="glow")
        decal(m, rect(15.4, 2.6, 0, -2.1), 0.10, "#2B1A78", tex="glow")
        sun = [polar(2.9, a, -3.0, -0.8) for a in range(0, 181, 18)]
        decal(m, sun, 0.13, "#FF6A5A", tex="glow")
        for z in (-0.2, 0.55):
            decal(m, rect(6.0, 0.24, -3.0, z), 0.16, "#8A2BD8", tex="glow")
        for i in range(-3, 4):
            ribbon(m, [(-3 + i * 0.9, -0.85), (-3 + i * 1.4, -3.35)], [0.14, 0.2], 0.16, CYAN, tex="glow")
        for z in (-1.5, -2.5):
            decal(m, rect(15.2, 0.16, 0, z), 0.17, CYAN, tex="glow")
        decal(m, star(5, 2.3, 1.0, 4.4, 0.9), 0.2, "#FFFFFF", tex="glow")
        decal(m, star(5, 1.6, 0.7, 4.4, 0.9), 0.23, PINK, tex="glow")
    # tower with the tank
    house(1.6, 20.4, -20, -5, 23, PINK, "#4C5AC4")
    stand(m, 7.4, -12.5, 23, 5.2, 6.6)
    decal(m, ngon(14, 4.6, 7.4, -12.5), 23.1, DARK, tex="metal", c2=DARK2)
    decal(m, ngon(14, 4.1, 7.4, -12.5), 23.13, YEL, tex="glow")
    decal(m, star(5, 3.7, 1.6, 7.4, -12.5), 23.16, DARK, tex="plain")
    windows(m, 0, (20.45, -12.5, 4.0), 4, 5, 1.8, 2.2, 3.4, 3.9, WIN, DARK, 9, 0.3)
    windows(m, 180, (1.55, -12.5, 4.0), 4, 5, 1.8, 2.2, 3.4, 3.9, WIN, DARK, 10, 0.3)
    windows(m, -90, (11, -20.05, 4.0), 5, 5, 1.8, 2.2, 3.4, 3.9, WIN, DARK, 11, 0.3)
    with on_wall(m, 90, (4.6, -4.95, 11.4)):  # tall neon sign
        decal(m, octo(4.6, 0.8, 14.6), 0.05, YEL, tex="glow")
        decal(m, octo(3.9, 0.6, 13.9), 0.09, DARK, tex="plain")
        for i in range(3):
            decal(m, chevron(0, -4.2 + 4.0 * i, 2.8, 1.6, 1.1), 0.13, (PINK, "#FF8AD0", "#FFFFFF")[i], tex="glow")
    with on_wall(m, 90, (13.6, -4.95, 18.0)):  # gamepad sign
        decal(m, octo(9.6, 1.6, 5.2), 0.05, CYAN, tex="glow")
        decal(m, octo(8.8, 1.4, 4.4), 0.09, DARK, tex="plain")
        decal(m, rect(2.9, 0.95, -2.3, 0), 0.13, PINK, tex="glow")
        decal(m, rect(0.95, 2.9, -2.3, 0), 0.14, PINK, tex="glow")
        for u, v, c in ((1.4, -0.7, YEL), (3.0, 0.7, CYAN), (2.9, -1.1, "#FF7AD0"), (1.5, 1.0, "#8CFF9A")):
            decal(m, ngon(8, 0.62, u, v), 0.13, c, tex="glow")
    drum(m, 17.0, -16.4, [(3.0, 22.8), (3.0, 25.0), (0.4, 26.2)], STEEL, 10, tex="metal", c2=STEEL2)
    drum(m, 17.0, -16.4, [(3.12, 23.6), (3.12, 24.3)], CYAN, 10, tex="glow")
    # terrace and garage on the right
    house(6.4, 20.8, -4.4, 6.0, 14.6, YEL, "#6A44B0")
    decal(m, chevron(13.6, 0.8, 5.2, 2.4, 1.6, 270), 14.7, CYAN, tex="glow")
    stand(m, 13.6, 0.8, 14.6, 6.4, 4.4)
    windows(m, 90, (13.6, 6.05, 10.4), 4, 1, 1.9, 2.4, 3.2, 1, WIN, DARK, 12, 0.1)
    windows(m, 0, (20.85, 0.8, 4.0), 3, 3, 1.8, 2.2, 3.2, 3.6, WIN, DARK, 13, 0.3)
    house(5.0, 20.8, 7.4, 19.4, 6, CYAN)
    for i in range(3):
        decal(m, turned(rect(1.3, 9.0), -45, 9.4 + 3.6 * i, 13.4), 6.1, YEL, tex="glow")
    stand(m, 12.9, 13.4, 6, 7.0, 5.2)
    with on_wall(m, 90, (12.9, 19.45, 0)):
        decal(m, rect(9.4, 4.2, 0, 2.2), 0.04, CYAN, tex="glow")
        decal(m, rect(8.8, 3.8, 0, 2.0), 0.08, DARK, tex="metal", c2=DARK2)
        for z in (0.9, 1.9, 2.9):
            decal(m, rect(8.4, 0.2, 0, z), 0.12, STEEL2, tex="plain")
    # alley: vending machine, bins, pipes
    slab(m, -3.4, -0.4, 3.2, 5.6, 0, 5.2, PINK, 0.2, 0.3, tex="metal", c2="#B01C90")
    with on_wall(m, 90, (-1.9, 5.64, 0)):
        decal(m, rect(2.3, 2.6, 0, 3.2), 0.04, "#FFFFFF", tex="glow")
        for i in range(6):
            decal(m, ngon(6, 0.34, -0.7 + 0.7 * (i % 3), 2.6 + 1.1 * (i // 3)), 0.08, (CYAN, PINK, YEL)[i % 3], tex="glow")
    for x, y in ((0.4, 9.5), (2.4, 11.4)):
        drum(m, x, y, [(1.1, 0), (1.3, 2.4), (1.5, 2.5), (0.6, 3.1)], "#3E86D8", 9, tex="metal", c2="#3A3AA8")
    m.tube([(-0.8, -20.6, 1), (-0.8, -20.4, 13), (0.8, -19.0, 14.5)], 0.7, STEEL, sides=6, curve=False, tex="metal", c2=STEEL2)
    slab(m, -4.4, 1.5, -17.4, -12.6, 0, 7, "#6A44B0", 0.2, 0.3, tex="metal", c2=WALL2)


# ====================================================================== HONEY
def arc_shell(m, x, y, prof, thick, spans, color, n=14, **kw):
    """Broken-open pot: profile (radius, z) from the bottom up, wall of the given thickness, every row with its own start and end angle."""
    bm = bmesh.new()
    out, inn = [], []
    for (r, z), (a0, a1) in zip(prof, spans):
        out.append([bm.verts.new(polar(r, a0 + (a1 - a0) * i / n, x, y) + (z,)) for i in range(n + 1)])
        inn.append([bm.verts.new(polar(r - thick, a0 + (a1 - a0) * i / n, x, y) + (z,)) for i in range(n + 1)])
    for j in range(len(prof) - 1):
        for i in range(n):
            bm.faces.new((out[j][i], out[j][i + 1], out[j + 1][i + 1], out[j + 1][i]))
            bm.faces.new((inn[j][i + 1], inn[j][i], inn[j + 1][i], inn[j + 1][i + 1]))
        bm.faces.new((inn[j][0], out[j][0], out[j + 1][0], inn[j + 1][0]))
        bm.faces.new((out[j][n], inn[j][n], inn[j + 1][n], out[j + 1][n]))
    for i in range(n):
        bm.faces.new((out[-1][i], out[-1][i + 1], inn[-1][i + 1], inn[-1][i]))
        bm.faces.new((out[0][i + 1], out[0][i], inn[0][i], inn[0][i + 1]))
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


@landmark()
def LandmarkHoney(m):
    """Burst beehive: the back wall still stands, giant wax cells spill out in front like a stair."""
    WAX, WAX2, STRAW, STRAW2 = "#FFE39A", "#F7B93E", "#E8A93E", "#A8602A"
    HON, HON2, WOOD, WOOD2 = "#FFB21E", "#E0700E", "#C98042", "#7A3E24"
    BLUE, BLUE2 = "#5CB8F4", "#2C74D0"
    m.piece("Body")
    block(m, 0, -16.6, 0, 15.8, 4.0, 3.6)
    block(m, 12.0, -10.8, 0, 11, 1.4, 1.8)
    block(m, -12.0, -10.8, 0, 11, 1.4, 1.8)
    cx, cy = 0, -6.6
    R = 5.7

    def hexp(x, y, r=R):
        return ngon(6, r, x, y)

    # honey lake
    lump(m, 7, 0, 4, 19, 0.9, HON, 16, 1.05, 0.8, tex="goo", c2=HON2, ts=0.8)
    lump(m, 9, -15, 14, 5.0, 0.7, HON, 10, tex="goo", c2=HON2, ts=0.8)
    # the hive: straw coils, torn along both edges
    zs = [0, 1.3, 2.6, 4.2, 5.4, 6.8, 8.2, 9.6, 11, 12.4, 13.8, 15.2, 16.6, 18.0, 19.4, 20.8, 22.4, 25.6]
    base = lambda z: 15.2 + 0.4 * math.sin(z / 24 * 3.0) - 4.6 * max(0, (z - 9) / 15) ** 2.0
    rnd = random.Random(4)
    prof = [(base(z) + (0.75 if i % 2 else -0.25), z) for i, z in enumerate(zs)]
    left = [172, 170, 166, 172, 176, 170, 178, 184, 178, 188, 184, 192, 198, 194, 204, 212, 208, 226]
    right = [368, 372, 376, 370, 364, 370, 360, 364, 356, 350, 354, 344, 340, 342, 332, 326, 330, 312]
    arc_shell(m, cx, cy, prof, 1.7, list(zip(left, right)), STRAW, 18, tex="shell", c2=STRAW2, ts=1.0)
    for z in (6.8, 13.8):  # blue bands keep the straw together
        a0, a1 = left[zs.index(z)] + 9, right[zs.index(z)] - 9
        P = [polar(base(z) + 0.7, a0 + (a1 - a0) * i / 14, cx, cy) + (z,) for i in range(15)]
        m.tube(P, 0.55, BLUE, sides=5, curve=False, tex="cloth", c2=BLUE2)
    # honey still stuck inside the wall
    for a, z, h, r in ((190, 17, 9, 1.6), (215, 19.5, 6, 1.4), (322, 18.6, 7, 1.5), (345, 14.6, 8, 1.6)):
        x, y = polar(base(z) - 1.6, a, cx, cy)
        m.lathe((x, y, z - h), [(0, -0.6), (r * 0.8, 0.4), (r * 0.6, h * 0.5), (r, h)], HON, sides=7, smooth=True, tex="goo", c2=HON2)
    cells = [(0, 0, 24, 1), (0, 1, 13, 0), (0, 2, 5, 1), (1, 1, 10, 1), (1, 0, 17.5, 0), (-1, 2, 8, 0), (-1, 1, 20, 1)]
    sx, sy = R * 1.5 * 1.004, R * math.sqrt(3) * 1.004
    # wax mass behind, so nobody looks past the middle
    for q, r, h in ((0, -1, 16), (1, -1, 12), (-1, 0, 13)):
        x, y = cx + sx * q, cy + sy * (r + q / 2)
        loft(m, [(hexp(x, y, 5.2), 0), (hexp(x, y, 5.2), h)], HON, tex="goo", c2=HON2)
    for q, r, h, full in cells:
        x, y = cx + sx * q, cy + sy * (r + q / 2)
        p = hexp(x, y)
        loft(m, [(inset(p, 0.3), 0), (inset(p, 0.3), h - 1.3)], WAX2, tex="skin", c2="#DE8420", ts=0.8)
        for z in [k for k in (3.2, 7.4, 11.6, 15.8, 19.8) if k < h - 2.4]:
            loft(m, [(inset(p, 0.3), z - 0.5), (inset(p, 0.02), z), (inset(p, 0.3), z + 0.5)], WAX, tex="skin", c2=WAX2)
        chunk(m, p, h - 1.4, h, "#FFF3CC", ch=0.08, drop=0.12, tex="skin", c2=WAX)
        decal(m, inset(p, 0.85), h + 0.03, HON2 if full else BLUE2, tex="plain")
        decal(m, inset(p, 1.15), h + 0.06, "#FFC53A" if full else "#9BD8FF", tex="goo" if full else "skin", c2=HON if full else BLUE, ts=0.8)
        for i in range(6):  # small comb drawing
            a = 60 * i + 30
            decal(m, inset(hexp(*polar(2.35, a, x, y), 1.32), 0.1), h + 0.09, "#FFE59A" if full else "#FFFFFF", tex="plain")
        decal(m, inset(hexp(x, y, 1.32), 0.1), h + 0.09, HON2 if full else BLUE2, tex="plain")
        stand(m, x, y, h, 3.5)
        # honey runs over the rim on the open side
        for i in ((1, 2) if q >= 0 else (2, 1)):
            a, b = Vector(p[i]), Vector(p[(i + 1) % 6])
            if h > 7:
                k = a.lerp(b, 0.35 if i == 1 else 0.6)
                L = min(h * 0.45, 5.5) * (1 if i == 1 else 0.65)
                m.lathe((k.x, k.y, h - 0.5 - L), [(0, -0.9), (0.8, -0.1), (0.5, L * 0.5), (0.75, L)], HON, sides=6, smooth=True, tex="goo", c2=HON2)
    # honey jar with a cloth lid
    jx, jy = -17.6, 4.5
    drum(m, jx, jy, [(4.7, 0), (5.2, 0.8), (5.2, 9.6), (4.5, 11.0)], HON, 14, smooth=True, tex="goo", c2=HON2, ts=0.7)
    drum(m, jx, jy, [(5.32, 2.6), (5.32, 7.6)], "#FFF6E0", 14, tex="skin", c2="#F6D9A0")
    for a in (90, 180, 141):
        with on_wall(m, a, polar(5.32, a, jx, jy) + (5.1,)):
            for u, v in ((-1.05, 0.6), (1.05, 0.6), (0, -1.2)):
                decal(m, turned(hexp(0, 0, 1.12), 30, u, v), 0.1, HON2, tex="plain")
                decal(m, turned(hexp(0, 0, 0.75), 30, u, v), 0.13, HON, tex="plain")
    drum(m, jx, jy, [(5.05, 10.6), (5.15, 11.9)], "#FF6F61", 14, tex="cloth", c2="#C23A4E")
    drum(m, jx, jy, [(5.55, 9.6), (5.0, 10.8)], BLUE, 14, tex="cloth", c2=BLUE2)
    drum(m, jx, jy, [(5.1, 11.8), (5.4, 12.2), (5.4, 13.7), (5.2, 14)], BLUE, 14, tex="cloth", c2=BLUE2)
    decal(m, ngon(14, 5.1, jx, jy), 14.03, "#9BD8FF", tex="cloth", c2=BLUE)
    for a in range(0, 360, 60):
        decal(m, hexp(*polar(3.1, a, jx, jy), 1.0), 14.06, "#FFFFFF", tex="plain")
    decal(m, hexp(jx, jy, 1.3), 14.06, "#FFC53A", tex="plain")
    stand(m, jx, jy, 14, 3.5)
    # the straw crown of the hive, blown off and landed on its feet
    kx, ky = 17.3, 3.8
    drum(m, kx, ky, [(5.2, 0), (5.7, 0.7), (5.2, 1.4), (5.75, 2.2), (5.2, 3.0), (5.75, 3.8), (5.2, 4.6), (5.7, 5.3), (5.4, 6)], STRAW, 14, tex="shell", c2=STRAW2)
    decal(m, ngon(14, 5.25, kx, ky), 6.03, "#FFD98A", tex="shell", c2="#EDB04A", ts=1.4)
    decal(m, ngon(14, 2.6, kx, ky), 6.06, BLUE2, tex="plain")
    decal(m, ngon(14, 2.2, kx, ky), 6.09, "#9BD8FF", tex="skin", c2=BLUE)
    stand(m, kx, ky, 6, 3.5)
    # front door board with the round door, thrown out by the burst
    with moved(m, loc=(14.6, 13.6, 0), rot=(0, 0, 24)):
        with moved(m, rot=(-68, 0, 0), loc=(0, 0, 4.0)):
            chunk(m, octo(7.4, 1.4, 8.4), -0.5, 0.5, BLUE, ch=0.2, drop=0.2, tex="wood", c2=BLUE2, ts=0.7)
            decal(m, ngon(12, 2.3, 0, -0.4), 0.55, "#FFFFFF", tex="plain")
            decal(m, ngon(12, 1.75, 0, -0.4), 0.6, "#5A2A1C", tex="plain")
    # honey dipper leaning on the hive
    a, b = Vector((-17.4, 10.6, 0.5)), Vector((-20.4, -4.5, 15.5))
    d = (b - a).normalized()
    e = tuple(math.degrees(v) for v in d.to_track_quat("Z", "Y").to_euler())
    m.tube([a, b], [0.75, 0.95], WOOD, sides=8, curve=False, tex="wood", c2=WOOD2)
    m.ball(b, 1.3, WOOD, detail=1, tex="wood", c2=WOOD2)
    with moved(m, loc=a, rot=e):
        for k in range(4):
            r = (1.7, 2.4, 2.4, 1.7)[k]
            m.lathe((0, 0, 0.3 + 1.35 * k), [(r - 0.4, 0), (r, 0.3), (r, 0.6), (r - 0.4, 0.9)], WOOD if k > 1 else HON, sides=10, smooth=False, tex="wood" if k > 1 else "goo", c2=WOOD2 if k > 1 else HON2)
    # clover flowers
    for x, y, h, c in ((19.8, -5.6, 3.6, "#C48CFF"), (21.0, -8.6, 2.6, "#FF9FD6"), (18.4, -10.6, 3.0, "#C48CFF"), (-20.8, 16.8, 2.8, "#C48CFF"), (8.8, 18.8, 2.4, "#FF9FD6")):
        bar(m, (x, y, 0), (x, y, h), 0.5, "#5CB83E", sides=5, tex="leaf", c2="#2C8A4A")
        m.ball((x, y, h + 0.6), (1.25, 1.25, 1.05), c, detail=1, tex="feather", c2=shade(c, 0.7), ts=1.5)
        for s in (0, 130, 250):
            decal(m, turned([(0.3, 0), (1.4, -0.7), (2.4, 0), (1.4, 0.7)], s + h * 30, x, y), 0.35, "#6BCB4A", tex="leaf", c2="#2C8A4A")


# ====================================================================== HOLLOW
@landmark()
def LandmarkHollow(m):
    """Crooked haunted mansion: porch, steep roofs with flat tops, a leaning clock tower, a pumpkin and an open coffin."""
    WALL, WALL2, SLATE, SLATE2 = "#A596DC", "#5A3FA0", "#4C6AB8", "#33307E"
    PALE, PALE2, BONE, BONE2 = "#D3C9F2", "#9C8AE0", "#FFEFCF", "#DDA468"
    MOSS, MOSS2, WOOD, WOOD2 = "#9CC53A", "#23906C", "#B8623E", "#5C2250"
    PUMP, PUMP2, LAMP = "#FF8B22", "#C42C2A", "#FFD34A"
    m.piece("Body")
    block(m, 0.4, -7, 0, 10.5, 6.9, 7.0)
    block(m, 14.2, -7, 0, 9, 5.3, 5.8)
    block(m, -0.2, 6.0, 0, 6.6, 5.1, 3.9)
    block(m, 12.7, -16.8, 0, 17.4, 1.7)
    block(m, 12.6, -16.8, 17.4, 21, 1.4)
    wall_ = dict(tex="wood", c2=WALL2, ts=0.55)
    roof_ = dict(tex="scales", c2=SLATE2, ts=0.9)
    for s, x, y, r, sx_, sy_ in ((1, 0, -6, 19, 1.05, 0.75), (2, -13, 12, 7, 1.0, 1.1), (3, 13, 12, 7.5, 1.0, 1.0)):
        lump(m, s, x, y, r, 0.9, "#6C5AA8", 14, sx_, sy_, tex="skin", c2="#4A3C82", ts=1.5)

    def deck(p, z, mark=None):
        chunk(m, p, z - 0.9, z, PALE, ch=0.25, drop=0.3, tex="stone", c2=PALE2, ts=1.1)
        decal(m, inset(p, 0.55), z + 0.03, WALL2, tex="plain")
        decal(m, inset(p, 0.85), z + 0.06, "#E4DCFA", tex="stone", c2="#B4A4EC", ts=1.1)

    def crooked(levels, color, **kw):
        """Stack of rectangles (w, d, x, y, z), each may be shifted: leaning walls."""
        loft(m, [(octo(w, 0.35, d, x, y), z) for w, d, x, y, z in levels], color, **kw)

    def pane(az, p, w, h, lean=0.0, pointed=True):
        with on_wall(m, az, p):
            q = [(-w / 2, 0), (w / 2, 0), (w / 2, h * 0.62), (0, h), (-w / 2, h * 0.62)] if pointed else rect(w, h, 0, h / 2)
            with moved(m, rot=(0, 0, lean)):
                big = [(x * 1.38, (y - h * 0.45) * 1.24 + h * 0.45) for x, y in q]
                loft(m, [(ccw(big), -0.25), (ccw(big), 0.18)], WOOD, tex="wood", c2=WOOD2)
                decal(m, q, 0.24, LAMP, tex="glow")
                decal(m, rect(0.22, h * 0.9, 0, h * 0.48), 0.28, WOOD2, tex="plain")
                decal(m, rect(w, 0.22, 0, h * 0.42), 0.28, WOOD2, tex="plain")

    def bat(x, y, k, z):
        half = [(0, 0.35), (0.12, 0.6), (0.2, 0.34), (0.5, 0.52), (1.0, 0.55), (0.92, 0.1), (0.78, -0.2), (0.6, 0.0), (0.42, -0.26), (0.24, -0.06), (0, -0.45)]
        decal(m, [(x + a * k, y + b * k) for a, b in half + [(-a, b) for a, b in half[-2:0:-1]]], z, "#4A1B52", tex="plain")

    # main house leans to the right
    crooked([(15.4, 15.4, 0.0, -7.0, 0), (15.0, 15.0, 0.3, -7.0, 6), (16.2, 16.0, 0.9, -7.0, 11.4)], WALL, **wall_)
    crooked([(18.4, 18.0, 0.9, -7.0, 10.9), (18.4, 18.0, 0.9, -7.0, 11.7), (14.6, 14.4, 1.1, -7.0, 14.4), (12.6, 12.6, 1.0, -7.0, 17.2)], SLATE, **roof_)
    deck(octo(13.4, 1.0, 13.4, 1.0, -7.0), 17.6)
    mo = [(polar(3.4, a, 1.0, -7.0)) for a in range(50, 311, 26)] + [polar(2.7, a, 2.3, -7.0) for a in range(290, 69, -24)]
    decal(m, mo, 17.7, "#FFC338", tex="plain")
    stand(m, 1.0, -7.0, 17.6, 5.7)
    for x, l in ((-4.6, 4), (6.0, -5)):
        pane(90, (x, 0.95, 5.6 if x > 0 else 5.6), 2.3, 3.8, l)
    # roof windows
    for x in (-3.4, 5.4):
        with moved(m, loc=(x + 0.6, 0.2, 12.2), rot=(0, 4 if x < 0 else -4, 0)):
            slab(m, -1.5, 1.5, -2.4, 0.9, 0, 2.6, WALL, 0, **wall_)
            m.plate((0, -0.6, 2.5), [(-2.1, 0), (2.1, 0), (0, 1.9)], 3.6, SLATE, **roof_)
            pane(90, (0, 0.92, 0.35), 1.5, 2.1, 0, False)
    # porch with a mouth of a door
    with moved(m, loc=(0, 1.8, 0)):
        crooked([(11.4, 8.6, -0.2, 4.0, 0), (11.0, 8.6, -0.2, 4.0, 7.0)], "#7E68C4", **wall_)
        crooked([(13.4, 10.0, -0.2, 4.4, 6.5), (12.2, 9.0, -0.2, 4.4, 8.0)], SLATE, **roof_)
        deck(octo(12.0, 0.8, 8.8, -0.2, 4.4), 8.6)
        decal(m, chevron(-0.2, 4.4, 4.6, 2.2, 1.4, 270), 8.7, "#FFC338", tex="plain")
        with on_wall(m, 90, (-0.2, 8.32, 0)):
            loft(m, [([(-2.5, 0), (2.5, 0), (2.3, 4.6), (0, 6.3), (-2.3, 4.6)], -0.2), ([(-2.5, 0), (2.5, 0), (2.3, 4.6), (0, 6.3), (-2.3, 4.6)], 0.35)], BONE, tex="bone", c2=BONE2)
            decal(m, [(-1.8, 0.6), (1.8, 0.6), (1.65, 4.3), (0, 5.4), (-1.65, 4.3)], 0.4, "#5E1E46", tex="wood", c2="#36103A")
            for i in range(4):  # teeth
                decal(m, [(-1.5 + i * 0.8, 4.3), (-0.9 + i * 0.8, 4.3), (-1.2 + i * 0.8, 3.3)], 0.45, BONE, tex="plain")
            decal(m, ngon(6, 0.3, 1.1, 2.3), 0.45, LAMP, tex="glow")
        for s in (-1, 1):
            m.tube([(-0.2 + s * 5.8, 8.8, 0), (-0.2 + s * 5.5, 8.7, 3.2), (-0.2 + s * 6.0, 8.8, 6.8)], [0.55, 0.42, 0.55], BONE, sides=6, tex="wood", c2=BONE2)
        slab(m, -3.2, 2.8, 8.2, 11.2, 0, 1.3, PALE, 0.2, 0.25, tex="stone", c2=PALE2)
    stand(m, -0.2, 6.2, 8.6, 5.0, 3.6)
    # leaning clock tower
    T = [(9.4, 9.4, -13.6, -12.4, 0), (8.2, 8.2, -14.4, -12.4, 8), (8.0, 8.0, -13.8, -12.6, 15), (8.6, 8.6, -13.2, -12.6, 20.4)]
    crooked(T, "#8E7CD0", **wall_)
    crooked([(10.6, 10.6, -13.2, -12.6, 19.8), (10.6, 10.6, -13.2, -12.6, 20.8), (9.6, 9.6, -13.2, -12.6, 23.2)], SLATE, **roof_)
    tp = octo(10.2, 0.9, 10.2, -13.2, -12.6)
    deck(tp, 24)
    decal(m, star(5, 3.4, 1.5, -13.2, -12.6), 24.1, "#FFC338", tex="plain")
    stand(m, -13.2, -12.6, 24, 4.1)
    with on_wall(m, 90, (-13.7, -8.35, 14.6)):
        m.lathe((0, 0, -0.3), [(2.9, 0), (2.9, 0.5), (2.5, 0.7)], WOOD, sides=12, smooth=False, tex="wood", c2=WOOD2)
        decal(m, ngon(12, 2.35), 0.46, "#FFF0B0", tex="glow")
        decal(m, turned(rect(0.4, 1.9, 0, 0.8), 20), 0.5, WOOD2, tex="plain")
        decal(m, turned(rect(0.4, 1.4, 0, 0.6), -100), 0.5, WOOD2, tex="plain")
    pane(90, (-14.2, -8.0, 4.0), 2.2, 3.8, -6)
    pane(180, (-18.5, -12.4, 9.6), 2.2, 3.8, 4)
    # thin turret behind, only for the outline
    crooked([(4.8, 4.8, 12.4, -16.8, 0), (4.0, 4.0, 13.0, -16.8, 12), (4.6, 4.6, 12.6, -16.8, 17.6)], WALL, **wall_)
    m.lathe((12.6, -16.8, 17.2), [(3.9, 0), (2.0, 3.4), (1.1, 6.2), (0, 9.0)], SLATE, rot=(0, 5, 0), sides=8, smooth=False, **roof_)
    pane(90, (12.8, -14.75, 11.6), 1.7, 2.9, 3)
    # right wing
    crooked([(11.6, 12.4, 14.0, -7.0, 0), (11.8, 12.4, 14.5, -7.0, 9.4)], "#8E7CD0", **wall_)
    crooked([(13.2, 13.8, 14.4, -7.0, 8.9), (13.2, 13.8, 14.4, -7.0, 9.6), (10.8, 11.0, 14.2, -7.0, 12.4)], SLATE, **roof_)
    deck(octo(11.2, 0.9, 11.4, 14.4, -7.0), 13)
    decal(m, chevron(14.6, -7.0, 4.6, 2.2, 1.4, 180), 13.1, "#FFC338", tex="plain")
    stand(m, 15.0, -7.0, 13, 4.2, 4.8)
    pane(90, (14.3, -0.62, 3.4), 2.4, 3.9, -4)
    pane(0, (20.05, -7.0, 3.4), 2.4, 3.9, 4)
    # pumpkin with a flat lid
    px, py = 14.2, 12.2
    for i in range(10):
        a = 36 * i
        with moved(m, loc=polar(2.7, a, px, py) + (0,), rot=(0, 0, a)):
            m.ball((0, 0, 3.3), (3.5, 2.05, 3.55), PUMP, detail=1, tex="skin", c2=PUMP2, ts=0.8)
    drum(m, px, py, [(4.7, 5.0), (5.7, 6.1), (5.4, 7)], "#FFB04A", 14, tex="skin", c2=PUMP, ts=0.8)
    decal(m, ngon(14, 4.9, px, py), 7.03, "#FFD890", tex="skin", c2="#FFB04A")
    decal(m, star(7, 3.4, 2.2, px, py), 7.06, MOSS, tex="leaf", c2=MOSS2)
    stand(m, px, py, 7, 3.52)
    with on_wall(m, 90, (px, py + 5.98, 3.5)):
        for s in (-1, 1):
            chunk(m, [(s * 0.7, 0.3), (s * 2.5, 0.3), (s * 1.8, 1.9)], -0.8, 0.3, "#FFF07A", ch=0, tex="glow")
        chunk(m, [(-2.9, -0.4), (-1.6, -0.9), (-1.0, -0.4), (-0.2, -0.95), (0.6, -0.4), (1.4, -0.9), (2.9, -0.4), (1.8, -1.9), (0, -2.3), (-1.8, -1.9)], -0.8, 0.3, "#FFF07A", ch=0, tex="glow")
    # coffin step
    cof = [(-14 + x, 11.8 + y) for x, y in ((-3.4, -7.0), (3.4, -7.0), (5.0, 2.4), (4.0, 7.2), (-4.0, 7.2), (-5.0, 2.4))]
    chunk(m, cof, 0, 4.2, WOOD, ch=0.4, drop=0.4, tex="wood", c2=WOOD2, ts=0.6)
    decal(m, inset(cof, 0.7), 4.23, LAMP, tex="plain")
    decal(m, inset(cof, 1.0), 4.26, "#D98A5A", tex="wood", c2=WOOD, ts=0.6)
    bat(-14, 13.0, 3.3, 4.3)
    stand(m, -14, 13.0, 4.2, 3.5, 3.6)
    # bat-winged dead tree, graves, candles
    m.tube([(20.0, 3.4, 0), (19.4, 3.8, 4), (20.4, 3.4, 8), (18.8, 3.8, 11)], [1.1, 0.8, 0.6, 0.12], "#7C5AA8", sides=6, tex="wood", c2=WOOD2)
    m.tube([(19.8, 3.6, 5.6), (21.4, 5.0, 8.0), (20.8, 6.0, 10)], [0.55, 0.4, 0.1], "#7C5AA8", sides=5, tex="wood", c2=WOOD2)
    for x, y, t, w in ((-19.6, 3.0, 10, 3.0), (-17.4, -1.4, -8, 2.6), (7.4, 16.0, 8, 2.8), (5.4, 19.2, -9, 2.4)):
        with moved(m, loc=(x, y, 0), rot=(-8, t, 0)):
            m.plate((0, 0, -0.4), [(-w / 2, 0), (w / 2, 0), (w / 2, w), (w * 0.3, w * 1.4), (-w * 0.3, w * 1.4), (-w / 2, w)], 1.0, PALE, tex="stone", c2=PALE2, ts=1.4)
            with on_wall(m, 90, (0, 0.55, w * 0.75)):
                decal(m, ngon(9, w * 0.3, 0, w * 0.1), 0, WALL2, tex="plain")
                decal(m, rect(w * 0.3, w * 0.3, 0, -w * 0.18), 0.01, WALL2, tex="plain")
                for k in (-1, 1):
                    decal(m, ngon(6, w * 0.09, k * w * 0.12, w * 0.1), 0.03, PALE, tex="plain")
    for x, y, h in ((-7.6, 4.4, 2.0), (-8.6, 5.4, 1.3), (6.8, 12.0, 1.7), (9.0, 6.2, 2.0)):
        drum(m, x, y, [(0.62, 0), (0.55, h)], BONE, 7, tex="skin", c2=BONE2)
        m.lathe((x, y, h), [(0.1, 0), (0.34, 0.4), (0, 1.2)], LAMP, sides=5, tex="glow")
    for x, y, z, w, l in ((6.2, -12.6, 17.35, 2.4, 2.0), (-17.8, -16.6, 23.8, 1.6, 2.2), (19.2, -12.0, 12.8, 1.8, 1.8)):
        m.ball((x, y, z), (w * 0.62, l * 0.62, 0.45), MOSS, detail=1, tex="leaf", c2=MOSS2)


# ====================================================================== LAGOON
@landmark()
def LandmarkLagoon(m):
    """Striped lighthouse on rocks, tiki decks and a thatched bar wind up to its roof, a water slide goes back down."""
    PINK, PINK2, TEAL, TEAL2 = "#FF4F8E", "#C22A78", "#2FD0C0", "#1484A8"
    WHITE, WHITE2, SAND, SAND2 = "#FFF7EA", "#F2C9A8", "#F2D594", "#D9A25C"
    BAM, BAM2, WOOD, WOOD2 = "#C8C050", "#7E8A30", "#C07A44", "#74402C"
    THATCH, THATCH2, YEL, YEL2, ORG = "#F0C050", "#B87A2C", "#FFD23C", "#FF9A2E", "#FF8A3C"
    m.piece("Body")
    block(m, 2.4, -9, 0, 17.4, 3.8)
    block(m, 2.4, -9, 17.4, 22.4, 2.9)
    block(m, 16.6, 3.7, 0, 3.6, 4.0, 0.7)
    for s, x, y, r in ((1, 2, -4, 17), (2, -10, 8, 11), (3, 12, 8, 10.5), (4, -9, -13, 9), (5, 13, -13, 8)):
        lump(m, s, x, y, r, 1.0, SAND, 14, tex="skin", c2=SAND2, ts=1.3)
    lx, ly = 2.4, -9
    for i, (a, d, r, h) in enumerate(((20, 7.4, 3.0, 3.6), (75, 8.0, 3.4, 4.2), (130, 7.8, 2.8, 3.2), (250, 8.4, 3.2, 4.4), (300, 8.2, 3.4, 3.4), (200, 8, 3, 3.6))):
        x, y = polar(d, a, lx, ly)
        p = pool(i + 3, 7, r, 0.15, x, y)
        loft(m, [(p, 0), (inset(p, r * 0.06), h * 0.5), (inset(p, r * 0.42), h)], "#E3A58C", tex="stone", c2="#A8607A", ts=1.2)
    rad_at = lambda z: 7.0 - 1.7 * z / 17
    for i in range(5):
        z0, z1 = 0.5 + 3.3 * i, 0.5 + 3.3 * (i + 1)
        drum(m, lx, ly, [(rad_at(z0), z0), (rad_at(z1), z1)], PINK if i % 2 == 0 else WHITE, 16, tex="skin", c2=PINK2 if i % 2 == 0 else WHITE2)
    drum(m, lx, ly, [(5.4, 16.6), (6.9, 17.6), (6.9, 18.3), (5.0, 18.4)], TEAL, 16, tex="wood", c2=TEAL2)
    drum(m, lx, ly, [(4.3, 18.2), (4.3, 22.6)], "#FFE98A", 12, tex="glow")
    for i in range(6):
        x, y = polar(4.35, 60 * i + 15, lx, ly)
        drum(m, x, y, [(0.42, 18.2), (0.42, 22.8)], WHITE, 5, tex="plain")
    for i in range(8):
        x, y = polar(6.45, 45 * i, lx, ly)
        drum(m, x, y, [(0.22, 18.2), (0.22, 19.7)], WHITE, 4, tex="plain")
    m.torus((lx, ly, 19.7), 6.45, 0.22, WHITE, sides=16, ring=4, tex="plain")
    drum(m, lx, ly, [(5.0, 22.3), (6.9, 23.4), (6.9, 24.2), (6.2, 25)], PINK, 16, tex="skin", c2=PINK2)
    for i in range(16):
        a = 22.5 * i
        decal(m, [polar(1.6, a, lx, ly), polar(5.9, a, lx, ly), polar(5.9, a + 22.5, lx, ly), polar(1.6, a + 22.5, lx, ly)], 25.03, WHITE if i % 2 else "#FF7CB0", tex="skin", c2=WHITE2 if i % 2 else PINK)
    decal(m, ngon(16, 1.7, lx, ly), 25.05, YEL, tex="plain")
    stand(m, lx, ly, 25, 4.25, None, 22.4)
    with on_wall(m, 90, (lx, ly + 6.9, 0.8)):
        loft(m, [([(-1.9, 0), (1.9, 0), (1.9, 3.6), (0, 5.0), (-1.9, 3.6)], -0.8), ([(-1.9, 0), (1.9, 0), (1.9, 3.6), (0, 5.0), (-1.9, 3.6)], 0.2)], TEAL, tex="wood", c2=TEAL2)
        decal(m, ngon(8, 0.7, 0, 3.0), 0.25, "#FFE98A", tex="glow")
    for z, a in ((9.0, 60), (12.4, 100), (8.6, 0), (13.2, 200)):
        with on_wall(m, a, polar(rad_at(z), a, lx, ly) + (z,)):
            m.lathe((0, 0, -0.3), [(1.25, 0), (1.15, 0.55)], TEAL, sides=9, smooth=False, tex="wood", c2=TEAL2)
            decal(m, ngon(9, 0.8), 0.3, "#FFE98A", tex="glow")

    def tiki_deck(x0, x1, y0, y1, h, planks=TEAL, planks2=TEAL2, along=0, flower=None):
        """Plank deck on a wall of bamboo."""
        slab(m, x0 + 0.9, x1 - 0.9, y0 + 0.9, y1 - 0.9, 0, h - 1.0, "#6E7A2C", 0, tex="wood", c2="#46582A")
        w, d = x1 - x0, y1 - y0
        nx, ny = max(3, round(w / 1.9)), max(3, round(d / 1.9))
        spots = [(x0 + 0.95 + (w - 1.9) * i / (nx - 1), y) for i in range(nx) for y in (y0 + 0.95, y1 - 0.95)]
        spots += [(x, y0 + 0.95 + (d - 1.9) * i / (ny - 1)) for i in range(1, ny - 1) for x in (x0 + 0.95, x1 - 0.95)]
        for i, (x, y) in enumerate(spots):
            m.tube([(x, y, 0), (x, y, h - 0.9)], 0.86, BAM if i % 3 else "#DCD070", sides=5, curve=False, tex="wood", c2=BAM2, ts=0.8)
        for z in (h * 0.3, h * 0.72):
            slab(m, x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, z - 0.35, z + 0.35, ORG, 0, tex="cloth", c2=PINK2)
        slab(m, x0 - 0.4, x1 + 0.4, y0 - 0.4, y1 + 0.4, h - 1.0, h, WOOD, 0.25, 0.3, tex="wood", c2=WOOD2)
        n = round((d if along == 0 else w) / 1.7)
        for i in range(n):
            t = (i + 0.5) / n
            c = planks if i % 2 else shade(planks, 1.25)
            q = rect(w - 0.4, d / n - 0.16, (x0 + x1) / 2, y0 + d * t) if along == 0 else rect(w / n - 0.16, d - 0.4, x0 + w * t, (y0 + y1) / 2)
            decal(m, q, h + 0.04, c, tex="wood", c2=planks2, ts=0.7)
        if flower:
            x, y = (x0 + x1) / 2, (y0 + y1) / 2
            for i in range(5):
                decal(m, turned([(0.3, 0), (1.3, -0.95), (2.4, -0.75), (2.7, 0), (2.4, 0.75), (1.3, 0.95)], 72 * i + 18, x, y), h + 0.07 + 0.002 * i, flower, tex="skin", c2=PINK2)
            decal(m, ngon(8, 0.8, x, y), h + 0.1, YEL, tex="plain")
        stand(m, (x0 + x1) / 2, (y0 + y1) / 2, h, w / 2 - 0.2, d / 2 - 0.2)

    tiki_deck(-6.6, 8.6, 6.0, 16.4, 6, flower="#FF5C9C")
    tiki_deck(-19.4, -10.4, -5.6, 5.6, 12, YEL, YEL2)
    tiki_deck(-16.6, -7.6, -19.6, -10.2, 18.5, along=1, flower="#FFFFFF")
    tiki_deck(12.4, 21.0, -20.4, -11.8, 19.5, YEL, YEL2, 1)
    # tiki face on the front deck
    with moved(m, loc=(1.0, 16.9, 0.3)):
        m.box((0, 0, 2.9), (6.6, 1.5, 5.6), WOOD, bevel=0.5, taper=(0.86, 1), tex="wood", c2=WOOD2, ts=0.7)
        with on_wall(m, 90, (0, 0.78, 0)):
            for s in (-1, 1):
                decal(m, ngon(8, 0.95, s * 1.45, 3.9), 0.02, WHITE, tex="plain")
                decal(m, ngon(8, 0.45, s * 1.3, 3.8), 0.06, WOOD2, tex="plain")
                decal(m, turned(rect(2.1, 0.5), s * 16, s * 1.45, 5.0), 0.04, TEAL, tex="plain")
            decal(m, rect(4.4, 1.7, 0, 1.5), 0.02, WOOD2, tex="plain")
            for i in range(4):
                decal(m, rect(0.85, 0.7, -1.5 + i, 1.95), 0.06, WHITE, tex="plain")
                decal(m, rect(0.85, 0.6, -1.5 + i, 1.0), 0.06, WHITE, tex="plain")
        m.box((0, 0.8, 3.0), (1.0, 0.9, 1.6), ORG, bevel=0.25, tex="wood", c2=PINK2)
    # beach bar with a flat thatched roof
    slab(m, 12.6, 20.6, -6.4, 3.0, 0, 9.4, "#E89A5A", 0, tex="wood", c2=WOOD, ts=0.7)
    p = rect(9.6, 11.0, 16.6, -1.7)
    loft(m, [(inset(p, -1.2), 8.0), (inset(p, -0.5), 10.2), (p, 12.1), (inset(p, 0.3), 12.6)], THATCH, tex="fur", c2=THATCH2, ts=0.7)
    loft(m, [(inset(p, -1.5), 7.4), (inset(p, -0.9), 9.0)], "#FFD98A", tex="fur", c2=THATCH2, ts=0.7)
    decal(m, inset(p, 0.6), 12.63, WHITE, tex="plain")
    for i in range(6):
        decal(m, rect(1.32, 9.4, 13.2 + 1.36 * i, -1.7), 12.66, PINK if i % 2 else "#FFF0DC", tex="cloth", c2=PINK2 if i % 2 else WHITE2)
    stand(m, 16.6, -1.7, 12.6, 4.3, 4.9)
    with on_wall(m, 90, (16.6, 3.04, 0)):
        decal(m, rect(6.6, 3.2, 0, 5.4), 0.02, "#5A2A3C", tex="plain")
        for i in range(5):
            decal(m, [(-2.6 + 1.3 * i - 0.32, 3.9), (-2.6 + 1.3 * i + 0.32, 3.9), (-2.6 + 1.3 * i + 0.25, 5.6), (-2.6 + 1.3 * i - 0.25, 5.6)], 0.06, (TEAL, YEL, PINK, "#8CF07A", ORG)[i], tex="glow")
    slab(m, 12.4, 20.8, 2.9, 4.6, 0, 3.7, TEAL, 0.15, 0.2, tex="wood", c2=TEAL2)
    # water slide from the yellow deck to the beach
    path = [(-15.0, 6.6, 11.1), (-15.3, 8.6, 10.2), (-16.6, 11.4, 7.6), (-15.6, 15.0, 4.4), (-12.4, 17.4, 2.0), (-8.8, 18.4, 1.0)]
    P = [Vector(q) for q in path]
    for hi, low in zip(P, P[1:]):  # the slide can be run up as well
        m.ramps.append([[round(v, 2) for v in (q.x, q.y, q.z + 0.5)] for q in (low, hi)] + [1.3])
    sec = [(-2.3, 1.3), (-1.9, 1.3), (-1.3, 0.3), (1.3, 0.3), (1.9, 1.3), (2.3, 1.3), (1.6, -0.5), (-1.6, -0.5)]
    bm = bmesh.new()
    rows = []
    for i, q in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])
        s = Vector((d.y, -d.x, 0)).normalized()
        rows.append([bm.verts.new(q + s * a + Vector((0, 0, b))) for a, b in sec])
    for a, b in zip(rows, rows[1:]):
        for j in range(8):
            bm.faces.new((a[j], a[(j + 1) % 8], b[(j + 1) % 8], b[j]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), "#FF7CB0", smooth=False, tex="skin", c2=PINK2)
    bm = bmesh.new()
    rows = []
    for i, q in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)])
        s = Vector((d.y, -d.x, 0)).normalized()
        rows.append([bm.verts.new(q + s * a + Vector((0, 0, 0.5))) for a in (-1.4, 1.4)])
    for a, b in zip(rows, rows[1:]):
        bm.faces.new((a[0], a[1], b[1], b[0]))
    m._add(bm, (0, 0, 0), (0, 0, 0), "#4FE0F0", smooth=False, tex="goo", c2="#1E9CD8", ts=1.2)
    face_up(m)
    for q in (P[2], P[3]):
        drum(m, q.x, q.y, [(0.9, 0), (0.7, q.z - 0.3)], WHITE, 7, tex="skin", c2=WHITE2)
    lump(m, 12, -6.6, 19.0, 3.0, 0.9, "#4FE0F0", 10, 1.2, 0.8, tex="goo", c2="#1E9CD8")
    # palm, surfboards, torches, starfish
    x, y = 17.2, 11.6
    m.tube([(x, y, 0), (x + 0.8, y + 0.4, 4), (x + 0.4, y + 0.2, 8), (x - 0.6, y, 11.5)], [1.0, 0.75, 0.65, 0.6], WOOD, sides=7, tex="shell", c2=WOOD2, ts=2)
    for i in range(7):
        a = 51.4 * i + 10
        pts = [(0, 0), (1.9, 0.75), (3.9, 0.1), (5.3, -1.9)]
        bm = bmesh.new()
        prev = None
        rows = []
        for (r, z), w in zip(pts, (0.4, 1.15, 0.95, 0.1)):
            c = Vector(polar(r, a, x - 0.6, y) + (11.5 + z,))
            s = Vector((-math.sin(rad(a)), math.cos(rad(a)), 0)) * w
            rows.append([bm.verts.new(c - s - Vector((0, 0, 0.35))), bm.verts.new(c + Vector((0, 0, 0.18))), bm.verts.new(c + s - Vector((0, 0, 0.35))), bm.verts.new(c - Vector((0, 0, 0.3)))])
        for q, k in zip(rows, rows[1:]):
            for j in range(4):
                bm.faces.new((q[j], q[(j + 1) % 4], k[(j + 1) % 4], k[j]))
        bm.faces.new(rows[0])
        bm.faces.new(rows[-1])
        m._add(bm, (0, 0, 0), (0, 0, 0), "#6CD84A" if i % 2 else "#8CEB5A", smooth=False, tex="leaf", c2="#1E9A5C")
    for a in (40, 160, 280):
        m.ball(polar(0.8, a, x - 0.6, y) + (10.9,), 0.75, ORG, detail=1, tex="skin", c2=PINK2)
    for i, (bx, by, c, c2) in enumerate(((20.4, 6.4, YEL, ORG), (21.0, 9.2, TEAL, WHITE), (11.6, 17.4, PINK, WHITE))):
        with moved(m, loc=(bx, by, 3.4), rot=(-12, 8 - 7 * i, 20 - 30 * i)):
            o = [(0, 4.2), (0.8, 3.0), (1.15, 0.6), (1.0, -2.2), (0.5, -3.6), (-0.5, -3.6), (-1.0, -2.2), (-1.15, 0.6), (-0.8, 3.0)]
            m.plate((0, 0, 0), o, 0.4, c, tex="plain", c2=c2)
            with on_wall(m, 90, (0, 0.22, 0)):
                decal(m, rect(0.4, 6.4, 0, -0.1), 0.02, c2, tex="plain")
                decal(m, rect(1.9, 0.5, 0, 1.0), 0.03, c2, tex="plain")
    for x, y in ((-7.4, 6.8), (9.4, 6.4)):
        m.tube([(x, y, 0), (x, y, 8.6)], 0.36, BAM, sides=5, curve=False, tex="wood", c2=BAM2)
        drum(m, x, y, [(0.35, 8.2), (0.95, 9.4)], WOOD, 6, tex="wood", c2=WOOD2)
        m.lathe((x, y, 9.3), [(0.7, 0), (0.75, 0.7), (0, 2.6)], "#FFB02E", sides=6, tex="glow")


S.run()
