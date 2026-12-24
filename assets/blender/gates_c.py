"""Sector gates and rides, third set: Forge, Sunken, Jungle, Station, Cosmos, Carnival, Teapot, Lab, Topsy, Music. Brief: GATES.md.

Every gate also gets a preview with its Extra opened (out/gates_c/<Name>_open*.png) and a check that the Extra does not cut through the Body on its way."""

import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landkit import *

import kit

S = kit.Set("gates_c")
HERE = os.path.dirname(os.path.abspath(__file__))
FACTS = {}
LIFT = 1.0  # rides fly: built this much higher so the kit keeps their undersides, exported at their true place

_export, _render = S._export, S._render


def _export_low(name, m, jobs, img, budget):
    if name.startswith("Ride"):
        for js in jobs.values():
            for j in js:
                j[0].data.transform(Matrix.Translation((0, 0, -LIFT)))
    _export(name, m, jobs, img, budget)


def pose(f, t):
    """Matrix that opens the Extra by the share t."""
    v, j = f["mover"], Vector(f["joint"])
    if v["kind"] == "slide":
        return Matrix.Translation(Vector(v["by"]) * t)
    return Matrix.Translation(j) @ Matrix.Rotation(rad(v.get("open", 40) * t), 4, v["axis"].upper()) @ Matrix.Translation(-j)


def _render_open(name, m, height, radius, draft):
    _render(name, m, height, radius, draft)
    f = FACTS.get(name)
    if not f:
        return
    obs = {o.name.split("__")[1]: o for o in S.final}
    body, extra = obs["Body"], obs["Extra"]
    tree = lambda ob, M: BVHTree.FromPolygons([M @ v.co for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons])
    still, hits = tree(body, Matrix()), []
    for k in range(11):
        pairs = still.overlap(tree(extra, pose(f, k / 10)))
        if pairs:
            c = sum((body.data.polygons[a].center for a, _ in pairs), Vector()) / len(pairs)
            hits.append(f"{k * 10}%:{len(pairs)} near ({c.x:.1f}, {c.y:.1f}, {c.z:.1f})")
    print(f"KIT {name} opening: " + ("; ".join(hits) if hits else "clear"))
    for o in list(bpy.context.scene.objects):
        if o not in S.final:
            bpy.data.objects.remove(o)
    extra.data.transform(pose(f, 1))
    _render(name + "_open", m, height, radius, draft)


S._export, S._render = _export_low, _render_open
import bpy  # noqa: E402


def gate(mouth, radius, faces, joint, mover, seat):
    """Model with a mouth. Writes gates/<Id>.json."""
    def deco(fn):
        def build(m):
            FACTS[m.name] = {"mover": mover, "joint": joint}
            os.makedirs(os.path.join(HERE, "gates"), exist_ok=True)
            with open(os.path.join(HERE, "gates", m.name[4:] + ".json"), "w") as f:
                json.dump({"mouth": mouth, "radius": radius, "faces": faces, "mover": mover, "seat": seat}, f)
            m.piece("Body")
            m.joint = joint
            fn(m)
            for q in m.pieces["Body"]["parts"]:  # nothing dips below the floor
                for v in q["ob"].data.vertices:
                    v.co.z = max(v.co.z, 0.0)

        build.__name__ = fn.__name__
        return S.model(tris=1700, res=1024)(build)

    return deco


def ride(fn):
    def build(m):
        m.piece("Body")
        with moved(m, loc=(0, 0, LIFT)):
            fn(m)

    build.__name__ = fn.__name__
    return S.model(tris=750, res=512)(build)


# ---------------------------------------------------------------------- helpers
def last(m):
    return m.pieces[m.current]["parts"][-1]["ob"]


def sheets(m, polys, color, up=None, **kw):
    """Open painted faces. up(centre) = direction the face must look."""
    bm = bmesh.new()
    fs = [bm.faces.new([bm.verts.new(p) for p in poly]) for poly in polys]
    bm.normal_update()
    big = [f for f in fs if len(f.verts) > 4]
    if big:
        bmesh.ops.triangulate(bm, faces=big)
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    me = last(m).data
    for p in me.polygons:
        if p.normal.dot(Vector(up(p.center))) < 0:
            p.flip()
    me.update()
    return m


def wall(m, poly, y, color, x=0.0, z=0.0, **kw):
    """Paint that looks to +Y. poly = (x, up)."""
    return sheets(m, [[(x + a, y, z + b) for a, b in poly]], color, up=lambda c: (0, 1, 0), **kw)


def vortex(m, c, r, cols, out="z", deep=0.9, n=12, arms=4, turn=0, bend=150, w=0.62):
    """Glowing whirl in a shallow funnel at the bottom of a mouth. cols = (outside, inside, core, arms)."""
    M = Matrix.Translation(Vector(c)) @ (Matrix.Rotation(rad(-90), 4, "X") if out == "y" else Matrix())
    if hasattr(out, "to_4x4"):
        M = Matrix.Translation(Vector(c)) @ out.to_4x4()
    look = M.to_3x3() @ Vector((0, 0, 1))
    z = lambda q: -deep * (1 - q / r)
    P = lambda q, a, up=0.0: tuple(M @ Vector((*polar(q, a), z(q) + up)))
    R = [r, r * 0.62, r * 0.26]
    for a, b, col in ((R[0], R[1], cols[0]), (R[1], R[2], cols[1])):
        sheets(m, [[P(a, 360 * i / n), P(a, 360 * (i + 1) / n), P(b, 360 * (i + 1) / n), P(b, 360 * i / n)] for i in range(n)], col, up=lambda c: look, tex="glow")
    sheets(m, [[P(R[2], 360 * i / n) for i in range(n)]], cols[2], up=lambda c: look, tex="glow")
    k = 5
    quads = []
    for s in range(arms):
        row = []
        for i in range(k + 1):
            t = i / k
            q, a = r * (0.93 - 0.72 * t), turn + 360 * s / arms + bend * t
            h = r * w * 0.5 * math.sin(math.pi * (0.12 + 0.8 * t)) * (1 - 0.45 * t)
            row.append((P(min(q + h * 0.5, r * 0.97), a - 14 * (1 - t), 0.07), P(max(q - h * 0.5, 0.05), a + 14 * (1 - t), 0.07)))
        quads += [[a[0], b[0], b[1], a[1]] for a, b in zip(row, row[1:])]
    return sheets(m, quads, cols[3], up=lambda c: look, tex="glow")


def bell(m, prof, n, c, color, **kw):
    """Solid of revolution round an axis along Y through c = (x, up). prof = (radius, y)."""
    kw.setdefault("smooth", False)
    return m.lathe((c[0], 0, c[1]), prof, color, rot=(-90, 0, 0), sides=n, **kw)


def ry(m, loop, n, c, color, turn=0.0, **kw):
    """Ring round Y. loop = (radius, y) once round the cross-section."""
    return yhoop(m, [(ngon(n, r, c[0], c[1], turn), y) for r, y in loop], color, **kw)


def yhoop(m, loop, color, **kw):
    """Ring round Y with any outline: loop = [((x, up) polygon, y), ...]."""
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for x, z in poly] for poly, y in loop]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def yblock(m, levels, color, **kw):
    """Solid along Y: levels = [((x, up) polygon, y), ...]."""
    return sweep(m, [[(x, y, z) for x, z in poly] for poly, y in levels], color, **kw)


def carve(m, poly, y0, y1):
    """Cut a prism along Y out of the last shape. poly = (x, up)."""
    ob = last(m)
    bm = bmesh.new()
    a, b = [[bm.verts.new((x, y, z)) for x, z in poly] for y in (y0, y1)]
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
    mod = ob.modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", cut
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    new = bpy.data.meshes.new_from_object(ev)
    ob.modifiers.clear()
    ob.data = new
    bpy.data.objects.remove(cut)
    return m


def panels(m, prof, n, cols, inside=False, lift=0.0, loc=(0, 0, 0), wave=0.0, axis="z", **kw):
    """Lathe skin with coloured segments, open sheet. cols[i % len] = colour of segment i (None = leave out); kw may hold c2s."""
    c2s = kw.pop("c2s", None)
    s = -1 if inside else 1
    def P(r, z, i):
        q = (r + s * lift) * (1 + (wave if i % 2 else 0) * (r - prof[0][0]) / ((prof[-1][0] - prof[0][0]) or 1))
        x, y = polar(q, 360 * i / n)
        v = Vector((x, z, y)) if axis == "y" else Vector((x, y, z))
        return tuple(v + Vector(loc))
    for k, col in enumerate(cols):
        if col is None:
            continue
        polys = [[P(*a, i), P(*a, i + 1), P(*b, i + 1), P(*b, i)] for i in range(k, n, len(cols)) for a, b in zip(prof, prof[1:])]
        L = Vector(loc)
        up = lambda c: (Vector((c.x - L.x, 0, c.z - L.z)) if axis == "y" else Vector((c.x - L.x, c.y - L.y, 0))) * s
        if kw.get("roof"):
            up = lambda c: (0, 0, s)
        sheets(m, polys, col, up=up, **{**{a: b for a, b in kw.items() if a != "roof"}, **({"c2": c2s[k]} if c2s else {})})
    return m


def onface(m, a, b, n, i, poly, color, loc=(0, 0, 0), lift=0.04, **kw):
    """Paint on facet i of a lathe between profile points a and b (radius, up). poly = (u -1..1, v 0..1)."""
    L = Vector(loc)
    p0, p1, q0, q1 = [Vector((*polar(r, 360 * k / n), z)) for r, z in (a, b) for k in (i, i + 1)]
    nrm = (p1 - p0).cross(q0 - p0).normalized()
    mid = (p0 + p1) / 2
    nrm = nrm if nrm.dot(Vector((mid.x, mid.y, 0))) > 0 else -nrm
    at = lambda u, v: (p0.lerp(p1, (u + 1) / 2)).lerp(q0.lerp(q1, (u + 1) / 2), v) + nrm * lift + L
    return sheets(m, [[tuple(at(u, v)) for u, v in poly]], color, up=lambda c: nrm, **kw)


def leafy(m, base, az, path, widths, color, thick=0.22, **kw):
    """Leaf or petal with a keel. path = (outwards, up) from base."""
    d, s = Vector((*polar(1, az), 0)), Vector((*polar(1, az + 90), 0))
    rings = []
    for (o, z), w in zip(path, widths):
        c = Vector(base) + d * o + Vector((0, 0, z))
        rings.append([tuple(c + s * w), tuple(c - Vector((0, 0, thick))), tuple(c - s * w), tuple(c + Vector((0, 0, -thick * 0.3)))])
    return sweep(m, rings, color, **kw)


def wheel(m, c, r, w, color, hub, n=10, spokes=3, hubc2=None, **kw):
    """Wheel standing in the YZ plane, spoked."""
    x, y, z = c
    poly = lambda q, t=0: [(polar(q, t + 360 * i / n)) for i in range(n)]
    bm = bmesh.new()
    loop = [(r, -w / 2), (r, w / 2), (r * 0.76, w / 2), (r * 0.76, -w / 2)]
    rows = [[bm.verts.new((x + dx, y + a, z + b)) for a, b in poly(q)] for q, dx in loop]
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
    for k in range(spokes):
        m.box((x, y, z), (w * 0.6, r * 1.66, r * 0.24), hub, rot=(180 * k / spokes + 15, 0, 0), bevel=0, tex="metal", c2=hubc2)
    m.lathe((x, y, z), [(r * 0.24, -w * 0.75), (r * 0.24, w * 0.75)], hub, rot=(0, 90, 0), sides=6, smooth=False, tex="metal", c2=hubc2)


def hexbar(m, a, b, r, color, sides=6, **kw):
    kw.setdefault("smooth", False)
    return m.tube([a, b], r, color, sides=sides, curve=False, **kw)


