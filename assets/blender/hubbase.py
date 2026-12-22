"""Hub base: the floating rooftop home.

COLOUR RULES  60% floor: hubfloor.py, one calm lawn. Nothing that stands on it is green, except leaves.
              30% furniture: stone, wood, violet, coral and aqua on rails, lamps, benches, planters.
              10% loud: only things you can use. Each has one colour of its own and a dark ring round its foot.
              PLAY yellow with orange = the solo portal, PARTY pink = the pads and nothing else, sky blue = trampolines.
"""

import math
import os
import random
import sys
from contextlib import contextmanager

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hubfloor
import kit
from kit import INK, shade

S = kit.Set("hubbase")

NAVY, NAVY2, NAVYL, NAVYD = "#3A57AE", "#25246E", "#5B7BD2", "#28397F"
CREAM, CREAM2 = "#FFE9CB", "#EE9F78"
CREAMT = "#E9D6C2"  # cream for faces that look straight up: the painted sunlight bleaches the lighter one
ORANGE, ORANGE2, ORANGEL = "#FF7A1F", "#D42B3A", "#FF9A45"
TEAL, TEAL2, TEALL = "#22C9BC", "#1270B4", "#7DF5E4"
SUN, SUN2 = "#FFCB2E", "#F2701E"
STEEL, STEEL2 = "#B4C2E4", "#5F69B4"
STONE, STONE2 = "#FFEBD0", "#C98F62"
GLOW, NEON = "#FFE680", "#4DFFE6"
GO, GO2, GOL = "#FFD01F", "#F07A12", "#FFF3A0"  # the solo portal and its arrows
PARTY, PARTY2, PARTYL = "#F0249A", "#8E128C", "#FFB3E2"  # the party pads, used nowhere else
SKY, SKY2 = "#35AEFF", "#1C6CE0"  # trampolines
FOOT = "#20234C"  # the dark ring that cuts useful things out of the floor
WOOD, WOOD2 = "#C9A47C", "#8C6452"
PLUM, PLUM2, PLUML = "#8A62D2", "#4E2F92", "#B190EC"  # street furniture, in the hues of the floor
CORAL, CORAL2 = "#F0805E", "#B8405A"
AQUA, AQUA2 = "#3FB4C6", "#23709E"


# The kit drops faces that lie inside other shapes by counting walls along a ray. One-sided decals and liners have a
# single wall, so everything behind them counted as buried: hide shapes marked "open" from that test (this file only).
_solid_tree = kit._tree
kit._tree = lambda ob: BVHTree.FromPolygons([], []) if ob.get("open") else _solid_tree(ob)


# The painted wood grain always runs up along Z. Every board in this set lies along X, so turn the pattern (this file only).
_material = kit.Painter.material


def _lengthwise(self, tex):
    if tex.startswith("floor:"):
        if tex not in self.cache:
            self.cache[tex] = _floor_paint(bpy.data.materials.new(tex), *map(int, tex.split(":")[1:]))
        return self.cache[tex]
    fresh = tex not in self.cache
    mat = _material(self, tex)
    if fresh and tex == "wood":
        nt = mat.node_tree
        geo = next(n for n in nt.nodes if n.type == "NEW_GEOMETRY")
        for l in list(geo.outputs["Position"].links):
            if l.to_node.type == "VECT_MATH" and l.to_node.operation == "SCALE":
                # new pattern space: across the board = y + z, along the board = x
                sock = l.to_socket
                sep, com = nt.nodes.new("ShaderNodeSeparateXYZ"), nt.nodes.new("ShaderNodeCombineXYZ")
                nt.links.new(geo.outputs["Position"], sep.inputs[0])
                for out, op in ((0, "ADD"), (1, "SUBTRACT")):
                    k = nt.nodes.new("ShaderNodeMath")
                    k.operation = op
                    nt.links.new(sep.outputs[1], k.inputs[0])
                    nt.links.new(sep.outputs[2], k.inputs[1])
                    nt.links.new(k.outputs[0], com.inputs[out])
                nt.links.new(sep.outputs[0], com.inputs[2])
                nt.links.new(com.outputs[0], sock)
    return mat


kit.Painter.material = _lengthwise


# ------------------------------------------------------------------ helpers
def rad(a):
    return math.radians(a)


def pol(r, a, z=0.0):
    """Point on a circle seen from above; a = 0 is the front (+Y), 90 is right (+X)."""
    return Vector((r * math.sin(rad(a)), r * math.cos(rad(a)), z))


def deg(q):
    return tuple(math.degrees(x) for x in q.to_euler())


def aim(d):
    """Rotation that turns +Z towards d."""
    return deg(Vector(d).normalized().to_track_quat("Z", "Y"))


def last(m):
    return m.pieces[m.current]["parts"][-1]["ob"].data


def mark_open(m):
    m.pieces[m.current]["parts"][-1]["ob"]["open"] = True


