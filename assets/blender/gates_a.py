"""Sector gates A: Gate<Id> (Body + Extra) and Ride<Id> for Gardens, Sands, Shroom, Docks, Candy, Neon, Honey, Hollow, Lagoon, Diner.

Brief: GATES.md. The facts of every gate live in FACTS and are written to gates/<Id>.json on every build.
Every gate build also writes out/gates_a/<Name>_open.png (Extra opened) and prints a check: size, free mouth depth, cuts while opening."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landkit import *

import bpy

import kit

S = kit.Set("gates_a")
HERE = os.path.dirname(os.path.abspath(__file__))

FACTS = {
    "Gardens": {"mouth": [0, 0, 7.4], "radius": 3.5, "faces": "up", "mover": {"kind": "hinge", "axis": "x", "open": 95}, "seat": 0.9},
    "Sands": {"mouth": [0, 0.8, 5.2], "radius": 3.4, "faces": "front", "mover": {"kind": "hinge", "axis": "z", "open": -110}, "seat": 2.1},
    "Shroom": {"mouth": [0, 0, 7.8], "radius": 3.4, "faces": "up", "mover": {"kind": "spin", "axis": "z"}, "seat": 0.22},
    "Docks": {"mouth": [0, 1.6, 3.8], "radius": 3.5, "faces": "up", "mover": {"kind": "hinge", "axis": "y", "open": -112}, "seat": 1.3},
    "Candy": {"mouth": [0, 0, 7.8], "radius": 3.5, "faces": "up", "mover": {"kind": "hinge", "axis": "x", "open": 110}, "seat": 1.5},
    "Neon": {"mouth": [3.3, 2.0, 4.6], "radius": 3.5, "faces": "front", "mover": {"kind": "slide", "by": [-7.6, 0, 0]}, "seat": 1.2},
    "Honey": {"mouth": [0, 7.1, 4.9], "radius": 3.4, "faces": "front", "mover": {"kind": "hinge", "axis": "x", "open": 105}, "seat": 4.0},
    "Hollow": {"mouth": [0, 6.2, 4.6], "radius": 3.4, "faces": "front", "mover": {"kind": "hinge", "axis": "x", "open": -78}, "seat": 1.3},
    "Lagoon": {"mouth": [0, 0.6, 4.8], "radius": 3.5, "faces": "up", "mover": {"kind": "hinge", "axis": "x", "open": 82}, "seat": 1.3},
    "Diner": {"mouth": [0, 0, 7.8], "radius": 4.0, "faces": "up", "mover": {"kind": "hinge", "axis": "x", "open": 115}, "seat": 2.1},
}


# ---------------------------------------------------------------------- set hooks: facts, open preview, checks
_bake, _render = S._bake, S._render


def _bake_apart(name, jobs, lows, res, radius):
    """Extra is painted away from Body, so neither the mouth nor the inside of the lid is baked dark."""
    far = [j[0] for j in jobs.get("Extra", [])]
    for o in far:
        o.data.transform(Matrix.Translation((0, 80, 0)))
    img = _bake(name, jobs, lows, res, radius)
    for o in far:
        o.data.transform(Matrix.Translation((0, -80, 0)))
    return img


def opened(fact, joint, t=1.0):
    mv = fact["mover"]
    if mv["kind"] == "slide":
        return Matrix.Translation(Vector(mv["by"]) * t)
    j = Matrix.Translation(joint)
    return j @ Matrix.Rotation(rad(mv.get("open", 45) * t), 4, mv["axis"].upper()) @ j.inverted()


def _check(name, m, parts, fact):
    body, extra = parts["Body"], parts["Extra"]
    pts = [v.co for o in parts.values() for v in o.data.vertices]
    lo, hi = [[f(p[i] for p in pts) for i in range(3)] for f in (min, max)]
    print("KIT CHECK %s: %.1f x %.1f x %.1f, x %.1f..%.1f y %.1f..%.1f z from %.2f" % (name, *(h - l for l, h in zip(lo, hi)), lo[0], hi[0], lo[1], hi[1], lo[2]))
    bm = bmesh.new()
    bm.from_mesh(body.data)
    tb = BVHTree.FromBMesh(bm)
    bm.free()
    c, d = Vector(fact["mouth"]), Vector((0, 0, -1) if fact["faces"] == "up" else (0, -1, 0))
    u, w = Vector((1, 0, 0)), Vector((0, 1, 0) if fact["faces"] == "up" else (0, 0, 1))
    deep = []
    for r in (0, 0.5, 0.97):
        for k in range(24):
            p = c + (u * math.cos(k * math.pi / 12) + w * math.sin(k * math.pi / 12)) * r * fact["radius"]
            hit = tb.ray_cast(p - d * 12, d)
            deep.append(((hit[3] - 12) if hit[0] else -99, r, k * 15))
    print("KIT CHECK %s: mouth depth %.2f (r %.2f, %d deg) .. %.2f" % (name, *min(deep), max(deep)[0]))
    j, mv = m.pieces["Extra"]["joint"], fact["mover"]
    for t in (0, 0.1, 0.25, 0.5, 0.75, 1.0):
        M = opened(fact, j, t)
        bm = bmesh.new()
        bm.from_mesh(extra.data)
        bm.transform(M)
        bm.faces.ensure_lookup_table()
        te = BVHTree.FromBMesh(bm)
        cuts = [bm.faces[b].calc_center_median() for _, b in tb.overlap(te)]
        low = min(v.co.z for v in bm.verts)
        bm.free()
        if cuts or low < -0.05:
            a = sum(cuts, Vector()) / max(1, len(cuts))
            print("KIT CHECK %s: open %.2f cuts %d near (%.1f, %.1f, %.1f), lowest %.2f" % (name, t, len(cuts), *a, low))


def _render_both(name, m, height, radius, draft):
    _render(name, m, height, radius, draft)
    parts = {o.name.split("__")[1]: o for o in S.final}
    if name.startswith("Ride"):
        bm = bmesh.new()
        bm.from_mesh(parts["Body"].data)
        t = BVHTree.FromBMesh(bm)
        bm.free()
        z = [round(h[0].z, 2) if h[0] else None for h in (t.ray_cast(Vector((x, y, 50)), Vector((0, 0, -1))) for x, y in ((0, 0), (1.3, 0), (-1.3, 0), (0, 1), (0, -1), (1.65, 1.65), (-1.65, -1.65)))]
        ps = [v.co for v in parts["Body"].data.vertices]
        print("KIT CHECK", name, "seat", FACTS[name[4:]]["seat"], "tops", z, "size", [round(max(p[i] for p in ps) - min(p[i] for p in ps), 1) for i in range(3)], "low", round(min(p.z for p in ps), 2))
        return
    fact = FACTS[name[4:]]
    os.makedirs(os.path.join(HERE, "gates"), exist_ok=True)
    with open(os.path.join(HERE, "gates", name[4:] + ".json"), "w") as f:
        json.dump(fact, f)
    _check(name, m, parts, fact)
    for o in list(bpy.context.scene.collection.objects):
        if o not in S.final:
            bpy.data.objects.remove(o)
    parts["Extra"].data = parts["Extra"].data.copy()
    parts["Extra"].data.transform(opened(fact, m.pieces["Extra"]["joint"]))
    _render(name + "_open", m, height * 1.12, radius * 1.05, draft)


S._bake, S._render = _bake_apart, _render_both


HIDE = []  # tests (face centre) -> True for walls that a mouth covers completely; set by a model while it builds
_cull = kit._cull


def _cull_more(ob, trees, height):
    _cull(ob, trees, height)
    if HIDE:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        dead = [f for f in bm.faces if any(all(t(v.co) for v in f.verts) for t in HIDE)]
        if dead and len(dead) < len(bm.faces):
            bmesh.ops.delete(bm, geom=dead, context="FACES")
            bm.to_mesh(ob.data)
        bm.free()


kit._cull = _cull_more


def floored(fn, tris):
    def build(m):
        HIDE.clear()
        fn(m)
        for q in m.pieces["Body"]["parts"]:  # nothing dips below the floor
            for v in q["ob"].data.vertices:
                v.co.z = max(v.co.z, 0.0)

    build.__name__ = fn.__name__
    return S.model(tris=tris, res=1024)(build)


def gate(fn):
    return floored(fn, 1700)


def ride(fn):
    return floored(fn, 750)


# ---------------------------------------------------------------------- helpers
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


def facing(m, y=0.0, x=0.0, z=0.0):
    """What is built standing up (axis +Z) looks to the front instead: up becomes +Y. Outlines are drawn as (x, -height)."""
    return moved(m, loc=(x, y, z), rot=(-90, 0, 0))


def flat(poly):
    """(x, height) outline -> outline for facing(), counter-clockwise again."""
    return ccw([(x, -z) for x, z in poly])


def blade(m, path, widths, cols, thick=0.3, dome=0.0, top=5, frill=0.0, side=None, mid=None, **kw):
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


def carve(m, outline, y0, y1, op="DIFFERENCE", part=-1):
    """Cut the outline (x, height), pulled from y0 to y1, out of a closed part (or keep only that with INTERSECT)."""
    ob = m.pieces[m.current]["parts"][part]["ob"]
    bm = bmesh.new()
    a, b = [[bm.verts.new((x, y, z)) for x, z in ccw(outline)] for y in (y0, y1)]
    n = len(a)
    for i in range(n):
        bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("cut")
    bm.to_mesh(me)
    bm.free()
    cut = bpy.data.objects.new("cut", me)
    bpy.context.scene.collection.objects.link(cut)
    md = ob.modifiers.new("b", "BOOLEAN")
    md.operation, md.object, md.solver = op, cut, "EXACT"
    kit._active(ob)
    bpy.ops.object.modifier_apply(modifier="b")
    bpy.data.objects.remove(cut)
    return m


def dome(m, p, out, r, h, color, sides=7, **kw):
    """Low bump on a surface: spots, gumballs, rivets."""
    e = tuple(math.degrees(x) for x in Vector(out).to_track_quat("Z", "Y").to_euler())
    kw.setdefault("smooth", True)
    return m.lathe(Vector(p) - Vector(out).normalized() * 0.08, [(r, 0), (r * 0.72, h * 0.72 + 0.08), (0, h + 0.08)], color, e, sides, **kw)


def bulb(m, p, r, color, sides=6, **kw):
    """Cheap round berry (closed)."""
    return m.lathe(p, [(0, -r), (r * 0.8, -r * 0.6), (r, 0.1 * r), (r * 0.7, r * 0.72), (0, r)], color, sides=sides, **kw)


def half(outline, z):
    """Half width of a symmetric (x, height) outline at a height."""
    best = 0
    for a, b in zip(outline, outline[1:] + outline[:1]):
        if min(a[1], b[1]) <= z <= max(a[1], b[1]) and a[1] != b[1]:
            t = (z - a[1]) / (b[1] - a[1])
            best = max(best, abs(a[0] + (b[0] - a[0]) * t))
    return best


# ====================================================================== Gardens
GREEN, GREEN2, LIME = "#6FCB45", "#1F8F62", "#B4E858"
PINK, PINK2, ROSE = "#FF7DB8", "#D83A9C", "#FFC2DC"
SUN, SUN2 = "#FFD23C", "#F58A1E"


@gate
def GateGardens(m):
    m.piece("Body")
    n = 16
    lv = [(2.9, 0.0), (4.5, 1.1), (5.0, 2.7), (4.5, 4.5), (4.05, 5.8), (4.7, 6.7)]
    body = [(GREEN, GREEN2, "skin", 1.2), (LIME, GREEN, "skin", 1.2), ("#C94FC0", "#8A2FA8", "skin", 1.2), (PINK, PINK2, "skin", 1.2)]
    skin(m, [circ(n, r, z, lobe=0.07) for r, z in lv], body, pick=lambda i, j: (2 if i > 1 else 1) if j % 4 == 0 else (0 if i < 3 else 3 if i > 3 else 1))
    # fat striped lip
    lip = [(4.7, 6.7), (5.2, 7.15), (4.9, 7.65), (4.2, 7.7), (3.75, 7.3)]
    skin(m, [circ(n, r, z) for r, z in lip], [(SUN, SUN2, "skin"), ("#FF5A4A", "#C81E5A", "skin")], pick=lambda i, j: (j // 1) % 2)
    well(m, ngon(n, 3.75), 7.3, 3.6, ["#C2307E", "#E8509A", "#FF86B8"], ("#FFF27A", "#FF9A3C", "#FFFFFF"))
    # frilly petals all round, a gap at the back for the lid's hinge
    for k in range(9):
        a = -90 + 40 * k + 20
        with moved(m, rot=(0, 0, a - 90)):
            c = (PINK, PINK2) if k % 2 else ("#FF9CCB", "#F0579F")
            blade(m, [(0, 4.4, 6.8), (0, 5.8, 7.5), (0, 7.1, 7.65), (0, 8.0, 7.2), (0, 8.35, 6.4)], [2.4, 4.0, 4.9, 3.9, 1.5], [(*c, "skin", 1.2), (PINK2, "#8E2480", "skin", 1.2), (ROSE, PINK, "skin", 1.2)], thick=0.35, frill=0.28, top=4)
    # leaves and tendrils hold the pitcher
    for a in (15, 70, 165, 235, 310):
        with moved(m, rot=(0, 0, a - 90)):
            blade(m, [(0, 2.6, 0.4), (0, 4.8, 1.5), (0, 6.6, 1.2), (0, 8.2, 0.15)], [1.4, 3.0, 2.6, 0.3], [(GREEN, GREEN2, "skin"), (GREEN2, "#12604E", "skin"), (LIME, GREEN, "skin")], thick=0.4, dome=-0.3, top=4)
    for s in (-1, 1):
        m.tube([(s * 4.0, -2.2, 0.2), (s * 6.4, -3.0, 2.0), (s * 7.2, -3.4, 4.8), (s * 6.4, -3.2, 6.0), (s * 5.8, -3.0, 5.0)], [0.5, 0.45, 0.35, 0.28, 0.2], GREEN, sides=4, c2=GREEN2, tex="skin")
    # lid petal
    m.piece("Extra", joint=(0, -5.0, 8.1))
    n0 = len(m.pieces["Extra"]["parts"])
    blade(m, [(0, -5.0, 8.2), (0, -3.6, 8.3), (0, -1.4, 8.3), (0, 1.0, 8.3), (0, 3.2, 8.3), (0, 4.8, 8.2), (0, 5.9, 8.15)], [2.2, 7.4, 10.6, 11.0, 9.0, 5.6, 1.6],
          [("#FF5FA8", "#C82A98", "skin", 1.2), ("#FFB0D2", "#F0609E", "glow"), (SUN, SUN2, "skin")], thick=0.5, dome=1.3, top=7, frill=0.22, side=(1, 0, 0), mid={2, 3})
    for x, y in ((-3.2, 0.6), (3.2, 0.6), (-2.6, -2.2), (2.6, -2.2), (2.3, 3.0), (-2.3, 3.0)):
        w = 10.7 - abs(y) * (0.6 if y > 0 else 0.75)
        dome(m, (x, y, 8.6 + 1.3 * w / 11 * (1 - (2 * x / w) ** 2)), (x * 0.18, 0, 1), 0.62, 0.2, ROSE, sides=4, tex="skin", c2=PINK)
    m.tube([(0, -4.4, 8.7), (0, -4.9, 9.8), (0, -4.3, 10.9), (0, -3.5, 10.8)], [0.6, 0.5, 0.38, 0.25], GREEN, sides=6, c2=GREEN2, tex="skin")


@ride
def RideGardens(m):
    """Curled leaf boat."""
    m.piece("Body")
    rows = [(-3.9, 1.5, 0.25, 2.1), (-3.1, 0.75, 1.3, 1.9), (-1.9, 0.9, 1.75, 1.8), (0, 0.9, 1.85, 1.9), (1.9, 0.9, 1.75, 1.8), (3.1, 1.25, 1.15, 2.0), (4.05, 2.4, 0.15, 2.6)]
    rings = []
    for y, z, w, e in rows:  # floor height, floor half width, rim height
        o = w + 0.85 * min(1, w)
        rings.append([(-o, y, e), (-w, y, z), (-0.28 * min(1, w), y, z), (0.28 * min(1, w), y, z), (w, y, z), (o, y, e), (w * 1.05 + 0.1, y, z - 0.55), (0, y, max(0, z - 0.9)), (-w * 1.05 - 0.1, y, z - 0.55)])
    skin(m, rings, [("#8EDC4C", GREEN, "skin"), (GREEN2, "#12604E", "skin"), ("#E6F58A", LIME, "skin")], pick=lambda i, j: (0, 0, 2, 0, 0, 1, 1, 1, 1)[j], cap0=1, cap1=1)
    for s in (-1, 1):  # veins
        for y in (-2.3, -0.9, 0.5):
            seam(m, [(0, y, 0), (s * 1.6, y + 0.95, 0)], 0.94, "#E6F58A", w=0.26, tex="skin", c2=LIME)
    m.tube([(0, -3.4, 1.0), (0, -4.4, 1.9), (0, -4.6, 3.2), (0, -3.9, 3.7), (0, -3.6, 3.1)], [0.4, 0.34, 0.27, 0.22, 0.16], GREEN2, sides=6, c2="#12604E", tex="skin")
    # ladybird on the bow
    with moved(m, loc=(0, 2.95, 1.2), rot=(28, 0, 0)):
        m.lathe((0, 0, 0), [(0.75, 0), (0.62, 0.42), (0, 0.72)], "#FF4A38", sides=8, c2="#B81848", tex="skin")
        m.lathe((0, 0.68, 0.0), [(0.4, 0), (0.3, 0.3), (0, 0.42)], "#4A2A58", sides=6, tex="skin")
        for x, y in ((-0.34, 0.1), (0.34, 0.1), (0, -0.4)):
            dome(m, (x, y, 0.52), (x, y, 1), 0.17, 0.08, "#4A2A58", sides=5, tex="skin")
    # dew drops in the leaf
    for x, y in ((1.5, -2.2), (-1.45, 2.3)):
        bulb(m, (x, y, 1.15), 0.32, "#BDF0FF", tex="glow")


# ====================================================================== Sands
STONE, STONE2, BLOCK, BLOCK2 = "#F2D08F", "#DB8F52", "#E0AC68", "#B4623E"
GOLD, GOLD2 = "#FFC22E", "#E06A1E"
TURQ, TURQ2, LAPIS, LAPIS2 = "#22CFC0", "#1377B4", "#3266EA", "#3426A0"
COFFIN = [(-3.9, 0.7), (3.9, 0.7), (4.7, 4.5), (5.3, 8.4), (4.0, 10.7), (3.6, 12.9), (2.1, 14.4), (-2.1, 14.4), (-3.6, 12.9), (-4.0, 10.7), (-5.3, 8.4), (-4.7, 4.5)]


def kingface(m, y, z, k=1.0):
    """Sleeping golden face with a striped head cloth, looking to +Y."""
    with moved(m, loc=(0, y, z), scale=k):
        cloth = [(-2.6, -2.5), (-1.3, -2.7), (1.3, -2.7), (2.6, -2.5), (2.5, 0.2), (1.9, 1.7), (0.9, 2.3), (-0.9, 2.3), (-1.9, 1.7), (-2.5, 0.2)]
        with facing(m):
            skin(m, [at_z(flat(cloth), 0), at_z(flat(cloth), 0.55), at_z(inset(flat(cloth), 0.35), 0.85)], (LAPIS, LAPIS2, "skin"), cap0=0, cap1=0)
            face = [(-0.8, -1.5), (0.8, -1.5), (1.4, -0.4), (1.45, 0.7), (0.8, 1.35), (-0.8, 1.35), (-1.45, 0.7), (-1.4, -0.4)]
            skin(m, [at_z(flat(face), 0.7), at_z(flat(face), 1.15), at_z(inset(flat(face), 0.32), 1.5)], ("#FFDB6A", GOLD, "skin"), cap0=0, cap1=0)
        for s in (-1, 1):
            for z0 in (-2.1, -1.2, -0.3, 0.6):  # head cloth stripes
                front(m, [(s * 1.55, z0), (s * 2.2, z0 - 0.15), (s * 2.18, z0 + 0.32), (s * 1.55, z0 + 0.45)], 0.88, GOLD, tex="skin", c2=GOLD2)
            front(m, [(s * 0.22, 0.1), (s * 1.0, 0.28), (s * 1.02, 0.44), (s * 0.6, 0.12), (s * 0.24, 0.26)], 1.54, LAPIS2, tex="glow")
            front(m, [(s * 0.25, 0.55), (s * 0.95, 0.72), (s * 0.92, 0.88), (s * 0.25, 0.74)], 1.54, LAPIS2, tex="glow")
        front(m, [(-0.45, -0.6), (0, -0.82), (0.45, -0.6), (0.4, -0.86), (0, -1.05), (-0.4, -0.86)], 1.54, "#C8441E", tex="glow")
        m.box((0, 1.55, -0.12), (0.34, 0.4, 0.62), GOLD, bevel=0, taper=(0.6, 1), tex="skin", c2=GOLD2)
        m.crystal((0, 1.0, 1.25), 0.42, 1.1, TURQ, sides=5, c2=TURQ2)


@gate
def GateSands(m):
    m.piece("Body")
    out = flat(COFFIN)
    with facing(m):
        inn = inset(out, 0.85)
        skin(m, [at_z(inset(out, 0.5), -3.3), at_z(out, -2.7), at_z(out, 0.8), at_z(inn, 0.8)], [(GOLD, GOLD2, "metal", 1.4), (LAPIS, LAPIS2, "metal", 1.4)], pick=lambda i, j: 1 if i == 1 and j % 2 else 0, cap0=0)
        well(m, inn, 0.8, -2.75, ["#1A6FC0", "#1F94D8", "#2440B8"], ("#FFF08A", "#22E0CC", "#FFFFFF"), r=3.3)
    # floor and blocks
    chunk(m, octo(16.4, 1.2, 8.6, 0, 0.1), 0, 0.6, STONE, ch=0.2, tex="stone", c2=STONE2, ts=1.2)
    chunk(m, rect(8.4, 1.7, 0, 4.9), 0, 0.42, BLOCK, ch=0.12, tex="stone", c2=BLOCK2)
    for s, blocks in ((1, ((6.5, -1.6, 0.6, 3.1, 3.4, 2.6), (6.7, -1.9, 3.2, 2.7, 2.7, 2.2), (6.4, -2.0, 5.4, 2.2, 2.3, 1.7))), (-1, ((6.5, -1.6, 0.6, 3.1, 3.4, 2.4), (6.6, -1.8, 3.0, 2.6, 2.8, 1.9)))):
        for i, (x, y, z, w, d, h) in enumerate(blocks):
            with moved(m, loc=(s * x, y, z), rot=(0, 0, (5, -7, 9)[i] * s)):
                chunk(m, rect(w, d), 0, h, (BLOCK, STONE, BLOCK)[i], ch=0.16, drop=0.2, tex="stone", c2=(BLOCK2, STONE2, BLOCK2)[i], ts=1.2)
                front(m, starpoly(0.62, n=4, k=0.4) if i == 1 else rect(w * 0.66, 0.34), d / 2 + 0.03, TURQ if i else LAPIS, z=h / 2, tex="skin", c2=TURQ2)
    # fire bowl on the low stack, jar on the high one
    m.lathe((-6.6, -1.8, 4.85), [(0.45, 0), (0.5, 0.3), (1.25, 1.0), (1.3, 1.35), (0.9, 1.3)], GOLD, sides=8, smooth=False, tex="metal", c2=GOLD2)
    tongue(m, (-6.6, -1.8, 6.0), 2.4, 0.9, "#FF8A2A", tip=(0.2, 0), full=True)
    tongue(m, (-6.45, -1.45, 6.1), 1.5, 0.55, "#FFE36A", tip=(0.1, 0.1))
    m.lathe((6.4, -2.0, 7.05), [(0.5, 0), (0.9, 0.6), (0.8, 1.2), (0.42, 1.5), (0.6, 1.85)], TURQ, sides=8, smooth=False, tex="skin", c2=TURQ2)
    # lid = door
    m.piece("Extra", joint=(5.3, 0.86, 7.0))
    front_y = 2.05
    with facing(m):
        skin(m, [at_z(inset(out, 0.95), 0.87), at_z(out, 0.87), at_z(out, 1.4), at_z(inset(out, 0.55), front_y)], [(GOLD, GOLD2, "metal", 1.4), ("#3A44D8", None, "glow")], pick=lambda i, j: 0, cap0=1, cap1=0)
    inner = [(x, z) for x, z in COFFIN]
    for x, z, k in ((0, 7.4, 1.5), (-2.2, 4.0, 0.7), (2.1, 3.0, 0.6), (-2.4, 10.0, 0.6), (1.7, 11.4, 0.8), (0.2, 1.9, 0.5), (3.0, 7.0, 0.5)):  # night sky inside
        patch(m, [(x + a, 0.83, z + b) for a, b in starpoly(k, n=4, k=0.3)], "#FFE27A", up=(0, -1, 0), tex="glow")

    def band(z0, z1, c, c2, tex="skin", lift=0.04):
        a, b = half(inner, z0) - 0.62, half(inner, z1) - 0.62
        front(m, [(-a, z0), (a, z0), (b, z1), (-b, z1)], front_y + lift, c, tex=tex, c2=c2)

    for i, z in enumerate((1.5, 2.6, 3.7)):  # wrapped lower half
        band(z, z + 0.62, (TURQ, LAPIS, TURQ)[i], (TURQ2, LAPIS2, TURQ2)[i])
    band(8.55, 9.0, TURQ, TURQ2)
    kingface(m, front_y - 0.1, 11.6, 0.98)
    for s in (-1, 1):  # crossed arms with bracelets
        a, b = Vector((s * 3.6, front_y + 0.2, 7.9)), Vector((-s * 1.7, front_y + (0.5 if s > 0 else 0.25), 6.1))
        m.tube([a, b], [0.75, 0.55], "#FFDB6A", sides=6, curve=False, tex="skin", c2=GOLD, smooth=False)
        c = a.lerp(b, 0.72)
        bulb(m, tuple(b), 0.72, "#FFDB6A", sides=6, tex="skin", c2=GOLD)
        m.tube([c, c.lerp(b, 0.45)], [0.72, 0.68], LAPIS, sides=6, curve=False, tex="skin", c2=LAPIS2, smooth=False)
    with facing(m, front_y, 0, 5.0):
        m.lathe((0, 0, 0), [(0.95, -0.1), (0.95, 0.3), (0.5, 0.62)], "#FF5038", sides=6, smooth=False, tex="crystal", c2="#B8143C")


@ride
def RideSands(m):
    """Coffin lid as a sled."""
    m.piece("Body")
    for s in (-1, 1):
        m.tube([(s * 1.55, -3.6, 0.32), (s * 1.55, 0, 0.32), (s * 1.55, 2.9, 0.32), (s * 1.5, 4.0, 1.0), (s * 1.4, 4.1, 1.9)], [0.28] * 5, TURQ, sides=5, tex="metal", c2=TURQ2)
        for y in (-2.2, 1.5):
            m.box((s * 1.55, y, 0.75), (0.5, 0.7, 0.8), GOLD, bevel=0, tex="metal", c2=GOLD2)
    p = [(-1.6, -3.9), (1.6, -3.9), (2.3, 0.6), (2.0, 1.9), (1.7, 3.2), (0.9, 3.9), (-0.9, 3.9), (-1.7, 3.2), (-2.0, 1.9), (-2.3, 0.6)]
    skin(m, [at_z(inset(p, 0.4), 0.95), at_z(p, 1.25), at_z(p, 1.6), at_z(inset(p, 0.35), 1.85)], [(GOLD, GOLD2, "metal", 1.4), (LAPIS, LAPIS2, "skin")], pick=lambda i, j: 1 if i == 1 else 0, cap0=0, cap1=0)
    chunk(m, octo(3.1, 0.35, 2.7), 1.7, 2.1, "#F0483C", ch=0.14, drop=0.18, tex="cloth", c2="#A81E50")
    for y in (-1.95, -2.7, -3.35):
        w = 1.5 + (y + 3.9) * 0.15
        decal(m, rect(2 * w - 0.7, 0.4, 0, y), 1.89, TURQ, tex="skin", c2=TURQ2)
    with moved(m, loc=(0, 2.85, 1.72), rot=(82, 0, 180), scale=(0.72, 0.72, 0.66)):
        kingface(m, 0, 0)


# ====================================================================== Shroom
CORAL, CORAL2 = "#FF6A3C", "#D81F5E"
MINT, MINT2, GLOWC = "#4FF0B4", "#129CA8", "#5CF5E8"
FLESH, FLESH2, SPOT, SPOT2 = "#F6E6F2", "#C6A8E4", "#FFF0DC", "#F2B08C"
VIO, VIO2 = "#B45CF0", "#5E2CB4"


def toadstool(m, x, y, r, h, c, c2, lean=(0, 0)):
    m.tube([(x, y, 0), (x + lean[0], y + lean[1], h)], [r * 0.44, r * 0.3], FLESH, sides=6, curve=False, tex="skin", c2=FLESH2)
    m.lathe((x + lean[0], y + lean[1], h - 0.1), [(r * 0.3, 0.05), (r, -0.12 * r), (r * 0.8, r * 0.5), (0, r * 0.82)], c, rot=(-lean[1] * 9, lean[0] * 9, 0), sides=8, tex="skin", c2=c2)
    dome(m, (x + lean[0], y + lean[1], h + r * 0.64), (0, 0, 1), r * 0.3, 0.12, SPOT, sides=5, tex="skin", c2=SPOT2)


@gate
def GateShroom(m):
    m.piece("Body")
    n = 16
    stem = [(5.3, 0), (5.2, 1.0), (4.6, 2.4), (4.2, 3.4), (4.2, 5.0)]
    skin(m, [circ(n, r, z, lobe=0.05) for r, z in stem], [(FLESH, FLESH2, "skin", 1.2), ("#E4CCF2", "#A884DC", "skin", 1.2)], pick=lambda i, j: j % 2)
    # skirt, gills, cap
    skin(m, [circ(n, 4.1, 3.7), circ(n, 5.6, 3.1, lobe=0.1), circ(n, 5.5, 3.3, lobe=0.1), circ(n, 4.1, 4.1)], (FLESH, FLESH2, "skin"))
    cap = [(6.9, 3.5), (7.7, 3.5), (8.05, 4.3), (7.7, 5.8), (6.6, 7.2), (5.5, 7.8), (4.4, 7.85), (3.75, 7.4)]
    wave = lambda r, z, k: [(x * (1 + 0.03 * k * math.sin(3 * j * math.tau / n)), y * (1 + 0.03 * k * math.sin(3 * j * math.tau / n)), h + 0.42 * k * math.sin(3 * j * math.tau / n + 1.0)) for j, (x, y, h) in enumerate(circ(n, r, z))]
    skin(m, [circ(n, 4.0, 5.0), wave(6.9, 3.5, 1)], [("#FFC8A0", CORAL, "skin"), ("#F08A8A", CORAL2, "skin")], pick=lambda i, j: j % 2)
    skin(m, [wave(r, z, (1, 1, 0.9, 0.4, 0, 0, 0, 0)[i]) for i, (r, z) in enumerate(cap)], [(CORAL, CORAL2, "skin", 1.1), ("#FF9A4A", CORAL, "skin"), (SPOT, SPOT2, "skin")], pick=lambda i, j: 2 if i >= 5 else 1 if i == 0 else 0)
    well(m, ngon(n, 3.75), 7.4, 3.6, ["#7A3AD0", "#4C6CE8", "#38B4EC"], ("#D8FFF0", "#2CE0B8", "#FFFFFF"), shrink=0.9)
    for k, (a, r, s) in enumerate(((56, 7.2, 1.25), (96, 7.5, 0.75), (132, 7.2, 1.35), (178, 7.4, 1.0), (218, 7.1, 1.3), (262, 7.3, 1.1), (308, 7.2, 1.3), (12, 7.4, 1.0))):
        x, y = polar(r, a)
        r -= 0.4
        x, y = polar(r, a)
        z = 5.95 + (7.7 - r) * 1.2
        m.lathe((x, y, z), [(s * 1.15, -0.25), (s * 0.95, 0.2)], SPOT, rot=tuple(math.degrees(v) for v in Vector((x / r, y / r, 0.9)).to_track_quat("Z", "Y").to_euler()), sides=7, smooth=False, tex="skin", c2=SPOT2)
    # a little round-topped door in the stem
    with moved(m, loc=(0, 5.05, 0), rot=(9, 0, 0)):
        arch = lambda k: [(-1.15 * k, 0.0), (1.15 * k, 0.0), (1.15 * k, 1.6), (0.7 * k, 1.6 + 0.85 * k), (0, 1.6 + 1.15 * k), (-0.7 * k, 1.6 + 0.85 * k), (-1.15 * k, 1.6)]
        m.plate((0, 0, 0), arch(1.25), 0.7, VIO, tex="skin", c2=VIO2)
        front(m, arch(0.95), 0.38, "#E8A24A", tex="wood", c2="#A04A3A")
        front(m, ngon(8, 0.42, 0, 1.75), 0.42, "#FFE66A", tex="glow")
        dome(m, (0.7, 0.38, 0.9), (0, 1, 0), 0.17, 0.12, "#FFE66A", sides=5, tex="glow")
    toadstool(m, 6.5, 3.2, 1.3, 2.2, VIO, VIO2, (0.5, 0.3))
    toadstool(m, -6.4, 2.8, 1.5, 1.7, MINT, MINT2, (-0.4, 0.3))
    toadstool(m, -4.4, 5.8, 1.1, 1.1, "#FFC62E", "#F0701E", (0.1, 0.3))
    # ring of spore bulbs
    m.piece("Extra", joint=(0, 0, 8.3))
    m.torus((0, 0, 8.3), 5.0, 0.36, VIO, sides=16, ring=5, tex="skin", c2=VIO2)
    for k in range(8):
        x, y = polar(5.0, 45 * k)
        big = k % 2 == 0
        m.tube([(x, y, 8.4), (x * 1.06, y * 1.06, 9.5)], [0.34, 0.24], FLESH, sides=5, curve=False, tex="skin", c2=FLESH2)
        m.lathe((x * 1.07, y * 1.07, 9.35), [(0.3, 0), (1.0, 0.75), (0.75, 1.4), (0, 1.75)] if big else [(0.25, 0), (0.68, 0.5), (0, 1.2)], "#FFE35A" if big else GLOWC, sides=6, tex="glow")


@ride
def RideShroom(m):
    """Spore parachute: a dandelion seed with a grip bar."""
    m.piece("Body")
    m.tube([(-1.35, 0, 0.22), (1.35, 0, 0.22)], [0.22, 0.22], VIO, sides=6, curve=False, tex="skin", c2=VIO2)
    for s in (-1, 1):
        bulb(m, (s * 1.45, 0, 0.32), 0.32, "#FFE35A", tex="glow")
        m.tube([(s * 1.15, 0, 0.25), (s * 0.95, 0, 1.2), (0, 0, 2.1)], [0.15, 0.15, 0.2], MINT2, sides=4, tex="skin", c2="#0E6C80")
    m.lathe((0, 0, 1.7), [(0, 0), (0.55, 0.45), (0.7, 1.1), (0.3, 2.0), (0.2, 3.6)], CORAL, sides=8, tex="skin", c2=CORAL2)
    k = 8
    for i in range(k):  # silky hairs, each ends in a wide tuft: together they make the canopy
        up = i % 2
        with moved(m, rot=(0, 0, 360 * i / k)):
            blade(m, [(0, 0.2, 6.35), (0, 1.5, 6.3 + 0.2 * up), (0, 2.6, 5.7 + 0.2 * up), (0, 3.15 - 0.1 * up, 4.8 + 0.25 * up)], [0.5, 1.6, 2.5, 1.5], [(("#FFF4FA", "#F0A8D8") if up else ("#FF9AD0", "#D84AB0")) + ("skin",), ("#C878E0", VIO, "skin")], thick=0.2, frill=0.12, top=4)
    for i in range(4):
        x, y = polar(3.1, 90 * i)
        bulb(m, (x, y, 4.75), 0.3, GLOWC, sides=5, tex="glow")
    m.lathe((0, 0, 5.4), [(0.4, 0), (0.85, 0.9), (0.6, 1.5), (0, 1.75)], "#FFC62E", sides=7, tex="skin", c2="#F0701E")


# ====================================================================== Docks
SNOW, SNOW2, ICE, ICE2 = "#FAFDFF", "#CFE4FA", "#8AE4F4", "#2B8FD4"
WOODS = ("#D8964E", "#BE7440", "#E2A862")
WOOD2, RED, RED2, YEL, YEL2 = "#6B2F1C", "#E8423A", "#9A1838", "#F7C330", "#DE7A1C"
STEEL, STEEL2 = "#93A7BE", "#4B5F8C"


@gate
def GateDocks(m):
    m.piece("Body")
    n = 16
    q = random.Random(4)
    w = [1 + q.uniform(-0.05, 0.05) for _ in range(n)]
    ring = lambda r, z, y, k: [(math.cos(rad(22.5 * i)) * r * (1 + (w[i] - 1) * k), y + math.sin(rad(22.5 * i)) * r * (1 + (w[(i + 3) % n] - 1) * k), z) for i in range(n)]
    skin(m, [ring(8.0, 0, 0, 1), ring(7.8, 1.0, 0, 1), ring(6.6, 2.4, 0.5, 1), ring(5.2, 3.6, 1.3, 0.6), circ(n, 4.5, 3.85, y=1.6), circ(n, 3.75, 3.75, y=1.6)],
         [(SNOW, SNOW2, "skin"), (ICE, ICE2, "crystal"), ("#C8ECFA", ICE, "skin")], pick=lambda i, j: (1 if (j * 5) % 7 < 3 else 0) if i == 0 else 2 if i > 3 else 0)
    well(m, ngon(n, 3.75, 0, 1.6), 3.75, 0.62, ["#3FB4F0", "#2C86E0", "#2460D0"], ("#D4FFFF", "#38D2F4", "#FFFFFF"), sink=0.5)
    # crooked hut behind the hole
    with moved(m, loc=(1.6, -5.35, 0), rot=(0, 5, 0)):
        for i in range(6):  # wall boards, uneven
            x = -3.3 + 1.32 * i
            m.box((x, 0, 3.6), (1.26, 4.2, 7.2 + (0.0, 0.0, 1.2, 1.2, 0, 0)[i]), WOODS[i % 3], bevel=0, tex="wood", c2=WOOD2)
        with facing(m, 2.1, 0.1, 5.6):
            m.lathe((0, 0, 0), [(1.35, -0.2), (1.35, 0.3), (0.95, 0.34)], RED, sides=8, smooth=False, tex="skin", c2=RED2)
            m.lathe((0, 0, 0), [(0.95, 0), (0.95, 0.38)], "#FFE67A", sides=8, smooth=False, tex="glow")
        m.box((0.1, 2.5, 5.6), (1.8, 0.16, 0.2), RED, bevel=0, tex="skin", c2=RED2)
        m.box((0.1, 2.5, 5.6), (0.2, 0.16, 1.8), RED, bevel=0, tex="skin", c2=RED2)
        for s, tilt in ((-1, -41), (1, 47)):  # roof: planks under a thick snow quilt
            with moved(m, loc=(0.1, 0.1, 10.1), rot=(0, s * 0 + (tilt if s < 0 else tilt), 0)):
                m.box((s * 2.9, 0, -0.1), (5.9, 5.4, 0.45), RED, bevel=0, tex="wood", c2=RED2)
                m.box((s * 2.55, 0, 0.42), (5.2, 5.0, 0.75), SNOW, bevel=0.25, tex="skin", c2=SNOW2)
        # bent stove pipe
        m.tube([(2.0, -0.6, 8.0), (2.0, -0.6, 10.9), (2.7, -0.6, 11.9), (2.9, -0.6, 12.9)], [0.45] * 4, STEEL, sides=6, tex="metal", c2=STEEL2)
        m.lathe((2.9, -0.6, 12.8), [(0.9, 0), (0.9, 0.2), (0.15, 0.75)], YEL, sides=6, smooth=False, tex="metal", c2=YEL2)
    # fishing rod with a float, a bucket with a fish
    m.tube([(5.7, 4.2, 1.6), (6.0, 4.0, 5.2), (5.6, 3.7, 8.6), (4.8, 3.3, 9.9)], [0.3, 0.24, 0.18, 0.13], WOODS[2], sides=5, tex="wood", c2=WOOD2)
    m.tube([(4.8, 3.3, 9.85), (4.7, 3.3, 7.4)], [0.07, 0.07], SNOW, sides=3, curve=False, tex="skin")
    bulb(m, (4.7, 3.3, 7.0), 0.62, RED, sides=8, tex="skin", c2=RED2)
    m.lathe((4.7, 3.3, 7.35), [(0.52, 0), (0.3, 0.3), (0, 0.4)], SNOW, sides=8, tex="skin")
    # round ice plug
    m.piece("Extra", joint=(-4.45, 1.6, 4.05))
    skin(m, [circ(n, 3.5, 4.0, y=1.6), circ(n, 4.25, 4.0, y=1.6), circ(n, 4.3, 4.6, y=1.6), circ(n, 3.9, 5.0, y=1.6)], [(ICE, ICE2, "crystal"), ("#B8F0FF", ICE, "skin"), (SNOW, SNOW2, "skin")], pick=lambda i, j: 0 if i < 2 else 2, cap0=1, cap1=1)
    fish = [(1.9, 0), (0.9, 0.8), (-0.4, 0.75), (-1.1, 0.2), (-1.9, 0.85), (-1.9, -0.85), (-1.1, -0.2), (-0.4, -0.75), (0.9, -0.8)]
    decal(m, turned(fish, 90, 2.2, 1.6, 0.8), 5.04, ICE2, tex="skin", c2="#1C5CB0")
    decal(m, turned(fish, 90, -2.2, 1.6, 0.8), 5.04, ICE2, tex="skin", c2="#1C5CB0")
    m.tube([(-0.0, 0.2, 4.9), (0.0, 0.3, 5.9), (0, 1.6, 6.3), (0, 2.9, 5.9), (0, 3.0, 4.9)], [0.26] * 5, YEL, sides=5, tex="metal", c2=YEL2)
    m.box((-4.35, 1.6, 4.55), (0.9, 2.2, 0.9), STEEL, bevel=0.12, tex="metal", c2=STEEL2)


@ride
def RideDocks(m):
    """Ice floe with a flag."""
    m.piece("Body")
    p = [(-1.4, -3.6), (1.2, -3.8), (2.7, -2.2), (2.9, 0.4), (2.2, 2.6), (0.4, 3.9), (-1.6, 3.1), (-2.8, 1.0), (-2.6, -1.9)]
    skin(m, [at_z(inset(p, 1.1), 0), at_z(inset(p, 0.2), 0.45), at_z(p, 0.95), at_z(inset(p, 0.3), 1.3)], [(ICE, ICE2, "crystal"), (SNOW, SNOW2, "skin"), ("#C8ECFA", ICE, "skin")], pick=lambda i, j: 0 if i < 2 else 1, cap0=0, cap1=1)
    decal(m, inset(p, 0.75), 1.32, "#D4F2FF", tex="crystal", c2="#8AD8F4")
    for a in ([(-1.9, 0.9), (-0.7, 1.5), (-0.4, 2.3)], [(1.8, -1.0), (0.8, -1.7), (0.7, -2.6)]):
        seam(m, [(x, y, 0) for x, y in a], 1.35, ICE2, w=0.2, tex="skin")
    m.tube([(-1.5, -2.7, 1.1), (-1.5, -2.7, 5.6)], [0.2, 0.15], WOODS[1], sides=6, curve=False, tex="wood", c2=WOOD2)
    bulb(m, (-1.5, -2.7, 5.7), 0.3, YEL, tex="metal", c2=YEL2)
    with moved(m, loc=(-1.5, -2.75, 0), rot=(0, 0, -30)):  # pennant streams backwards
        m.plate((0, 0, 0), [(0.1, 5.4), (0.1, 3.6), (1.3, 3.75), (2.6, 4.35), (1.3, 5.2)], 0.2, RED, tex="cloth", c2=RED2)
        for s in (-1, 1):
            patch(m, [(0.3, s * 0.13, 4.75), (0.3, s * 0.13, 4.25), (1.7, s * 0.13, 4.4), (1.7, s * 0.13, 4.6)], SNOW, up=(0, s, 0), tex="skin")
    for x, y, r, h, t in ((1.7, -2.3, 0.75, 1.9, 14), (0.75, -2.9, 0.5, 1.2, -8), (0.2, 3.0, 0.6, 1.0, 0)):
        m.crystal((x, y, 1.0), r, h, ICE, rot=(8, t, 20), sides=5, c2=ICE2)
    for s in (-1, 1):  # snow lumps
        m.lathe((s * 2.0, 0.9 * s, 1.15), [(0.65, 0), (0.5, 0.3), (0, 0.45)], SNOW, sides=6, tex="skin", c2=SNOW2)


# ====================================================================== Candy
CPINK, CPINK2, CHERRY, CHERRY2 = "#FF5CA8", "#C8249C", "#F8304C", "#A80E5C"
LEMON, LEMON2, ICING, ICING2 = "#FFD63A", "#FF8F2A", "#FFF4E8", "#FFC0DA"
CMINT, CMINT2 = "#35D6BC", "#128FBE"
GUMS = (("#FF4C9E", "#C21C9A"), ("#FFD63A", "#FF8F2A"), ("#42D860", "#128F70"), ("#FF7A2E", "#D83A2A"), ("#7A5CFF", "#4A2CC8"), ("#FFFFFF", "#D8D0F0"))


@gate
def GateCandy(m):
    m.piece("Body")
    n = 16
    skin(m, [circ(n, r, z) for r, z in ((5.3, 0), (5.3, 0.55), (4.6, 0.95), (4.1, 2.0), (4.5, 2.7), (4.8, 2.95))], [(CHERRY, CHERRY2, "skin"), (LEMON, LEMON2, "metal"), (CHERRY, "#C81E70", "skin")], pick=lambda i, j: 1 if i in (0, 4) else 0)
    globe = [(4.6, 2.9), (5.6, 3.9), (6.0, 5.1), (5.6, 6.4), (4.6, 7.3)]
    skin(m, [circ(n, r, z) for r, z in globe], ("#A8ECFF", "#62BCF4", "skin", 1.0))
    skin(m, [circ(n, r, z) for r, z in ((4.6, 7.2), (4.95, 7.45), (4.75, 7.9), (3.95, 7.95), (3.75, 7.6))], (LEMON, LEMON2, "metal"))
    well(m, ngon(n, 3.75), 7.6, 3.8, ["#C83AC8", "#F05AB8", "#FF8AC8"], ("#FFFFFF", "#38E0D0", "#FFF27A"))
    q = random.Random(7)
    k = 0
    for z, r, cnt, off in ((3.75, 5.45, 8, 0), (4.95, 5.95, 10, 18), (6.15, 5.7, 10, 0)):  # gumballs pressed against the glass
        for i in range(cnt):
            a = off + 360 * i / cnt + q.uniform(-6, 6)
            if abs((a % 360) - 45) < 14 and z > 4:  # room for the shine on the glass
                continue
            x, y = polar(r - 0.12, a)
            c = GUMS[k % 6]
            k += 1 if i % 3 else 2
            e = tuple(math.degrees(v) for v in Vector((x, y, (z - 5) * 2.2)).to_track_quat("Z", "Y").to_euler())
            m.lathe((x, y, z), [(0.95, -0.12), (0.66, 0.48), (0, 0.66)], c[0], e, 6, smooth=True, tex="skin", c2=c[1])
    # coin plate, crank and chute with a gumball
    with facing(m, 3.9, 0, 1.55):
        m.lathe((0, 0, 0), [(1.25, -0.6), (1.25, 0.65), (1.0, 0.85)], "#DCE6F4", sides=8, smooth=False, tex="metal", c2="#8A9CC8")
        m.box((0, 0, 1.0), (1.7, 0.42, 0.4), LEMON, rot=(0, 0, 35), bevel=0, tex="metal", c2=LEMON2)
    m.box((0, 5.2, 0.45), (2.6, 1.9, 0.9), LEMON, bevel=0.2, tex="metal", c2=LEMON2)
    bulb(m, (0, 5.7, 1.3), 0.72, "#42D860", sides=7, tex="skin", c2="#128F70")
    for a, r, s, g in ((130, 6.6, 0.9, 0), (40, 6.9, 1.0, 1)):
        x, y = polar(r, a)
        bulb(m, (x, y, s * 0.95), s, GUMS[g][0], sides=7, tex="skin", c2=GUMS[g][1])
    m.piece("Extra", joint=(0, -5.1, 8.05))
    skin(m, [circ(n, r, z) for r, z in ((4.2, 8.0), (5.15, 8.0), (5.35, 8.55), (4.5, 9.6), (2.4, 10.45), (0.9, 10.6))], [(CHERRY, CHERRY2, "skin"), (ICING, ICING2, "skin"), (CPINK, CPINK2, "skin"), ("#FF8AC0", CPINK, "glow")], pick=lambda i, j: 3 if i == 0 else 2 if i == 1 else j // 2 % 2, cap0=3, cap1=0)
    m.lathe((0, 0, 10.4), [(0.6, 0), (0.55, 0.5), (1.1, 1.0), (1.1, 1.6), (0.6, 2.1), (0, 2.2)], LEMON, sides=8, tex="metal", c2=LEMON2)


@ride
def RideCandy(m):
    """Half a hollow gumball, cracked open."""
    m.piece("Body")
    n = 14
    q = random.Random(3)
    cr = [q.uniform(0.0, 0.18) + (0.45 if i % 2 else 0) for i in range(n)]
    rag = lambda r, z: [(x, y, z + c) for (x, y, _), c in zip(circ(n, r, z), cr)]
    skin(m, [circ(n, 1.5, 0), circ(n, 2.5, 0.55), circ(n, 3.05, 1.5), rag(3.1, 2.3), rag(2.65, 2.3), circ(n, 2.5, 1.5), circ(n, 2.1, 1.1)],
         [(CPINK, CPINK2, "skin", 1.1), (ICING, ICING2, "skin"), ("#FFC0DC", CPINK, "skin")], pick=lambda i, j: 0 if i < 3 else 1 if i == 3 else 2, cap0=0, cap1=2)
    m.lathe((0, 0, 0.9), [(1.75, 0), (1.75, 0.45), (1.5, 0.6)], LEMON, sides=12, smooth=False, tex="cloth", c2=LEMON2)
    for s in (-1, 1):  # candy cane handles
        pts = [(s * 1.5, 1.7, 1.2), (s * 1.55, 1.9, 2.5), (s * 1.55, 1.8, 3.3), (s * 1.5, 1.2, 3.6), (s * 1.5, 0.75, 3.3)]
        for i in range(4):
            m.tube(pts[i : i + 2], [0.22, 0.22], (CHERRY, ICING)[i % 2], sides=6, curve=False, tex="skin", c2=(CHERRY2, ICING2)[i % 2])
    for x, y, r, g in ((0, 2.15, 0.5, 2), (0.75, 1.95, 0.4, 1), (-0.8, 1.95, 0.42, 4), (0.4, -2.1, 0.42, 3), (-0.5, -2.05, 0.5, 0)):
        bulb(m, (x, y, 1.1 + r), r, GUMS[g][0], tex="skin", c2=GUMS[g][1])
    for a in (75, 120, 200, 260, 330, 20):  # sugar dots outside
        x, y = polar(2.86, a)
        dome(m, (x, y, 1.15), (x, y, -1.6), 0.36, 0.1, ICING, sides=6, tex="skin", c2=ICING2)


# ====================================================================== Neon
WALLN, WALLN2, TOPN, TOPN2, DARKN, DARKN2 = "#6A58C8", "#7A2FA8", "#9A8AE8", "#7440CC", "#3A2C78", "#54228A"
CYAN, NPINK, NYEL = "#25E4FF", "#FF35B0", "#FFCF33"


@gate
def GateNeon(m):
    m.piece("Body")
    cx = 3.3
    base = octo(16.8, 1.0, 9.4, 0, 0.0)
    chunk(m, base, 0, 0.5, TOPN, ch=0.14, tex="stone", c2=TOPN2, ts=1.2)
    chunk(m, rect(8.0, 1.9, cx, 3.5), 0.4, 0.9, DARKN, ch=0.1, tex="metal", c2=DARKN2)
    decal(m, rect(7.4, 0.5, cx, 4.0), 0.93, NYEL, tex="glow")
    # tunnel: arch-like housing with light tubes running over it
    hood = flat([(-4.9, 0.45), (4.9, 0.45), (4.9, 7.4), (4.0, 9.3), (2.2, 10.4), (-2.2, 10.4), (-4.0, 9.3), (-4.9, 7.4)])
    hole = flat([(-3.75, 1.0), (3.75, 1.0), (3.75, 6.6), (3.3, 7.8), (2.2, 8.4), (-2.2, 8.4), (-3.3, 7.8), (-3.75, 6.6)])
    with facing(m, 0, cx, 0):
        skin(m, [at_z(inset(hood, 0.6), -4.4), at_z(hood, -3.9), at_z(hood, 1.95), at_z(inset(hood, 0.34), 1.95), at_z(inset(hood, 0.34), 1.95), at_z(hole, 1.95)], [(WALLN, WALLN2, "metal"), (NPINK, None, "glow"), (DARKN, DARKN2, "metal")], pick=lambda i, j: 0 if i < 2 else 1 if i == 2 else 2, cap0=0)
        well(m, hole, 1.95, -3.6, ["#3A3AE0", "#2A7CF0", "#22B4F8", "#3A2CB8"], ("#FFF27A", NPINK, "#FFFFFF"), r=3.3, shrink=0.95)
        for i, y in enumerate((-3.1, -1.2, 0.7)):
            c = (CYAN, NPINK, NYEL)[i]
            hoop(m, [(inset(hood, 0.1), y), (inset(hood, -0.26), y + 0.05), (inset(hood, -0.26), y + 0.5), (inset(hood, 0.1), y + 0.55)], c, tex="glow")
        rim(m, inset(hole, -0.42), inset(hole, -0.08), 1.9, 2.0, CYAN, ch=0.03, tex="glow")
    # wall the door slides along
    chunk(m, rect(7.2, 5.0, -4.8, -1.0), 0.4, 9.3, WALLN, ch=0.3, drop=0.35, tex="brick", c2=WALLN2)
    for i, (z, c) in enumerate(((7.3, NPINK), (4.9, NYEL), (2.5, CYAN))):  # arrows that point to the way in
        pts = lambda o: [(-1.1 + o, -0.75), (-0.2 + o, -0.75), (0.75 + o, 0), (-0.2 + o, 0.75), (-1.1 + o, 0.75), (-0.25 + o, 0)]
        for o in (-1.9, 0.0, 1.9):
            q = pts(o)
            front(m, [q[0], q[1], q[2], q[5]], 1.54, c, x=-4.7, z=z, tex="glow")
            front(m, [q[2], q[3], q[4], q[5]], 1.54, c, x=-4.7, z=z, tex="glow")
    m.box((-0.2, 2.0, 8.95), (16.2, 1.5, 0.55), DARKN, bevel=0, tex="metal", c2=DARKN2)  # rail
    front(m, rect(15.6, 0.22), 2.78, CYAN, x=-0.2, z=8.95, tex="glow")
    # tall sign: a round disc with a train
    m.box((-6.2, -1.6, 11.0), (0.7, 0.7, 4.2), DARKN, bevel=0, tex="metal", c2=DARKN2)
    with moved(m, loc=(-5.2, -1.2, 13.0), rot=(12, 0, 0)):
        with facing(m):
            m.lathe((0, 0, 0), [(2.7, -0.4), (2.9, 0), (2.7, 0.4)], NPINK, sides=16, smooth=False, tex="glow")
            m.lathe((0, 0, 0), [(2.25, 0.1), (2.25, 0.48)], DARKN, sides=16, smooth=False, tex="metal", c2=DARKN2)
        front(m, [(-1.2, -1.0), (1.2, -1.0), (1.45, 0.4), (0.8, 1.45), (-0.8, 1.45), (-1.45, 0.4)], 0.54, CYAN, tex="glow")
        front(m, [(-0.95, 0.15), (0.95, 0.15), (0.6, 1.05), (-0.6, 1.05)], 0.58, DARKN, tex="skin", c2=DARKN2)
        for s in (-1, 1):
            front(m, ngon(6, 0.26), 0.58, NYEL, x=s * 0.75, z=-0.5, tex="glow")
    # roof lamp box on the wall
    chunk(m, rect(4.6, 2.2, -3.4, -1.4), 9.2, 10.1, NYEL, ch=0.25, tex="glow")
    m.piece("Extra", joint=(cx, 2.4, 4.6))
    door = [(-3.85, 0.98), (3.85, 0.98), (3.85, 8.55), (-3.85, 8.55)]
    with facing(m, 0, cx, 0):
        d = flat(door)
        skin(m, [at_z(d, 2.1), at_z(d, 2.45), at_z(inset(d, 0.2), 2.62)], [("#C4BEF4", "#7A6CD8", "metal"), (CYAN, None, "glow")], pick=lambda i, j: 0, cap0=0, cap1=0)
    for s in (-1, 1):
        X = cx + s * 1.88
        front(m, octo(2.9, 0.5, 3.0), 2.66, DARKN, x=X, z=6.1, tex="skin", c2=DARKN2)
        front(m, octo(2.4, 0.4, 2.5), 2.7, "#7FF2FF", x=X, z=6.1, tex="glow")
        front(m, [(-0.75, -0.9), (-0.2, -0.9), (0.6, 0.9), (0.05, 0.9)], 2.74, "#FFFFFF", x=X, z=6.1, tex="glow")
        for k, c in enumerate((NPINK, NYEL)):
            for t in (-1, 1):
                z = 3.6 - 1.15 * k
                front(m, [(0, -0.55), (0, 0.0), (t * 1.4, 0.6), (t * 1.4, 0.05)], 2.68, c, x=X, z=z, tex="glow")
    m.box((cx, 2.6, 4.75), (0.24, 0.24, 7.4), DARKN, bevel=0, tex="skin", c2=DARKN2)


@ride
def RideNeon(m):
    """Hoverboard."""
    m.piece("Body")
    rows = [(-3.9, 1.0, 2.15), (-3.2, 1.65, 1.5), (-2.3, 2.0, 1.2), (0, 2.05, 1.2), (2.2, 2.0, 1.2), (3.1, 1.65, 1.5), (3.9, 0.85, 2.35)]
    rings = [[(-w * 0.86, y, z), (w * 0.86, y, z), (w, y, z - 0.18), (w * 0.94, y, z - 0.42), (w * 0.6, y, z - 0.6), (-w * 0.6, y, z - 0.6), (-w * 0.94, y, z - 0.42), (-w, y, z - 0.18)] for y, w, z in rows]
    skin(m, rings, [("#6A54E0", "#9A34D8", "metal"), (NPINK, None, "glow"), (DARKN, DARKN2, "metal"), (NYEL, "#F58A1E", "skin")], pick=lambda i, j: (3 if i in (0, 5) else 0) if j == 0 else 2 if j in (3, 4, 5) else 1, cap0=1, cap1=1)
    for y, d in ((-1.35, 1), (0.05, 1), (1.45, 1)):  # grip arrows
        for s in (-1, 1):
            decal(m, [(0, y + 0.5), (s * 1.3, y - 0.35), (s * 1.3, y - 0.85), (0, y)], 1.23, CYAN, tex="glow")
    for y in (-2.0, 2.0):  # thrusters
        m.lathe((0, y, 0.12), [(0.95, 0), (1.25, 0.25), (1.05, 0.75)], "#B8B0F0", sides=10, smooth=False, tex="metal", c2="#6A5FC0")
        m.lathe((0, y, 0.0), [(0.4, 0), (0.75, 0.3)], CYAN, sides=10, smooth=False, tex="glow")
    for s in (-1, 1):  # side fins at the tail
        m.box((s * 2.15, -1.9, 1.15), (0.9, 1.9, 0.3), "#B8B0F0", rot=(0, -s * 14, s * 12), bevel=0, taper=(0.7, 0.6), tex="metal", c2="#6A5FC0")
        m.box((s * 1.98, 1.6, 0.95), (0.5, 1.2, 0.5), NYEL, bevel=0.1, tex="metal", c2="#F0801C")


# ====================================================================== Honey
WAX, WAX2, HONEY, HONEY2 = "#FFF0C6", "#F2BC5C", "#FFA414", "#D2560C"
HGOLD, HGOLD2, STRAW, STRAW2 = "#FFD034", "#F08A1C", "#F6CE72", "#C07A2C"
LILAC, LILAC2, HWOOD, HWOOD2 = "#9C86FF", "#5A3ED0", "#E6A862", "#9C5630"


def hexa(r, sub=1):
    """Flat-topped hexagon, sub points per edge."""
    p = ngon(6, r)
    return [tuple(Vector(a).lerp(Vector(b), k / sub)) for a, b in zip(p, p[1:] + p[:1]) for k in range(sub)]


def bee(m, loc, rot, k=1.0):
    with moved(m, loc=loc, rot=rot, scale=k):
        skin(m, [[(x * 1.0, y, z) for x, z in ngon(7, r)] for y, r in ((-1.1, 0.15), (-0.75, 0.6), (-0.2, 0.8), (0.35, 0.78), (0.95, 0.5), (1.15, 0.2))], [(HGOLD, HGOLD2, "skin"), ("#5A3048", "#3A1E40", "skin")], pick=lambda i, j: i % 2, cap0=1, cap1=0)
        for s in (-1, 1):
            blade(m, [(s * 0.2, -0.1, 0.65), (s * 1.0, -0.5, 1.15), (s * 1.75, -0.9, 1.3)], [0.4, 1.0, 0.5], [("#E8FAFF", "#A8DCFF", "skin"), ("#C8ECFF", "#A8DCFF", "skin")], thick=0.14, top=3)
            bulb(m, (s * 0.44, 0.78, 0.34), 0.21, "#4A2A48", sides=4, tex="skin")


@gate
def GateHoney(m):
    m.piece("Body")
    n = 14
    cut = [(x, z + 4.9) for x, z in hexa(4.3)]
    for i, (r, z, h) in enumerate(((6.75, 0.5, 1.75), (7.2, 2.1, 1.75), (7.2, 3.7, 1.75), (6.95, 5.3, 1.75), (6.4, 6.9, 1.7), (5.5, 8.45, 1.65))):
        m.lathe((0, -0.6, z), [(r - 0.6, 0), (r, 0.35), (r, h - 0.35), (r - 0.6, h)], (STRAW, "#FFB62E")[i % 2], sides=11, smooth=False, tex="skin", c2=(STRAW2, "#D8701C")[i % 2], ts=1.3)
        if 0 < i < 6 or i == 0:
            carve(m, cut, 1.9, 12)
    # the cut faces of the straw lie behind the glowing tunnel
    hexr = lambda x, z: max(abs(z - 4.9), abs(x) * 0.866 + abs(z - 4.9) * 0.5) / 0.866
    HIDE.append(lambda v: v.y < 6.65 and 4.2 < hexr(v.x, v.z) < 4.36 or v.y < 2.0 and hexr(v.x, v.z) < 4.36 and v.y > 1.8)
    # honey poured over the top, long drips down the sides
    skin(m, [circ(n, 5.7, 8.7, y=-0.6), circ(n, 6.25, 8.75, y=-0.6), circ(n, 6.2, 9.3, y=-0.6), circ(n, 5.2, 10.7, y=-0.6), circ(n, 3.6, 11.9, y=-0.6), circ(n, 1.6, 12.7, y=-0.6)], (HONEY, HONEY2, "goo"), cap1=0)
    for a, l in ((10, 1.05), (36, 0.5), (146, 0.55), (172, 1.0), (245, 0.9), (310, 0.8)):
        with moved(m, loc=(0, -0.6, 0), rot=(0, 0, a - 90)):
            z = lambda t: 9.2 - 4.2 * l * t
            R = lambda h: 6.25 + min(0.95, max(0, 9.0 - h) * 0.27)
            blade(m, [(0, R(z(t)) + e, z(t)) for t, e in ((0, 0), (0.4, 0), (0.85, 0.1), (1.0, 0.0))], [2.4, 1.25, 1.35, 0.7], [("#FFB42A", HONEY2, "goo"), (HONEY, HONEY2, "goo")], thick=0.42, top=3, side=(-1, 0, 0))
    m.lathe((0, -0.6, 12.7), [(0.9, 0), (1.3, 0.6), (0.9, 1.3), (0, 1.6)], HGOLD, sides=6, tex="metal", c2=HGOLD2)
    # wax frame and glowing tunnel
    with facing(m, 0, 0, 4.9):
        hx = hexa(4.02, 2)
        skin(m, [at_z(hexa(4.95, 2), 4.2), at_z(hexa(4.95, 2), 6.7), at_z(hexa(4.65, 2), 7.1), at_z(hx, 7.1)], [(WAX, WAX2, "skin"), (HGOLD, HGOLD2, "skin")], pick=lambda i, j: 1 if i == 0 else 0)
        well(m, hx, 7.1, 2.4, ["#FF9A14", "#FFB82A", "#FF8A10", "#E85A10"], ("#FFF6B0", "#FFB020", "#FFFFFF"), r=3.3, shrink=0.96)
    chunk(m, octo(15.0, 2.6, 14.8, 0, 0.1), 0, 0.6, HWOOD, ch=0.2, tex="wood", c2=HWOOD2)
    for x, y, c, c2, s in ((-6.6, 5.6, LILAC, LILAC2, 1.0), (6.5, 5.9, "#FF7DB8", "#D83A9C", 1.0) ):  # flowers
        m.tube([(x, y, 0.3), (x, y, 1.9 * s)], [0.16, 0.14], "#4CB050", sides=4, curve=False, tex="skin")
        with moved(m, loc=(x, y, 1.9 * s), rot=(-28, 0, 0), scale=s):
            m.lathe((0, 0, 0), [(0.2, -0.15), (1.25, 0.12), (0.3, 0.25)], c, sides=8, smooth=False, tex="skin", c2=c2)
            dome(m, (0, 0, 0.2), (0, 0, 1), 0.45, 0.28, HGOLD, sides=6, tex="skin", c2=HGOLD2)
    bee(m, (3.4, 4.6, 10.0), (38, 0, -150), 1.05)
    m.piece("Extra", joint=(0, 7.2, 8.95))
    with facing(m, 0, 0, 4.9):
        hx = hexa(4.68)
        skin(m, [at_z(hexa(4.3), 7.2), at_z(hx, 7.2), at_z(hx, 7.65), at_z(hexa(4.2), 7.9)], [(WAX, WAX2, "skin"), (HGOLD, HGOLD2, "skin")], pick=lambda i, j: 1 if i < 2 else 0, cap0=1, cap1=0)
        for k in range(7):  # honey cells
            x, y = (0, 0) if k == 0 else polar(2.5, 30 + 60 * k)
            c = ((HONEY, HONEY2), (HGOLD, HGOLD2), (HONEY, HONEY2))[k % 3]
            m.lathe((x, y, 7.8), [(1.28, 0), (1.05, 0.38)], c[0], sides=6, smooth=False, tex="goo", c2=c[1])
    m.box((0, 7.5, 8.95), (3.4, 0.6, 0.5), HWOOD, bevel=0.12, tex="wood", c2=HWOOD2)


@ride
def RideHoney(m):
    """Honey dipper with bee wings and a saddle."""
    m.piece("Body")
    with moved(m, loc=(0, 0, 1.9), rot=(-90, 0, 0)):
        for i, (y, r) in enumerate(((-2.1, 1.3), (-1.1, 1.75), (-0.05, 1.9), (1.0, 1.75), (2.0, 1.3))):
            m.lathe((0, 0, y), [(r - 0.35, -0.42), (r, -0.2), (r, 0.2), (r - 0.35, 0.42)], HWOOD, sides=10, smooth=False, tex="wood", c2=HWOOD2)
        m.lathe((0, 0, 0), [(1.05, -2.6), (1.25, 0), (1.05, 2.5), (0.5, 3.0)], HONEY, sides=8, smooth=False, tex="goo", c2=HONEY2)
        m.lathe((0, 0, 0), [(0.42, -5.0), (0.36, -2.4)], HWOOD, sides=7, smooth=False, tex="wood", c2=HWOOD2)
        m.lathe((0, 0, -5.0), [(0.4, -0.5), (0.75, -0.2), (0.75, 0.25), (0.4, 0.5)], HGOLD, sides=8, smooth=False, tex="metal", c2=HGOLD2)
    skin(m, [rect3(2.5, 2.3, 3.4), rect3(3.0, 2.7, 3.7), rect3(2.7, 2.4, 4.0)], (LILAC, LILAC2, "cloth"), cap0=0, cap1=0)
    m.box((0, -1.25, 4.15), (2.3, 0.45, 0.9), LILAC, rot=(12, 0, 0), bevel=0.15, tex="cloth", c2=LILAC2)
    for s in (-1, 1):
        blade(m, [(s * 1.5, -0.2, 2.6), (s * 2.3, -0.7, 3.1), (s * 3.0, -1.4, 3.2), (s * 3.3, -2.0, 3.0)], [0.7, 1.9, 1.9, 0.8], [("#F0FCFF", "#A8DCFF", "skin"), ("#C8ECFF", "#8AC4F4", "skin"), ("#BCE8FF", "#8AC4F4", "skin")], thick=0.18, top=4)
    m.tube([(-1.1, 1.75, 3.9), (0, 1.9, 4.3), (1.1, 1.75, 3.9)], [0.17] * 3, HGOLD, sides=5, tex="metal", c2=HGOLD2)
    m.tube([(0, 1.6, 3.0), (0, 1.88, 4.25)], [0.2, 0.2], HGOLD, sides=5, curve=False, tex="metal", c2=HGOLD2)


def rect3(w, d, z, cut=0.35):
    return at_z(octo(w, cut, d), z)


# ====================================================================== Hollow
SLATE, SLATE2, BONEC, BONEC2 = "#7E76B8", "#43379A", "#FFEFCF", "#DDA468"
MOSS, MOSS2, PUMP, PUMP2 = "#9CC53A", "#23906C", "#FF8B22", "#D2382A"
GRIN = [(-2.3, 1.1), (2.3, 1.1), (3.7, 3.0), (4.95, 7.1), (3.4, 8.15), (-3.4, 8.15), (-4.95, 7.1), (-3.7, 3.0)]


def pumpkin(m, k=1.0):
    n = 20
    lv = [(4.4, 0), (6.7, 1.1), (7.7, 3.6), (7.9, 6.4), (7.2, 9.0), (5.4, 11.1), (2.6, 12.1), (1.0, 11.6)]
    skin(m, [[(x, y * 0.88 - 0.2, z) for x, y, z in circ(n, r * k, zz, turn=9, lobe=0.075)] for r, zz in lv], (PUMP, PUMP2, "skin", 0.9), cap0=0, cap1=0)


@gate
def GateHollow(m):
    m.piece("Body")
    pumpkin(m)
    carve(m, GRIN, 1.0, 12)
    with facing(m):
        well(m, inset(flat(GRIN), 0.03), 4.0, 1.4, ["#FFB03A", "#FF7A2A", "#B838B0"], ("#FFF6A0", "#8A4CF0", "#FFFFFF"), r=3.2, shrink=0.98)
    for x, w, h in ((-2.0, 1.25, 1.5), (0.9, 1.3, 1.7)):  # upper teeth
        m.box((x, 5.55, 8.2 - h / 2), (w, 0.7, h), BONEC, bevel=0.1, taper=(1.15, 1), tex="bone", c2=BONEC2)
    for s in (-1, 1):  # window eyes
        with moved(m, loc=(s * 2.75, 4.95, 10.0), rot=(43, 0, -s * 20)):
            tri = [(-1.6 * s, -1.0), (1.3 * s, -1.15), (0.5 * s, 1.35)]
            m.plate((0, 0, 0), tri, 1.0, SLATE2, tex="skin", c2="#2A1E68")
            c = Vector((0.07 * s, -0.27))
            front(m, [tuple(c + (Vector(p) - c) * 0.72) for p in tri], 0.55, "#FFE45A", tex="glow")
            m.box((0.05 * s, 0.56, -0.3), (0.2, 0.14, 1.9), SLATE2, bevel=0, tex="skin")
            m.box((0.05 * s, 0.56, -0.45), (1.9, 0.14, 0.2), SLATE2, bevel=0, tex="skin")
    # crooked stem and brick chimney
    twist(m, [(0, -0.2, 11.4, 1.7), (0.2, -0.4, 12.6, 1.0), (0.9, -0.8, 13.8, 0.8), (2.1, -1.0, 14.5, 0.85)], 5, MOSS, lobe=0.14, spin=18, tex="skin", c2=MOSS2)
    with moved(m, loc=(-3.7, -2.6, 9.6), rot=(-4, -9, 12)):
        loft(m, [(rect(1.9, 1.9), 0), (rect(1.6, 1.6), 4.2)], SLATE, tex="brick", c2=SLATE2, ts=1.4)
        chunk(m, rect(2.3, 2.3), 4.0, 4.7, "#C6BCE8", ch=0.15, tex="stone", c2="#8A78D2")
    # vines, leaves, a small pumpkin
    for a, b in ((22, 0.9), (158, 1.0), (200, 0.9), (335, 0.9)):
        with moved(m, rot=(0, 0, a - 90), scale=b):
            blade(m, [(0, 6.6, 0.5), (0, 7.4, 1.3), (0, 8.4, 1.1), (0, 9.2, 0.2)] if abs(math.sin(rad(a))) < 0.4 and False else [(0, 5.6, 0.5), (0, 6.8, 1.4), (0, 8.0, 1.1), (0, 8.8, 0.2)], [0.8, 3.0, 2.6, 0.5], [(MOSS, MOSS2, "leaf"), (MOSS2, "#12604E", "skin")], thick=0.3, dome=0.3, top=4, frill=0.15)
    m.lathe((-6.6, 5.2, 0), [(0.7, 0), (1.5, 0.5), (1.6, 1.2), (0.9, 1.95), (0.3, 1.8)], "#FFB03A", sides=9, smooth=False, tex="skin", c2="#E0602A")
    m.tube([(-6.6, 5.2, 1.7), (-6.4, 5.2, 2.6)], [0.3, 0.2], MOSS, sides=5, curve=False, tex="skin", c2=MOSS2)
    # lower jaw: cut from the same pumpkin, falls open as a ramp
    m.piece("Extra", joint=(0, 5.6, 1.15))
    pumpkin(m, 1.012)
    lo = [(-2.2, 1.22), (2.2, 1.22), (3.55, 3.05), (4.25, 5.35), (3.2, 5.0), (2.2, 3.9), (-2.2, 3.9), (-3.2, 5.0), (-4.25, 5.35), (-3.55, 3.05)]
    carve(m, lo, 5.15, 12, op="INTERSECT")
    for x, w, h in ((-0.75, 1.35, 1.35), (1.45, 1.2, 1.1)):
        m.box((x, 5.75, 3.65 + h / 2), (w, 0.75, h), BONEC, bevel=0.1, taper=(0.86, 1), tex="bone", c2=BONEC2)
    patch(m, [(x, 5.12, z) for x, z in [(-1.7, 1.5), (1.7, 1.5), (2.5, 3.0), (1.6, 3.6), (-1.6, 3.6), (-2.5, 3.0)]], "#FF6A9A", up=(0, -1, 0), tex="glow")


@ride
def RideHollow(m):
    """Small wooden coffin boat with a lantern."""
    m.piece("Body")
    wood, wood2 = "#D88A54", "#8A3264"
    p = [(-1.0, -3.9), (1.0, -3.9), (1.75, -1.6), (2.2, 0.9), (1.2, 3.8), (-1.2, 3.8), (-2.2, 0.9), (-1.75, -1.6)]
    skin(m, [at_z(inset(p, 0.55), 0), at_z(p, 1.45), at_z(inset(p, -0.16), 1.5), at_z(inset(p, -0.16), 1.85), at_z(inset(p, 0.28), 1.85), at_z(inset(p, 0.4), 0.65)], [(wood, wood2, "wood"), (SLATE, SLATE2, "metal"), ("#B8685A", wood2, "wood")], pick=lambda i, j: 0 if i == 0 else 1 if i < 4 else 2, cap0=0, cap1=2)
    chunk(m, rect(3.1, 2.4), 0.7, 1.3, "#A86CE8", ch=0.12, drop=0.16, tex="cloth", c2="#5A2CA8")
    m.box((0, -1.55, 1.7), (2.9, 0.4, 1.7), wood, rot=(8, 0, 0), bevel=0.1, tex="wood", c2=wood2)
    for y in (-3.0, 2.6):  # planks across
        m.box((0, y, 1.45), (2.2, 0.5, 0.25), wood, bevel=0, tex="wood", c2=wood2)
    # lantern on a hook at the bow
    m.tube([(0, 3.5, 1.3), (0, 3.9, 3.0), (0, 3.7, 4.3), (0, 2.9, 4.5), (0, 2.6, 4.0)], [0.24, 0.2, 0.17, 0.15, 0.13], SLATE, sides=5, tex="metal", c2=SLATE2)
    m.lathe((0, 2.6, 2.75), [(0.45, 0), (0.62, 0.35), (0.5, 0.95)], "#FFE45A", sides=6, smooth=False, tex="glow")
    m.lathe((0, 2.6, 3.6), [(0.75, 0), (0.7, 0.15), (0.12, 0.55)], SLATE, sides=6, smooth=False, tex="metal", c2=SLATE2)
    m.lathe((0, 2.6, 2.55), [(0.4, 0), (0.62, 0.25)], SLATE, sides=6, smooth=False, tex="metal", c2=SLATE2)
    for s in (-1, 1):  # bone oars
        m.tube([(s * 1.3, 0.9, 2.3), (s * 2.7, -0.4, 1.4), (s * 3.0, -0.9, 0.95)], [0.17, 0.17, 0.17], BONEC, sides=5, curve=False, tex="bone", c2=BONEC2)
        m.box((s * 3.05, -1.35, 0.65), (0.22, 1.3, 0.75), BONEC, rot=(-30, 0, -s * 18), bevel=0.08, tex="bone", c2=BONEC2)
        bulb(m, (s * 1.2, 1.0, 2.35), 0.3, BONEC, tex="bone", c2=BONEC2)


# ====================================================================== Lagoon
TUR, TUR2, LPINK, LPINK2 = "#2FD3D0", "#1490BE", "#FF5A92", "#C8267E"
LORG, LORG2, LWHITE, LWHITE2, LSAND, LSAND2 = "#FF8A4A", "#E8485A", "#FFF4E2", "#FFC8B4", "#F4D290", "#D39A54"


@gate
def GateLagoon(m):
    m.piece("Body")
    n = 20
    zig = lambda j: 0.45 if j % 2 else -0.3

    def fan(k, z, dz=0.0, shift=0.0):
        """Shell outline: broad scalloped front, narrow back."""
        out = []
        for j in range(n):
            a = rad(360 * j / n)
            b = 1 - 0.13 * max(0, -math.sin(a)) ** 2
            r = k * b * (1.0 if j % 2 == 0 else 0.93 if dz else 0.96)
            out.append((8.1 * math.cos(a) * r, 7.6 * math.sin(a) * r + 0.1 + shift, z + dz * zig(j)))
        return out

    shell = [(LORG, LORG2, "skin", 1.1), (LWHITE, LWHITE2, "skin", 1.1)]
    skin(m, [fan(0.5, 0), fan(0.84, 1.4), fan(0.98, 3.0), fan(1.0, 4.0, 1), fan(0.9, 4.15, 1)], shell + [(LWHITE, LWHITE2, "skin")], pick=lambda i, j: 2 if i == 3 else (j // 2) % 2)
    # soft mantle, then the way in
    M = [(LPINK, LPINK2, "skin", 1.1), ("#FF9AC0", LPINK, "skin", 1.1)]
    skin(m, [fan(0.9, 4.15, 1), circ(n, 5.4, 4.75, y=0.6), circ(n, 4.6, 5.15, y=0.6), circ(n, 3.9, 4.95, y=0.6), circ(n, 3.7, 4.5, y=0.6)], M, pick=lambda i, j: 1 if i in (1, 2) else 0)
    well(m, ngon(n, 3.7, 0, 0.6), 4.5, 1.1, ["#1C9CE0", "#1E78D8", "#2456C8"], ("#E8FFF0", "#26E0D0", "#FFFFFF"), shrink=0.96)
    for k in range(9):
        a = -50 + 280 * k / 8
        x, y = polar(5.5, a, 0, 0.6)
        dome(m, (x, y, 4.72), (x * 0.05, y * 0.05, 1), 0.45, 0.2, TUR, sides=6, tex="glow")
    # sand, pearls, starfish, sea grass
    chunk(m, pool(5, 14, 8.2, 0.05), 0, 0.5, LSAND, ch=0.9, tex="skin", c2=LSAND2)
    for x, y, r in ((-5.9, 5.0, 0.95), (-4.4, 6.5, 0.6), (6.8, 4.2, 0.7)):
        bulb(m, (x, y, r + 0.2), r, "#FFFFFF", sides=8, tex="skin", c2="#E8C8F4")
    with moved(m, loc=(4.8, 6.4, 0.45), rot=(0, 0, 20)):
        loft(m, [(starpoly(1.5, k=0.5), 0), (starpoly(0.9, k=0.5), 0.5)], LORG, tex="skin", c2=LORG2)
    for x, y, h, t in ((7.2, -2.6, 3.4, 0.5), (6.6, -3.6, 2.6, 0.9), (-7.2, -2.8, 3.0, -0.6)):
        blade(m, [(x, y, 0), (x + t * 0.3, y, h * 0.5), (x + t, y, h)], [0.9, 0.8, 0.15], [("#5CD85A", "#17886E", "skin"), ("#2FA86A", "#17886E", "skin")], thick=0.25, top=3, side=(1, 0, 0))
    m.piece("Extra", joint=(0, -6.7, 4.5))
    rows = [fan(0.3, 7.0), fan(0.72, 6.2), fan(0.93, 4.95, 1), fan(1.0, 4.45, 1), fan(0.99, 5.6, 0.5), fan(0.84, 7.5, 0, -0.5), fan(0.56, 9.0, 0, -1.6), fan(0.22, 9.6, 0, -3.2)]
    skin(m, rows, shell + [(LWHITE, LWHITE2, "skin"), ("#FFD0E4", "#FF9AC8", "glow"), ("#E8C8FF", "#C89AF0", "glow")], pick=lambda i, j: (4 if i == 0 else 3) if i < 2 else 2 if i == 2 else (j // 2) % 2, cap0=4, cap1=0)
    m.lathe((0, -6.6, 4.9), [(0.5, -1.9), (0.95, -1.2), (0.95, 1.2), (0.5, 1.9)], LORG, rot=(0, 90, 0), sides=8, smooth=False, tex="skin", c2=LORG2)


@ride
def RideLagoon(m):
    """Striped swim ring with a duck head."""
    m.piece("Body")
    n = 16
    prof = [(1.7, 0.75), (1.9, 0.22), (2.45, 0.0), (3.0, 0.35), (3.15, 0.9), (2.85, 1.45), (2.35, 1.6), (1.85, 1.3)]
    skin(m, [circ(n, r, z) for r, z in prof + prof[:1]], [(LPINK, LPINK2, "skin", 1.1), ("#FFFAF0", "#FFD0DC", "skin", 1.1)], pick=lambda i, j: (j // 2) % 2)
    m.lathe((0, 0, 0.55), [(1.6, 0), (1.95, 0.3), (1.95, 0.55), (1.65, 0.75)], TUR, sides=12, smooth=False, tex="cloth", c2=TUR2)
    ye, ye2 = "#FFD23A", "#F08A1E"
    m.lathe((0, 2.75, 1.1), [(0.95, 0), (0.75, 0.7), (0.7, 1.1)], ye, sides=7, tex="skin", c2=ye2)
    m.lathe((0, 2.8, 1.95), [(0.6, 0), (1.05, 0.4), (1.1, 0.95), (0.7, 1.55), (0, 1.75)], ye, sides=10, tex="skin", c2=ye2)
    skin(m, [[(-0.6, 3.6, 2.65), (0.6, 3.6, 2.65), (0.6, 3.6, 2.95), (-0.6, 3.6, 2.95)], [(-0.75, 4.3, 2.65), (0.75, 4.3, 2.65), (0.75, 4.3, 2.85), (-0.75, 4.3, 2.85)], [(-0.4, 4.75, 2.75), (0.4, 4.75, 2.75), (0.4, 4.75, 2.9), (-0.4, 4.75, 2.9)]], (LORG, LORG2, "skin"), cap0=0, cap1=0)
    for s in (-1, 1):
        m.eye((s * 0.6, 3.4, 3.1), 0.36, look=(s * 0.35, 1, 0.45), iris="#3A2A6B")
        m.tube([(s * 2.1, -0.6, 1.45), (s * 2.35, 0, 2.15), (s * 2.1, 0.6, 1.45)], [0.17] * 3, ye, sides=5, tex="skin", c2=ye2)


# ====================================================================== Diner
DRED, DRED2, DCREAM, DCREAM2 = "#F0382C", "#A81246", "#FFF0CC", "#F8CE98"
DTEAL, DTEAL2, CHROME, CHROME2 = "#2FC4B4", "#17789A", "#E4ECF8", "#8FA4D4"
MUST, MUST2 = "#FFC726", "#F0801C"


@gate
def GateDiner(m):
    m.piece("Body")
    n = 16
    chunk(m, octo(16.6, 2.2, 14.6), 0, 0.5, DTEAL, ch=0.25, tex="metal", c2=DTEAL2)
    rim(m, octo(16.6, 2.2, 14.6), octo(15.2, 1.9, 13.2), 0.0, 0.85, CHROME, ch=0.18, tex="metal", c2=CHROME2)
    r = lambda z: 4.05 + (z - 0.5) * 0.135
    zs = [0.5, 1.2, 3.2, 5.0, 7.5]
    skin(m, [circ(n, r(z), z) for z in zs], [(DRED, DRED2, "skin", 1.1), (DCREAM, DCREAM2, "skin", 1.1), (MUST, MUST2, "skin", 1.1)], pick=lambda i, j: (2 if i == 0 else 0 if (j // 2) % 2 == 0 else 1))
    with facing(m, 4.35, 0, 4.1):  # round badge with a star
        m.lathe((0, 0, 0), [(1.95, -0.4), (1.95, 0.45), (1.7, 0.62)], MUST, sides=12, smooth=False, tex="skin", c2=MUST2)
    front(m, starpoly(1.45), 5.0, DRED, z=4.1, tex="skin", c2=DRED2)
    skin(m, [circ(n, a, z) for a, z in ((5.0, 7.45), (5.35, 7.6), (5.3, 7.95), (4.75, 8.0), (4.55, 7.65))], (DCREAM, DCREAM2, "skin"))
    well(m, ngon(n, 4.55), 7.65, 3.7, ["#FF6A4A", "#E8386A", "#B82488"], ("#FFE6A0", "#FF7A2A", "#FFFFFF"), shrink=0.94)
    # fries
    with moved(m, loc=(-6.2, 3.7, 0.5), rot=(0, 0, 32)):
        loft(m, [(rect(2.0, 1.1), 0), (rect(2.8, 1.5), 2.3)], DRED, tex="skin", c2=DRED2)
        q = random.Random(2)
        for i in range(8):
            x, y = -1.05 + 0.3 * i, 0.18 if i % 2 else -0.3
            m.box((x, y, 2.6), (0.42, 0.42, 2.6 + q.uniform(-0.5, 0.7)), MUST, rot=(q.uniform(-4, 4), x * 7, 0), bevel=0, tex="skin", c2=MUST2)
        front(m, ngon(8, 0.6), 0.72, DCREAM, z=1.2, tex="skin", c2=DCREAM2)
    # sauce bottle and ice cubes
    m.lathe((6.3, 2.6, 0.5), [(1.05, 0), (1.15, 0.4), (1.1, 2.6), (0.75, 3.2), (0.6, 3.3), (0.55, 3.8), (0.18, 5.0)], DRED, sides=10, smooth=False, tex="skin", c2=DRED2)
    m.lathe((6.3, 2.6, 1.2), [(1.2, 0), (1.18, 1.3)], DCREAM, sides=10, smooth=False, tex="skin", c2=DCREAM2)
    for x, y, a, s in ((5.0, 5.3, 20, 1.25), (6.5, 5.2, 55, 1.0), (-5.9, -3.9, 15, 1.2)):
        m.box((x, y, 0.45 + s / 2), (s, s, s), "#B8F0FF", rot=(0, 0, a), bevel=0.15, tex="crystal", c2="#5CB8F0")
    m.piece("Extra", joint=(0, -5.55, 8.1))
    lid = [(4.4, 8.3), (5.42, 8.15), (5.42, 7.75), (5.7, 7.75), (5.7, 8.45), (5.1, 8.8), (5.1, 9.2), (4.6, 9.45), (4.3, 9.1)]
    skin(m, [circ(n, a, z) for a, z in lid], [(CHROME, CHROME2, "skin"), (DTEAL, DTEAL2, "skin"), ("#FFFFFF", CHROME, "skin")], pick=lambda i, j: 1 if i == 5 else 2 if i == 6 else 0, cap0=0, cap1=0)
    for i, a in enumerate((25, 65, 105, 145)):  # flavour bumps
        x, y = polar(3.1, a)
        dome(m, (x, y, 9.1), (0, 0, 1), 0.68, 0.32, (DRED, MUST, DTEAL, DRED)[i], sides=8, tex="skin", c2=(DRED2, MUST2, DTEAL2, DRED2)[i])
    pts = [(-0.3, -0.9, 9.0), (-0.3, -0.9, 10.3), (-0.3, -0.9, 11.6), (-0.3, -0.9, 12.7), (0.1, -0.85, 13.5), (1.1, -0.7, 14.2), (2.4, -0.5, 14.8), (3.7, -0.3, 15.4)]
    for i in range(7):
        m.tube([pts[i], Vector(pts[i + 1]).lerp(Vector(pts[i]), -0.03)], [0.66, 0.66], (DRED, "#FFFFFF")[i % 2], sides=8, curve=False, smooth=False, tex="skin", c2=(DRED2, "#FFD0C8")[i % 2])
    m.tube([Vector(pts[7]) - Vector((0.05, 0, 0.02)), Vector(pts[7]) + Vector((0.03, 0, 0.012))], [0.42, 0.42], DRED2, sides=8, curve=False, tex="skin")


@ride
def RideDiner(m):
    """Open burger: the top bun is the backrest."""
    m.piece("Body")
    n = 14
    bun, bun2 = "#F0A04A", "#B8541E"
    m.lathe((0, 0, 0), [(2.2, 0), (2.75, 0.35), (2.7, 0.85)], bun, sides=n, smooth=False, tex="skin", c2=bun2)
    fr = lambda r, z: [(x, y, z + (0.24 if i % 2 else -0.24)) for i, (x, y, z) in enumerate(circ(2 * n, r, z))]
    skin(m, [circ(2 * n, 2.3, 0.7), fr(3.15, 0.85), fr(3.1, 1.02), circ(2 * n, 2.3, 1.05)], [("#8EE048", "#2FA050", "skin"), ("#B8F060", "#5CC040", "skin")], pick=lambda i, j: (j // 2) % 2)
    m.lathe((0, 0, 0.9), [(2.5, 0), (2.68, 0.25), (2.5, 0.55)], "#A85032", sides=n, smooth=False, tex="stone", c2="#6A2438")
    ch = [(-2.75, -1.2), (0, -2.9), (2.75, -1.2), (2.9, 1.0), (0, 2.95), (-2.9, 1.0)]
    chunk(m, ch, 1.42, 1.62, MUST, ch=0.06, tex="skin", c2=MUST2)
    m.lathe((0, 0.15, 1.6), [(1.95, 0), (2.0, 0.3), (1.85, 0.5)], DRED, sides=n, smooth=False, tex="skin", c2=DRED2)
    ringpaint(m, 0, 0.15, 2.06, 1.45, 1.68, "#FF9A7A", n=n, tex="skin", c2="#FF7A5A")
    with moved(m, loc=(0, -2.0, 3.55), rot=(-68, 0, 0)):  # top bun leaning back
        m.lathe((0, 0, 0), [(2.15, 0.25), (2.45, 0.0), (2.5, -0.5), (2.05, -1.15), (1.1, -1.55), (0, -1.65)], bun, sides=n, tex="skin", c2=bun2)
        m.lathe((0, 0, 0), [(2.0, 0.1), (2.0, 0.32)], "#FFE0A0", sides=n, smooth=False, tex="skin", c2="#F0B05A")
        for i in range(9):
            a, r = 40 * i, 1.75 if i % 2 else 1.1
            x, y = polar(r, a)
            z = -1.32 if i % 2 else -1.56
            m.lathe((x, y, z), [(0.2, 0.12), (0, -0.14)], "#FFF6DA", rot=(0, 0, a), sides=4, smooth=False, tex="skin", c2="#F2D49A")


S.run()