def star3(m, c, r, h, color, rot=(0, 0, 0), k=0.5, n=5, **kw):
    """Raised star lying flat, ridge towards +up."""
    kw.setdefault("smooth", False)
    bm = bmesh.new()
    low = [bm.verts.new((x, y, 0)) for x, y in starpoly(r, k=k, n=n)]
    top = bm.verts.new((0, 0, h))
    for i in range(len(low)):
        bm.faces.new((low[i], low[(i + 1) % len(low)], top))
    f = bm.faces.new(low[::-1])
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f])
    return m._add(bm, c, rot, color, **kw)


def under(m, z, r0, r1, color, n=16, **kw):
    """Painted ring on the underside of a lid (r0 = 0: a disc)."""
    P = lambda r, i: (*polar(r, 360 * i / n), z)
    polys = [[P(r1, i) for i in range(n)]] if not r0 else [[P(r0, i), P(r1, i), P(r1, i + 1), P(r0, i + 1)] for i in range(n)]
    return sheets(m, polys, color, up=lambda c: (0, 0, -1), **kw)


def front_of(m, x, z):
    """Nearest surface seen from +Y at x, up: point and its turn (degrees) for things lying on it."""
    best = None
    for q in m.pieces[m.current]["parts"]:
        me = q["ob"].data
        hit = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(f.vertices) for f in me.polygons]).ray_cast(Vector((x, 40, z)), Vector((0, -1, 0)))
        if hit[0] and (best is None or hit[0].y > best[0].y):
            best = hit
    n = best[1] if best[1].y > 0 else -best[1]
    return best[0], tuple(math.degrees(a) for a in n.to_track_quat("Z", "Y").to_euler())


GOLD = "#FFC22E"
gold_ = dict(tex="metal", c2="#C85F1C")


# ---------------------------------------------------------------------- Forge
@gate([0, 5.6, 4.9], 3.6, "front", (-4.9, 5.95, 4.9), {"kind": "hinge", "axis": "z", "open": 124}, 1.9)
def GateForge(m):
    n, y = 12, -2.0
    copper = dict(tex="metal", c2="#94383C")
    brick = dict(tex="brick", c2="#A8303E", ts=2.0)
    drum(m, 0, y, [(6.45, 0), (6.45, 0.8), (6.1, 1.0)], "#A8A6D0", n=n, turn=15, tex="stone", c2="#5A5290", ts=2)
    chunk(m, [(-4.6, 2.5), (4.6, 2.5), (3.9, 8.2), (-3.9, 8.2)], 0, 0.55, "#A8A6D0", tex="stone", c2="#5A5290", ts=2)
    # bottle shaped brick oven
    drum(m, 0, y, [(5.8, 0.8), (6.0, 3.2), (5.5, 6.2), (3.7, 9.2), (2.3, 11.2), (2.0, 13.4)], "#FF7A48", n=n, turn=15, **brick)
    carve(m, ngon(14, 4.1, 0, 4.9), 1.2, 12)
    for r0, r1, z0, z1 in ((6.12, 6.0, 2.3, 3.0), (3.1, 2.75, 10.2, 10.9)):
        drum(m, 0, y, [(r0, z0), (r1, z1)], GOLD, n=n, turn=15, **gold_)
        if z0 < 9:
            carve(m, ngon(14, 4.1, 0, 4.9), 1.2, 12)
    # fire in the chimney
    hoop(m, [(ngon(8, 2.5, 0, y), 13.0), (ngon(8, 3.0, 0, y), 14.2), (ngon(8, 2.1, 0, y), 14.2), (ngon(8, 1.8, 0, y), 13.0)], GOLD, **gold_)
    decal(m, ngon(8, 2.2, 0, y), 13.6, "#FF5A34", tex="glow")
    for a, r, h, c in ((90, 0.85, 3.4, "#FFB43C"), (215, 0.8, 2.7, "#FF7A34"), (330, 0.75, 2.2, "#FFE27A")):
        px, py = polar(0.85, a, 0, y)
        tongue(m, (px, py, 13.4), h, r * 1.3, c, tip=(0.3, 0.1))
    # iron mouth
    ry(m, [(4.75, 0.8), (4.75, 4.9), (4.55, 5.5), (3.6, 5.5), (3.6, 1.4)], 14, (0, 4.9), "#E08A52", **copper)
    ry(m, [(5.05, 4.0), (5.05, 4.7), (4.7, 4.7), (4.7, 4.0)], 14, (0, 4.9), GOLD, **gold_)
    panels(m, [(3.6, 1.7), (3.6, 4.2)], 14, ["#C43A3A", "#A82A40"], inside=True, lift=0.03, axis="y", loc=(0, 0, 4.9), tex="glow")
    vortex(m, (0, 2.3, 4.9), 3.62, ("#FF5A24", "#FF9A2C", "#FFF6B0", "#FFE04A"), out="y", n=14)
    # hinge post, bent side pipe, gauge
    for z in (3.4, 6.4):
        m.box((-4.85, 5.5, z), (0.7, 0.9, 0.9), GOLD, bevel=0, **gold_)
    m.tube([(5.0, -3, 3.2), (7.2, -3, 3.4), (7.3, -3, 7.0), (6.2, -3, 9.6), (2.4, -2.6, 11.8)], [0.75, 0.75, 0.75, 0.7, 0.6], "#E08A52", sides=6, **copper)
    m.torus((7.3, -3, 6.2), 0.75, 0.32, GOLD, sides=8, ring=4, **gold_)
    m.tube([(-5.0, -3, 2.6), (-7.0, -3, 3.0), (-7.2, -3, 5.6)], [0.7, 0.7, 0.7], "#E08A52", sides=6, **copper)
    m.lathe((-7.2, -3, 5.5), [(0.8, 0), (1.15, 0.5), (0.5, 1.6), (0, 1.75)], GOLD, sides=6, smooth=False, **gold_)
    m.piece("Extra", joint=m.joint)
    bell(m, [(0, 5.62), (4.3, 5.62), (4.3, 6.1), (3.7, 6.35), (0, 6.5)], 14, (0, 4.9), "#8E8CC4", tex="metal", c2="#4A4488")
    for z in (3.4, 6.4):
        w = 3.35
        m.box((-0.55, 6.42, z), (w * 2 + 1.7, 0.4, 0.8), GOLD, bevel=0, **gold_)
    # inside of the door: hot plate with a cross
    back = lambda c: (0, -1, 0)
    sheets(m, [[(x, 5.59, z) for x, z in ngon(14, 3.3, 0, 4.9)]], "#C43A3A", up=back, tex="metal", c2="#7A2440")
    for q in (rect(6.2, 0.9, 0, 4.9), rect(0.9, 6.2, 0, 4.9)):
        sheets(m, [[(x, 5.56 if q[0][0] < -1 else 5.53, z) for x, z in q]], GOLD, up=back, **gold_)
    # glowing peep slots
    for x in (-1.3, 0, 1.3):
        m.box((x, 6.45, 4.9), (0.62, 0.3, 1.5), "#FFB43C", bevel=0, tex="glow")
    m.tube([(3.1, 6.2, 4.2), (3.3, 7.1, 4.4), (3.3, 7.1, 5.4), (3.1, 6.2, 5.6)], 0.22, "#E08A52", sides=5, curve=False, **copper)


@ride
def RideForge(m):
    copper = dict(tex="metal", c2="#94383C")
    # tub that opens towards the top
    a, b = octo(3.6, 0.6, 5.2), octo(4.7, 0.7, 6.4)
    loft(m, [(a, 0.95), (b, 2.9), (inset(b, 0.42), 2.9), (inset(a, 0.35), 1.2)], "#E08A52", **copper)
    rim(m, octo(5.1, 0.8, 6.8), inset(b, 0.42), 2.75, 3.2, GOLD, ch=0.14, **gold_)
    chunk(m, octo(3.5, 0.4, 3.2, 0, -0.5), 1.1, 1.9, "#F2362A", ch=0.25, drop=0.3, tex="cloth", c2="#A01440")
    m.box((0, -2.25, 2.7), (3.3, 0.6, 2.0), "#F2362A", rot=(8, 0, 0), bevel=0.2, tex="cloth", c2="#A01440")
    for i, (x, y, s) in enumerate(((-1.0, 2.0, 0.8), (0.9, 2.2, 0.9), (0.0, 1.6, 0.7))):
        m.ball((x, y, 1.9 + 0.4 * s), s, ("#FFC22E", "#FF7A34", "#FFE27A")[i], detail=1, smooth=False, tex="crystal", c2="#FF5A34")
    for sy in (-1, 1):
        hexbar(m, (-2.3, sy * 1.7, 0.85), (2.3, sy * 1.7, 0.85), 0.2, "#5A5290", sides=4, tex="metal")
        for s in (-1, 1):
            m.lathe((s * 1.95, sy * 1.7, 0.85), [(0.85, -0.25), (0.85, 0.1), (0.4, 0.25)] if s > 0 else [(0.4, -0.25), (0.85, -0.1), (0.85, 0.25)], "#A8A6D0", rot=(0, 90, 0), sides=9, smooth=False, tex="metal", c2="#5A5290")
    # lamp on the nose
    m.lathe((0, 3.0, 2.2), [(0.55, 0), (0.75, 0.55), (0.6, 0.65)], GOLD, rot=(-90, 0, 0), sides=8, smooth=False, **gold_)
    wall(m, ngon(8, 0.52), 3.68, "#FFF6B0", z=2.2, tex="glow")
    for s in (-1, 1):
        for y in (-1.6, 0, 1.6):
            m.box((s * 2.2, y, 2.0), (0.3, 0.36, 1.7), GOLD, rot=(0, s * 16, 0), bevel=0, **gold_)


# ---------------------------------------------------------------------- Sunken
MARB, marb_ = "#FFF6E6", dict(tex="stone", c2="#BFA9CC", ts=1.6)
AQUA, aqua_ = "#35CFC2", dict(tex="scales", c2="#1A7FB0", ts=1.6)
TERRA, terra_ = "#F07048", dict(tex="skin", c2="#B4304A", ts=1.5)
OCEAN = ("#1E8CE8", "#25C8F0", "#F0FFFF", "#8CFFF0")