@contextmanager
def moved(m, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Everything added inside the block is turned, then moved."""
    parts = m.pieces[m.current]["parts"]
    n = len(parts)
    yield
    r = Euler([rad(a) for a in rot]).to_matrix()
    M = Matrix.Translation(Vector(loc)) @ r.to_4x4()
    for p in parts[n:]:
        p["ob"].data.transform(M)
        if p["eye"]:
            p["eye"]["c"] = M @ p["eye"]["c"]
            p["eye"]["d"] = r @ p["eye"]["d"]


def sheet(m, bm, color, **kw):
    """One-sided surface: keeps the winding it was built with."""
    bm.normal_update()
    want = [f.normal.copy() for f in bm.faces]
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    me = last(m)
    for p, w in zip(me.polygons, want):
        if p.normal.dot(w) < 0:
            p.flip()
    me.update()
    mark_open(m)
    return m


def decal(m, pts, color, n=(0, 0, 1), **kw):
    """Flat painted-on polygon looking along n: costs corners - 2 triangles."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    f.normal_update()
    if f.normal.dot(Vector(n)) < 0:
        f.normal_flip()
    return sheet(m, bm, color, **kw)


def spin(m, loc, profile, color, rot=(0, 0, 0), sides=12, pick=None, turn=0.0, **kw):
    """Open lathe, facet 0 faces the front. A profile that runs up, then inwards, looks outwards; one that runs down
    is a liner. pick(i, row) chooses facets (stripes, doors)."""
    bm = bmesh.new()
    st = 360 / sides
    rings = [[bm.verts.new((0, 0, z))] if r < 1e-3 else [bm.verts.new(pol(r, (i - 0.5) * st + turn, z)) for i in range(sides)] for r, z in profile]
    for k, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(sides):
            if pick and not pick(i, k):
                continue
            j = (i + 1) % sides
            bm.faces.new(list(dict.fromkeys([a[i % len(a)], b[i % len(b)], b[j % len(b)], a[j % len(a)]])))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.transform(Matrix.Translation(Vector(loc)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4())
    return sheet(m, bm, color, **kw)


def lathe(m, loc, profile, color, sides=12, rot=(0, 0, 0), turn=0.0, **kw):
    """Closed lathe whose facet 0 faces the front (the kit's own starts at an edge)."""
    kw.setdefault("smooth", False)
    m.lathe((0, 0, 0), profile, color, sides=sides, **kw)
    last(m).transform(Matrix.Translation(Vector(loc)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4() @ Matrix.Rotation(rad(90 - 180 / sides - turn), 4, "Z"))
    return m


def prism(m, prof, x0, x1, color, **kw):
    """Outline of (y, z) points pushed along X."""
    bm = bmesh.new()
    a, b = [[bm.verts.new((x, y, z)) for y, z in prof] for x in (x0, x1)]
    for i in range(len(prof)):
        j = (i + 1) % len(prof)
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(a)
    bm.faces.new(b)
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def slab(m, pts, z0, z1, color, chamfer=0.0, **kw):
    """Flat plate from an (x, y) outline standing between two heights; chamfer slopes its top edge."""
    c = sum((Vector(p) for p in pts), Vector((0, 0))) / len(pts)
    rows = [(z0, 0)] + ([(z1 - chamfer, 0), (z1, chamfer)] if chamfer else [(z1, 0)])
    bm = bmesh.new()
    rings = []
    for z, g in rows:
        ring = []
        for p in pts:
            d = Vector(p) - c
            q = c + d * (1 - g / max(d.length, 1e-3))
            ring.append(bm.verts.new((q.x, q.y, z)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(len(pts)):
            j = (i + 1) % len(pts)
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def bar(m, a, b, w, color, h=None, **kw):
    """Beam from a to b, w wide and h deep."""
    a, b = Vector(a), Vector(b)
    kw.setdefault("bevel", 0)
    return m.box((a + b) / 2, (w, h or w, (b - a).length), color, rot=aim(b - a), **kw)


def loop(m, pts, r, color, sides=5, **kw):
    """Closed tube through pts."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    mid = sum(pts, Vector()) / n
    bm = bmesh.new()
    rows = []
    for i, p in enumerate(pts):
        d = (pts[(i + 1) % n] - pts[i - 1]).normalized()
        x = (p - mid) - d * (p - mid).dot(d)
        x = x.normalized()
        y = d.cross(x)
        rows.append([bm.verts.new(p + (x * math.cos(2 * math.pi * j / sides) + y * math.sin(2 * math.pi * j / sides)) * r) for j in range(sides)])
    for i in range(n):
        a, b = rows[i], rows[(i + 1) % n]
        for j in range(sides):
            bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j]))
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def bulb(m, loc, r, color=GLOW, n=(0, 0, 1), sides=6, tex="glow", h=0.8, **kw):
    """Round light with no underside."""
    return spin(m, loc, [(r, 0), (r * 0.85, r * h * 0.6), (0, r * h)], color, rot=aim(n), sides=sides, tex=tex, **kw)


def star(r, k=0.45, n=5, turn=0.0, sx=1.0):
    """Star outline as (x, up) pairs, one point up."""
    return [(sx * (r if i % 2 == 0 else r * k) * math.sin(math.pi * i / n + rad(turn)), (r if i % 2 == 0 else r * k) * math.cos(math.pi * i / n + rad(turn))) for i in range(2 * n)]


BOLT = [(0.25, 1.0), (-0.62, -0.12), (-0.08, -0.12), (-0.3, -1.0), (0.62, 0.2), (0.1, 0.2), (0.62, 1.0)]


def front(pts, x, y, z, s=1.0):
    """(x, up) outline placed on a wall that looks to the front."""
    return [(x + s * a, y, z + s * b) for a, b in pts]


def flat(pts, x, y, z, s=1.0):
    """(x, up) outline laid on a floor, up = front."""
    return [(x + s * a, y + s * b, z) for a, b in pts]


def cut(m, cutter, hollow=None):
    """Subtract a closed bmesh from the newest shape. hollow(point) marks the wall faces to throw away (a liner covers them)."""
    ob = m.pieces[m.current]["parts"][-1]["ob"]
    me = bpy.data.meshes.new("cut")
    bmesh.ops.recalc_face_normals(cutter, faces=cutter.faces)
    cutter.to_mesh(me)
    cutter.free()
    tool = bpy.data.objects.new("cut", me)
    bpy.context.scene.collection.objects.link(tool)
    mod = ob.modifiers.new("cut", "BOOLEAN")
    mod.operation, mod.solver, mod.object = "DIFFERENCE", "EXACT", tool
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    ob.data = new
    bpy.data.objects.remove(tool)
    if hollow:
        bm = bmesh.new()
        bm.from_mesh(new)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(hollow(v.co) for v in f.verts)], context="FACES")
        bm.to_mesh(new)
        bm.free()
        ob["open"] = True
    return m


def stream(m, d, path, color, **kw):
    """Solid falling water: closed, rounded slab along (out, z, width, thickness) rows, flowing in direction d."""
    d = Vector(d).normalized()
    t = Vector((-d.y, d.x, 0))
    pts = [d * r + Vector((0, 0, z)) for r, z, _, _ in path]
    bm, rows = bmesh.new(), []
    for i, (_, _, w, h) in enumerate(path):
        run = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        n = t.cross(run)
        rows.append([bm.verts.new(pts[i] + t * w / 2 * a + n * h / 2 * b) for a, b in ((1, 0), (0.6, 1), (-0.6, 1), (-1, 0), (-0.6, -1), (0.6, -1))])
    for a, b in zip(rows, rows[1:]):
        for j in range(6):
            bm.faces.new((a[j], a[(j + 1) % 6], b[(j + 1) % 6], b[j]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    # bright streak down the outer side, tapering off towards the foot
    mids = [((a[4].co + a[5].co) / 2, (a[5].co - a[4].co) / 2, ((a[4].co + a[5].co) - (a[1].co + a[2].co)).normalized()) for a in rows[1:]]
    sb = bmesh.new()
    sv = [[sb.verts.new(c + n * 0.03 + w * k + w * 0.15) for k in (-f, f)] for (c, w, n), f in zip(mids, (0.35, 0.6, 0.5, 0.12))]
    for (a, b), (c, e) in zip(sv, sv[1:]):
        f = sb.faces.new((a, b, e, c))
        f.normal_update()
        if f.normal.dot(d + Vector((0, 0, 0.5))) < 0:
            f.normal_flip()
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    return sheet(m, sb, "#DDFBFF", tex="glow", smooth=True)


LEAF = [0.3, 0.85, 1.0, 0.85, 0.5, 0.0]


def leaf(m, base, tip, width, color, lift=0.0, up=(0, 0, 1), thick=0.16, cup=0.3, shape=LEAF, **kw):
    """Bent, folded leaf with a real thickness. lift = how high it arches."""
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


# ------------------------------------------------------------------ ground
COLS, ROWS = 5, 4  # as HubLayout.TILES


def _floor_paint(mat, col, row, step):
    """Emission = this tile's part of the picture, looked up by position."""
    k = 32
    cut = hubfloor.picture(k)[(row - 1) * 32 * k : row * 32 * k, (col - 1) * 32 * k : col * 32 * k]
    n = cut.shape[0] // step
    cut = cut.reshape(n, step, n, step, 3).mean((1, 3), dtype=np.float32)[::-1] / 255
    img = bpy.data.images.new("floor", n, n)
    img.pixels.foreach_set(np.dstack([cut, np.ones((n, n), dtype=np.float32)]).ravel())
    img.update()
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    geo, to, tex, em, out = (nt.nodes.new("ShaderNode" + kind) for kind in ("NewGeometry", "Mapping", "TexImage", "Emission", "OutputMaterial"))
    to.inputs["Location"].default_value = (0.5, 0.5, 0)
    to.inputs["Scale"].default_value = (1 / 32, 1 / 32, 0)
    tex.image, tex.extension = img, "EXTEND"
    nt.links.new(geo.outputs["Position"], to.inputs[0])
    nt.links.new(to.outputs[0], tex.inputs[0])
    nt.links.new(tex.outputs[0], em.inputs[0])
    nt.links.new(em.outputs[0], out.inputs[0])
    nt.nodes.new("ShaderNodeTexImage").name = "TARGET"
    return mat


def floor_tile(col, row):
    """32 x 32 piece of the big picture in hubfloor.py. Drawn as seen from above: +X is the hub's +X, +Y its -Z."""
    paint = f"floor:{col}:{row}:2"
    kit.TEX.append(paint)

    def build(m):
        m.piece("Body")
        bm = bmesh.new()
        ring = ((-16, -16), (16, -16), (16, 16), (-16, 16))
        top = [bm.verts.new((x, y, 2)) for x, y in ring]
        bm.faces.new(top)
        for i, edge in enumerate((row == ROWS, col == COLS, row == 1, col == 1)):  # the roof's own edge is 2 thick
            a, b = ring[i], ring[(i + 1) % 4]
            z = 0 if edge else 1.7
            bm.faces.new([bm.verts.new((*p, h)) for p, h in ((a, z), (b, z), (b, 2), (a, 2))])
        sheet(m, bm, "#808080", tex=paint)

    build.__name__ = f"HubFloor{col}{row}"
    S.model(tris=10, res=512)(build)


for _col in range(1, COLS + 1):
    for _row in range(1, ROWS + 1):
        floor_tile(_col, _row)


@S.model(tris=550, res=1024)
def HubEdge(m):
    m.piece("Body")
    prism(m, [(-1.5, 0), (1.5, 0), (1.5, 0.85), (1.05, 1.3), (-1.05, 1.3), (-1.5, 0.85)], -8, 8, STONE, tex="bone", c2=STONE2, ts=1.6)
    # hazard stripes wrap over the kerb
    wrap = [(1.53, 0.12), (1.53, 0.87), (1.08, 1.34), (-1.08, 1.34), (-1.53, 0.87), (-1.53, 0.12)]
    run = [0]
    for a, b in zip(wrap, wrap[1:]):
        run.append(run[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    for i in range(8):
        bm = bmesh.new()
        rows = [[bm.verts.new((-8 + 2 * i + 1.0 * (1 - s / run[-1]) + d, y, z)) for d in (0, 1.0)] for (y, z), s in zip(wrap, run)]
        for a, b in zip(rows, rows[1:]):
            bm.faces.new((a[0], b[0], b[1], a[1]))
        sheet(m, bm, CORAL, tex="skin", c2=CORAL2, ts=2)
    hexa = [(math.cos(rad(60 * k + 30)), math.sin(rad(60 * k + 30))) for k in range(6)]
    prism(m, [(0.5 * a, 3.25 + 0.5 * b) for a, b in hexa], -8, 8, PLUM, tex="metal", c2=PLUM2)
    for x0, x1 in ((-8, -7.35), (7.35, 8), (-2.75, -2.25), (2.25, 2.75)):
        prism(m, [(0.6 * a, 3.25 + 0.6 * b) for a, b in hexa], x0, x1, CREAM if abs(x0) < 5 else CORAL2, tex="metal", c2=CREAM2 if abs(x0) < 5 else PLUM2)
    prism(m, [(0.24 * a, 2.05 + 0.24 * b) for a, b in hexa], -8, 8, TEALL, tex="glow")
    for x in (-4, 4):
        lathe(m, (x, 0, 0), [(0.95, 1.2), (0.95, 1.6), (0.6, 1.85), (0.55, 2.7), (0.88, 2.85), (0.88, 3.65), (0.55, 3.75)], PLUM, sides=8, tex="metal", c2=PLUM2)
        spin(m, (x, 0, 0), [(0.64, 3.6), (0.64, 3.8), (0.4, 4.08), (0, 4.14)], SUN, sides=8, tex="glow")
    # bolt badge in the middle
    m.plate((0, 0, 2.6), [(-1.35, 0.95), (-1.6, 0.6), (-1.2, -0.75), (0, -1.15), (1.2, -0.75), (1.6, 0.6), (1.35, 0.95)], 0.95, PLUM, tex="metal", c2=PLUM2)
    for s in (-1, 1):
        decal(m, front(BOLT, 0, s * 0.51, 2.55, 0.85), SUN, n=(0, s, 0), tex="glow")


# ------------------------------------------------------------------ launch area
def footprint(m, x, y, z, s, color, turn=0):
    """Two shoe soles, toes to the back (-Y): that is where the camera looks."""
    for q in (-1, 1):
        with moved(m, (x + q * 0.62 * s, y, z), (0, 0, turn + q * 7)):
            decal(m, [(0.44 * s * a, -s * b, 0) for a, b in ((-0.7, -0.1), (0.7, -0.1), (1, 0.55), (0.85, 1.15), (0, 1.4), (-0.85, 1.15), (-1, 0.55))], color, tex="plain")
            decal(m, [(0.44 * s * a, -s * b, 0) for a, b in ((-0.75, -1.15), (0.75, -1.15), (0.75, -0.3), (-0.75, -0.3))], color, tex="plain")


@S.model(tris=1500, res=1024)
def HubDropPad(m):
    """Party pad: room for four pairs of feet, three little friends peep over the board. Blank board: SIGNS in HubLayout."""
    m.piece("Body")
    n = 24
    spin(m, (0, 0, 0), [(8.9, 0), (8.9, 0.14), (0, 0.14)], FOOT, sides=n, tex="plain")
    prof = [(7.9, 0.1), (8.1, 0.4), (8.0, 0.85), (7.2, 1.5), (6.35, 1.5), (6.35, 1.35), (5.85, 1.35), (5.85, 1.5)]
    spin(m, (0, 0, 0), prof[:3], PARTY2, sides=n, tex="metal", c2="#5A1070", ts=1.6)
    for k, (c, c2) in enumerate(((PARTY, PARTY2), ("#FFF4EC", "#F0C4D8"))):
        spin(m, (0, 0, 0), prof[2:4], c, sides=n, pick=lambda i, r, k=k: i // 2 % 2 == k, tex="skin", c2=c2, ts=2)
    spin(m, (0, 0, 0), prof[3:5], PARTY, sides=n, tex="skin", c2=PARTY2, ts=2)
    spin(m, (0, 0, 0), prof[4:8], "#4A0E50", sides=n, tex="plain")
    decal(m, [pol(5.85, (i - 0.5) * 360 / n, 1.5) for i in range(n)], "#C41C8C", tex="skin", c2="#A01488", ts=2)
    # four places to stand
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 2.75, sy * 2.75
            decal(m, [(x + 2.2 * math.cos(rad(a)), y + 2.2 * math.sin(rad(a)), 1.53) for a in range(0, 360, 24)], "#FFF4EC", tex="plain")
            decal(m, [(x + 1.9 * math.cos(rad(a)), y + 1.9 * math.sin(rad(a)), 1.56) for a in range(0, 360, 24)], PARTYL, tex="plain")
            footprint(m, x, y, 1.59, 1.05, "#7A1068")
    # a plus in the middle: add a friend
    for w, z, c in ((0.42, 1.6, "#FFFFFF"),):
        for a, b in ((w, 1.25), (1.25, w)):
            z += 0.02
            decal(m, [(-a, -b, z), (a, -b, z), (a, b, z), (-a, b, z)], c, tex="glow")
    # the board at the back
    for s in (-1, 1):
        lathe(m, (s * 6.1, -7.1, 0), [(0.95, 0.1), (0.95, 0.9), (0.6, 1.2), (0.5, 5.4)], FOOT, sides=8, tex="metal", c2=NAVY2)
    with moved(m, (0, -6.7, 6.6), (20, 0, 0)):
        o = [(-6.9, -2.2), (-6.3, -2.8), (6.3, -2.8), (6.9, -2.2), (6.9, 2.2), (6.3, 2.8), (-6.3, 2.8), (-6.9, 2.2)]
        m.plate((0, -0.5, 0), o, 0.7, FOOT, tex="metal", c2=NAVY2, ts=2)
        m.plate((0, -0.2, 0), [(a * 0.965, b * 0.92) for a, b in o], 0.5, PARTY, tex="skin", c2=PARTY2, ts=2)
        m.plate((0, 0, 0), [(a * 0.91, b * 0.8) for a, b in o], 0.24, "#4A0E50", tex="plain")
    for x, r, c, c2, hair in ((-2.6, 0.95, "#FFD0A0", "#E89A70", SUN), (0, 1.15, "#C98A5C", "#8E5440", "#4A2A3A"), (2.6, 0.95, "#FFE0BC", "#F0A884", "#5A7BE8")):
        z = 9.6 + (0.45 if x == 0 else 0)
        y = -8.0
        m.ball((x, y, z - 1.3), (r * 1.25, 0.8, 0.9), "#FFF4EC", detail=1, tex="cloth", c2="#F0C4D8")
        m.ball((x, y, z), r, c, detail=2, tex="plain", c2=c2)
        spin(m, (x, y - 0.05, z + 0.12), [(r * 1.08, 0), (r * 0.95, r * 0.6), (0, r * 1.12)], hair, sides=10, tex="cloth", smooth=True)
        for q in (-1, 1):
            m.ball((x + q * r * 0.36, y + r * 0.9, z - 0.05), (0.15, 0.12, 0.24), INK, detail=1, tex="glow")
    m.piece("Extra", joint=(0, 0, 1.4))
    spin(m, (0, 0, 0), [(5.9, 1.36), (6.3, 1.36), (6.24, 1.72), (5.96, 1.72), (5.9, 1.36)], "#FFD9F2", sides=n, tex="glow")


@S.model(tris=1600, res=1024)
def HubPortal(m):
    """THE way to play: a fat sunny gate on an orange step. Mouth: x +-5, z 0.55 to 5.6. The blank board on top is for PLAY."""
    m.piece("Body")
    octo = lambda w, d, c: [(-w, -d + c), (-w + c, -d), (w - c, -d), (w, -d + c), (w, d - c), (w - c, d), (-w + c, d), (-w, d - c)]
    slab(m, octo(11.8, 7.0, 2.4), 0, 0.14, FOOT, tex="plain")
    slab(m, octo(10.9, 6.1, 2.1), 0.1, 0.38, "#F58A1C", chamfer=0.1, tex="skin", c2="#D4600E", ts=2)
    slab(m, octo(10.0, 5.3, 1.8), 0.3, 0.58, "#DE6A20", chamfer=0.08, tex="skin", c2="#C85818", ts=2)
    for y in (5.0, 3.5):  # arrows into the mouth
        for s in (-1, 1):
            decal(m, [(0, y - 1.5, 0.61), (s * 3.6, y, 0.61), (s * 3.6, y - 0.85, 0.61), (0, y - 2.35, 0.61)], GO, tex="skin", c2=GO2)

    def arch(r):
        """Middle line of a tube of radius r round the mouth."""
        cx, top, k = 5.0 + r, 5.6 + r, 3.0
        half = [(-cx, 0.5), (-cx, top - k)] + [(-cx + k - k * math.cos(rad(a)), top - k + k * math.sin(rad(a))) for a in (30, 60, 90)]
        return half + [(-x, z) for x, z in reversed(half)]

    # the gate: yellow tube with a white lip, on a dark one
    m.tube([(x, -0.9, z) for x, z in arch(1.05)], 1.4, FOOT, sides=8, curve=False, smooth=False, tex="metal", c2=NAVY2, ts=2)
    m.tube([(x, 0.0, z) for x, z in arch(1.0)], 1.2, GO, sides=10, curve=False, smooth=True, tex="skin", c2=GO2, ts=2)
    m.tube([(x, 0.95, z) for x, z in arch(0.25)], 0.3, "#FFFFF0", sides=6, curve=False, smooth=True, tex="glow")
    for s in (-1, 1):
        lathe(m, (s * 6.05, 0, 0), [(1.95, 0.5), (1.95, 1.2), (1.5, 1.6), (1.2, 1.65)], "#FFF8E8", sides=10, tex="skin", c2="#C4B098", ts=2)
        for z in (2.6, 4.0):
            bulb(m, (s * 6.15, 1.12, z), 0.42, GOL, n=(0, 1, 0.3), sides=8)
    # the far side of the mouth: deep orange light, the game hangs its swirl in front
    m.plate((0, -1.0, 0), [(-5.6, 0.5), (5.6, 0.5), (5.6, 4.4), (3.6, 6.2), (-3.6, 6.2), (-5.6, 4.4)], 0.5, "#C24A08", tex="glow")
    # the board stands behind the crown, so the high camera sees gate and words
    with moved(m, (0, -0.9, 9.1), (24, 0, 0)):
        o = [(-7.2, -1.1), (-6.5, -1.8), (6.5, -1.8), (7.2, -1.1), (7.2, 1.1), (6.5, 1.8), (-6.5, 1.8), (-7.2, 1.1)]
        m.plate((0, -0.55, 0), [(a * 1.06, b * 1.17) for a, b in o], 0.8, FOOT, tex="metal", c2=NAVY2, ts=2)
        m.plate((0, -0.2, 0), [(a * 1.02, b * 1.05) for a, b in o], 0.6, "#FFF8E8", tex="skin", c2="#E8D8C0", ts=2)
        m.plate((0, 0.0, 0), [(a * 0.965, b * 0.89) for a, b in o], 0.4, "#D9480F", tex="plain")
    for s in (-1, 1):  # arms that carry it
        bar(m, (s * 4.4, -1.2, 5.4), (s * 4.4, -1.9, 8.4), 0.9, FOOT, tex="metal", c2=NAVY2)


@S.model(tris=120, res=512)
def HubArrow(m):
    """Chevron on the floor between the spawn and the portal, points to its front (+Y)."""
    m.piece("Body")
    def chev(w, t, y0):
        return [(-w, y0 - w * 0.5), (0, y0), (w, y0 - w * 0.5), (w, y0 - w * 0.5 - t), (0, y0 - t), (-w, y0 - w * 0.5 - t)]
    for pts, z0, z1, c, c2 in ((chev(4.3, 2.9, 2.95), 0, 0.16, FOOT, NAVY2), (chev(3.8, 1.9, 2.4), 0.1, 0.38, GO2, GO2), (chev(3.3, 1.1, 2.0), 0.3, 0.5, GO, GO)):
        for s in (-1, 1):  # two arms, a chevron is not convex
            q = [(s * abs(a), b) for a, b in (pts[1], pts[2], pts[3], pts[4])]
            slab(m, q, z0, z1, c, tex="plain", c2=c2)


@S.model(tris=1000, res=1024)
def HubDropPod(m):
    m.piece("Body")
    n = 14
    # hatch: a big round mouth that looks up at the camera
    el = 36
    ax = Vector((0, math.cos(rad(el)), math.sin(rad(el))))
    o = Vector((0, 0.35, 3.25))
    R = 1.72

    def bore():
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=R, radius2=R, depth=5)
        bm.transform(Matrix.Translation(o + ax * 2.6) @ ax.to_track_quat("Z", "Y").to_matrix().to_4x4())
        return bm

    def inside(p):
        d = p - o
        return d.dot(ax) > -0.02 and (d - ax * d.dot(ax)).length < R + 0.02

    lathe(m, (0, 0, 0), [(1.95, 0.85), (2.6, 1.75), (2.8, 3.1), (2.62, 4.5)], "#FFF6E6", sides=n, tex="metal", c2="#F4B48C", smooth=True)
    cut(m, bore(), inside)
    lathe(m, (0, 0, 0), [(2.6, 4.6), (2.2, 5.55), (1.35, 6.2), (0.6, 6.4)], ORANGE, sides=n, tex="metal", c2=ORANGE2, smooth=True)
    cut(m, bore(), inside)
    lathe(m, (0, 0, 0), [(2.6, 4.2), (2.86, 4.3), (2.8, 4.72), (2.5, 4.8)], NAVY, sides=n, tex="metal", c2=NAVY2)
    cut(m, bore(), inside)
    rot = aim(ax)
    # planar collar with a thick yellow lip, lit cabin behind it
    spin(m, o, [(R + 0.36, 1.2), (R + 0.36, 2.5), (R + 0.2, 2.75), (R - 0.05, 2.75), (R - 0.12, 2.5)], SUN, rot=rot, sides=16, tex="metal", c2=SUN2)
    spin(m, o, [(R - 0.12, 2.55), (R - 0.12, 0.9), (1.1, 0.35), (0, 0.3)], "#1C6FA8", rot=rot, sides=16, tex="glow")
    spin(m, o, [(1.42, 0.86), (1.05, 1.0), (0.7, 0.72), (0, 0.66)], TEAL, rot=rot, sides=10, tex="glow")
    for a in (60, 120, 180, 240):  # bolts on the collar
        spin(m, o + (ax.to_track_quat("Z", "Y") @ pol(R + 0.34, a + 30)) + ax * 2.05, [(0.2, 0), (0.2, 0.16), (0, 0.2)], NAVY, rot=aim(ax.to_track_quat("Z", "Y") @ pol(1, a + 30)), sides=6, tex="metal", c2=NAVY2)
    spin(m, (0, 0, 0), [(2.62, 4.75), (2.25, 5.57), (1.38, 6.23), (0.65, 6.42)], "#F6DFD6", sides=n, pick=lambda i, k: i in (6, 8), tex="metal", c2="#EE9F8E")
    # booster skirt, collar and fins
    lathe(m, (0, 0, 0), [(1.7, 0), (2.05, 0.3), (2.15, 0.95), (1.8, 1.1)], NAVY, sides=n, tex="metal", c2=NAVY2)
    for a in (90, 180, 270):
        with moved(m, rot=(0, 0, 90 - a)):
            m.plate((0, 0, 0), [(2.1, 0.7), (3.4, 0), (3.85, 0), (3.85, 1.0), (3.2, 2.5), (2.55, 3.1)], 0.5, NAVY, tex="metal", c2=NAVY2)
            m.plate((0, 0, 0), [(3.45, 0), (3.95, 0), (3.95, 1.05), (3.6, 1.8), (3.45, 1.2)], 0.62, ORANGE, tex="metal", c2=ORANGE2)
    spin(m, (0, 0, 0), [(2.1, 0.36), (2.2, 0.9)], SUN, sides=n, pick=lambda i, k: i % 2 == 0, tex="metal", c2=SUN2)
    for a in (-360 / 7, 360 / 7):
        with moved(m, pol(2.72, a, 2.35), (0, 0, -a)):
            for z in (0.42, -0.2):
                decal(m, [(x, 0.09 * (z + h), z + h) for x, h in ((-0.48, 0.2), (0, -0.2), (0.48, 0.2), (0.48, -0.12), (0, -0.52), (-0.48, -0.12))], ORANGE, n=(0, 1, 0), tex="metal", c2=ORANGE2)
    for a in (112, 248):  # side lamps
        spin(m, pol(2.6, a, 3.15), [(0.55, 0), (0.55, 0.3), (0.4, 0.42), (0, 0.42)], TEALL, rot=aim(pol(1, a)), sides=8, tex="glow")
    lathe(m, (0, 0, 0), [(0.75, 6.2), (0.75, 6.5), (0.6, 6.55)], NAVY, sides=8, tex="metal", c2=NAVY2)
    spin(m, (0, 0, 0), [(0.5, 6.5), (0.5, 6.75), (0.3, 7.0), (0, 7.05)], GLOW, sides=8, tex="glow")


# ------------------------------------------------------------------ landmarks
@S.model(tris=1900, res=1024)
def HubGate(m):
    m.piece("Body")
    for s in (-1, 1):
        x = s * 9.4
        m.box((x, 0, 0.8), (5.2, 5.4, 1.6), STONE, bevel=0.35, tex="stone", c2=STONE2, ts=1.6)
        m.box((x, 0, 5.6), (4.0, 4.2, 8.4), NAVY, bevel=0, tex="brick", c2=NAVY2, ts=1.5)
        for dx in (-1, 1):  # orange corner irons
            for dy in (-1, 1):
                m.box((x + dx * 1.85, dy * 1.95, 5.6), (0.8, 0.8, 8.4), ORANGE, bevel=0.18, tex="metal", c2=ORANGE2, ts=2)
        m.box((x, 0, 1.9), (4.6, 4.8, 0.7), STEEL, bevel=0.18, tex="metal", c2=STEEL2, ts=2)
        for y in (-1, 1):  # light column on both faces
            m.box((x, y * 2.1, 5.7), (1.9, 0.5, 5.6), "#1F2A66", bevel=0.2, tex="metal", c2=NAVY2)
            decal(m, [(x + 1.7 * a * 0.9, y * 2.4, 5.7 + 2.2 * b) for a, b in BOLT], SUN, n=(0, y, 0), tex="glow")
        m.box((x, 0, 10.2), (5.2, 5.2, 1.3), STONE, bevel=0.35, tex="stone", c2=STONE2, ts=1.6)
        # corner bracket under the beam
        m.plate((s * 7.3, 0, 9.6), [(0, 0), (-s * 0.0, -2.6), (-s * 0.7, -1.9), (-s * 1.6, -0.8), (-s * 2.7, 0)], 2.2, ORANGE, tex="metal", c2=ORANGE2, ts=2)
        # lantern on the pillar
        lathe(m, (x, 0, 0), [(1.7, 10.7), (1.7, 11.3), (1.25, 11.5)], NAVY, sides=8, tex="metal", c2=NAVY2)
        spin(m, (x, 0, 0), [(1.1, 11.4), (1.3, 12.2), (1.1, 13.0)], GLOW, sides=8, tex="glow")
        lathe(m, (x, 0, 0), [(1.2, 12.9), (1.95, 13.0), (1.7, 13.4), (0.5, 14.5), (0, 14.7)], ORANGE, sides=8, tex="metal", c2=ORANGE2, ts=2)
    # beam and sign
    prism(m, [(-1.9, 9.5), (1.9, 9.5), (1.9, 10.4), (-1.9, 10.4)], -7.2, 7.2, NAVY, tex="metal", c2=NAVY2, ts=2)
    for i in range(7):  # warning teeth along the beam
        for y in (-1, 1):
            x = -6 + 2 * i
            decal(m, [(x - 0.5, y * 1.94, 9.6), (x + 0.3, y * 1.94, 9.6), (x + 0.7, y * 1.94, 10.3), (x - 0.1, y * 1.94, 10.3)], SUN, n=(0, y, 0), tex="skin", c2=SUN2)
    m.plate((0, 0, 0), [(-7.9, 10.2), (7.9, 10.2), (8.4, 10.8), (8.4, 13.4), (7.6, 14.2), (3.4, 14.9), (-3.4, 14.9), (-7.6, 14.2), (-8.4, 13.4), (-8.4, 10.8)], 2.6, ORANGE, bevel=0, tex="metal", c2=ORANGE2, ts=2)
    for y in (-1, 1):
        m.plate((0, y * 1.22, 0), [(-7.4, 10.65), (7.4, 10.65), (7.75, 11.05), (7.75, 13.1), (7.1, 13.7), (3.2, 14.35), (-3.2, 14.35), (-7.1, 13.7), (-7.75, 13.1), (-7.75, 11.05)], 0.5, CREAM, tex="glow")
    # the hub's monster hangs over the sign
    f, d = "#19B7B4", "#1463A8"
    m.ball((0, -0.4, 14.3), (3.5, 1.7, 1.7), f, tex="fur", c2=d, ts=3, soft="k")
    for s in (-1, 1):
        m.tube([(s * 2.6, -0.5, 14.9), (s * 3.3, -0.5, 15.6), (s * 3.2, -0.3, 16.3)], [0.55, 0.4, 0.0], CREAM, sides=6, tex="shell", c2="#C8503C", ts=3)
        m.eye((s * 1.15, 0.8, 14.9), 1.02, look=(s * 0.1, 1, 0.5), iris="#FF7A1F")
        for k in (-1, 0, 1):
            x = s * 5.5 + k * 0.78
            z = 14.9 - 0.16 * max(0, abs(x) - 3.4)
            m.tube([(x, -1.1, z - 0.2), (x, 0.5, z + 0.3), (x, 1.55, z + 0.05), (x, 1.75, z - 0.9)], [0.36, 0.44, 0.42, 0.34], f, sides=6, curve=False, tex="fur", c2=d, ts=3)
            m.cone((x, 1.86, z - 1.35), 0.29, 0.85, "#FFF3D2", rot=(172, 0, 0), sides=5, tex="bone")


@S.model(tris=2500, res=1024)
def HubFountain(m):
    m.piece("Body")
    n = 16
    st, st2 = STONE, STONE2
    # basin
    spin(m, (0, 0, 0), [(6.7, 0), (7.0, 0.35), (6.7, 0.55), (6.6, 1.5)], st, sides=n, tex="stone", c2=st2, ts=1.6)
    spin(m, (0, 0, 0), [(6.6, 1.35), (7.0, 1.5), (7.0, 1.95), (6.75, 2.2), (5.9, 2.2), (5.75, 1.9), (5.75, 1.2)], PLUM, sides=n, tex="metal", c2=PLUM2, ts=1.6)
    for i in range(0, n, 2):  # lights round the wall
        a = i * 360 / n
        spin(m, pol(6.52, a, 0.98), [(0.42, 0), (0.42, 0.22), (0, 0.32)], TEALL, rot=aim(pol(1, a)), sides=6, tex="glow")
    w, w2 = "#8FB6CC", "#5F86B0"
    decal(m, [pol(5.85, (i - 0.5) * 360 / n, 1.6) for i in range(n)], w, tex="goo", c2=w2, ts=2)
    # pedestal and upper bowl
    lathe(m, (0, 0, 0), [(2.7, 1.2), (2.7, 1.9), (1.7, 2.3), (1.5, 3.2), (2.2, 3.7)], st, sides=10, tex="stone", c2=st2, ts=1.6)
    spin(m, (0, 0, 0), [(1.7, 3.3), (3.3, 3.9), (3.75, 4.4), (3.75, 4.75), (3.4, 4.85), (3.2, 4.5)], st, sides=12, tex="stone", c2=st2, ts=2)
    decal(m, [pol(3.3, (i - 0.5) * 30, 4.62) for i in range(12)], w, tex="goo", c2=w2, ts=2)
    # statue: the hub's horned champion in gold
    g, g2 = "#C9BFA6", "#8C7F78"  # weathered stone, only useful things are bright
    m.ball((0, -0.1, 7.2), (2.15, 1.9, 2.1), g, tex="metal", c2=g2, ts=2, soft="s")
    m.ball((0, 0.1, 5.7), (1.8, 1.65, 1.2), g, tex="metal", c2=g2, ts=2, soft="s")
    for s in (-1, 1):
        m.ball((s * 1.15, 0.55, 4.95), (0.95, 1.3, 0.62), g, tex="metal", c2=g2, ts=2, soft="s")
        m.tube([(s * 1.7, 0, 7.2), (s * 3.0, 0.1, 7.1), (s * 3.35, 0.35, 8.5)], [0.72, 0.62, 0.72], g, tex="metal", c2=g2, ts=2, soft="s")
        m.ball((s * 3.4, 0.4, 8.9), (0.85, 0.8, 0.8), g, tex="metal", c2=g2, ts=2, soft="s")
        for k in (-1, 0, 1):
            m.cone((s * 3.4 + k * 0.5, 0.75, 9.75), 0.26, 0.85, CREAM, rot=(-18, k * 16, 0), sides=5, tex="bone")
        m.tube([(s * 1.1, -0.3, 8.7), (s * 2.0, -0.5, 9.9), (s * 1.75, -0.2, 11.2), (s * 1.3, 0.1, 11.9)], [0.62, 0.5, 0.3, 0.0], CREAM, sides=7, tex="shell", c2="#C8503C", ts=2.5)
        m.eye((s * 0.82, 1.45, 8.15), 0.68, iris="#12A59C", lid=g2, angry=True)
        for k in (0, 1):
            m.cone((s * (0.75 + 0.7 * k), 1.7 - 0.05 * k, 4.75), 0.24, 0.6, CREAM, rot=(-100, 0, 0), sides=5, tex="bone")
    m.ball((0, 1.55, 6.85), (1.05, 0.5, 0.62), "#7A1636", detail=1, tex="glow")
    m.teeth((0, 1.98, 7.3), 1.5, 4, 0.5)
    # water: out of the mouth, over the bowl
    aqua = "#BFDCE8"
    m.tube([(0, 1.7, 6.8), (0, 3.3, 7.7), (0, 4.6, 6.2), (0, 5.1, 1.5)], [0.34, 0.42, 0.5, 0.62], aqua, sides=7, tex="glow")
    falls = (60, 120, 180, 240, 300)
    for a in falls:
        stream(m, pol(1, a), [(3.2, 4.5, 1.2, 0.3), (3.6, 4.88, 1.3, 0.42), (4.1, 4.62, 1.3, 0.42), (4.4, 3.5, 1.25, 0.45), (4.55, 1.4, 1.5, 0.6)], aqua, tex="glow")  # glow: the painted floor shade would turn the foot grey
    for k, (a, r0, w0) in enumerate([(0, 5.1, 0.62)] + [(a, 4.55, 0.7) for a in falls]):  # foam at the foot of each stream
        with moved(m, pol(r0, a, 1.56), (0, 0, -a)):
            for x, y, r in ((-w0, 0.12, 0.4), (-0.28, 0.44, 0.45), (0.36, 0.4, 0.36), (w0 + 0.04, 0.0, 0.43)):
                spin(m, (x if k % 2 else -x, y, 0), [(r, 0), (r * 0.8, r * 0.5), (0, r * 0.85)], "#E4FCFF", sides=6, turn=k * 17, tex="glow", smooth=True)


# ------------------------------------------------------------------ street furniture
@S.model(tris=600, res=1024)
def HubLamp(m):
    m.piece("Body")
    lathe(m, (0, 0, 0), [(1.35, 0), (1.35, 0.55), (0.95, 0.95)], STONE, sides=8, tex="stone", c2=STONE2, ts=1.6)
    lathe(m, (0, 0, 0), [(0.75, 0.8), (0.75, 1.25), (0.5, 1.5), (0.45, 2.4)], AQUA2, sides=8, tex="metal", c2=AQUA2)
    lathe(m, (0, 0, 0), [(0.35, 2.2), (0.32, 5.9)], AQUA, sides=8, tex="metal", c2=AQUA2)
    for z in (2.95, 4.95):
        lathe(m, (0, 0, z), [(0.36, -0.2), (0.52, -0.14), (0.52, 0.14), (0.36, 0.2)], STEEL, sides=8, tex="metal", c2=STEEL2)
    # banner on an arm, held out past the head so the high camera sees it
    bar(m, (0.2, 0, 4.95), (3.05, 0, 4.95), 0.24, AQUA, tex="metal", c2=AQUA2)
    m.ball((3.05, 0, 4.95), 0.25, CORAL, detail=1, tex="glow", smooth=False)
    m.plate((1.3, 0, 4.9), [(0, 0), (1.5, 0), (1.5, -2.1), (0.75, -1.6), (0, -2.1)], 0.18, CORAL, tex="cloth", c2=CORAL2)
    for y in (-0.1, 0.1):
        decal(m, front(star(0.52), 2.05, y, 4.05), "#FFF4DE", n=(0, y, 0), tex="glow")
    # lantern: glowing pot between navy bars, small horned cap
    lathe(m, (0, 0, 0), [(0.4, 5.45), (1.2, 5.85), (1.3, 6.0), (1.3, 6.2), (1.05, 6.3)], AQUA, sides=8, tex="metal", c2=AQUA2)
    for prof, c in (([(0.95, 6.15), (1.22, 6.6)], "#FF9E22"), ([(1.22, 6.6), (1.22, 7.25)], "#FFD93F"), ([(1.22, 7.25), (0.66, 8.0)], "#FFEE86")):
        lathe(m, (0, 0, 0), prof, c, sides=8, tex="glow")  # hot at the top, where the high camera looks
    for a in (45, 135, 225, 315):
        for (r0, z0), (r1, z1) in (((1.16, 6.15), (1.24, 7.28)), ((1.24, 7.2), (0.66, 8.05))):
            bar(m, pol(r0, a, z0), pol(r1, a, z1), 0.2, AQUA, tex="metal", c2=AQUA2)
    lathe(m, (0, 0, 0), [(0.74, 7.9), (0.78, 8.08), (0.58, 8.36)], AQUA2, sides=8, tex="metal", c2=AQUA2)
    lathe(m, (0, 0, 0), [(0.5, 8.3), (0.4, 8.55), (0, 8.7)], CREAM, sides=8, tex="metal", c2=CREAM2)
    for s in (-1, 1):
        m.tube([(s * 0.5, 0, 8.15), (s * 0.95, 0, 8.4), (s * 0.9, 0, 9.0)], [0.22, 0.17, 0.0], CREAM, sides=5, tex="shell", c2="#C8503C", ts=2.5)


@S.model(tris=600, res=1024)
def HubBench(m):
    m.piece("Body")
    for i in range(3):  # seat
        m.box((0, 1.0 - 0.95 * i, 1.75), (8.6, 0.82, 0.36), (SUN, CORAL, SUN)[i], bevel=0.1, tex="wood", c2=SUN2, ts=2)
    with moved(m, (0, -1.35, 1.9), (14, 0, 0)):  # back
        m.box((0, 0, 0.72), (8.6, 0.34, 0.8), CREAM, bevel=0.1, tex="wood", c2=CREAM2, ts=2)
        m.plate((0, 0, 1.09), [(-4.3, 0), (4.3, 0), (4.3, 0.75), (2.2, 1.15), (-2.2, 1.15), (-4.3, 0.75)], 0.34, CORAL, tex="wood", c2=CORAL2, ts=2)
        for y in (-0.19, 0.19):
            decal(m, front(star(0.42), 0, y, 1.62), SUN, n=(0, y, 0), tex="glow")
        for x in (-3.0, 3.0):  # posts carry both boards
            m.box((x, -0.27, 0.77), (0.5, 0.3, 2.35), PLUM, bevel=0.06, tex="metal", c2=PLUM2)
    m.box((0, -1.42, 1.56), (7.2, 0.4, 0.3), PLUM, bevel=0, tex="metal", c2=PLUM2)  # rail between the frames, under the posts
    for s in (-1, 1):  # cast frames on monster paws
        x = s * 3.7
        with moved(m, (x, 0, 0), (0, 0, 90)):
            m.plate((0, 0, 0), [(-1.55, 0.5), (-1.0, 0.5), (-0.55, 1.2), (0.75, 1.2), (1.05, 0.5), (1.65, 0.5), (1.35, 1.55), (1.75, 2.6), (1.35, 3.0), (-1.6, 2.75), (-1.6, 2.35), (0.95, 2.45), (1.0, 1.6), (-1.45, 1.6)], 0.6, PLUM, tex="metal", c2=PLUM2)
        for y in (-1.3, 1.25):
            m.box((x, y, 0.32), (0.95, 1.15, 0.64), PLUML, bevel=0.18, taper=0.8, tex="fur", c2=PLUM, ts=2)
            for k in (-1, 0, 1):
                m.cone((x + k * 0.3, y + 0.68, 0.2), 0.13, 0.36, "#FFF3D2", rot=(-90, 0, 0), sides=4, tex="bone")


@S.model(tris=850, res=1024)
def HubPlanter(m):
    m.piece("Body")
    n = 8
    lathe(m, (0, 0, 0), [(2.5, 0), (2.6, 0.45), (2.4, 0.5)], PLUM, sides=n, tex="metal", c2=PLUM2)
    lathe(m, (0, 0, 0), [(2.35, 0.4), (2.85, 1.9)], STONE, sides=n, tex="stone", c2=STONE2, ts=1.5)
    spin(m, (0, 0, 0), [(2.8, 1.75), (3.15, 1.9), (3.15, 2.35), (2.95, 2.5), (2.55, 2.5), (2.5, 2.1)], CORAL, sides=n, tex="metal", c2=CORAL2, ts=1.4)
    decal(m, [pol(2.56, (i - 0.5) * 45, 2.24) for i in range(n)], "#7A4660", tex="stone", c2="#43265A", ts=2)
    for i in range(n):  # lights set into the stone
        a = i * 45
        spin(m, pol(2.42, a, 1.15), [(0.36, 0), (0.36, 0.2), (0, 0.3)], GLOW, rot=aim(pol(1, a, -0.25)), sides=6, tex="glow")
    # agave with a biting bloom in the middle
    for i in range(6):
        leaf(m, pol(0.5, i * 60 + 30, 2.2), pol(3.5, i * 60 + 30, 2.9), 1.5, "#5C9C94", lift=0.85, thick=0.3, c2="#3C6480", ts=1.4, shape=[0.35, 0.95, 0.85, 0.0])
    for i in range(5):
        leaf(m, pol(0.3, i * 72 + 36, 2.4), pol(2.1, i * 72 + 36, 4.5), 1.25, "#7CB4A0", lift=0.35, thick=0.28, c2="#487C8C", ts=1.4, shape=[0.35, 0.95, 0.85, 0.0])
    m.tube([(0, -0.1, 2.2), (0, -0.25, 3.4), (0, 0.0, 4.2)], [0.34, 0.28, 0.3], "#7CB4A0", sides=6, tex="wood", c2="#487C8C")
    c = Vector((0, 0.15, 4.75))
    with moved(m, c, (-32, 0, 0)):
        spin(m, (0, 0, 0), [(0, -0.95), (0.85, -0.55), (1.25, 0.15), (1.15, 0.5), (0.9, 0.42)], "#E88A5C", sides=10, smooth=True, tex="spots", c2="#FFD27A", ts=1.1)
        spin(m, (0, 0, 0), [(0.95, 0.45), (0.6, -0.1), (0, -0.25)], "#8A3A5C", sides=10, tex="glow")
        for i in range(8):
            q = pol(1.02, i * 45 + 22)
            m.cone(q + Vector((0, 0, 0.72)), 0.19, 0.6, "#FFF3D2", rot=aim(Vector((-q.x * 0.35, -q.y * 0.35, 1))), sides=4, tex="bone")


@S.model(tris=600, res=1024)
def HubSign(m):
    m.piece("Body")
    lathe(m, (0, 0, 0), [(1.45, 0), (1.45, 0.5), (1.0, 0.95)], STONE, sides=8, tex="stone", c2=STONE2, ts=1.6)
    lathe(m, (0, 0, 0), [(0.42, 0.7), (0.36, 7.7)], NAVY, sides=8, tex="metal", c2=NAVY2, ts=1.5)
    for z in (1.1, 7.7):
        lathe(m, (0, 0, z), [(0.38, -0.22), (0.62, -0.15), (0.62, 0.13), (0.45, 0.22)], SUN, sides=8, tex="metal", c2=SUN2)
    m.ball((0, 0, 8.32), 0.68, TEALL, detail=1, tex="glow", smooth=False)
    lathe(m, (0, 0, 8.32), [(0.5, -0.14), (0.95, -0.1), (0.95, 0.1), (0.5, 0.14)], ORANGE, rot=(20, 12, 0), sides=10, tex="metal", c2=ORANGE2)
    out = [(-2.2, -0.68), (1.5, -0.68), (1.5, -1.08), (3.0, 0), (1.5, 1.08), (1.5, 0.68), (-2.2, 0.68), (-1.7, 0)]
    ins = [(-1.7, -0.44), (1.72, -0.44), (1.74, -0.6), (2.56, 0), (1.74, 0.6), (1.72, 0.44), (-1.7, 0.44), (-1.32, 0)]
    chev = [(0.1, 0.32), (0.55, 0.32), (0.95, 0), (0.55, -0.32), (0.1, -0.32), (0.5, 0)]
    # each lower arrow stands a little further forward, like steps, so the high camera sees all three faces
    for y, z, s, off, yaw, roll, c, c2, cl in (
        (0.42, 6.65, 1, 1.0, -4, 2, ORANGE, ORANGE2, "#FFB061"),
        (0.6, 4.6, -1, 0.8, 5, -2, TEAL, TEAL2, "#6FE8DA"),
        (0.78, 2.6, 1, 0.6, 2, -3, SUN, SUN2, "#FFE588"),
    ):
        with moved(m, (0, y, z), (22, 0, yaw)):
            with moved(m, (s * off, 0, 0), (0, -roll, 0)):
                m.plate((0, 0, 0), [(s * a, b) for a, b in out], 0.55, c, tex="wood", c2=c2, ts=1.6)
                m.plate((0, 0.25, 0), [(s * a, b) for a, b in ins], 0.14, cl, tex="skin", c2=c, ts=1.4)  # solid: a decal leaves a slit seen from behind
                decal(m, front(star(0.4), s * -0.85, 0.335, 0), "#FFFDF4" if c != SUN else NAVY, n=(0, 1, 0), tex="glow")
                for x in (0, 0.85):
                    decal(m, [(s * (a + x), 0.335, b) for a, b in chev], NAVY, n=(0, 1, 0), tex="glow")


@S.model(tris=750, res=1024)
def HubTrampoline(m):
    m.piece("Body")
    n = 12
    spin(m, (0, 0, 0), [(5.6, 0), (5.6, 0.12), (0, 0.12)], FOOT, sides=n, tex="plain")
    # padded ring
    prof = [(4.55, 1.55), (5.05, 1.85), (5.05, 2.25), (4.75, 2.6), (3.95, 2.6), (3.7, 2.3), (3.75, 1.75)]
    for k, (c, c2) in enumerate(((SKY, SKY2), ("#FFFFFF", "#C8DCF4"))):
        spin(m, (0, 0, 0), prof, c, sides=n, pick=lambda i, r, k=k: i % 2 == k, tex="cloth", c2=c2, ts=1.5)
    spin(m, (0, 0, 0), [(3.75, 1.75), (4.55, 1.55)], NAVY, sides=n, tex="plain")
    for a in range(30, 360, 60):  # legs with rubber feet
        m.tube([pol(4.3, a, 1.9), pol(4.75, a, 1.0), pol(4.55, a, 0.25)], [0.36, 0.36, 0.36], NAVY, sides=6, curve=False, smooth=False, tex="metal", c2=NAVY2)
        lathe(m, pol(4.5, a), [(0.62, 0), (0.62, 0.3), (0.45, 0.45)], SUN, sides=6, tex="metal", c2=SUN2)
    m.piece("Extra", joint=(0, 0, 0.3))
    # coil spring and the mat it pushes
    turns = [(1.25 * math.cos(rad(72 * i)), 1.25 * math.sin(rad(72 * i)), 0.32 + 0.12 * i) for i in range(16)]
    m.tube(turns, 0.2, STEEL, sides=4, curve=False, smooth=False, tex="metal", c2=STEEL2)
    spin(m, (0, 0, 0), [(0, 2.1), (3.4, 2.15)], NAVY, sides=n, tex="plain")
    spin(m, (0, 0, 0), [(3.4, 2.1), (3.68, 2.3), (3.5, 2.55), (3.15, 2.62)], NAVY, sides=n, tex="metal", c2=NAVY2)
    for k, c in enumerate((SKY2, "#2F7CEC")):
        spin(m, (0, 0, 0), [(3.15, 2.62), (0, 2.62)], c, sides=n, pick=lambda i, r, k=k: i % 2 == k, tex="cloth", c2="#1650B8", ts=2)
    for i in range(n):  # clips where the springs hook on
        a = i * 30 + 15
        with moved(m, pol(3.42, a, 2.56), (0, 0, -a)):
            decal(m, [(-0.2, -0.42, 0.08), (0.2, -0.42, 0.08), (0.2, 0.2, 0.02), (-0.2, 0.2, 0.02)], SUN, tex="glow")
    decal(m, [(x, y, 2.65) for x, y in star(2.35, 0.5)], "#F6E1D8", tex="skin", c2="#EFC2B4")
    decal(m, [(x, y, 2.68) for x, y in star(1.6, 0.5)], SUN, tex="skin", c2="#FF9F1E")


@S.model(tris=1200, res=1024)
def HubDummy(m):
    m.piece("Body", joint=(0, 0, 0))
    f, d = "#27C7B0", "#1569B0"
    # crate base, pole
    m.box((0, 0, 0.35), (3.6, 3.2, 0.7), "#E8994E", bevel=0.14, tex="wood", c2="#A04A3C", ts=1.5)
    for x in (-1.45, 1.45):
        m.box((x, 0, 0.42), (0.5, 3.36, 0.86), NAVY, bevel=0.08, tex="metal", c2=NAVY2)
    m.cyl((0, 0, 1.2), 0.36, 1.4, STEEL, sides=8, bevel=0, tex="metal", c2=STEEL2, smooth=False)
    # stuffed sack
    m.ball((0, 0, 2.75), (1.55, 1.25, 1.4), f, tex="cloth", c2=d, ts=1.3, soft="b")
    m.ball((0, 0.05, 2.1), (1.65, 1.3, 0.95), f, tex="cloth", c2=d, ts=1.3, soft="b")
    o = Vector((0, 1.33, 2.55))
    ax = Vector((0, 1, 0.2)).normalized()
    for r, c, k in ((1.02, "#FFF1D6", 0.02), (0.74, "#F0442E", 0.06), (0.46, "#FFF1D6", 0.1), (0.2, "#F0442E", 0.14)):
        spin(m, o + ax * k, [(r, -0.12), (r, 0.03), (0, 0.05)], c, rot=aim(ax), sides=12, tex="cloth", c2=shade(c, 0.8))
    for s in (-1, 1):  # stick arms in foam gloves
        m.tube([(s * 1.2, 0, 3.1), (s * 2.1, 0.15, 3.2), (s * 2.9, 0.4, 3.75)], [0.2, 0.18, 0.18], "#D88A48", sides=5, curve=False, smooth=False, tex="wood", c2="#8A4238")
        m.ball((s * 3.05, 0.45, 4.1), (0.62, 0.5, 0.62), ORANGE, tex="cloth", c2=ORANGE2, ts=1.6, soft="g%d" % s)
        m.ball((s * 2.55, 0.65, 4.2), (0.28, 0.28, 0.36), ORANGE, tex="cloth", c2=ORANGE2, ts=1.6, soft="g%d" % s)
        lathe(m, (s * 2.75, 0.33, 3.45), [(0.42, 0), (0.46, 0.3)], CREAM, sides=8, rot=(0, s * 24, 0), tex="cloth", c2=CREAM2)
    for x, y, z, a in ((0.9, -0.4, 1.35, 60), (-0.8, 0.6, 1.3, -40), (0.2, 0.9, 1.25, 10), (-0.5, -0.8, 1.3, 200)):  # straw leaking out
        m.cone((x, y, z), 0.24, 0.8, SUN, rot=(165, a / 6, 0), sides=4, smooth=False, tex="wood", c2=SUN2)
    m.piece("Head", joint=(0, 0, 3.75))
    m.ball((0, 0, 4.9), (1.6, 1.3, 1.2), f, tex="cloth", c2=d, ts=1.3, soft="h")
    m.ball((0, 0.25, 4.35), (1.45, 1.2, 0.75), f, tex="cloth", c2=d, ts=1.3, soft="h")
    # traffic cones for horns
    for s in (-1, 1):
        with moved(m, (s * 1.0, -0.15, 5.65), (0, s * 26, 0)):
            lathe(m, (0, 0, 0), [(0.68, 0), (0.68, 0.14), (0.44, 0.18), (0.13, 1.5), (0, 1.52)], ORANGE, sides=8, tex="metal", c2=ORANGE2)
            spin(m, (0, 0, 0), [(0.385, 0.6), (0.29, 1.0)], "#FFF6E4", sides=8, tex="plain")
    m.eye((-0.62, 1.0, 5.25), 0.52, iris="#E2352E")
    with moved(m, (0.62, 1.12, 5.25), aim((0.12, 1, 0.7))):  # the other eye is a button
        lathe(m, (0, 0, 0), [(0.5, -0.2), (0.52, 0.14), (0.4, 0.2), (0.34, 0.12), (0, 0.12)], SUN, sides=10, tex="metal", c2=SUN2)
        for x, y in ((-0.12, -0.12), (0.12, 0.12), (-0.12, 0.12), (0.12, -0.12)):
            decal(m, [(x + a, y + b, 0.15) for a, b in ((0.08, 0), (0, 0.08), (-0.08, 0), (0, -0.08))], INK, tex="glow")
    # stitched grin with odd teeth
    m.ball((0, 1.22, 4.42), (0.95, 0.4, 0.38), "#6B1238", detail=2, tex="glow")
    m.teeth((0, 1.5, 4.68), 1.3, 4, 0.36)
    m.teeth((0.1, 1.46, 4.2), 0.8, 2, 0.3, down=False)


# ------------------------------------------------------------------ boards, mast and airship
@S.model(tris=1200, res=1024)
def HubBoard(m):
    m.piece("Body")
    m.box((0, 0, 0.5), (14, 3.4, 1.0), STONE, bevel=0.3, tex="stone", c2=STONE2, ts=1.6)
    m.box((0, 0, 1.2), (12.8, 2.5, 0.6), NAVY, bevel=0.12, tex="metal", c2=NAVY2, ts=1.5)
    m.box((0, -0.1, 5.2), (11.4, 0.9, 7.6), NAVYD, bevel=0, tex="metal", c2=NAVY2, ts=1.5)
    # the blank face: x -4.95..4.95, z 1.9..8.3, y 0.42
    decal(m, [(-4.95, 0.42, 1.9), (4.95, 0.42, 1.9), (4.95, 0.42, 8.3), (-4.95, 0.42, 8.3)], "#1F2B63", n=(0, 1, 0), tex="glow")
    for z in (1.72, 8.55):
        m.box((0, 0.35, z), (11.0, 0.95, 0.6), ORANGE, bevel=0.14, tex="metal", c2=ORANGE2, ts=1.6)
    for s in (-1, 1):
        m.box((s * 5.25, 0.35, 5.1), (0.6, 0.95, 6.3), ORANGE, bevel=0.14, tex="metal", c2=ORANGE2, ts=1.6)
        m.box((s * 6.2, 0, 5.1), (1.4, 1.9, 8.0), NAVY, bevel=0.2, tex="metal", c2=NAVY2, ts=1.5)
        for z in (2.6, 5.1, 7.6):  # light strips down the posts
            m.box((s * 6.2, 0.93, z), (0.5, 0.2, 1.7), TEALL, bevel=0, tex="glow")
        m.box((s * 6.2, 0, 9.3), (1.8, 2.3, 0.5), SUN, bevel=0.14, tex="metal", c2=SUN2)
        spin(m, (s * 6.2, 0, 9.5), [(0.75, 0), (0.8, 0.35), (0.5, 0.8), (0, 0.95)], GLOW, sides=8, tex="glow")
        for i in range(4):
            bulb(m, (s * (0.75 + 1.4 * i), 0.82, 1.72), 0.21, SUN, n=(0, 1, 0), sides=6)
        for x, z in ((0.95, 10.32), (1.72, 10.32), (2.75, 9.72), (3.65, 9.62), (4.5, 9.52)):  # lights along the crest
            bulb(m, (s * x, 0.45, z), 0.24, (SUN, TEALL)[int(x * 10) % 2], sides=6)
    # crest with the three medals
    m.plate((0, 0, 0), [(-5.0, 8.6), (5.0, 8.6), (4.6, 9.5), (2.6, 9.75), (1.9, 10.3), (-1.9, 10.3), (-2.6, 9.75), (-4.6, 9.5)], 1.7, NAVY, tex="metal", c2=NAVY2, ts=1.5)
    for x, z, r0, c, c2, k in ((0, 9.5, 0.82, SUN, SUN2, 5), (-3.35, 9.15, 0.6, "#E3EBFA", "#7E8CC8", 0), (3.35, 9.15, 0.6, "#F0935A", "#9C3F3A", 0)):
        spin(m, (x, 0.84, z), [(r0, 0), (r0, 0.22), (r0 * 0.8, 0.3), (r0 * 0.74, 0.2), (0, 0.2)], c, rot=aim((0, 1, 0)), sides=10, tex="metal", c2=c2, ts=1.6)
        decal(m, front(star(r0 * 0.62), x, 1.08, z), "#FFFDF0" if k else NAVY, n=(0, 1, 0), tex="glow")
    # crown
    bm = bmesh.new()
    k = 10
    lo = [bm.verts.new(pol(1.05, i * 36, 10.2)) for i in range(k)]
    hi = [bm.verts.new(pol(1.35, i * 36, 11.35 if i % 2 == 0 else 10.65)) for i in range(k)]
    li = [bm.verts.new(pol(1.12, i * 36, 11.25 if i % 2 == 0 else 10.6)) for i in range(k)]
    fl = [bm.verts.new(pol(0.95, i * 36, 10.45)) for i in range(k)]
    for i in range(k):
        j = (i + 1) % k
        for a, b in ((lo, hi), (hi, li), (li, fl)):
            bm.faces.new((a[i], b[i], b[j], a[j]))
    bm.faces.new(fl[::-1])
    sheet(m, bm, SUN, tex="metal", c2=SUN2, ts=1.6)
    for i in range(5):
        spin(m, pol(1.35, i * 72, 11.4), [(0, -0.2), (0.2, 0), (0, 0.24)], (ORANGE, TEALL)[i % 2], sides=6, tex="glow")


@S.model(tris=1000, res=1024)
def HubAntenna(m):
    m.piece("Body")
    lathe(m, (0, 0, 0), [(3.4, 0), (3.4, 0.55), (3.0, 0.9)], STONE, sides=8, tex="stone", c2=STONE2, ts=1.6)
    lathe(m, (0, 0, 0), [(2.8, 0.8), (2.8, 1.15), (2.6, 1.25)], PLUM, sides=8, tex="metal", c2=PLUM2, ts=1.5)
    # lattice mast
    def leg(k, z):
        t = (z - 1.0) / 8.6
        return pol(2.35 + (0.8 - 2.35) * t, 45 + 90 * k, z)
    for k in range(4):
        bar(m, leg(k, 1.0), leg(k, 9.7), 0.42, PLUM, tex="metal", c2=PLUM2, ts=1.5)
        for z in (3.6, 6.2, 8.4):
            bar(m, leg(k, z), leg(k + 1, z), 0.3, "#FFF2E0", tex="metal", c2=CREAM2)
        for z0, z1 in ((1.2, 3.6), (3.6, 6.2), (6.2, 8.4)):
            a, b = (k, k + 1) if z0 != 3.6 else (k + 1, k)
            bar(m, leg(a, z0), leg(b, z1), 0.24, CORAL, tex="metal", c2=PLUM2)
    slab(m, [tuple(pol(1.7, 45 * i + 22.5).xy) for i in range(8)], 9.5, 10.0, PLUM, chamfer=0.15, tex="metal", c2=PLUM2, ts=1.5)
    # control desk
    with moved(m, (0, 2.3, 1.1)):
        prism(m, [(-0.6, 0), (0.8, 0), (0.95, 1.0), (-0.1, 1.9), (-0.6, 1.9)], -1.2, 1.2, PLUM, tex="metal", c2=PLUM2, ts=1.5)
        n = Vector((0, 0.9, 1.05)).normalized()
        q = Vector((0, -1.05, 0.9)) / 1.383
        o = Vector((0, 0.425, 1.45)) + n * 0.04
        decal(m, [o + Vector((x, 0, 0)) + q * h for x, h in ((-0.95, -0.35), (0.25, -0.35), (0.25, 0.45), (-0.95, 0.45))], TEALL, n=n, tex="glow")
        for x, h, c in ((0.55, 0.25, ORANGE), (0.9, 0.25, SUN), (0.55, -0.2, SUN), (0.9, -0.2, TEAL)):
            bulb(m, o + Vector((x, 0, 0)) + q * h, 0.15, c, n=n, sides=5)
    # striped mast and beacon
    for i in range(4):
        spin(m, (0, 0, 0), [(0.36 - 0.02 * i, 10.0 + i), (0.34 - 0.02 * i, 11.0 + i)], (CORAL, "#FFF2E0")[i % 2], sides=7, tex="metal", c2=(PLUM2, CREAM2)[i % 2])
    for z, r0 in ((12.2, 0.95), (12.95, 0.8)):
        lathe(m, (0, 0, z), [(r0 - 0.1, -0.13), (r0, 0), (r0 - 0.1, 0.13)], TEAL, sides=10, tex="metal", c2=TEAL2)
    lathe(m, (0, 0, 0), [(0.62, 14.0), (0.72, 14.15), (0.72, 14.45), (0.6, 14.55)], PLUM, sides=8, tex="metal", c2=PLUM2)
    spin(m, (0, 0, 0), [(0.55, 14.5), (0.66, 15.0), (0.5, 15.6), (0, 16.0)], "#FF5A3C", sides=8, tex="glow")
    # listening dish
    ax = Vector((0, 1, 0.95)).normalized()
    c = Vector((0, 2.35, 10.4))
    rot = aim(ax)
    bar(m, (0, 0.2, 9.8), c + ax * 0.15, 0.75, STEEL, tex="metal", c2=STEEL2)
    spin(m, c, [(0.5, 0.0), (1.7, 0.3), (2.7, 0.95), (3.15, 1.6)], PLUM, rot=rot, sides=12, tex="metal", c2=PLUM2, ts=1.5)
    for k, (col, c2) in enumerate((("#F6DFD6", "#EE9F8E"), (CORAL, PLUM))):
        spin(m, c, [(3.02, 1.66), (2.6, 1.1), (1.6, 0.5), (0, 0.28)], col, rot=rot, sides=12, pick=lambda i, r, k=k: i % 2 == k, tex="metal", c2=c2, ts=1.5)
    spin(m, c, [(3.1, 1.5), (3.3, 1.6), (3.25, 1.8), (3.0, 1.78), (2.95, 1.6)], STEEL, rot=rot, sides=12, tex="metal", c2=SUN2, ts=1.5)
    qt = ax.to_track_quat("Z", "Y")
    for a in (0, 120, 240):
        bar(m, c + qt @ pol(2.4, a, 1.0), c + ax * 2.9, 0.16, STEEL, tex="metal", c2=STEEL2)
    m.ball(c + ax * 2.95, 0.42, ORANGE, detail=1, tex="glow", smooth=False)


@S.model(tris=1700, res=1024)
def HubBlimp(m):
    m.piece("Body")
    zc, n = 12.0, 12
    prof = [(0, -14.6), (1.7, -13.6), (3.4, -10.6), (4.8, -6.0), (5.35, -0.6), (5.2, 4.6), (4.45, 8.6), (3.2, 11.6), (1.7, 13.7), (0, 14.6)]
    along = (-90, 0, 0)

    def skin(y, a, lift=0.0):
        """Point on the envelope: y along it, a round it (0 = belly, 90 = right side, 180 = top)."""
        for (r0, y0), (r1, y1) in zip(prof, prof[1:]):
            if y <= y1:
                break
        rr = r0 + (r1 - r0) * (y - y0) / (y1 - y0) + lift
        return Vector((rr * math.sin(rad(a)), y, zc - rr * math.cos(rad(a))))

    for k, (c, c2) in enumerate((("#F8E6DA", "#F2CDBE"), (ORANGE, "#F0541F"))):  # striped hull, orange face
        spin(m, (0, 0, zc), prof, c, rot=along, sides=n, pick=lambda i, r, k=k: (r < 6 and i % 2 == k) or (r >= 6 and k == 1), smooth=True, tex="cloth", c2=c2, ts=2.4)
    spin(m, (0, 0, zc), [(4.4, 8.35), (4.62, 8.45), (4.5, 8.95), (4.25, 9.05)], NAVY, rot=along, sides=n, tex="metal", c2=NAVY2, ts=1.5)
    spin(m, (0, 0, zc), [(1.2, -14.1), (2.1, -13.3), (1.95, -13.0)], NAVY, rot=along, sides=n, tex="metal", c2=NAVY2, ts=1.5)
    # face: grin round the nose, eyes looking down at the players, stubby horns
    span, steps = 118, 12
    lips = []
    for i in range(steps + 1):
        t = -1 + 2 * i / steps
        lips.append((t * span, 12.5 - 0.5 * t * t, 12.5 - 0.5 * t * t - 2.5 * (1 - t * t) - 0.02))
    bm = bmesh.new()
    up = [bm.verts.new(skin(f, a, 0.12)) for a, f, _ in lips]
    dn = [bm.verts.new(skin(b, a, 0.12)) for a, _, b in lips]
    for i in range(steps):
        bm.faces.new((up[i], dn[i], dn[i + 1], up[i + 1]))
    bm.normal_update()
    if sum(f.normal.dot(f.calc_center_median() - Vector((0, 8, zc))) for f in bm.faces) < 0:
        for f in bm.faces:
            f.normal_flip()
    sheet(m, bm, "#7A1238", tex="glow")
    for i in range(1, steps):
        a, f, b = lips[i]
        da = 7.5
        for y0, y1, w in ((f + 0.12, f - min(1.15, (f - b) * 0.62), da), (b - 0.12, b + min(0.7, (f - b) * 0.35), da * 0.8)):
            if (y0 > y1) or i % 2:
                p = [skin(y0, a - w, 0.17), skin(y0, a + w, 0.17), skin(y1, a, 0.2)]
                decal(m, p, "#FFF6DC", n=skin(y0, a) - Vector((0, 6, zc)), tex="bone", c2="#F0C08C")
    for s in (-1, 1):
        m.eye(skin(10.7, 180 - s * 38, 0.25), 1.6, look=(s * 0.2, 1, 0.3), iris="#13A79C", lid=NAVY, lid_open=1.0, angry=True)
        b = skin(7.3, 180 - s * 38, -0.2)
        m.tube([b, b + Vector((s * 1.1, 0.1, 1.3)), b + Vector((s * 1.25, 0.9, 2.7))], [0.85, 0.6, 0.0], CREAM, sides=7, tex="shell", c2="#C8503C", ts=2)
    for y0, big, c, c2, lift in ((1.8, 2.9, NAVY, NAVY2, 0.2), (1.8, 2.1, SUN, SUN2, 0.3)):  # star on the back, wrapped over the hull
        bm = bmesh.new()
        mid = bm.verts.new(skin(y0, 180, lift))
        rim = [bm.verts.new(skin(y0 + v, 180 - math.degrees(u / 5.3), lift)) for u, v in star(big, 0.5)]
        for i in range(10):
            bm.faces.new((mid, rim[(i + 1) % 10], rim[i]))
        sheet(m, bm, c, tex="cloth", c2=c2, ts=1.6)
    # tail fins
    for k in range(4):
        with moved(m, (0, 0, zc), (0, 90 * k, 0)):
            with moved(m, rot=(0, 0, 90)):
                m.plate((0, 0, 0), [(-14.0, 1.2), (-7.6, 3.6), (-9.6, 5.6), (-11.4, 6.7), (-14.6, 6.7), (-14.0, 4.0)], 0.6, NAVY, tex="metal", c2=NAVY2, ts=1.5)
                m.plate((0, 0, 0), [(-11.5, 6.0), (-10.8, 6.2), (-11.3, 7.0), (-14.9, 7.0), (-14.6, 6.0)], 0.76, SUN, tex="metal", c2=SUN2, ts=1.5)
    # gondola
    m.box((0, 0.6, 6.5), (3.0, 8.6, 1.4), NAVY, bevel=0.35, tex="metal", c2=NAVY2, ts=1.5)
    m.box((0, 0.6, 5.45), (2.7, 8.0, 1.1), CREAM, bevel=0.3, taper=1.0, tex="metal", c2=CREAM2, ts=1.5)
    for s in (-1, 1):
        for i in range(4):
            y = -2.1 + 1.8 * i
            decal(m, [(s * 1.54, y - 0.6, 6.15), (s * 1.54, y + 0.6, 6.15), (s * 1.54, y + 0.6, 6.95), (s * 1.54, y - 0.6, 6.95)], TEALL, n=(s, 0, 0), tex="glow")
        # engines
        bar(m, (s * 1.3, -1.6, 5.6), (s * 2.8, -1.6, 5.6), 0.5, STEEL, tex="metal", c2=STEEL2)
        lathe(m, (s * 3.0, -1.6, 5.6), [(0.3, -1.0), (0.62, -0.7), (0.72, 0.5), (0.4, 1.0)], ORANGE, sides=8, rot=along, tex="metal", c2=ORANGE2, ts=1.5)
        for t in (35, 125):
            with moved(m, (s * 3.0, -2.72, 5.6), (0, t, 0)):
                m.plate((0, 0, 0), [(-1.35, -0.1), (-1.2, -0.3), (0, -0.14), (1.2, -0.3), (1.35, 0.1), (1.2, 0.3), (0, 0.14), (-1.2, 0.3)], 0.14, SUN, tex="metal", c2=SUN2)
    decal(m, [(-1.1, 4.94, 6.15), (1.1, 4.94, 6.15), (1.1, 4.94, 6.95), (-1.1, 4.94, 6.95)], TEALL, n=(0, 1, 0), tex="glow")
    # blank banner, readable from both sides (x = +-0.2, y -6.6..7.8, z 0.45..3.95)
    for y in (-3.0, 4.2):
        bar(m, (0, y, 3.9), (0, y, 5.2), 0.24, STEEL, tex="metal", c2=STEEL2)
    m.box((0, 0.6, 2.2), (0.3, 15.2, 4.1), ORANGE, bevel=0, tex="cloth", c2=ORANGE2, ts=1.6)
    for s in (-1, 1):
        decal(m, [(s * 0.2, -6.6, 0.45), (s * 0.2, 7.8, 0.45), (s * 0.2, 7.8, 3.95), (s * 0.2, -6.6, 3.95)], CREAM, n=(s, 0, 0), tex="glow")
    for z in (0.18, 4.22):
        m.tube([(0, -7.4, z), (0, 8.6, z)], [0.3, 0.3], SUN, sides=6, curve=False, smooth=False, tex="metal", c2=SUN2, ts=1.5)


S.run()