@gate([0, 0, 5.6], 3.7, "up", (0, -4.95, 6.2), {"kind": "hinge", "axis": "x", "open": 104}, 1.7)
def GateSunken(m):
    drum(m, 0, 0, [(8.2, 0), (8.2, 0.55), (8.0, 0.75)], MARB, n=16, **marb_)
    drum(m, 0, 0, [(6.9, 0.7), (6.9, 1.2), (6.7, 1.4)], "#9ADCE8", n=16, turn=0, tex="stone", c2="#4C86BC", ts=1.6)
    hoop(m, [(ngon(16, 4.75), 1.3), (ngon(16, 4.75), 4.7), (ngon(16, 3.7), 4.7), (ngon(16, 3.7), 1.3)], AQUA, **aqua_)
    hoop(m, [(ngon(16, 5.2), 4.4), (ngon(16, 5.75), 4.8), (ngon(16, 5.75), 5.35), (ngon(16, 5.5), 5.6), (ngon(16, 3.7), 5.6), (ngon(16, 3.7), 4.4)], MARB, **marb_)
    for i in range(16):  # frieze and tile ring
        if i % 2 == 0:
            onface(m, (5.75, 4.8), (5.75, 5.35), 16, i, [(-0.7, 0.05), (0.7, 0.05), (0.7, 0.95), (-0.7, 0.95)], TERRA, **terra_)
    ringpaint(m, 0, 0, 5.6, 4.0, 4.4, GOLD, n=16, lift=0.03, **gold_)
    vortex(m, (0, 0, 2.2), 3.72, OCEAN, n=16)
    panels(m, [(3.7, 2.2), (3.7, 5.0)], 16, ["#1FA8D8", "#2C8CD0"], inside=True, lift=0.03, tex="glow")
    for i in range(8):  # short pillars carry the ring
        x, y = polar(5.35, 45 * i + 22.5)
        m.lathe((x, y, 1.35), [(0.75, 0), (0.48, 0.5), (0.44, 2.7), (0.72, 3.15)], MARB, sides=6, smooth=False, **marb_)
    # two tall pillars, one of them broken
    for s, h in ((-1, 9.6), (1, 6.2)):
        x, y = s * 6.75, -1.6
        m.box((x, y, 1.0), (2.5, 2.5, 0.8), MARB, bevel=0.15, **marb_)
        fl = [(polar(1.05 if k % 2 else 0.88, 30 * k, x, y)) for k in range(12)]
        sweep(m, [[(px, py, 1.3) for px, py in fl], [(px, py, 1.3 + h + (0 if s < 0 else 0.75 * (px - x) - 0.6 * (py - y) + (0.5 if k % 3 == 0 else 0))) for k, (px, py) in enumerate(fl)]], MARB, **marb_)
        if s < 0:
            m.lathe((x, y, 1.2 + h), [(0.95, 0), (1.45, 0.6), (1.45, 0.9)], GOLD, sides=8, smooth=False, **gold_)
            m.ball((x, y, 1.2 + h + 1.75), 1.15, "#FFE3F4", detail=1, tex="glow")
    # fallen pillar drum, coral
    m.lathe((5.9, 4.2, 1.35), [(0.95, -1.0), (0.95, 1.0)], MARB, rot=(90, 0, 60), sides=8, smooth=False, **marb_)
    for x1, y1, h, c in ((-5.9, 4.6, 3.4, "#FF6FA0"), (-4.6, 5.4, 2.4, "#FFB04A"), (-7.0, 3.6, 2.2, "#FF6FA0")):
        m.tube([(-5.7, 4.3, 0.6), (x1, y1, 0.6 + h * 0.5), (x1 * 1.04, y1, 0.6 + h)], [0.5, 0.36, 0.3], c, sides=5, curve=False, tex="skin", c2="#C0307A")
        m.ball((x1 * 1.04, y1, 0.6 + h), 0.5, "#FFE3F4", detail=1, tex="glow")
    for s in (-1, 1):
        m.box((s * 1.3, -5.1, 5.75), (0.8, 0.7, 0.6), GOLD, bevel=0, **gold_)
    m.piece("Extra", joint=m.joint)
    drum(m, 0, 0, [(4.35, 5.64), (4.5, 5.8), (4.5, 6.15), (4.2, 6.4)], MARB, n=16, **marb_)
    under(m, 5.6, 2.7, 3.5, AQUA, tex="skin", c2="#1A7FB0")
    under(m, 5.6, 0, 1.6, GOLD, **gold_)
    ringpaint(m, 0, 0, 6.4, 3.35, 3.9, AQUA, n=16, lift=0.03, tex="skin", c2="#1A7FB0")
    star3(m, (0, 0, 6.38), 3.2, 0.95, TERRA, k=0.46, tex="spots", c2="#FFD27A", ts=2.4)
    for i in range(5):
        x, y = polar(2.55, 90 + 36 + 72 * i)
        m.ball((x, y, 6.45), 0.38, "#FFE3F4", detail=1, tex="glow")
    for s in (-1, 1):
        m.box((s * 1.3, -4.45, 6.3), (0.8, 1.0, 0.36), GOLD, bevel=0, **gold_)


def scallop(m, c, R, n, thick, color, lean=0, ridge=0.22, arc=200, **kw):
    """Standing fan shell, ribs on both sides, looking to +Y."""
    bm = bmesh.new()
    fr, bk = [], []
    for i in range(2 * n + 1):
        a = 90 + arc / 2 - arc * i / (2 * n)
        r, o = (R, ridge) if i % 2 else (R * 0.9, 0)
        x, z = polar(r, a)
        fr.append(bm.verts.new((x, thick / 2 + o, z)))
        bk.append(bm.verts.new((x, -thick / 2 - o, z)))
    f0, b0 = bm.verts.new((0, thick / 2, -0.4)), bm.verts.new((0, -thick / 2, -0.4))
    for i in range(2 * n):
        bm.faces.new((f0, fr[i], fr[i + 1]))
        bm.faces.new((b0, bk[i + 1], bk[i]))
        bm.faces.new((fr[i], bk[i], bk[i + 1], fr[i + 1]))
    bm.faces.new((f0, b0, bk[0], fr[0]))
    bm.faces.new((f0, fr[-1], bk[-1], b0))
    kw.setdefault("smooth", False)
    return m._add(bm, c, (lean, 0, 0), color, **kw)


@ride
def RideSunken(m):
    hull = [(-1.9, -2.2), (1.9, -2.2), (2.45, -0.6), (2.2, 1.2), (1.1, 2.7), (0, 3.2), (-1.1, 2.7), (-2.2, 1.2), (-2.45, -0.6)]
    k = lambda f, dy=0: [(x * f, y * f + dy) for x, y in hull]
    loft(m, [(k(0.55, -0.2), 0.55), (hull, 2.0), (k(0.84), 2.05), (k(0.6), 1.2)], AQUA, **aqua_)
    rim(m, k(1.07), k(0.84), 1.85, 2.3, GOLD, ch=0.12, **gold_)
    loft(m, [(k(0.6), 1.15), (k(0.82), 1.5), (k(0.72), 1.7)], "#FF8FC0", tex="cloth", c2="#D8509A")
    scallop(m, (0, -1.75, 2.3), 2.7, 5, 0.35, "#FFB0CC", lean=14, tex="skin", c2="#F0608E", ts=2)
    m.ball((0, -1.6, 2.35), 0.62, "#FFF3FA", detail=1, tex="glow")
    for s in (-1, 1):  # shell wheels
        m.lathe((s * 2.5, -0.5, 1.35), [(1.35, -0.2), (1.35, 0.2)], MARB, rot=(0, 90, 0), sides=10, smooth=False, tex="shell", c2="#FF9A6C", ts=2)
        star3(m, (s * 2.7, -0.5, 1.35), 1.05, 0.35, TERRA, rot=(0, s * 90, 0), **terra_)
    # curled prow
    m.tube([(0, 2.6, 1.3), (0, 3.7, 2.0), (0, 3.7, 3.2), (0, 2.9, 3.4), (0, 2.8, 2.8)], [0.45, 0.42, 0.34, 0.26, 0.2], GOLD, sides=5, **gold_)


# ---------------------------------------------------------------------- Jungle
VIO, VIO2, LIMEG = "#9A62F0", "#4B24A0", "#C8FF5A"
ACID = ("#38C86A", "#8CF04A", "#FFFFD8", "#E8FF7A")


@gate([0, 0, 7.4], 3.6, "up", (0, 0, 7.2), {"kind": "spin", "axis": "z"}, 0.15)
def GateJungle(m):
    n = 14
    prof = [(0, 0.2), (2.6, 0.2), (4.9, 1.7), (5.6, 3.6), (4.9, 5.5), (4.15, 6.5), (4.3, 7.0), (3.95, 7.4), (3.6, 7.2), (3.6, 3.0), (0, 2.8)]
    m.lathe((0, 0, 0), prof, VIO, sides=n, tex="spots", c2="#FF5CA8", ts=2.0)
    for i in range(7):  # glowing ribs
        a = 360 * (i + 0.0) / 7 + 90
        pts = [(*polar(r + 0.1, a), z) for r, z in ((3.0, 0.4), (4.95, 1.7), (5.65, 3.6), (4.95, 5.5), (4.2, 6.6))]
        m.tube(pts, [0.2, 0.36, 0.42, 0.34, 0.16], LIMEG, sides=4, curve=False, tex="glow")
    panels(m, [(3.6, 3.4), (3.6, 7.0)], n, ["#FF5CA8", "#E0409A"], inside=True, lift=0.03, tex="glow")
    vortex(m, (0, 0, 3.7), 3.62, ACID, n=n, deep=0.6)
    # leaves lie round the foot, roots grip the ground
    for i in range(7):
        a = 360 * (i + 0.5) / 7 + 90
        leafy(m, (*polar(3.2, a), 0.0), a, [(0, 0.9), (1.8, 2.2), (3.6, 2.3), (5.0, 1.0)], [0.6, 1.5, 1.25, 0.08], ("#22D0A8", "#5FE0A8")[i % 2], thick=0.3, tex="leaf", c2="#0F7290", ts=1.5)
    for a in (60, 180, 300):
        d = lambda r, z, t=0: (*polar(r, a + t), z)
        m.tube([d(3.5, 1.6), d(5.6, 1.6, 6), d(7.0, 0.3, 14), d(8.2, 0.9, 22)], [0.7, 0.55, 0.4, 0.02], VIO2, sides=4, tex="skin", c2="#33206A")
    # stamen horns with light bulbs on the sides
    for a, h in ((25, 7.4), (155, 6.6)):
        d = lambda r, z: (*polar(r, a), z)
        m.tube([d(4.6, 1.6), d(7.0, 2.6), d(8.0, h - 2), d(7.6, h)], [0.5, 0.42, 0.3, 0.22], "#22BFA0", sides=4, tex="skin", c2="#0F7290")
        m.ball(d(7.5, h + 0.2), 0.85, "#FFE14A", detail=1, tex="glow")
    m.piece("Extra", joint=m.joint)
    m.torus((0, 0, 7.55), 4.45, 0.48, "#FF5CA8", sides=n, ring=5, tex="skin", c2="#B0209A", ts=2)
    for i in range(6):
        a = 60 * i
        d = lambda r, z, t=0: (*polar(r, a + t), z)
        m.tube([d(4.4, 7.5), d(6.0, 8.7, 6), d(6.0, 10.4, 16), d(4.9, 11.0, 24)], [0.72, 0.6, 0.4, 0.18], "#FF5CA8", sides=4, tex="skin", c2="#B0209A", ts=2)
        m.ball(d(4.8, 11.0, 26), 0.62, "#FFF08A", detail=1, tex="glow")


@ride
def RideJungle(m):
    # seed heart with a glow, two leaf wings and a tail leaf; the vine loop below is the handle
    m.lathe((0, 0, 4.3), [(0, -2.0), (0.8, -1.5), (1.15, -0.2), (0.8, 1.3), (0, 2.6)], "#FFE14A", rot=(-90, 0, 0), sides=8, tex="glow")
    for a in (0, 60, 120):
        c = [Vector((0, y, 4.3)) + Vector((math.cos(rad(a)), 0, math.sin(rad(a)))) * r for r, y in ((0.75, -1.7), (1.22, -0.2), (0.85, 1.4))]
        d = [Vector((0, y, 4.3)) - Vector((math.cos(rad(a)), 0, math.sin(rad(a)))) * r for r, y in ((0.75, -1.7), (1.22, -0.2), (0.85, 1.4))]
        for p in (c, d):
            m.tube(p, [0.14, 0.24, 0.12], VIO, sides=4, curve=False, tex="skin", c2=VIO2)
    for s in (-1, 1):
        rings = []
        for o, y0, y1, z, t in ((0.5, -0.9, 1.0, 4.4, 0.25), (1.6, -2.4, 1.8, 5.1, 0.3), (2.6, -3.3, 1.2, 5.2, 0.25), (3.2, -2.9, -0.6, 4.6, 0.12)):
            ym = y0 * 0.4 + y1 * 0.6
            rings.append([(s * o, y1, z), (s * o, ym, z + t), (s * o, y0, z), (s * o, ym, z - t)])
        sweep(m, rings, "#5FF0B0", tex="leaf", c2="#1390A0", ts=1.6)
        m.tube([(s * 0.5, 0.35, 4.5), (s * 1.6, 0.2, 5.38), (s * 2.6, -0.5, 5.42), (s * 3.15, -1.4, 4.75)], [0.22, 0.18, 0.13, 0.05], LIMEG, sides=4, curve=False, tex="glow")
        m.tube([(s * 0.5, 0, 3.6), (s * 1.15, 0, 2.2), (s * 1.0, 0, 0.18)], [0.18, 0.15, 0.17], "#22BFA0", sides=5, tex="skin", c2="#0F7290")
        m.ball((s * 1.2, 0, 0.32), 0.32, "#FF5CA8", detail=1, tex="skin", c2="#B0209A")
    leafy(m, (0, -1.4, 4.4), -90, [(0, 0), (1.1, 0.35), (2.2, 0.1)], [0.35, 0.8, 0.06], "#22D0A8", tex="leaf", c2="#0F7290")
    hexbar(m, (-1.2, 0, 0.17), (1.2, 0, 0.17), 0.17, "#FF5CA8", sides=6, tex="skin", c2="#B0209A")


# ---------------------------------------------------------------------- Station
HULL, hull_ = "#F2F5FC", dict(tex="metal", c2="#A9B4D2", ts=1.5)
ORG, org_ = "#FF7A22", dict(tex="metal", c2="#D2401E", ts=1.5)
DARK, dark_ = "#3A4270", dict(tex="metal", c2="#262C52", ts=1.5)
YEL, yel_ = "#FFC62E", dict(tex="skin", c2="#F08A28", ts=2)
SKYV = ("#2A6CF0", "#34B4FF", "#F4FFFF", "#9CF0FF")


@gate([0, 3.9, 4.75], 3.6, "front", (0, 4.3, 4.75), {"kind": "slide", "by": [0, 0, 8.1]}, 2.0)
def GateStation(m):
    chunk(m, octo(16.6, 1.6, 11.5, 0, -0.6), 0, 0.6, DARK, ch=0.25, drop=0.25, **dark_)
    p = [(-5.6, 0.5), (5.6, 0.5), (5.6, 7.6), (3.6, 9.9), (-3.6, 9.9), (-5.6, 7.6)]
    q = lambda d: inset(p, d)
    yblock(m, [(q(0.9), -5.6), (p, -4.4), (p, 2.2), (q(0.35), 2.7)], HULL, **hull_)
    carve(m, ngon(16, 4.1, 0, 4.75), -0.6, 9)
    yblock(m, [([(x * 1.035, 5 + (z - 5) * 1.03) for x, z in p], -3.0), ([(x * 1.035, 5 + (z - 5) * 1.03) for x, z in p], -1.6)], ORG, **org_)
    carve(m, ngon(16, 4.1, 0, 4.75), -0.6, 9)
    ry(m, [(5.0, 1.8), (5.0, 3.5), (4.75, 3.8), (3.6, 3.8), (3.6, -0.6)], 16, (0, 4.75), YEL, **yel_)
    for i in range(16):  # slanted warning stripes on the ring
        a = 22.5 * i
        wall(m, [polar(3.66, a, 0, 4.75), polar(4.72, a + 9, 0, 4.75), polar(4.72, a + 20, 0, 4.75), polar(3.66, a + 11, 0, 4.75)], 3.84, "#2B3154", tex="skin", c2="#1C2040")
    panels(m, [(3.6, -0.2), (3.6, 3.0)], 16, ["#5AC8FF", "#3E9CF4"], inside=True, lift=0.03, axis="y", loc=(0, 0, 4.75), tex="glow")
    vortex(m, (0, 0.3, 4.75), 3.62, SKYV, out="y", n=16)
    for s in (-1, 1):  # lift towers
        x = s * 6.7
        m.box((x, 1.2, 6.9), (2.3, 4.6, 12.6), DARK, bevel=0.3, **dark_)
        m.box((x, 1.2, 13.4), (2.7, 5.0, 0.9), ORG, bevel=0.2, **org_)
        m.box((s * 5.65, 4.0, 7.0), (0.5, 1.4, 12.4), HULL, bevel=0, **hull_)  # rail
        for i, z in enumerate((3.0, 5.6, 8.2, 10.8)):
            m.box((x + s * 0.12, 3.55, z), (1.3, 0.3, 1.5), ("#4FD4FF", "#7CF26A")[i % 2], bevel=0, tex="glow")
        m.lathe((x, 1.2, 13.8), [(0.9, 0), (0.9, 0.35), (0.65, 0.4), (0.65, 1.3), (0.3, 1.7)], "#FF3B4E", sides=8, smooth=False, tex="glow")
        m.lathe((s * 6.3, -3.6, 0.5), [(1.5, 0), (1.7, 0.6), (1.7, 5.2), (0.9, 6.3)], HULL, sides=8, smooth=False, **hull_)
        m.lathe((s * 6.3, -3.6, 3.0), [(1.8, 0), (1.8, 1.3)], ORG, sides=8, smooth=False, **org_)
    m.box((0, 0.6, 12.4), (11.4, 1.6, 1.4), HULL, bevel=0.2, **hull_)
    for i in range(5):
        wall(m, [(-0.5, -0.48), (0.2, -0.48), (0.5, 0.48), (-0.2, 0.48)], 1.44, ORG, x=-4 + 2 * i, z=12.4, tex="skin", c2="#D2401E")
    m.piece("Extra", joint=m.joint)
    bell(m, [(0, 3.92), (3.95, 3.92), (4.1, 4.1), (4.1, 4.5), (3.6, 4.85), (0, 4.9)], 16, (0, 4.75), HULL, **hull_)
    wall(m, ngon(12, 1.9, 0, 4.75), 4.96, "#2B3154", tex="skin", c2="#1C2040")
    wall(m, ngon(12, 1.45, 0, 4.75), 5.0, "#4FD4FF", tex="glow")
    for a in (45, 135, 225, 315):
        x, z = polar(2.8, a, 0, 4.75)
        m.box((x, 4.95, z), (1.5, 0.4, 0.75), ORG, rot=(0, -a, 0), bevel=0, **org_)
    for s in (-1, 1):
        m.box((s * 4.45, 4.35, 4.75), (1.6, 0.5, 1.7), ORG, bevel=0, **org_)


@ride
def RideStation(m):
    chunk(m, octo(3.4, 0.7, 4.2, 0, 0.3), 0, 1.1, DARK, ch=0.2, drop=0.2, **dark_)
    chunk(m, octo(3.2, 0.5, 3.2, 0, 0.1), 1.0, 2.0, ORG, ch=0.25, drop=0.3, tex="cloth", c2="#D2401E")
    m.box((0, -1.8, 3.2), (3.2, 0.9, 4.2), HULL, rot=(10, 0, 0), bevel=0.3, **hull_)
    m.box((0, -1.35, 3.1), (2.4, 0.5, 2.9), ORG, rot=(10, 0, 0), bevel=0.15, tex="cloth", c2="#D2401E")
    m.box((0, -1.85, 5.1), (1.9, 0.8, 1.0), ORG, rot=(10, 0, 0), bevel=0.2, tex="cloth", c2="#D2401E")
    m.box((0, 2.6, 0.6), (2.6, 1.5, 0.5), HULL, rot=(12, 0, 0), bevel=0.12, **hull_)
    for s in (-1, 1):
        m.box((s * 1.8, 0.2, 2.6), (0.6, 2.6, 0.5), HULL, bevel=0.1, **hull_)
        m.box((s * 1.8, 0.0, 1.6), (0.45, 1.0, 1.6), DARK, bevel=0, **dark_)
        m.box((s * 1.8, 1.0, 2.9), (0.4, 0.5, 0.35), ("#7CF26A", "#FF3B4E")[s > 0], bevel=0, tex="glow")
        c = (s * 2.3, -1.9, 2.2)
        m.lathe(c, [(0.5, -1.75), (0.76, -1.2), (0.76, 0.9), (0.4, 1.7), (0, 2.1)], HULL, rot=(-90, 0, 0), sides=8, smooth=False, **hull_)
        m.lathe(c, [(0.82, -0.3), (0.82, 0.5)], ORG, rot=(-90, 0, 0), sides=8, smooth=False, **org_)
        m.lathe(c, [(0.5, -1.7), (0.68, -2.1), (0, -3.1)], "#FFC62E", rot=(-90, 0, 0), sides=6, tex="glow")
        m.box((s * 2.3, -2.5, 3.2), (0.22, 1.2, 1.0), ORG, bevel=0, taper=(1, 0.5), **org_)


# ---------------------------------------------------------------------- Cosmos
ROCK, rock_ = "#C4B8F0", dict(tex="stone", c2="#6A55B8", ts=1.8)


def ring_stone(m, seed, a, r0, r1, w, d, color, cz, y=0.0, **kw):
    """Rough block standing outwards at angle a of an upright ring."""
    q = random.Random(seed)
    out, side = Vector((math.cos(rad(a)), 0, math.sin(rad(a)))), Vector((-math.sin(rad(a)), 0, math.cos(rad(a))))
    base = [(-0.5, -0.32), (-0.28, -0.5), (0.3, -0.5), (0.5, -0.2), (0.48, 0.34), (0.2, 0.5), (-0.34, 0.48), (-0.5, 0.2)]
    base = [(u * w * q.uniform(0.9, 1.1), v * d * q.uniform(0.92, 1.08)) for u, v in base]
    rings = []
    for r, k in ((r0, 0.86), (r0 + (r1 - r0) * 0.55, 1.12), (r1 - 0.15, 0.95), (r1, 0.6)):
        rings.append([tuple(Vector((0, y, cz)) + out * r + side * u * k + Vector((0, v * k, 0))) for u, v in base])
    return sweep(m, [[(x, yy, max(z, 0)) for x, yy, z in r] for r in rings], color, **kw)


@gate([0, 2.2, 5.0], 3.75, "front", (0, -1.3, 5.0), {"kind": "spin", "axis": "y"}, 2.2)
def GateCosmos(m):
    cz, n = 5.0, 14
    bell(m, [(0, -4.3), (2.4, -4.0), (4.3, -2.2), (4.7, 1.2), (3.8, 1.2), (3.6, -1.6), (0, -2.6)], n, (0, cz), "#7A46E8", tex="spots", c2="#25DBFF", ts=2.5)
    panels(m, [(3.62, -1.5), (3.8, 1.2)], n, ["#8A3CF0", "#FF3BA2", "#5A5CF8", "#25A8FF"][:2], inside=True, lift=0.03, axis="y", loc=(0, 0, cz), tex="glow")
    sheets(m, [[(*(lambda p: (p[0], -1.75, p[1]))(polar(3.6, 360 * i / n, 0, cz)),) for i in range(n)]], "#4A2CD0", up=lambda c: (0, 1, 0), tex="glow")
    sizes = (6.3, 6.9, 6.2, 7.3, 8.6, 7.0, 6.4, 7.0, 6.2, 6.0, 6.0)
    for i, r1 in enumerate(sizes):
        a = 90 + (i - 4) * 360 / 11 + 3
        ring_stone(m, i + 3, a, 3.75, r1, 3.1, (3.5, 4.1, 4.4)[i % 3] - (0.9 if 25 < a < 155 else 0), ("#F1EDFF", "#D3E4FF", "#FFFFFF")[i % 3], cz, y=-0.35 if 25 < a < 155 else 0.3, tex="stone", c2="#A48EF0", ts=1.8)
    # little craters with light in them
    for x, z, r in ((-3.9, 9.0, 0.7), (5.4, 6.0, 0.75), (-5.6, 3.9, 0.6), (0.3, 11.6, 0.8), (4.0, 1.6, 0.5)):
        at, turn = front_of(m, x, z)
        with moved(m, loc=at, rot=turn):
            hoop(m, [(ngon(7, r * 1.35), -0.3), (ngon(7, r * 0.95), 0.22), (ngon(7, r * 0.7), 0.2), (ngon(7, r * 0.7), -0.3)], "#DCD4FF", tex="skin", c2="#8C86E6")
            decal(m, ngon(7, r * 0.75), 0.02, "#25DBFF", tex="glow")
    # crystals and moon dust at the foot
    for x, y, r, h, c, c2, t in ((-6.6, 2.6, 0.9, 4.6, "#25DBFF", "#1C6BE8", -14), (-7.1, 1.0, 0.7, 2.8, "#FF3BA2", "#9A1FC4", -24), (6.5, 2.6, 0.9, 3.4, "#FF3BA2", "#9A1FC4", 16), (6.9, 1.2, 0.8, 5.2, "#25DBFF", "#1C6BE8", 10), (5.6, 3.6, 0.6, 1.9, "#FFC928", "#FF7A2E", 20)):
        m.crystal((x, y, -0.2), r, h, c, rot=(-8, t, 0), sides=5, c2=c2)
    rock(m, 5, 0, 0.6, 7.7, 0.75, "#A99CF0", n=12, sy=0.55, top=0.88, **rock_)
    m.piece("Extra", joint=m.joint)
    vortex(m, (0, -0.95, cz), 3.45, ("#3A2AC8", "#C03CF0", "#FFFFFF", "#38E8FF"), out="y", n=n, deep=0.55, arms=3, bend=200, w=0.85)
    vortex_arms = [(0.9, 60), (0.9, 180), (0.9, 300)]
    for k, a in vortex_arms:
        x, z = polar(3.45 * 0.8, a + 20, 0, cz)
        wall(m, starpoly(0.42, x, z, n=4, k=0.4), -0.72, "#FFF6B0", tex="glow")


@ride
def RideCosmos(m):
    p = pool(4, 9, 2.75, 0.07)
    loft(m, [([(x * 0.35, y * 0.5 + 0.3) for x, y in p], 0.0), ([(x * 0.85, y * 0.95 + 0.1) for x, y in p], 0.8), ([(x * 1.04, y * 1.12) for x, y in p], 1.6), (p, 2.1)], ROCK, **rock_ | dict(ts=1.2))
    decal(m, inset(ccw(p), 0.35), 2.14, "#EAE5FC", tex="skin", c2="#A79AE4", ts=1.5)
    ringpaint(m, 0, 0, 2.14, 1.55, 1.85, "#25DBFF", n=12, lift=0.03, tex="glow")
    for x, y, r in ((-1.1, 1.75, 0.3), (1.65, -1.35, 0.35)):
        spot(m, x, y, 2.17, r, "#8C86E6", n=7, lift=0.01, tex="skin")
    for s, x, y, h, c, c2 in ((1, 2.25, 0.9, 1.9, "#25DBFF", "#1C6BE8"), (-1, -2.4, 0.2, 1.7, "#FF3BA2", "#9A1FC4"), (-1, -2.2, 1.3, 1.2, "#FFC928", "#FF7A2E")):
        m.crystal((x, y, 1.2), 0.42, h, c, rot=(0, s * 28, 0), sides=5, c2=c2)
    # burning tail
    for x, z, r, l, c in ((0, 1.2, 1.1, 2.9, "#FF7A2E"), (-1.2, 1.0, 0.75, 2.5, "#FF3BA2"), (1.2, 1.0, 0.75, 2.6, "#FFC928"), (0, 1.75, 0.6, 2.8, "#FFF2A0")):
        m.lathe((x, -1.9, z), [(r * 0.7, 0), (r, 0.6), (r * 0.5, l * 0.6), (0, l)], c, rot=(90, 0, 0), sides=6, tex="glow")
    for x, y, z, r, ax in ((0, 3.0, 1.15, 0.5, 0), (1.5, 2.45, 1.2, 0.35, -30)):
        with moved(m, loc=(x, y, z), rot=(-82, 0, ax)):
            hoop(m, [(ngon(7, r * 1.4), -0.35), (ngon(7, r), 0.15), (ngon(7, r * 0.7), 0.1), (ngon(7, r * 0.7), -0.35)], "#DCD4FF", tex="skin", c2="#8C86E6")
            decal(m, ngon(7, r * 0.75), 0.0, "#25DBFF", tex="glow")


# ---------------------------------------------------------------------- Carnival
RED, CREAM, BLUE = "#F04434", "#FFF4DC", "#3F62F0"
red_, cream_, blue_ = dict(tex="skin", c2="#B71C40", ts=1.6), dict(tex="skin", c2="#F6CB92", ts=1.6), dict(tex="skin", c2="#2A2FA8", ts=1.6)
TILT, CC = -38, Vector((0, -0.7, 5.15))
_t = Euler((rad(TILT), 0, 0)).to_matrix()
_mouth, _hinge = CC + _t @ Vector((0, 0, 3.9)), CC + _t @ Vector((0, -5.1, 4.6))


@gate([0, round(_mouth.y, 2), round(_mouth.z, 2)], 3.5, "up", tuple(_hinge), {"kind": "hinge", "axis": "x", "open": 104}, 1.5)
def GateCarnival(m):
    n = 16
    with moved(m, loc=CC, rot=(TILT, 0, 0)):
        prof = [(0, -5.0), (1.5, -4.9), (3.0, -4.0), (3.8, -2.3), (3.95, 3.0), (3.7, 3.0), (3.5, 3.4), (3.5, 0.0), (0, -0.1)]
        m.lathe((0, 0, 0), prof, BLUE, sides=n, smooth=False, **blue_)
        panels(m, [(3.85, -2.0), (3.92, 0.7)], n, [RED, CREAM], lift=0.05, c2s=["#B71C40", "#F6CB92"], tex="skin", ts=1.6)
        hoop(m, [(ngon(n, 4.2), -2.5), (ngon(n, 4.2), -1.8), (ngon(n, 3.6), -1.8), (ngon(n, 3.6), -2.5)], GOLD, **gold_)
        hoop(m, [(ngon(n, 4.6), 2.8), (ngon(n, 5.0), 3.1), (ngon(n, 5.0), 3.8), (ngon(n, 4.8), 4.0), (ngon(n, 3.5), 4.0), (ngon(n, 3.5), 2.8)], GOLD, **gold_)
        for i in range(0, n, 2):  # light bulbs on the muzzle
            m.ball((*polar(5.0, 360 * (i + 0.5) / n), 3.45), 0.36, "#FFF7A8", detail=1, smooth=False, tex="glow")
        m.lathe((0, 0, -5.4), [(0, -0.75), (0.75, -0.5), (0.95, 0.1), (0.5, 0.7)], GOLD, sides=8, smooth=False, **gold_)
        panels(m, [(3.5, 0.3), (3.5, 3.9)], n, ["#FF7FB4", "#F0559A"], inside=True, lift=0.03, tex="glow")
        vortex(m, (0, 0, 0.6), 3.52, ("#F0408C", "#FF8A2C", "#FFFFE0", "#FFE04A"), n=n, deep=0.5)
        for a, z, r in ((90, 1.35, 1.25),):  # big star on the front
            with moved(m, loc=(0, 3.95, -0.55), rot=(-88, 0, 0)):
                star3(m, (0, 0, -0.1), 1.5, 0.5, GOLD, rot=(0, 0, 180), k=0.5, **gold_)
        for i in range(n):
            if i % 2 == 0:
                onface(m, (3.93, 1.0), (3.95, 2.9), n, i, [(u * 1.05, 0.5 + v * 0.42) for u, v in starpoly(1, k=0.45)], "#FFFBE8", tex="glow")
        # fuse with a spark
        m.tube([(0, -2.9, -3.8), (0, -4.4, -3.6), (0.5, -5.2, -2.3), (0.1, -5.6, -1.1)], [0.42, 0.3, 0.26, 0.24], CREAM, sides=4, **cream_)
        star3(m, (0.1, -5.6, -1.0), 1.0, 0.6, "#FFE04A", rot=(90, 0, 0), n=6, tex="glow")
        star3(m, (0.1, -5.6, -1.0), 1.0, 0.6, "#FFE04A", rot=(-90, 0, 0), n=6, tex="glow")
        panels(m, [(3.92, 0.6), (3.93, 1.0)], n, [GOLD], lift=0.08, **gold_)
        for s in (-1, 1):
            m.box((s * 1.4, -5.05, 4.05), (0.7, 0.6, 0.6), GOLD, bevel=0, **gold_)
    for s in (-1, 1):
        wheel(m, (s * 5.5, -1.4, 3.1), 3.1, 1.1, RED, GOLD, n=10, hubc2="#C85F1C", **red_)
        # carriage beam to the ground
        sweep(m, [[(s * 4.6 + dx, y + dy, z + dz) for dx, dy, dz in ((-0.45, 0, -0.6), (0.45, 0, -0.6), (0.45, 0, 0.6), (-0.45, 0, 0.6))] for y, z in ((0.6, 3.2), (-2.4, 3.3), (-7.8, 0.6))], BLUE, **blue_)
    hexbar(m, (-6.3, -1.4, 3.1), (6.3, -1.4, 3.1), 0.55, GOLD, sides=6, **gold_)
    m.box((0, -7.2, 0.7), (10.6, 1.3, 1.2), RED, bevel=0.2, **red_)
    m.piece("Extra", joint=m.joint)
    with moved(m, loc=CC, rot=(TILT, 0, 0)):
        prof = [(4.6, 4.05), (4.6, 4.45), (3.3, 5.35), (0, 5.85)]
        m.lathe((0, 0, 0), prof[:1] + [(4.6, 4.3)] + [(3.3, 5.2), (0, 5.7)], RED, sides=n, smooth=False, **red_)
        under(m, 4.02, 0, 3.4, "#FFE04A", tex="skin", c2="#FF8A2C")
        under(m, 4.0, 0, 1.6, BLUE, **blue_)
        hoop(m, [(ngon(n, 4.75), 4.04), (ngon(n, 4.75), 4.5), (ngon(n, 4.3), 4.5), (ngon(n, 4.3), 4.04)], GOLD, **gold_)
        star3(m, (0, 0, 5.0), 3.3, 1.25, CREAM, k=0.5, tex="skin", c2="#FFD27A", ts=1.6)
        m.ball((0, 0, 6.35), 0.6, "#FFF7A8", detail=1, smooth=False, tex="glow")
        for s in (-1, 1):
            m.box((s * 1.4, -4.6, 4.7), (0.7, 1.0, 0.35), GOLD, bevel=0, **gold_)


@ride
def RideCarnival(m):
    def egg(k, dy=0.0):
        return [(x * k, y * k + dy) for x, y in ((-1.7, -2.6), (1.7, -2.6), (2.45, -1.6), (2.5, 0.8), (1.8, 2.5), (0.7, 3.1), (-0.7, 3.1), (-1.8, 2.5), (-2.5, 0.8), (-2.45, -1.6))]
    hoop(m, [(egg(0.98), 0.0), (egg(1.08), 0.35), (egg(1.08), 0.95), (egg(0.98), 1.2), (egg(0.8), 1.2), (egg(0.8), 0.0)], "#4A3A78", tex="skin", c2="#2E2456")
    sheets(m, [[(x, y, 0.05) for x, y in egg(0.82)]], "#3A2A5C", up=lambda c: (0, 0, -1), tex="skin")
    cock = [(-1.45, -1.6), (1.45, -1.6), (1.6, -1.0), (1.6, 0.5), (1.4, 1.2), (0.7, 1.35), (-0.7, 1.35), (-1.4, 1.2), (-1.6, 0.5), (-1.6, -1.0)]
    hoop(m, [(egg(0.93), 1.0), (egg(0.9), 1.9), (egg(0.74, 0), 2.35), (cock, 2.4), (cock, 1.0)], RED, **red_)
    chunk(m, cock, 1.0, 1.5, CREAM, ch=0.1, drop=0.1, **cream_)
    m.box((0, -1.75, 2.6), (2.9, 0.7, 2.0), CREAM, rot=(10, 0, 0), bevel=0.25, **cream_)
    sweep(m, [[(-0.4, y, z), (0.4, y, z), (0.4, y - 0.05, z + 0.12), (-0.4, y - 0.05, z + 0.12)] for y, z in ((1.4, 2.36), (2.3, 2.33), (2.82, 1.88))], CREAM, **cream_)
    m.torus((0, 1.25, 2.75), 0.62, 0.14, "#4A3A78", rot=(55, 0, 0), sides=8, ring=4, tex="skin", c2="#2E2456")
    hexbar(m, (0, 1.6, 2.2), (0, 1.25, 2.75), 0.14, GOLD, sides=4, **gold_)
    for s in (-1, 1):
        m.ball((s * 1.15, 2.6, 1.75), 0.45, "#FFF7A8", detail=1, tex="glow")
    hexbar(m, (0, -2.25, 1.6), (0, -2.45, 5.2), 0.13, GOLD, sides=5, **gold_)
    with moved(m, loc=(0, -2.45, 5.5), rot=(-90, 0, 0)):
        star3(m, (0, 0, 0), 0.8, 0.3, "#FFE04A", rot=(0, 0, 180), tex="glow")
        star3(m, (0, 0, 0), 0.8, 0.3, "#FFE04A", rot=(180, 0, 0), tex="glow")


# ---------------------------------------------------------------------- Teapot
CHINA, china_ = "#F8FBFF", dict(tex="plain", c2="#C9D8F6")
COB, cob_ = "#2F5FD0", dict(tex="plain", c2="#1E3A9C")
ROSE, rose_ = "#FF9BB5", dict(tex="skin", c2="#F0608E", ts=2)
gold2_ = dict(tex="metal", c2="#D98A1E")


def flower(m, r, color=ROSE, mid="#FFC93C", n=5, **kw):
    """Flat blossom on up = 0 (move it into place)."""
    for i in range(n):
        a = 90 + 360 * i / n
        decal(m, [polar(r * 0.12, a), polar(r * 0.75, a - 27), polar(r, a - 9), polar(r, a + 9), polar(r * 0.75, a + 27)], 0.02, color, **(kw or rose_))
    decal(m, ngon(7, r * 0.3), 0.04, mid, tex="skin", c2="#D98A1E")


@gate([0, 0, 7.3], 3.6, "up", (0, -4.75, 7.45), {"kind": "hinge", "axis": "x", "open": 105}, 1.9)
def GateTeapot(m):
    n = 16
    drum(m, 0, 0, [(4.4, 0), (4.4, 0.35), (3.5, 1.0)], GOLD, n=n, **gold2_)
    prof = [(0, 0.8), (3.5, 0.8), (5.3, 2.3), (5.75, 3.9), (5.2, 5.4), (4.2, 6.4), (4.0, 6.6), (3.6, 6.6), (3.6, 3.2), (0, 3.1)]
    m.lathe((0, 0, 0), prof, CHINA, sides=n, smooth=False, **china_)
    drum(m, 0, 0, [(3.6, 0.8), (5.36, 2.25), (5.42, 2.5)], COB, n=n, **cob_)
    hoop(m, [(ngon(n, 4.35), 6.3), (ngon(n, 4.55), 6.6), (ngon(n, 4.55), 7.1), (ngon(n, 4.35), 7.3), (ngon(n, 3.6), 7.3), (ngon(n, 3.6), 6.3)], GOLD, **gold2_)
    for i in range(n):  # blue diamonds high up, pink drops between them
        if i in (3, 4, 11, 12, 0, 15, 7, 8):
            continue
        onface(m, (5.2, 5.4), (4.2, 6.4), n, i, [(0, 0.1), (0.55, 0.5), (0, 0.9), (-0.55, 0.5)], COB, **cob_)
        if i not in (2, 5, 10, 13):
            onface(m, (5.75, 3.9), (5.2, 5.4), n, i, [(0, 0.15), (0.5, 0.5), (0, 0.85), (-0.5, 0.5)], ROSE, **rose_)
    panels(m, [(3.6, 3.5), (3.6, 7.1)], n, ["#FFB04A", "#F59A3C"], inside=True, lift=0.03, tex="glow")
    vortex(m, (0, 0, 3.7), 3.62, ("#E8762A", "#FFA63C", "#FFFBE0", "#FFE9A8"), n=n, deep=0.5)
    for s in (1, -1):  # flower medal front and back
        with moved(m, loc=(0, s * 5.35, 4.0), rot=(-s * 90, 0, 0)):
            m.lathe((0, 0, -0.5), [(2.2, 0), (2.2, 0.75), (1.95, 0.95)], GOLD, sides=12, smooth=False, **gold2_)
            decal(m, ngon(12, 1.8), 0.48, CHINA, **china_)
            with moved(m, loc=(0, 0, 0.5)):
                flower(m, 1.6)
    # spout to the left, handle to the right
    m.tube([(-4.6, 0, 2.6), (-6.2, 0, 3.4), (-6.7, 0, 5.4), (-7.6, 0, 7.4)], [1.7, 1.25, 0.95, 0.8], CHINA, sides=8, smooth=False, **china_)
    m.tube([(-7.2, 0, 6.75), (-7.65, 0, 7.5)], [1.02, 1.08], GOLD, sides=8, curve=False, smooth=False, **gold2_)
    sheets(m, [[tuple(Vector((-7.68, 0, 7.55)) + Vector((0.86 * math.cos(rad(a)) * 0.72, math.sin(rad(a)) * 0.72, 0.51 * math.cos(rad(a)) * 0.72))) for a in range(0, 360, 45)]], "#E8762A", up=lambda c: (-0.5, 0, 0.86), tex="glow")
    m.tube([(4.7, 0, 5.4), (6.5, 0, 6.6), (7.7, 0, 5.4), (7.4, 0, 3.4), (5.2, 0, 2.3)], [0.5, 0.6, 0.62, 0.55, 0.45], COB, sides=6, smooth=False, **cob_)
    m.ball((6.7, 0, 6.7), 0.6, GOLD, detail=1, smooth=False, **gold2_)
    for s in (-1, 1):
        m.box((s * 1.2, -4.75, 6.95), (0.7, 0.6, 0.5), COB, bevel=0, **cob_)
    m.piece("Extra", joint=m.joint)
    m.lathe((0, 0, 0), [(4.2, 7.36), (4.2, 7.65), (3.9, 7.9), (2.6, 8.8), (1.0, 9.3), (0, 9.35)], CHINA, sides=n, smooth=False, **china_)
    panels(m, [(4.2, 7.36), (4.2, 7.65), (3.9, 7.9)], n, [COB], lift=0.05, **cob_)
    for i in range(0, n, 2):
        onface(m, (3.9, 7.9), (2.6, 8.8), n, i, [(0, 0.1), (0.7, 0.5), (0, 0.95), (-0.7, 0.5)], ROSE if i % 4 else COB, **(rose_ if i % 4 else cob_))
    under(m, 7.33, 2.6, 3.3, COB, **cob_)
    under(m, 7.33, 0, 1.5, ROSE, **rose_)
    m.lathe((0, 0, 9.2), [(1.1, 0), (0.5, 0.35), (1.15, 1.1), (1.0, 1.75), (0, 2.1)], GOLD, sides=8, smooth=False, **gold2_)
    for s in (-1, 1):
        m.box((s * 1.2, -4.3, 7.75), (0.7, 1.1, 0.35), GOLD, bevel=0, **gold2_)


@ride
def RideTeapot(m):
    n = 12
    m.lathe((0, 0, 0), [(1.5, 0), (2.95, 0.55), (2.95, 0.75), (1.4, 0.5)], CHINA, sides=n, smooth=False, **china_)
    ringpaint(m, 0, 0, 0.74, 2.5, 2.9, GOLD, n=n, lift=0.02, **gold2_)
    prof = [(0, 0.5), (1.3, 0.5), (2.0, 1.2), (2.4, 2.2), (2.55, 3.1), (2.2, 3.1), (2.05, 1.7), (0, 1.7)]
    m.lathe((0, 0, 0), prof, ROSE, sides=n, smooth=False, **rose_)
    hoop(m, [(ngon(n, 2.68), 2.85), (ngon(n, 2.68), 3.2), (ngon(n, 2.15), 3.2), (ngon(n, 2.15), 2.85)], GOLD, **gold2_)
    for i in range(0, n):
        onface(m, (2.0, 1.2), (2.4, 2.2), n, i, [(0, 0.0), (0.6, 0.5), (0, 1.0), (-0.6, 0.5)], CHINA, **china_)
    drum(m, 0, 0, [(2.1, 1.5), (2.05, 1.75), (1.75, 1.9)], COB, n=n, tex="cloth", c2="#1E3A9C")
    with moved(m, loc=(0, 0, 1.9)):
        flower(m, 1.35, CHINA, **china_)
    # handle at the back, sugar and a spoon on the saucer
    m.tube([(0, -2.3, 2.7), (0, -3.6, 2.8), (0, -3.6, 1.6), (0, -2.0, 1.3)], [0.3, 0.32, 0.3, 0.26], COB, sides=5, smooth=False, **cob_)
    m.box((2.25, 1.3, 1.0), (0.75, 0.75, 0.75), CHINA, rot=(0, 0, 25), bevel=0.08, **china_)
    hexbar(m, (-1.4, 2.9, 0.95), (-2.75, 0.4, 0.95), 0.13, GOLD, sides=4, **gold2_)
    m.ball((-1.2, 3.1, 0.98), (0.5, 0.65, 0.2), GOLD, rot=(0, 0, 28), detail=1, smooth=False, **gold2_)


# ---------------------------------------------------------------------- Lab
WHITE, white_ = "#F4F7FF", dict(tex="skin", c2="#C9D0F0", ts=1.6)
NAVY, navy_ = "#3E3888", dict(tex="skin", c2="#28235C", ts=1.6)
PURP, purp_ = "#8A5CFF", dict(tex="goo", c2="#4A22CC", ts=1.6)
AMB, amb_ = "#FFB92E", dict(tex="metal", c2="#F0701E", ts=1.6)
TOX = ("#22B860", "#74EC3A", "#FFFFE0", "#E4FF6A")


@gate([0, 4.3, 5.0], 3.6, "front", (0, 4.65, 5.0), {"kind": "slide", "by": [0, 0, 8.2]}, 1.3)
def GateLab(m):
    n, y, cz = 12, -1.4, 5.0
    drum(m, 0, 0, [(8.0, 0), (8.0, 0.5), (7.6, 0.8)], NAVY, n=12, turn=15, **navy_)
    ringpaint(m, 0, 0, 0.8, 6.7, 7.2, AMB, n=12, lift=0.02, turn=15, tex="glow")
    # round capsule
    prof = [(5.3, 0.7), (5.3, 9.0), (4.6, 10.0), (3.0, 10.7)]
    drum(m, 0, y, prof, WHITE, n=n, turn=15, **white_)
    carve(m, ngon(8, 4.25, 0, cz, 22.5), -0.4, 12)
    ry(m, [(5.0, -0.6), (5.0, 3.6), (4.6, 4.2), (3.9, 4.2), (3.9, -0.6)], 8, (0, cz), AMB, turn=22.5, **amb_)
    a8 = [polar(3.9, 22.5 + 45 * i, 0, cz) for i in range(8)]
    for k, col in enumerate(("#A4F060", "#6CD84A")):
        sheets(m, [[(a8[i][0], -0.3, a8[i][1]), (a8[(i + 1) % 8][0], -0.3, a8[(i + 1) % 8][1]), (a8[(i + 1) % 8][0], 3.4, a8[(i + 1) % 8][1]), (a8[i][0], 3.4, a8[i][1])] for i in range(k, 8, 2)], col, up=lambda c: (-c.x, 0, cz - c.z), tex="glow")
        last(m).data.transform(Matrix.Translation((0, 0, cz)) @ Matrix.Diagonal((0.99, 1, 0.99, 1)) @ Matrix.Translation((0, 0, -cz)))
    wall(m, a8, -0.45, TOX[0], tex="glow")
    vortex(m, (0, 0.35, cz), 3.6, TOX, out="y", n=16)
    # coils wind round the back and up to the big spark ball
    for z in (2.2, 4.4, 6.6, 8.8):
        arc = [(*polar(5.5, a, 0, y), z) for a in range(150, 391, 40)]
        m.tube(arc, 0.42, PURP, sides=5, curve=False, **purp_)
    for i, z in enumerate((10.7, 11.5, 12.3)):
        m.lathe((0, y, z), [(2.5 - i * 0.45, 0), (2.8 - i * 0.45, 0.28), (2.5 - i * 0.45, 0.56), (1.2, 0.8)], (PURP, AMB, PURP)[i], sides=10, smooth=False, **(purp_, amb_, purp_)[i])
    m.lathe((0, y, 14.5), [(0, -1.6), (1.13, -1.13), (1.6, 0), (1.13, 1.13), (0, 1.6)], "#B8FF5A", sides=10, tex="glow")
    m.torus((0, y, 14.5), 1.75, 0.28, WHITE, rot=(0, 0, 0), sides=10, ring=4, **white_)
    # side coils with lamps
    for s in (-1, 1):
        x, yy = s * 6.5, 2.0
        hexbar(m, (x, yy, 0.6), (x, yy, 5.4), 0.55, WHITE, sides=6, **white_)
        for i, z in enumerate((1.7, 2.8, 3.9, 5.0)):
            r = 1.25 - 0.13 * i
            m.lathe((x, yy, z), [(r * 0.8, -0.25), (r, 0), (r * 0.8, 0.25)], (AMB, PURP)[i % 2], sides=8, smooth=False, **(amb_, purp_)[i % 2])
        m.ball((x, yy, 6.4), 0.95, "#4FC4FF", detail=1, tex="glow")
        m.tube([(x, yy - 0.8, 1.2), (x * 1.02, -1.6, 1.0), (x * 0.92, -4.0, 1.8), (s * 4.2, -4.6, 2.8)], 0.32, "#4FB4FF", sides=4, tex="skin", c2="#2A62E0")
        # rails
        m.box((s * 4.95, 3.9, 6.2), (0.6, 0.8, 11.4), WHITE, bevel=0, **white_)
        m.box((s * 4.6, 2.2, 9.6), (0.5, 3.6, 0.6), AMB, bevel=0, **amb_)
    m.piece("Extra", joint=m.joint)
    o = lambda r: ngon(8, r, 0, cz, 22.5)
    yblock(m, [(o(4.1), 4.3), (o(4.35), 4.45), (o(4.35), 4.75), (o(3.9), 5.0)], WHITE, **white_)
    wall(m, o(3.45), 5.03, "#8CDCFF", tex="glow")
    wall(m, [(-3.18, 3.7), (3.18, 3.7), (3.18, 5.2), (1.6, 4.75), (0, 5.3), (-1.5, 4.9), (-3.18, 5.4)], 5.06, "#7CF04A", tex="glow")
    wall(m, [(-3.18, 3.75), (-1.32, 1.85), (1.32, 1.85), (3.18, 3.75)], 5.06, "#7CF04A", tex="glow")
    for x, z, r in ((-1.6, 6.3, 0.42), (0.6, 6.9, 0.3), (1.7, 6.0, 0.5), (-0.6, 3.4, 0.45), (1.3, 3.0, 0.3)):
        wall(m, ngon(7, r, x, z), 5.09, "#E8FFB0" if z < 4 else "#E8FAFF", tex="glow")
    for s in (-1, 1):
        m.box((s * 4.55, 4.65, cz), (0.9, 0.45, 2.2), AMB, bevel=0, **amb_)


@ride
def RideLab(m):
    n = 14
    m.lathe((0, 0, 0.35), [(0, 0), (1.6, 0), (2.7, 0.35), (2.85, 0.6), (2.85, 1.35), (2.45, 1.35), (2.4, 0.9), (0, 0.9)], "#BFE8FF", sides=n, smooth=False, tex="crystal", c2="#6AB4F4")
    drum(m, 0, 0, [(2.42, 1.1), (2.4, 1.3)], "#74E83A", n=n, tex="goo", c2="#1FB35A", ts=1.2)
    for x, y, r, c in ((-1.1, 0.9, 0.5, "#FFE95A"), (1.2, 1.1, 0.38, "#FF7FC4"), (0.9, -1.2, 0.55, "#B48CFF"), (-1.2, -1.0, 0.35, "#FF7FC4"), (0.1, 1.7, 0.28, "#FFE95A")):
        spot(m, x, y, 1.3, r, c, n=8, lift=0.02, tex="glow")
        spot(m, x, y, 1.3, r * 0.5, "#FFFFFF", n=6, lift=0.04, tex="glow")
    for a in (45, 135, 225, 315):
        x, y = polar(3.05, a)
        m.lathe((x, y, 0), [(0.45, 0.15), (0.8, 0.35), (0.8, 0.95), (0.45, 1.25)], PURP, sides=8, smooth=False, **purp_)
        drum(m, x, y, [(0.6, 0.0), (0.7, 0.3)], "#FFE95A", n=8, tex="glow")
        spot(m, x, y, 1.25, 0.32, AMB, n=6, lift=0.02, tex="glow")
    # sample loop as a nose
    m.tube([(0, 2.6, 1.1), (0, 3.3, 1.5), (0, 3.4, 2.4)], 0.14, WHITE, sides=5, **white_)
    m.ball((0, 3.4, 2.65), 0.38, "#FF7FC4", detail=1, tex="glow")


# ---------------------------------------------------------------------- Topsy
TV, tv_ = "#A874FF", dict(tex="skin", c2="#6A35D8", ts=1.8)
TY, ty_ = "#FFD23F", dict(tex="metal", c2="#F0901E", ts=1.5)
TT, tt_ = "#2FCFC0", dict(tex="wood", c2="#1590A8", ts=1.5)
TC, tc_ = "#FFF6E4", dict(tex="skin", c2="#EBCFAE", ts=1.8)
DOOR = [(-3.7, 1.35), (-2.5, 0.75), (2.3, 0.95), (3.65, 1.8), (4.5, 9.9), (-3.7, 8.2)]


@gate([0, 3.3, 5.0], 3.6, "front", (-3.75, 3.35, 5.0), {"kind": "hinge", "axis": "z", "open": 135}, 0.2)
def GateTopsy(m):
    o = ccw([(-5.9, 0.9), (-3.4, 0.0), (3.2, 0.0), (5.2, 1.1), (7.2, 12.6), (-6.3, 9.8)])
    i = ccw([(x + (0.12 if x > 0 else -0.12), z + (0.12 if z > 5 else -0.12)) for x, z in DOOR])
    k = lambda p, t: [(a + (c - a) * t, b + (d - b) * t) for (a, b), (c, d) in zip(p, i)]
    # thick picture frame, purple with a yellow inner lip
    yhoop(m, [(o, 0.6), (o, 2.9), (k(o, 0.3), 3.7), (k(o, 0.62), 3.2), (k(o, 0.62), 0.6)], TV, **tv_)
    yhoop(m, [(k(o, 0.58), 0.6), (k(o, 0.58), 3.5), (k(o, 0.8), 3.75), (i, 3.4), (i, 0.6)], TY, **ty_)
    # room behind it: a box that grows narrower
    b = lambda s, y: ([(x * s, 5 + (z - 5) * s) for x, z in o], y)
    yhoop(m, [b(0.95, 0.8), b(0.92, -2.6), ([(x, z) for x, z in i], -2.6), ([(x, z) for x, z in i], 0.8)], TC, **tc_)
    yblock(m, [b(0.92, -2.55), b(0.65, -3.4)], TC, **tc_)
    cx, cz2 = 0.0, 5.0
    q = i
    for s, col in ((0, "#FF8FBE"), (1, "#F56AA8")):
        sheets(m, [[(q[j][0], -0.6, q[j][1]), (q[(j + 1) % 6][0], -0.6, q[(j + 1) % 6][1]), (q[(j + 1) % 6][0], 3.0, q[(j + 1) % 6][1]), (q[j][0], 3.0, q[j][1])] for j in range(s, 6, 2)], col, up=lambda c: (-c.x, 0, 5 - c.z), tex="glow")
        last(m).data.transform(Matrix.Translation((0, 0, 5)) @ Matrix.Diagonal((0.99, 1, 0.99, 1)) @ Matrix.Translation((0, 0, -5)))
    wall(m, i, -0.5, "#7A3CF0", tex="glow")
    vortex(m, (0.05, 0.3, 4.85), 3.7, ("#A24CF8", "#FF6FB8", "#FFFBE0", "#FFE04A"), out="y", n=14, arms=3, bend=230)
    # frame corners: fat curls
    for x, z, s in ((-6.1, 9.8, 1), (6.9, 12.4, -1), (5.1, 0.9, -1), (-5.6, 0.9, 1)):
        m.lathe((x, 3.1, max(z, 1.35)), [(1.35, -0.7), (1.35, 0.5), (0.9, 0.95)], TY, rot=(-90, 0, 0), sides=9, smooth=False, **ty_)
        spr = [polar(1.0 - 0.13 * t, 90 * t * s, x, max(z, 1.35)) for t in range(7)]
        wall(m, ngon(7, 0.62, x, max(z, 1.35)), 4.1, "#F0604E", tex="skin", c2="#B0344C")
    # the doorstep and its lamps are on top, upside down
    for j, (w, z, d) in enumerate(((7.4, 11.75, 2.8), (10.0, 12.65, 3.8))):
        with moved(m, loc=(0.5, 0.6, z), rot=(0, -11.7, 0)):
            m.box((0, 0, 0), (w, d, 1.0), ("#D8C0FF", TC)[j], bevel=0.14, **tc_)
            if j:
                for t, x0 in ((0, -2.7), (180, 2.7)):  # curls painted on the sole of the step
                    pth = [polar(1.45 - 0.17 * q, t + 75 * q, x0, 0) for q in range(8)]
                    ribbon(m, pth, [0.4] * 7 + [0.2], 0.54, TV, tex="skin", c2="#6A35D8")
                for s in (-1, 1):
                    m.lathe((s * 4.2, 0, 0.4), [(0.55, 0), (0.3, 0.35), (0.3, 0.7), (1.0, 1.0), (0.8, 2.3), (0.35, 2.6)], TY, sides=7, smooth=False, **ty_)
                    m.lathe((s * 4.2, 0, 0), [(1.1, 1.5), (0.92, 2.55)], "#FFF6B0", sides=7, smooth=False, tex="glow")
    for s in (-1, 1):
        sweep(m, [[(s * 4.7 + dx, y + dy, z) for dx, dy in ((-0.6, -0.6), (0.6, -0.6), (0.6, 0.6), (-0.6, 0.6))] for y, z in ((-0.6, 6.5), (-6.6, 0.0))], TT, **tt_)
    m.piece("Extra", joint=m.joint)
    d = ccw(DOOR)
    yblock(m, [(d, 2.75), (d, 3.2), (inset(d, 0.14), 3.35)], TT, **tt_)
    up = lambda pts, col, y=3.4, **kw: wall(m, pts, y, col, **kw)
    for q, y, col in (([(-2.9, 1.7), (3.0, 1.9), (3.5, 8.9), (-2.9, 7.6)], 2.72, "#1FA8B8"), ([(-2.3, 2.4), (2.4, 2.5), (2.8, 8.0), (-2.3, 7.0)], 2.69, "#5FF0DC")):
        sheets(m, [[(x, y, z) for x, z in q]], col, up=lambda c: (0, -1, 0), tex="wood", c2="#127A98")
    # panels, fan light at the bottom (the door stands on its head)
    for poly in ([(-2.9, 5.4), (-0.2, 5.5), (-0.2, 7.9), (-2.9, 7.7)], [(0.45, 5.5), (3.2, 5.6), (3.4, 8.3), (0.45, 8.0)]):
        up(poly, "#1FA8B8", tex="wood", c2="#127A98")
        up(inset(ccw(poly), 0.35), "#5FF0DC", y=3.44, tex="wood", c2="#2FCFC0")
    fan = [(-2.9, 3.6), (-2.4, 1.6), (-0.2, 1.3), (2.0, 1.6), (2.8, 3.7)]
    up(fan, TY, **ty_)
    c = (0.0, 3.45)
    P = [(-2.6, 3.4), (-2.15, 1.85), (-0.15, 1.6), (1.85, 1.9), (2.5, 3.45)]
    for a, b2 in zip(P, P[1:]):
        t = [Vector(c).lerp(Vector(a), 0.95), Vector(c).lerp(Vector(b2), 0.95), Vector(c)]
        mid = sum(t, Vector((0, 0))) / 3
        up([tuple(mid + (p - mid) * 0.82) for p in t], "#FFF6B0", y=3.44, tex="glow")
    m.lathe((2.75, 3.3, 4.75), [(0.25, 0), (0.25, 0.35), (0.6, 0.6), (0.6, 0.95), (0.2, 1.2)], "#F0604E", rot=(-90, 0, 0), sides=8, smooth=False, tex="skin", c2="#B0344C")


@ride
def RideTopsy(m):
    n = 8
    # canopy: two skins make it solid, ribs end in little balls
    out = [(3.0, 4.4), (2.5, 5.4), (1.4, 6.2), (0.05, 6.5)]
    inn = [(3.0, 4.4), (2.3, 5.05), (1.3, 5.75), (0.05, 6.0)]
    cols, c2s = [TV, TC], ["#6A35D8", "#EBCFAE"]
    with moved(m, rot=(0, 0, 22.5)):
        panels(m, out, n, cols, c2s=c2s, roof=True, tex="cloth", ts=1.2)
        for q in m.pieces["Body"]["parts"][-2:]:
            pass
        P = lambda r, z, i: (*polar(r, 360 * i / n), z)
        sheets(m, [[P(*a, i), P(*a, i + 1), P(*b, i + 1), P(*b, i)] for i in range(n) for a, b in zip(inn, inn[1:])], "#FF9CC2", up=lambda c: (0, 0, -1), tex="cloth", c2="#D8509A")
        for i in range(n):
            m.ball(P(3.02, 4.38, i), 0.2, TY, detail=1, smooth=False, **ty_)
            sheets(m, [[P(3.0, 4.4, i), P(2.86, 3.93, i + 0.5), P(3.0, 4.4, i + 1)]], cols[i % 2], up=lambda c: (c.x, c.y, 0), tex="cloth", c2=c2s[i % 2])
            sheets(m, [[P(2.98, 4.4, i), P(2.84, 3.93, i + 0.5), P(2.98, 4.4, i + 1)]], "#FF9CC2", up=lambda c: (-c.x, -c.y, 0), tex="cloth", c2="#D8509A")
    m.lathe((0, 0, 6.4), [(0.35, 0), (0.45, 0.25), (0.15, 0.6), (0, 1.1)], TY, sides=6, smooth=False, **ty_)
    hexbar(m, (0, 0, 0.3), (0, 0, 6.2), 0.16, TY, sides=6, **ty_)
    for a in (0, 90, 180, 270):
        hexbar(m, (0, 0, 3.4), (*polar(1.9, a + 22.5), 5.15), 0.07, TY, sides=3, **ty_)
    # handle: an anchor shaped double crook
    m.tube([(-1.45, 0, 1.0), (-1.3, 0, 0.35), (-0.6, 0, 0.19), (0.6, 0, 0.19), (1.3, 0, 0.35), (1.45, 0, 1.0)], [0.2, 0.2, 0.19, 0.19, 0.2, 0.2], "#F0604E", sides=6, tex="skin", c2="#B0344C")
    for s in (-1, 1):
        m.ball((s * 1.45, 0, 1.1), 0.28, TY, detail=1, smooth=False, **ty_)


# ---------------------------------------------------------------------- Music
WOOD, mwood_ = "#D8844A", dict(tex="wood", c2="#8E4428", ts=1.4)
MRED, mred_ = "#EE3F54", dict(tex="skin", c2="#B41E58", ts=1.6)
VINYL, vinyl_ = "#4A4070", dict(tex="skin", c2="#2E2650", ts=1.6)


def record(m, z, r, h, n, label, x=0.0, y=0.0):
    """Vinyl disc with shiny grooves and a star label."""
    drum(m, x, y, [(r, z), (r, z + h * 0.7), (r - 0.12, z + h)], VINYL, n=n, **vinyl_)
    t = z + h
    for q, c in ((0.9, "#6A5EA0"), (0.72, "#5E5292"), (0.55, "#6A5EA0")):
        ringpaint(m, x, y, t, r * q - 0.12, r * q, c, n=n, lift=0.02, tex="skin", c2="#4A4070")
    for a in (35, 215):  # shine
        decal(m, [polar(r * 0.45, a, x, y), polar(r * 0.94, a - 9, x, y), polar(r * 0.94, a + 9, x, y)], t + 0.03, "#A79AE0", tex="glow")
    decal(m, ngon(n, r * 0.42, x, y), t + 0.045, label, **mred_)
    decal(m, starpoly(r * 0.3, x, y), t + 0.06, "#FFE27A", tex="glow")


@gate([0, 6.2, 5.3], 4.0, "front", (0, -4.2, 6.9), {"kind": "spin", "axis": "z"}, 1.2)
def GateMusic(m):
    n, cz = 16, 5.3
    # wooden cabinet
    chunk(m, octo(11.6, 1.0, 9.0, 0, -4.0), 0, 0.9, GOLD, ch=0.25, drop=0.3, **gold_)
    chunk(m, octo(10.4, 0.9, 7.9, 0, -4.0), 0.8, 5.9, WOOD, ch=0.2, drop=0.2, **mwood_)
    chunk(m, octo(11.2, 1.0, 8.7, 0, -4.0), 5.7, 6.5, GOLD, ch=0.2, drop=0.25, **gold_)
    decal(m, octo(9.6, 0.8, 7.2, 0, -4.0), 6.52, "#8E4428", tex="wood", c2="#6A2E24")
    for s in (-1, 1):  # side panels with notes of gold
        sheets(m, [[(s * 5.24, -4 + a, 3.4 + b) for a, b in rect(4.8, 3.2)]], GOLD, up=lambda c, s=s: (s, 0, 0), **gold_)
        sheets(m, [[(s * 5.28, -4 + a, 3.4 + b) for a, b in rect(4.0, 2.4)]], MRED, up=lambda c, s=s: (s, 0, 0), **mred_)
    # horn: a big flower, low and to the front
    wave = 0.13
    out = [(2.4, -0.75), (3.8, 0.4), (4.15, 3.0), (4.4, 5.0), (5.0, 6.6), (5.0, 7.0)]
    inn = [(3.65, 1.4), (3.7, 3.4), (4.0, 5.2), (4.75, 6.75), (5.0, 7.0)]
    bm = bmesh.new()
    P = lambda r, y, i: (*(lambda p: (p[0], y, p[1]))(polar(r * (1 + (wave if i % 2 else -0.02) * max(0, (y - 4.4) / 2.6)), 360 * (i + 0.5) / n, 0, cz)),)
    loop = out + inn[-2::-1]
    rows = [[bm.verts.new(P(r, y, i)) for i in range(n)] for r, y in loop]
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    m._add(bm, (0, 0, 0), (0, 0, 0), GOLD, smooth=False, **gold_)
    sheets(m, [[P(2.4, -0.75, i) for i in range(n)]], GOLD, up=lambda c: (0, -1, 0), **gold_)
    for k, (col, c2) in enumerate(((MRED, "#B41E58"), (MRED, "#B41E58"), ("#FFF5E0", "#F2CFA0"), ("#FFF5E0", "#F2CFA0"))):
        sheets(m, [[P(r0 - 0.04, y0 + 0.03, i), P(r0 - 0.04, y0 + 0.03, i + 1), P(r1 - 0.04, y1 + 0.03, i + 1), P(r1 - 0.04, y1 + 0.03, i)] for i in range(k, n, 4) for (r0, y0), (r1, y1) in zip(inn[1:3], inn[2:4])], col, up=lambda c: (-c.x, 0.6, cz - c.z), tex="skin", c2=c2, ts=1.6)
    sheets(m, [[P(3.62, 1.4, i), P(3.62, 1.4, i + 1), P(3.67, 3.4, i + 1), P(3.67, 3.4, i)] for i in range(n)], "#FF8A4A", up=lambda c: (-c.x, 0, cz - c.z), tex="glow")
    vortex(m, (0, 2.2, cz), 3.68, ("#F0407C", "#FF8A3C", "#FFFFE0", "#FFE04A"), out="y", n=16)
    # tone arm over the record, crank on the side
    m.lathe((4.1, -6.6, 6.4), [(0.95, 0), (0.95, 0.5), (0.5, 0.8), (0.5, 1.6)], GOLD, sides=8, smooth=False, **gold_)
    m.tube([(4.1, -6.6, 7.9), (4.3, -4.6, 8.7), (3.2, -2.9, 8.3), (2.2, -2.7, 7.75)], [0.42, 0.36, 0.3, 0.36], "#FFF5E0", sides=5, tex="skin", c2="#F2CFA0")
    m.tube([(-5.0, -5.0, 3.6), (-6.6, -5.0, 3.6), (-6.6, -5.0, 5.4), (-7.6, -5.0, 5.4)], 0.28, GOLD, sides=5, curve=False, **gold_)
    m.ball((-7.7, -5.0, 5.4), (0.75, 0.55, 0.55), MRED, detail=1, smooth=False, **mred_)
    for s in (-1, 1):
        for y in (-7.6, -0.6):
            m.ball((s * 4.9, y, 0.55), 0.85, MRED, detail=1, smooth=False, **mred_)
    m.piece("Extra", joint=m.joint)
    record(m, 6.75, 3.25, 0.4, 18, MRED, y=-4.2)
    m.cyl((0, -4.2, 7.3), 0.22, 0.5, GOLD, sides=6, bevel=0, smooth=False, **gold_)


@ride
def RideMusic(m):
    record(m, 0.7, 2.95, 0.5, 18, MRED)
    hoop(m, [(ngon(18, 3.0), 0.75), (ngon(18, 3.08), 0.92), (ngon(18, 3.0), 1.08), (ngon(18, 2.7), 1.08), (ngon(18, 2.7), 0.75)], GOLD, **gold_)
    # sound cones that keep it in the air
    m.lathe((0, 0, 0), [(1.7, 0.1), (1.9, 0.0), (1.9, 0.15), (0.9, 0.75)], GOLD, sides=10, smooth=False, **gold_)
    sheets(m, [[(*polar(1.65, 36 * i), 0.06) for i in range(10)]], "#FF8A3C", up=lambda c: (0, 0, -1), tex="glow")
    # note as a figurehead
    for x in (-0.55, 0.55):
        m.ball((x, 2.75, 1.45), (0.42, 0.34, 0.32), MRED, detail=1, smooth=False, **mred_)
        m.box((x + 0.3, 2.75, 2.3), (0.2, 0.2, 1.7), GOLD, bevel=0, **gold_)
    m.box((0.3, 2.75, 3.15), (1.3, 0.24, 0.42), GOLD, bevel=0, **gold_)


S.run()
