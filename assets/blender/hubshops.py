"""Hub shops: seven booths on the rooftop base. Each roof says what it sells from far away.

Layout shared by all seven: 16 x 10 deck with its floor at Z = 0.4, shopkeeper stands at (0, 1.6, 0.4) facing +Y
behind the counter (y 3.2 to 4.8), roof stays behind y = 1.9 so the high camera still sees the shopkeeper.
Every shop owns one roof colour (Weapons orange, Heroes purple, Perks teal, Store red, Index leather brown, Rewards gold,
Pass blue) and stands on a dark ring that cuts it out of the sand floor. Green and hot pink belong to the portal and the pads.
Every shop has one blank cream sign: its centre, size and tilt are in SIGNS below, for the text the game adds.
Preview a shopkeeper with: py -3 run.py hubshops.py --only ShopStore --draft --ghost   (--back shows the rear)
"""

import math
import os
import sys
from contextlib import contextmanager

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import INK, shade

S = kit.Set("hubshops")

NAVY, NAVY2, NAVYL = "#3A57AE", "#25246E", "#5B7BD2"
CREAM, CREAM2, CREAMT = "#FFE9CB", "#EE9F78", "#E9D6C2"
ORANGE, ORANGE2, ORANGEL = "#FF7A1F", "#D42B3A", "#FF9A45"
TEAL, TEAL2, TEALL = "#22C9BC", "#1270B4", "#7DF5E4"
SUN, SUN2 = "#FFCB2E", "#F2701E"
STEEL, STEEL2 = "#B4C2E4", "#5F69B4"
FOOT = "#20234C"  # the dark ring round every shop
GLOW, NEON, PAPER = "#FFE680", "#4DFFE6", "#FFF4DE"

# blank sign panels: centre of the face, (width, height), degrees it leans back
SIGNS = {}

# ------------------------------------------------------------------ kit workarounds (this file only)
# One-sided decals and liners have a single wall, so the kit's "is it buried" ray count is wrong behind them.
_solid_tree = kit._tree
kit._tree = lambda ob: BVHTree.FromPolygons([], []) if ob.get("open") else _solid_tree(ob)

# Edge highlights are only painted on fully flat shapes: switch them on for smooth shapes with creased rims.
_paint_rigid = kit._paint_rigid


def _paint_crisp(part, painter):
    _paint_rigid(part, painter)
    if part.get("crisp"):
        me = part["ob"].data
        dims = [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)]
        w = min(painter.radius * 0.04, min(dims) * 0.12)
        for d in me.attributes["Edge"].data:
            d.value = w


kit._paint_rigid = _paint_crisp

# The kit's normal repair turns some concave cut-outs inside out: a closed shape with negative volume is flipped back.
_add = kit.Model._add


def _add_outward(self, *a, **kw):
    _add(self, *a, **kw)
    me = self.pieces[self.current]["parts"][-1]["ob"].data
    vol = 0.0
    for f in me.polygons:
        q = [me.vertices[i].co for i in f.vertices]
        vol += sum(q[0].dot(b.cross(c)) for b, c in zip(q[1:], q[2:]))
    if vol < 0:
        me.flip_normals()
    return self


kit.Model._add = _add_outward

# Previews hide back faces like Roblox does, so a wall that faces the wrong way shows up as a hole.
# --back turns the model round in a draft to look at its rear.
_render = kit.Set._render


def _render_culled(self, *a):
    bpy.context.scene.display.shading.show_backface_culling = True
    if "--back" in sys.argv:
        for ob in self.final:
            ob.data.transform(Matrix.Rotation(math.pi, 4, "Z"))
    _render(self, *a)


kit.Set._render = _render_culled


# ------------------------------------------------------------------ helpers
def rad(a):
    return math.radians(a)


def pol(r, a, z=0.0):
    """Point on a circle seen from above; a = 0 is the front (+Y), 90 is +X."""
    return Vector((r * math.sin(rad(a)), r * math.cos(rad(a)), z))


def aim(d):
    """Rotation that turns +Z towards d."""
    return tuple(math.degrees(x) for x in Vector(d).normalized().to_track_quat("Z", "Y").to_euler())


def last(m):
    return m.pieces[m.current]["parts"][-1]["ob"].data


@contextmanager
def moved(m, loc=(0, 0, 0), rot=(0, 0, 0), s=1.0):
    """Everything added inside the block is scaled, turned, then moved."""
    parts = m.pieces[m.current]["parts"]
    n = len(parts)
    yield
    r = Euler([rad(a) for a in rot]).to_matrix()
    M = Matrix.Translation(Vector(loc)) @ r.to_4x4() @ Matrix.Scale(s, 4)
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
    m.pieces[m.current]["parts"][-1]["ob"]["open"] = True
    return m


def decal(m, pts, color, n=(0, 0, 1), **kw):
    """Flat painted-on polygon looking along n: costs corners - 2 triangles."""
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    f.normal_update()
    if f.normal.dot(Vector(n)) < 0:
        f.normal_flip()
    return sheet(m, bm, color, **kw)


def spin(m, loc, profile, color, rot=(0, 0, 0), sides=12, pick=None, sq=(1, 1), **kw):
    """Open lathe, facet 0 faces the front. A profile that runs up, then inwards, looks outwards; one that runs down
    is a liner. pick(i, row) chooses facets (stripes, windows)."""
    bm = bmesh.new()
    st = 360 / sides
    rings = []
    for r, z in profile:
        if r < 1e-3:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((p.x * sq[0], p.y * sq[1], z)) for p in (pol(r, (i - 0.5) * st) for i in range(sides))])
    for k, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(sides):
            if pick and not pick(i, k):
                continue
            j = (i + 1) % sides
            bm.faces.new(list(dict.fromkeys([a[i % len(a)], b[i % len(b)], b[j % len(b)], a[j % len(a)]])))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.transform(Matrix.Translation(Vector(loc)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4())
    return sheet(m, bm, color, **kw)


def crisp(m, angle=33):
    """Smooth shading on the last shape, but every edge sharper than angle stays a hard crease."""
    part = m.pieces[m.current]["parts"][-1]
    me = part["ob"].data
    bm = bmesh.new()
    bm.from_mesh(me)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0) < rad(angle)
    bm.to_mesh(me)
    bm.free()
    part["crisp"] = True
    return m


def skin_rings(bm, rings):
    for a, b in zip(rings, rings[1:]):
        n = max(len(a), len(b))
        for i in range(n):
            j = (i + 1) % n
            q = list(dict.fromkeys([a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]))
            if len(q) >= 3:
                bm.faces.new(q)
    for r in (rings[0], rings[-1]):
        if len(r) > 2:
            bm.faces.new(r)


def turn(m, loc, profile, color, axis="z", sides=12, sq=(1, 1), angle=33, rot=None, **kw):
    """Closed lathe along an axis with crisp rims, a flat facet to the front. profile = (radius, distance along it)."""
    bm, rings = bmesh.new(), []
    for r, z in profile:
        if r < 1e-3:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((p.x * sq[0], p.y * sq[1], z)) for p in (pol(r, (i + 0.5) * 360 / sides) for i in range(sides))])
    skin_rings(bm, rings)
    m._add(bm, loc, rot or {"z": (0, 0, 0), "y": (-90, 0, 0), "x": (0, 90, 0)}[axis], color, **kw)
    return crisp(m, angle)


def loft(m, secs, color, ch=0.16, **kw):
    """Gun body along Y from (y, half width, z low, z high) sections with cut corners."""
    bm, rings = bmesh.new(), []
    for y, w, a, b in secs:
        c = min(ch, w * 0.8, (b - a) * 0.42)
        pts = [(w, a + c), (w, b - c), (w - c, b), (c - w, b), (-w, b - c), (-w, a + c), (c - w, a), (w - c, a)]
        rings.append([bm.verts.new((px, y, pz)) for px, pz in pts])
    skin_rings(bm, rings)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    return crisp(m)


def orb(m, loc, r, color, u=8, v=6, sq=(1, 1, 1), rot=(0, 0, 0), **kw):
    """Round ball for 2 * u * (v - 1) tris."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bmesh.ops.scale(bm, vec=sq, verts=bm.verts)
    return m._add(bm, loc, rot, color, **kw)


def eyeball(m, loc, r, look=(0, 1, 0.75), iris="#3A2A6B", size=0.7, u=8, v=6, slit=False):
    d = Vector(look).normalized()
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bm.transform(d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    return m._add(bm, loc, (0, 0, 0), "#FFFFFF", tex="eye", c2=iris, eye={"c": Vector(loc), "d": d, "size": size, "slit": slit, "pupil": kit._lin(INK)})


def prism(m, prof, x0, x1, color, **kw):
    """Outline of (y, z) points pushed along X."""
    bm = bmesh.new()
    a, b = [[bm.verts.new((x, y, z)) for y, z in prof] for x in (x0, x1)]
    for i in range(len(prof)):
        j = (i + 1) % len(prof)
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(a)
    bm.faces.new(b)
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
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
    skin_rings(bm, rings)
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    kw.setdefault("smooth", False)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def block(m, x, y, z, color, **kw):
    """Box from its (low, high) extents: 12 triangles."""
    kw.setdefault("bevel", 0)
    return m.box([(a + b) / 2 for a, b in (x, y, z)], [b - a for a, b in (x, y, z)], color, **kw)


def octo(rx, ry, c):
    """Rectangle with cut corners."""
    return [(rx - c, -ry), (rx, c - ry), (rx, ry - c), (rx - c, ry), (c - rx, ry), (-rx, ry - c), (-rx, c - ry), (c - rx, -ry)]


def ngon(r, n, turn=0.0):
    return [(r * math.sin(2 * math.pi * i / n + rad(turn)), r * math.cos(2 * math.pi * i / n + rad(turn))) for i in range(n)]


def star(r, k=0.45, n=5, turn=0.0):
    """Star outline as (x, up) pairs, one point up."""
    return [((r if i % 2 == 0 else r * k) * math.sin(math.pi * i / n + rad(turn)), (r if i % 2 == 0 else r * k) * math.cos(math.pi * i / n + rad(turn))) for i in range(2 * n)]


BOLT = [(0.25, 1.0), (-0.62, -0.12), (-0.08, -0.12), (-0.3, -1.0), (0.62, 0.2), (0.1, 0.2), (0.62, 1.0)]
CHEVRON = [(0, 0.5), (0.8, -0.2), (0.8, -0.75), (0, -0.05), (-0.8, -0.75), (-0.8, -0.2)]


def front(pts, x, y, z, s=1.0):
    """(x, up) outline placed on a wall that looks to the front."""
    return [(x + s * a, y, z + s * b) for a, b in pts]


def flat(pts, x, y, z, s=1.0):
    """(x, up) outline laid on a floor, its top at the back so that a visitor reads it the right way up."""
    return [(x + s * a, y - s * b, z) for a, b in pts]


def deck(m, color, c2, floor, floor2, tex="metal", ftex="skin", ts=2, fts=2, c=1.0):
    slab(m, octo(8.8, 5.8, c + 0.4), 0, 0.14, FOOT, tex="plain")
    slab(m, octo(8, 5, c), 0, 0.4, color, chamfer=0.14, tex=tex, c2=c2, ts=ts)
    decal(m, [(x, y, 0.42) for x, y in octo(7.3, 4.4, c * 0.8)], floor, tex=ftex, c2=floor2, ts=fts)


def sign(m, loc, w, h, color, c2, tilt=20, tex="metal", face=PAPER, pts=None, back=0.5):
    """The blank panel. loc = centre of its face."""
    SIGNS[m.name] = (loc, (w, h), tilt)
    with moved(m, loc, (tilt, 0, 0)):
        m.plate((0, -0.14 - back / 2, 0), pts or octo(w / 2 + 0.35, h / 2 + 0.35, 0.45), back, color, tex=tex, c2=c2, ts=2)
        m.plate((0, -0.1, 0), octo(w / 2, h / 2, 0.25), 0.2, face, tex="plain", c2=CREAM2)


def ghost(m, at=(0, 1.6, 0.4)):
    """Shopkeeper stand-in for draft previews."""
    if "--ghost" in sys.argv:
        m.mannequin()
        for g in m.ghosts:
            g.data.transform(Matrix.Translation(at) @ Matrix.Scale(1.05, 4))


# ------------------------------------------------------------------ weapons
def toygun(m, at, rot, s, c, c2, tip, tip2, ball, tex="metal"):
    """Little display blaster, muzzle along +X."""
    with moved(m, at, rot, s):
        m.plate((0, 0, 0), [(-1.0, -0.05), (-0.85, -1.0), (-0.3, -1.0), (-0.2, -0.25), (0.8, -0.2), (0.8, 0.5), (-0.9, 0.62), (-1.25, 0.35)], 0.55, c, tex=tex, c2=c2)
        turn(m, (0.7, 0, 0.16), [(0.26, 0), (0.3, 0.45), (0.56, 0.95), (0.3, 1.0)], tip, axis="x", sides=7, tex="metal", c2=tip2)
        orb(m, (-0.15, 0, 0.78), 0.42, ball, u=6, v=5, tex="goo")


@S.model(tris=2200, res=1024)
def ShopWeapons(m):
    m.piece("Body")
    ghost(m)
    deck(m, NAVY, NAVY2, "#7D93D6", "#4C5BB0", ftex="metal")
    for i in range(8):  # hazard kerb
        x = -7.0 + 1.75 * i
        decal(m, [(x, 4.96, 0.44), (x + 0.9, 4.96, 0.44), (x + 1.35, 4.42, 0.44), (x + 0.45, 4.42, 0.44)], SUN, tex="skin", c2=SUN2)
    # armoury walls
    for k, (r, c) in enumerate(((2.3, ORANGE), (1.55, PAPER), (0.8, ORANGE))):  # rear emblem
        decal(m, front(ngon(r, 12, 15), 0, -4.93 - 0.02 * k, 3.6), c, n=(0, -1, 0), tex="skin", c2=ORANGE2 if c == ORANGE else CREAM2)
    block(m, (-6.8, 6.8), (-4.9, -4.3), (0.4, 6.8), NAVY, tex="metal", c2=NAVY2, ts=2)
    block(m, (-5.9, 5.9), (-4.4, -4.15), (1.2, 6.4), "#2FB4C8", tex="skin", c2="#1C64B0", ts=2)
    for s in (-1, 1):
        prism(m, [(-4.9, 0.4), (0.4, 0.4), (0.4, 2.6), (-1.2, 4.0), (-1.2, 6.8), (-4.9, 6.8)], s * 7.5, s * 6.8, ORANGE, tex="metal", c2=ORANGE2, ts=2)
        m.box((s * 7.05, 1.0, 3.55), (0.75, 0.75, 6.3), STEEL, bevel=0.14, tex="metal", c2=STEEL2, ts=2)
        block(m, (s * 7.05 - 0.55, s * 7.05 + 0.55), (0.45, 1.55), (2.0, 2.7), ORANGE, tex="metal", c2=ORANGE2)
        block(m, (s * 7.05 - 0.55, s * 7.05 + 0.55), (0.45, 1.55), (4.9, 5.6), ORANGE, tex="metal", c2=ORANGE2)
    toygun(m, (-4.3, -3.75, 3.9), (0, -18, 0), 1.15, "#FF5A4A", "#A81D55", SUN, SUN2, TEALL)
    toygun(m, (3.9, -3.75, 4.0), (0, -18, 0), 1.15, "#9A5BF0", "#4A2AB0", CREAM, CREAM2, "#FF5FA8")
    # bunker roof
    prism(m, [(-5.0, 6.7), (1.5, 6.7), (1.75, 7.0), (1.3, 7.55), (-4.7, 7.55), (-5.0, 7.2)], -7.4, 7.4, ORANGE, tex="metal", c2=ORANGE2, ts=2)
    for s in (-1, 1):
        prism(m, [(-5.2, 6.55), (1.6, 6.55), (2.0, 7.0), (1.4, 7.75), (-4.8, 7.75), (-5.2, 7.25)], s * 8.0, s * 6.9, CREAM, tex="metal", c2=CREAM2, ts=2)
    for s in (-1, 1):  # roof hatches and warning stripes
        m.box((s * 5.1, -3.1, 7.65), (2.2, 2.2, 0.4), STEEL, bevel=0.12, tex="metal", c2=STEEL2, ts=2)
        for k in range(3):
            decal(m, [(s * (4.35 + 0.75 * k) - 0.2, -3.9, 7.87), (s * (4.35 + 0.75 * k) + 0.2, -3.9, 7.87), (s * (4.35 + 0.75 * k) + 0.2, -2.3, 7.87), (s * (4.35 + 0.75 * k) - 0.2, -2.3, 7.87)], NAVY2, tex="plain")
        for k in range(4):
            x = s * 4.5 + 0.95 * (k - 1.5)
            decal(m, [(x - 0.5, 0.2, 7.57), (x + 0.05, 0.2, 7.57), (x + 0.5, 1.15, 7.57), (x - 0.05, 1.15, 7.57)], SUN, tex="skin", c2=SUN2)
    turn(m, (0, -1.8, 7.4), [(2.9, 0), (2.9, 0.35), (2.6, 0.55)], SUN, sides=14, sq=(1.1, 1), tex="metal", c2=SUN2)
    # the giant blaster
    o = "#3E63D8"
    with moved(m, (0.1, -1.9, 7.75), (0, 0, -58), 0.95):
        bm, rings = bmesh.new(), []  # grip
        for z, y, w, d in ((-0.1, -3.1, 0.85, 1.05), (0.4, -3.05, 0.95, 1.15), (0.9, -2.9, 0.75, 0.9), (2.6, -2.5, 0.75, 0.9)):
            rings.append([bm.verts.new((px, y + py, z)) for px, py in octo(w, d, 0.3)])
        skin_rings(bm, rings)
        m._add(bm, (0, 0, 0), (0, 0, 0), "#7A54E0", tex="cloth", c2="#3E2A9C", ts=2)
        crisp(m)
        m.box((0, -0.85, 1.75), (0.45, 0.4, 1.1), SUN, rot=(-16, 0, 0), bevel=0)
        m.tube([(0, 0.9, 2.3), (0, 0.6, 0.85), (0, -0.9, 0.5), (0, -2.2, 0.9)], 0.24, NAVYL, sides=5, curve=False, tex="metal", c2=NAVY2)
        loft(m, [(-5.5, 0.85, 2.75, 4.3), (-4.8, 1.35, 2.35, 4.95), (0.7, 1.5, 2.2, 5.05), (1.9, 1.1, 2.7, 4.6)], o, ch=0.5, tex="spots", c2="#FFC02E", ts=2.4)
        turn(m, (0, 1.6, 3.65), [(1.0, 0), (1.0, 0.9), (1.45, 2.0), (1.95, 3.3), (2.05, 4.0), (1.6, 4.05), (1.3, 3.4), (0, 3.3)], CREAM, axis="y", sides=12, tex="stripes", c2="#FF9A3C", ts=1.3)
        turn(m, (0, 1.45, 3.65), [(1.0, 0), (1.35, 0.1), (1.35, 0.6), (1.0, 0.7)], TEAL, axis="y", sides=10, tex="metal", c2=TEAL2)
        orb(m, (0, 5.35, 3.65), 1.5, "#FF5A3C", u=10, v=7, tex="goo", c2="#C4185A", ts=1.6)
        turn(m, (0, -1.9, 4.8), [(1.35, 0), (1.55, 0.2), (1.5, 0.55), (1.1, 0.75)], CREAM, sides=10, tex="metal", c2=CREAM2)
        orb(m, (0, -1.9, 5.65), 1.2, "#35D3F2", u=10, v=7, tex="goo", c2="#6B4DF0", ts=1.8)
        turn(m, (0, -1.9, 6.75), [(0.5, 0), (0.5, 0.3), (0.3, 0.42)], SUN, sides=8, tex="metal", c2=SUN2)
        turn(m, (0, -6.7, 3.5), [(0.3, 0), (0.3, 1.4)], STEEL, axis="y", sides=6, tex="metal")
        orb(m, (0, -6.7, 3.5), 0.62, SUN, u=7, v=6, tex="plain", c2=SUN2)
        for s in (-1, 1):
            decal(m, [(s * 1.47, -0.6 + 1.0 * a, 3.6 + 1.0 * b) for a, b in BOLT], CREAM, n=(s, 0, 0), tex="glow")
        turn(m, (0, 2.6, -0.1), [(0.95, 0), (0.55, 0.5), (0.5, 2.9)], NAVYL, sides=6, tex="metal", c2=NAVY2)
    sign(m, (0, 1.95, 7.85), 7.4, 1.7, SUN, SUN2)
    # armoured counter
    prism(m, [(3.2, 0.4), (4.55, 0.4), (4.85, 1.0), (4.85, 2.3), (4.6, 2.6), (3.2, 2.6)], -5.3, 5.3, NAVY, tex="metal", c2=NAVY2, ts=2)
    m.box((0, 4.0, 2.78), (11.2, 2.1, 0.42), "#F2A65A", bevel=0.12, tex="wood", c2="#C8603C", ts=2)
    for x in (-3.4, 0, 3.4):  # shooting targets
        for k, (r, c) in enumerate(((0.92, ORANGE), (0.62, PAPER), (0.32, ORANGE))):
            decal(m, front(ngon(r, 10, 18), x, 4.88 + 0.02 * k, 1.65), c, n=(0, 1, 0), tex="skin", c2=ORANGE2 if c == ORANGE else CREAM2)
    toygun(m, (-2.7, 4.0, 3.95), (0, -10, 18), 0.95, "#35C4E8", "#1C64B0", SUN, SUN2, "#FF5FA8")
    # bubble ammo and a toy rocket
    m.box((-6.75, 3.55, 1.25), (2.0, 2.0, 1.7), "#C97A3C", bevel=0, tex="wood", c2="#7A2F2A", ts=2)
    for x, y, r, c, c2 in ((-7.2, 3.95, 0.62, "#FF5FA8", "#C01F8E"), (-6.3, 3.9, 0.6, "#FFD23F", "#F2701E"), (-6.75, 3.1, 0.7, "#4FD6FF", "#3A6BE8")):
        orb(m, (x, y, 2.25), r, c, u=7, v=6, tex="goo", c2=c2)
    turn(m, (6.75, 3.5, 0.7), [(0.5, 0), (0.85, 0.7), (0.85, 2.3), (0.5, 3.2), (0, 3.7)], CREAM, sides=8, tex="stripes", c2=ORANGE, ts=2)
    for a in (0, 120, 240):
        with moved(m, (6.75, 3.5, 0.4), (0, 0, a)):
            m.plate((0, 0, 0), [(0.4, 0.5), (1.25, 0), (1.25, 0.9), (0.6, 1.9)], 0.28, TEAL, tex="metal", c2=TEAL2)


# ------------------------------------------------------------------ heroes
def chamber(m, r, h, glow, glow2, trim, trim2, n=12, win=2):
    """Tank standing on local z = 0 with an open window at the front. Creatures go inside at r = 0."""
    seen = lambda i, k: win < i < n - win
    turn(m, (0, 0, 0), [(r + 0.35, 0), (r + 0.42, 0.75), (r + 0.1, 1.05)], trim, sides=n, tex="metal", c2=trim2, ts=2)
    spin(m, (0, 0, 0), [(r, 0.95), (r, h - 0.95)], shade(glow, 0.92), sides=n, pick=seen, tex="goo", c2=glow2, ts=1.6)
    spin(m, (0, 0, 0), [(r - 0.12, h - 0.9), (r - 0.12, 1.0)], glow, sides=n, pick=seen, tex="glow")
    decal(m, [pol(r, (i - 0.5) * 360 / n, 1.08) for i in range(n)], glow2, tex="goo", c2=glow, ts=2)
    for s in (-1, 1):
        a = s * (win + 0.5) * 360 / n
        p = pol(r - 0.05, a)
        m.tube([(p.x, p.y, 0.8), (p.x, p.y, h - 0.8)], 0.16, "#E8FDFF", sides=5, curve=False, tex="plain", c2=glow)
    turn(m, (0, 0, h), [(r + 0.05, -1.0), (r + 0.26, -0.8), (r + 0.26, -0.35), (r * 0.6, 0.12)], trim, sides=n, tex="metal", c2=trim2, ts=2)


@S.model(tris=2200, res=1024)
def ShopHeroes(m):
    m.piece("Body")
    ghost(m)
    v, v2 = "#8B52EA", "#C02BC8"
    deck(m, v, v2, "#D9D2F2", "#8E86D6", ftex="metal")
    decal(m, front(star(2.3, 0.5), 0, -4.94, 3.5), "#FF5AD0", n=(0, -1, 0), tex="skin", c2=v)
    block(m, (-6.65, 6.65), (-4.9, -4.3), (0.4, 6.8), "#E4DCF6", tex="metal", c2="#9C8CE0", ts=2)
    for s in (-1, 1):
        block(m, (s * 7.0 - 0.35, s * 7.0 + 0.35), (-4.9, -1.4), (0.4, 6.8), v, tex="metal", c2=v2, ts=2)
    slab(m, [(-7.7, -5.1), (7.7, -5.1), (7.7, -1.2), (4.2, -1.2), (4.2, 1.6), (-4.2, 1.6), (-4.2, -1.2), (-7.7, -1.2)], 6.7, 7.5, v, tex="metal", c2=v2, ts=2)
    # helmets on the shelf
    block(m, (-5.6, 5.6), (-4.35, -3.0), (3.3, 3.6), TEAL, tex="metal", c2=TEAL2)
    turn(m, (0, -3.7, 3.6), [(0.8, 0), (0.95, 0.7), (0.75, 1.4), (0, 1.7)], STEEL, sides=8, tex="metal", c2=STEEL2)
    m.plate((0, -3.7, 5.2), [(-0.2, -0.3), (0.2, -0.3), (0.5, 0.5), (0, 1.0), (-0.5, 0.5)], 0.9, "#FF4F6E", tex="feather", c2="#A81D70")
    turn(m, (3.6, -3.7, 3.6), [(0.8, 0), (0.95, 0.7), (0.75, 1.4), (0, 1.7)], "#38B0C9", sides=8, tex="scales", c2="#0E7A78", ts=2)
    # vat ports and light strips on the roof
    for s in (-1, 1):
        for x, y, r, c in ((5.6, -3.3, 1.15, "#FFC23A" if s < 0 else "#3FE0FF"), (3.55, -3.9, 0.7, "#FF5AD0")):
            turn(m, (s * x, y, 7.45), [(r, 0), (r * 0.86, 0.3)], CREAM, sides=9, tex="metal", c2=CREAM2)
            decal(m, [(s * x + r * 0.62 * a, y + r * 0.62 * b, 7.78) for a, b in ngon(1, 9)], c, tex="goo", c2=shade(c, 0.6), ts=3)
        block(m, (s * 4.9 - 2.6, s * 4.9 + 2.6), (-1.6, -1.35), (7.45, 7.62), TEALL, tex="glow")
        block(m, (s * 7.3, s * 7.42), (-4.3, -2.0), (1.4, 5.8), "#5E7BE8", tex="metal", c2=v2, ts=2)
        decal(m, [(s * 7.46, -3.15 + 0.85 * a, 3.6 + 0.85 * b) for a, b in star(1, 0.5)], SUN, n=(s, 0, 0), tex="glow")
    # side tanks
    for s, g, g2 in ((-1, "#FFC23A", "#E8661E"), (1, "#3FE0FF", "#2A6BF0")):
        with moved(m, (s * 6.05, 0.7, 0.4)):
            chamber(m, 1.5, 8.4, g, g2, CREAM, CREAM2, n=10, win=2)
            turn(m, (0, 0, 8.45), [(0.8, 0), (0.8, 0.35), (0.5, 0.75)], SUN, sides=8, tex="glow")
        m.tube([(s * 6.6, -0.3, 8.5), (s * 5.6, -1.7, 9.7), (s * 3.6, -2.2, 9.3), (s * 2.2, -2.0, 8.4)], 0.32, SUN, sides=6, tex="metal", c2=SUN2)
    with moved(m, (-6.05, 0.8, 4.3)):  # one-eyed squidling
        orb(m, (0, 0, 0.6), 0.85, "#FF6A3C", u=8, v=6, sq=(1, 1, 1.15), tex="skin", c2="#C41F5E")
        eyeball(m, (0, 0.55, 0.75), 0.55, iris="#7A2BD6")
        for x, y in ((-0.5, 0.1), (0.05, 0.4), (0.5, 0.0)):
            m.tube([(x, y, 0.1), (x * 1.3, y + 0.25, -0.8), (x * 0.8, y + 0.1, -1.7)], [0.3, 0.22, 0.0], "#FF6A3C", sides=5, curve=False, tex="skin", c2="#C41F5E")
    with moved(m, (6.05, 0.8, 4.4)):  # brainy
        orb(m, (0, 0, 0.45), 0.98, "#FF7FB8", u=9, v=6, sq=(1, 0.95, 0.85), tex="goo", c2="#B8308E", ts=2)
        for s in (-1, 1):
            eyeball(m, (s * 0.42, 0.72, 0.45), 0.4, iris="#E0491F")
        m.tube([(0, 0, -0.2), (0.15, 0.2, -1.0), (-0.1, 0.1, -1.9)], [0.35, 0.25, 0.0], "#FF7FB8", sides=5, curve=False, tex="goo", c2="#B8308E")
    # the big chamber with the mutant champion
    turn(m, (0, -1.9, 7.4), [(3.1, 0), (3.1, 0.4), (2.5, 0.9)], CREAM, sides=12, tex="metal", c2=CREAM2, ts=2)
    with moved(m, (0, -1.35, 7.9), (30, 0, 0)):
        chamber(m, 2.3, 5.4, "#FF5AD0", "#A21FC8", NAVYL, NAVY2, n=12, win=2)
        turn(m, (0, 0, 5.45), [(1.0, 0), (1.0, 0.25), (0.7, 0.6)], SUN, sides=8, tex="glow")
        f, f2 = "#2ED3C0", "#126FB8"
        m.ball((0, 0.25, 2.35), (1.0, 0.85, 1.05), f, tex="fur", c2=f2, ts=2, soft="h")
        for s in (-1, 1):
            m.tube([(s * 0.8, 0.3, 2.5), (s * 1.55, 0.5, 2.3), (s * 1.5, 0.75, 3.25)], [0.36, 0.34, 0.42], f, tex="fur", c2=f2, ts=2, soft="h")
            m.ball((s * 0.6, 0.25, 3.25), (0.2, 0.2, 0.42), f, rot=(0, s * 22, 0), tex="fur", c2=f2, ts=2, soft="h")
            eyeball(m, (s * 0.4, 0.98, 2.75), 0.4, iris="#FF7A1F")
        block(m, (-0.55, 0.55), (0.95, 1.2), (1.75, 2.05), "#3B1147", tex="glow")
        for x in (-0.3, 0.05, 0.36):
            m.tooth((x, 1.18, 1.98), 0.13, 0.3)
        m.plate((0, -0.75, 2.3), [(-0.7, 0.6), (0.7, 0.6), (1.5, -1.2), (0.5, -0.9), (-0.4, -1.3), (-1.4, -0.9)], 0.2, "#FF4A3C", tex="cloth", c2="#A81D55")
    sign(m, (0, 1.95, 7.75), 6.6, 1.7, TEAL, TEAL2)
    # lab console
    prism(m, [(3.2, 0.4), (4.4, 0.4), (4.85, 2.0), (4.0, 3.0), (3.2, 3.0)], -4.6, 4.6, "#E8E0F8", tex="metal", c2="#9C8CE0", ts=2)
    for s in (-1, 1):
        prism(m, [(3.0, 0.4), (4.6, 0.4), (5.0, 2.05), (4.05, 3.2), (3.0, 3.2)], s * 4.3, s * 5.0, v, tex="metal", c2=v2, ts=2)
    n = Vector((0, 1.0, 0.85)).normalized()
    at = lambda x, t: (x, 4.87 - 0.85 * t, 2.02 + 1.0 * t)
    decal(m, [at(-1.4, 0.15), at(1.4, 0.15), at(1.4, 0.85), at(-1.4, 0.85)], "#38F5B4", n=n, tex="glow")
    for x, c in ((-3.5, "#FF4F6E"), (-2.5, SUN), (2.2, SUN), (3.0, "#7DF56A")):
        spin(m, at(x, 0.5), [(0.3, 0), (0.24, 0.18), (0, 0.22)], c, rot=aim(n), sides=6, tex="glow")
    m.tube([at(3.75, 0.5), (3.75, 4.75, 3.35)], 0.12, STEEL, sides=5, curve=False, tex="metal")
    orb(m, (3.75, 4.8, 3.45), 0.32, "#FF4F6E", u=6, v=5, tex="plain")
    # double helix across the front
    y = lambda z: 4.42 + 0.45 * (z - 0.4) / 1.6
    for ph, c in ((0, "#FF5AD0"), (math.pi, TEAL)):
        pts = [(-3.6 + 0.6 * i, 1.2 + 0.42 * math.sin(i * 1.05 + ph)) for i in range(13)]
        bm = bmesh.new()
        rows = [[bm.verts.new((x, y(z + d) + 0.05, z + d)) for d in (-0.14, 0.14)] for x, z in pts]
        for a, b in zip(rows, rows[1:]):
            bm.faces.new((a[0], a[1], b[1], b[0]))
        sheet(m, bm, c, tex="glow")


# ------------------------------------------------------------------ perks
def bottle(m, loc, s, c, c2, kind=0, glass="#D8F6FF"):
    """Corked potion: 0 round, 1 cone, 2 tall."""
    prof = ([(0.35, 0), (0.62, 0.3), (0.6, 0.75), (0.24, 1.1), (0.24, 1.4)], [(0.66, 0), (0.62, 0.2), (0.22, 1.1), (0.22, 1.5)], [(0.42, 0), (0.45, 1.05), (0.2, 1.3), (0.2, 1.6)])[kind]
    with moved(m, loc, s=s):
        turn(m, (0, 0, 0), prof, c, sides=7, tex="goo", c2=c2, ts=2)
        z = prof[-1][1]
        turn(m, (0, 0, z), [(0.3, -0.12), (0.3, 0.1), (0.22, 0.3)], "#C97A3C" if kind else CREAM, sides=6, tex="wood")


@S.model(tris=2200, res=1024)
def ShopPerks(m):
    m.piece("Body")
    ghost(m)
    pk, pk2 = "#FFC928", "#F0801E"
    deck(m, TEAL, TEAL2, "#F2E2CC", "#D89A80", tex="stone", ftex="stone", c=1.6)
    # tiled lab walls
    decal(m, front([(0, 0.85), (0.8, 0.05), (0.36, 0.05), (0.36, -0.75), (-0.36, -0.75), (-0.36, 0.05), (-0.8, 0.05)], 0, -4.94, 3.5, 2.6), pk, n=(0, -1, 0), tex="skin", c2=pk2)
    block(m, (-6.45, 6.45), (-4.9, -4.3), (0.4, 6.7), "#E4FBF2", tex="brick", c2="#8FDCD4", ts=1.6)
    for s in (-1, 1):
        block(m, (s * 6.75 - 0.3, s * 6.75 + 0.3), (-4.9, -0.8), (0.4, 6.7), "#E4FBF2", tex="brick", c2="#8FDCD4", ts=1.6)
        # test tube posts
        with moved(m, (s * 6.75, 0.95, 0.4)):
            c, c2 = (("#FF9A1F", "#E0361F"), ("#6E8CFF", "#3A2FA8"))[s > 0]
            turn(m, (0, 0, 0), [(1.05, 0), (1.05, 0.55), (0.8, 0.8)], "#C97A3C", sides=8, tex="wood", c2="#7A2F2A", ts=2)
            turn(m, (0, 0, 0), [(0.35, 0.5), (0.72, 1.0), (0.72, 4.1)], c, sides=8, tex="goo", c2=c2, ts=2)
            turn(m, (0, 0, 0), [(0.72, 4.05), (0.72, 5.7), (0.95, 5.8), (0.95, 6.3)], "#D8F6FF", sides=8, tex="metal", c2="#7FC8F0")
            turn(m, (0, 0, 0), [(0.76, 3.0), (0.92, 3.05), (0.92, 3.4), (0.76, 3.45)], SUN, sides=8, tex="metal", c2=SUN2)
    # shingled roof
    r1, r2 = octo(8.0, 3.45, 1.4), octo(4.6, 2.35, 0.9)
    bm = bmesh.new()
    skin_rings(bm, [[bm.verts.new((x, y - 1.65, z)) for x, y in o] for o, z in ((r1, 6.65), (r1, 7.0), (r2, 7.95))])
    m._add(bm, (0, 0, 0), (0, 0, 0), TEAL, tex="scales", c2=TEAL2, ts=2.2, smooth=False)
    slab(m, [(x, y - 1.65) for x, y in octo(8.2, 3.65, 1.4)], 6.5, 6.85, CREAM, tex="wood", c2=CREAM2, ts=2)
    # the giant flask on its burner ring
    with moved(m, (0, -1.75, 7.9), (5, 5, 0), 1.14):
        turn(m, (0, 0, 0), [(3.05, -0.25), (3.05, 0.3), (2.75, 0.45)], SUN, sides=14, tex="metal", c2=SUN2, ts=2)
        turn(m, (0, 0, 0), [(2.4, 0.2), (2.72, 0.6), (2.66, 1.15), (1.8, 2.75)], pk, sides=14, tex="goo", c2=pk2, ts=1.6)
        turn(m, (0, 0, 0), [(1.86, 2.6), (1.0, 4.1), (0.95, 4.75), (1.3, 4.85), (1.3, 5.2), (1.0, 5.25)], "#C4F1FF", sides=14, tex="skin", c2="#6FB8F0", ts=2)
        spin(m, (0, 0, 0), [(1.95, 2.52), (1.83, 2.78)], "#FFF0A0", sides=14, tex="glow")
        for a0, z0, z1, w in ((-25.7, 3.0, 4.0, 0.2), (-25.7, 1.2, 2.45, 0.36)):  # shine
            r = lambda z: 0.975 * (2.66 - (z - 1.15) * 0.5375 if z < 2.75 else 1.86 - (z - 2.6) * 0.573)
            p, q = pol(r(z0) + 0.05, a0, z0), pol(r(z1) + 0.05, a0, z1)
            t = pol(1, a0 + 90)
            decal(m, [p - t * w, p + t * w * 0.6, q + t * w * 0.4, q - t * w * 0.5], "#FFFFFF", n=pol(1, a0, 0.4), tex="glow")
        for a, z, r0 in ((25, 1.0, 0.42), (48, 1.75, 0.28), (-70, 1.3, 0.34), (75, 0.9, 0.24)):  # rising bubbles
            R = 2.7 - max(0, z - 1.15) * 0.54
            spin(m, pol(R - 0.03, a, z), [(r0, 0), (r0 * 0.75, r0 * 0.5), (0, r0 * 0.7)], "#FFF6C0", rot=aim(pol(1, a, 0.45)), sides=7, tex="glow")
        for x, y, z, r, u in ((0, 0.1, 5.45, 1.2, 7), (0.95, 0.75, 5.1, 0.72, 6), (-0.95, 0.65, 5.2, 0.66, 6), (0.35, 0.1, 6.65, 0.62, 6), (0.45, 1.32, 4.0, 0.46, 6)):  # foam bubbles
            orb(m, (x, y, z), r, "#FFE486", u=u, v=6 if u == 7 else 5, tex="goo", c2="#FFB52E", ts=2)
    sign(m, (0, 1.98, 7.75), 6.6, 1.7, pk, pk2, tex="skin")
    # shelves
    for z in (2.4, 4.5):
        block(m, (-5.4, 5.4), (-4.35, -3.2), (z - 0.25, z), "#C97A3C", tex="wood", c2="#7A2F2A", ts=2)
    for x, z, c, c2, k in ((-3.6, 2.4, "#FFB52E", "#E0491F", 1), (2.9, 2.4, "#4FD6FF", "#3A5BE8", 0), (4.4, 2.4, "#FF5A4A", "#A81D55", 2)):
        bottle(m, (x, -3.75, z), 0.95, c, c2, k)
    # round counter
    arc = [(5.0, 3.2)] + [(5.4 * math.sin(rad(a)), 3.6 + 1.25 * math.cos(rad(a))) for a in (70, 35, 0, -35, -70)] + [(-5.0, 3.2)]
    slab(m, arc, 0.4, 2.5, CREAM, tex="brick", c2="#E0907A", ts=1.6)
    slab(m, [(x * 1.06, 3.05 + (y - 3.2) * 1.12) for x, y in arc], 2.5, 2.9, TEAL, chamfer=0.12, tex="metal", c2=TEAL2, ts=2)
    for x, c, c2 in ((-2.45, SUN, SUN2), (0, pk, pk2), (2.45, "#FF5A3C", "#C4185A")):  # power-up arrows
        yy = 4.82 if x == 0 else 4.71
        with moved(m, (x, yy, 1.45), (0, 0, -x * 5.6)):
            m.plate((0, 0, 0), [(0, 0.85), (0.8, 0.05), (0.36, 0.05), (0.36, -0.75), (-0.36, -0.75), (-0.36, 0.05), (-0.8, 0.05)], 0.22, c, tex="skin", c2=c2)
    bottle(m, (-3.2, 3.95, 2.9), 1.1, pk, pk2, 1)
    bottle(m, (-2.0, 4.2, 2.9), 0.85, SUN, SUN2, 0)
    bottle(m, (3.0, 4.0, 2.9), 1.05, "#FF5A3C", "#C4185A", 0)
    # bubbling cauldron
    turn(m, (6.6, 3.4, 0.4), [(0.7, 0), (1.15, 0.5), (1.2, 1.1), (0.95, 1.5), (1.15, 1.6), (1.15, 1.85), (0.9, 1.85)], "#5A6CC8", sides=10, tex="metal", c2="#3A2F96", ts=2)
    turn(m, (6.6, 3.4, 0.4), [(0.92, 1.8), (0.7, 2.0), (0, 2.1)], "#6E8CFF", sides=8, tex="goo", c2="#3A2FA8")
    orb(m, (6.35, 3.6, 2.5), 0.34, "#C8D8FF", u=6, v=5, tex="glow")
    # copper still
    turn(m, (-6.6, 3.4, 0.4), [(0.95, 0), (1.15, 0.3), (1.15, 1.5), (0.8, 2.1), (0.35, 2.4), (0.35, 2.8)], "#F08A4A", sides=10, tex="metal", c2="#B0304A", ts=2)
    m.tube([(-6.6, 3.4, 3.1), (-6.3, 3.3, 3.75), (-5.6, 3.5, 3.7), (-5.2, 3.7, 3.0)], [0.33, 0.28, 0.24, 0.2], "#F08A4A", sides=6, tex="metal", c2="#B0304A")


# ------------------------------------------------------------------ store
def tent(m, cy, rows, cols, n=16, k=0.4):
    """Striped canopy: rows = (half width, half depth, z) from the eaves to the peak."""
    def p(i, rx, ry, z):
        a = 2 * math.pi * (i - 0.5) / n
        c, s = math.sin(a), math.cos(a)
        return Vector((math.copysign(abs(c) ** k, c) * rx, cy + math.copysign(abs(s) ** k, s) * ry, z))

    for w, (c, c2) in enumerate(cols):
        bm = bmesh.new()
        for i in range(w, n, len(cols)):
            q = [[bm.verts.new(p(j, *r)) for j in (i, i + 1)] for r in rows]
            for a, b in zip(q, q[1:]):
                bm.faces.new((a[0], b[0], b[1], a[1]))
            a, b = p(i, *rows[0]), p(i + 1, *rows[0])
            d = Vector((0, 0, -1))
            o = Vector((a.x + b.x, a.y + b.y - 2 * cy, 0)).normalized() * 0.12
            flap = [a, a + o * 0.6 + d * 0.65, a.lerp(b, 0.28) + o + d * 1.05, a.lerp(b, 0.72) + o + d * 1.05, b + o * 0.6 + d * 0.65, b]
            bm.faces.new([bm.verts.new(v) for v in reversed(flap)])
            bm.faces.new([bm.verts.new(v - o * 0.25) for v in flap])
        sheet(m, bm, c, tex="cloth", c2=c2, ts=2)
    decal(m, [p(i, *rows[0]) - Vector((0, 0, 0.02)) for i in range(n)], cols[0][0], n=(0, 0, -1), tex="cloth", c2=cols[0][1])


def gift(m, at, size, c, c2, rib, yaw=0):
    w, d, h = size
    with moved(m, at, (0, 0, yaw)):
        block(m, (-w / 2, w / 2), (-d / 2, d / 2), (0, h), c, tex="spots", c2=c2, ts=2)
        block(m, (-w * 0.12, w * 0.12), (-d / 2 - 0.05, d / 2 + 0.05), (0, h + 0.05), rib, tex="cloth")
        block(m, (-w / 2 - 0.05, w / 2 + 0.05), (-d * 0.12, d * 0.12), (0, h + 0.05), rib, tex="cloth")
        for s in (-1, 1):
            m.plate((s * w * 0.2, 0, h + 0.05), [(-s * w * 0.18, 0), (s * w * 0.2, 0.02), (s * w * 0.24, w * 0.3), (s * w * 0.02, w * 0.3)], d * 0.28, rib, tex="cloth")


@S.model(tris=2200, res=1024)
def ShopStore(m):
    m.piece("Body")
    ghost(m)
    r, r2 = "#FF4A2E", "#C4185A"
    deck(m, r, r2, "#F2C86A", "#E88A3C", tex="skin", ftex="wood", c=1.2)
    # curtain walls
    for i in range(5):  # rear stripes
        x = -5.2 + 2.6 * i
        decal(m, [(x - 0.65, -4.83, 0.4), (x + 0.65, -4.83, 0.4), (x + 0.65, -4.83, 6.6), (x - 0.65, -4.83, 6.6)], CREAM, n=(0, -1, 0), tex="cloth", c2=CREAM2, ts=2)
    block(m, (-6.55, 6.55), (-4.8, -4.4), (0.4, 6.7), "#FFB12E", tex="cloth", c2="#F0602A", ts=2)
    for i in range(7):
        x = -6.0 + 2.0 * i
        block(m, (x - 0.5, x + 0.5), (-4.5, -4.22), (0.4, 6.7), CREAM, tex="cloth", c2=CREAM2, ts=2)
    for s in (-1, 1):
        prism(m, [(-4.9, 0.4), (-0.6, 0.4), (-0.6, 3.0), (-1.6, 4.6), (-1.8, 6.7), (-4.8, 6.7)], s * 6.95, s * 6.55, "#FFB12E", tex="cloth", c2="#F0602A", ts=2)
        # barber poles
        for k, (c, c2) in enumerate(((r, r2), (CREAM, CREAM2))):
            spin(m, (s * 6.9, 1.2, 0.4), [(0.42, 0.9 * j) for j in range(8)], c, sides=6, pick=lambda i, j, k=k: j % 2 == k, tex="skin", c2=c2)
        orb(m, (s * 6.9, 1.2, 0.8), 0.72, SUN, u=7, v=5, sq=(1, 1, 0.7), tex="metal", c2=SUN2)
    tent(m, -1.65, [(8.0, 3.6, 6.7), (5.2, 2.6, 7.9), (2.9, 1.7, 8.6), (1.7, 1.1, 9.2)], ((r, r2), (CREAM, CREAM2)))
    for s in (-1, 1):  # pennants on the tent corners
        m.tube([(s * 6.3, -2.4, 7.3), (s * 6.5, -2.4, 10.7)], 0.16, SUN, sides=5, curve=False, tex="metal", c2=SUN2)
        m.plate((s * 6.5, -2.4, 9.9), [(0, 0.75), (s * 1.9, 0.1), (0, -0.6)], 0.16, TEAL, tex="cloth", c2=TEAL2)
        orb(m, (s * 6.5, -2.4, 10.85), 0.3, SUN, u=6, v=5, tex="metal", c2=SUN2)
    # the huge coin
    turn(m, (0, -1.5, 8.7), [(1.6, 0), (1.95, 0.3), (1.7, 0.9), (1.3, 1.0)], "#8B3FE0", sides=10, tex="metal", c2="#4A1FA8", sq=(1.25, 0.85))
    g, g2 = "#FFC928", "#F0801E"
    with moved(m, (0, -1.4, 11.75), (16, 0, 0)):
        turn(m, (0, 0, 0), [(2.2, -0.5), (2.65, -0.4), (2.75, -0.15), (2.75, 0.2), (2.6, 0.45), (2.15, 0.5), (2.0, 0.28), (0, 0.28)], g, axis="y", sides=18, tex="metal", c2=g2, ts=2)
        pts = star(1.55, 0.5)
        bm = bmesh.new()
        rings = [[bm.verts.new((x, y, z)) for x, z in pts] for y in (0.2, 0.5)] + [[bm.verts.new((0, 0.8, 0))]]
        skin_rings(bm, rings)
        m._add(bm, (0, 0, 0), (0, 0, 0), "#FFF0A8", tex="metal", c2="#FFB52E", smooth=False)
        decal(m, front(star(1.6, 0.5), 0, -0.53, 0), "#FFF0A8", n=(0, -1, 0), tex="metal", c2="#FFB52E")
    # sign with marquee bulbs
    sign(m, (0, 2.05, 7.65), 6.6, 1.6, "#8B3FE0", "#4A1FA8", tex="skin", pts=octo(3.95, 1.42, 0.5))
    with moved(m, (0, 2.05, 7.65), (20, 0, 0)):
        for x, z in [(-3.2 + 1.28 * i, s * 1.12) for i in range(6) for s in (-1, 1)] + [(-3.63, 0), (3.63, 0)]:
            spin(m, (x, -0.16, z), [(0.24, 0), (0, 0.24)], GLOW, rot=(-90, 0, 0), sides=5, tex="glow")
    # striped counter
    block(m, (-5.0, 5.0), (3.3, 4.6), (0.4, 2.5), CREAM, tex="skin", c2=CREAM2, ts=2)
    for i in range(5):
        x = -4.0 + 2.0 * i
        block(m, (x - 0.5, x + 0.5), (4.5, 4.72), (0.4, 2.5), r, tex="skin", c2=r2)
    m.box((0, 3.95, 2.7), (10.5, 1.95, 0.44), "#8B3FE0", bevel=0.12, tex="wood", c2="#4A1FA8", ts=2)
    # cash register
    with moved(m, (2.6, 3.9, 2.9), (0, 0, -12)):
        prism(m, [(-0.7, 0), (0.85, 0), (0.85, 0.45), (0.35, 1.05), (-0.7, 1.05)], -1.0, 1.0, TEAL, tex="metal", c2=TEAL2)
        block(m, (-0.7, 0.7), (-0.55, -0.15), (1.0, 1.75), TEAL, tex="metal", c2=TEAL2)
        decal(m, front([(-0.55, -0.22), (0.55, -0.22), (0.55, 0.22), (-0.55, 0.22)], 0, -0.13, 1.45), "#7DF5E4", n=(0, 1, 0), tex="glow")
        for i in range(3):
            decal(m, [(-0.7 + 0.5 * i, 0.77, 0.6), (-0.32 + 0.5 * i, 0.77, 0.6), (-0.32 + 0.5 * i, 0.47, 0.96), (-0.7 + 0.5 * i, 0.47, 0.96)], (SUN, PAPER, "#FF4F6E")[i], n=(0, 1, 1), tex="glow")
    gift(m, (-3.4, 3.9, 2.9), (1.5, 1.4, 1.2), "#36B8FF", "#2A5BF0", SUN, 14)
    for x, h in ((-1.6, 0.7), (-0.85, 0.4)):  # coin stacks
        turn(m, (x, 4.15, 2.92), [(0.4, 0), (0.4, h), (0.3, h + 0.05)], g, sides=8, tex="metal", c2=g2)
    # shelf of prizes
    block(m, (-5.6, 5.6), (-4.3, -3.0), (3.2, 3.5), "#8B3FE0", tex="wood", c2="#4A1FA8", ts=2)
    gift(m, (-4.0, -3.6, 3.5), (1.5, 1.2, 1.4), "#36B8FF", "#2A5BF0", SUN)
    gift(m, (4.0, -3.6, 3.5), (1.4, 1.2, 1.7), "#FF4F93", "#A81FC0", SUN)
    # arcade cabinet
    side = [(2.4, 0.4), (4.5, 0.4), (4.5, 2.0), (4.95, 2.35), (4.95, 2.6), (4.0, 3.05), (3.55, 4.6), (4.3, 5.1), (4.3, 5.9), (2.4, 5.9)]
    prism(m, side, -7.7, -5.75, "#2FB4E8", tex="metal", c2="#3A3FC8", ts=2)
    for x in (-7.8, -5.75):
        prism(m, [(y + (0.12 if y > 3 else -0.12), z) for y, z in side], x, x + 0.14, "#FF4F93", tex="skin", c2="#8B1FA8")
    at = lambda x, t: (x, 4.04 - 0.45 * t, 3.1 + 1.45 * t)
    decal(m, [at(-7.45, 0.1), at(-6.0, 0.1), at(-6.0, 0.95), at(-7.45, 0.95)], "#2B1A6E", n=(0, 1, 0.3), tex="glow")
    px = Vector((0, 0.05, 0.02))
    decal(m, [Vector(at(x, t)) + px for x, t in ((-7.2, 0.3), (-7.0, 0.3), (-7.0, 0.45), (-6.45, 0.45), (-6.45, 0.3), (-6.25, 0.3), (-6.25, 0.7), (-6.45, 0.85), (-7.0, 0.85), (-7.2, 0.7))], "#FFE680", n=(0, 1, 0.3), tex="glow")
    for x in (-6.95, -6.5):
        decal(m, [Vector(at(x + a, t)) + px * 1.6 for a, t in ((-0.1, 0.58), (0.1, 0.58), (0.1, 0.72), (-0.1, 0.72))], "#2B1A6E", n=(0, 1, 0.3), tex="glow")
    decal(m, front([(-0.8, -0.3), (0.8, -0.3), (0.8, 0.3), (-0.8, 0.3)], -6.72, 4.32, 5.5), GLOW, n=(0, 1, 0), tex="glow")
    m.tube([(-7.2, 4.5, 2.75), (-7.2, 4.55, 3.2)], 0.09, STEEL, sides=5, curve=False)
    orb(m, (-7.2, 4.55, 3.3), 0.2, "#FF4F6E", u=6, v=5, tex="plain")
    for x in (-6.6, -6.2):
        spin(m, (x, 4.5, 2.82), [(0.17, 0), (0, 0.14)], SUN, rot=(-25, 0, 0), sides=6, tex="glow")
    # gumball machine
    turn(m, (6.7, 3.4, 0.4), [(1.05, 0), (1.05, 0.35), (0.6, 0.7), (0.6, 1.2), (1.0, 1.7), (0.95, 2.1)], r, sides=8, tex="metal", c2=r2, ts=2)
    orb(m, (6.7, 3.4, 3.3), 1.15, "#BDEBFF", u=9, v=7, tex="spots", c2="#FF4F93", ts=3)
    turn(m, (6.7, 3.4, 4.2), [(0.75, 0), (0.75, 0.2), (0.25, 0.45), (0.25, 0.7), (0, 0.8)], r, sides=8, tex="metal", c2=r2)


# ------------------------------------------------------------------ index
def book(m, x, y, z, w, d, h, c, c2, yaw):
    """Closed book lying flat, spine to the front."""
    with moved(m, (x, y, z), (0, 0, yaw)):
        block(m, (-w / 2, w / 2), (-d / 2, d / 2), (0, h), c, tex="cloth", c2=c2, ts=2)
        block(m, (-w / 2 - 0.06, w / 2 + 0.06), (-d / 2 - 0.06, d / 2 - 0.2), (h * 0.2, h * 0.8), PAPER, tex="wood", c2="#D8A878", ts=3)


@S.model(tris=2200, res=1024)
def ShopIndex(m):
    m.piece("Body")
    ghost(m)
    w1, w2 = "#C4783C", "#7A2A2E"
    f, f2 = "#8A4A2C", "#4E2420"
    deck(m, "#A85A34", "#5E2030", "#F0C878", "#C88A4A", tex="wood", ftex="cloth", ts=2, c=0.8)
    # library walls with a gable that carries the book
    decal(m, front(ngon(1.5, 10), 0, -4.94, 3.9), TEAL, n=(0, -1, 0), tex="skin", c2=TEAL2)  # rear paw print
    for q in (-1.5, 0, 1.5):
        decal(m, front(ngon(0.65, 7), q, -4.94, 6.5 - 0.35 * abs(q)), TEAL, n=(0, -1, 0), tex="skin", c2=TEAL2)
    block(m, (-6.7, 6.7), (-4.9, -4.4), (0.4, 9.6), w1, tex="wood", c2=w2, ts=2)
    for s in (-1, 1):
        prism(m, [(-4.9, 0.4), (-1.4, 0.4), (-1.4, 8.0), (-4.9, 9.9)], s * 7.2, s * 6.7, w1, tex="wood", c2=w2, ts=2)
    for z in (2.6, 4.7):
        block(m, (-6.6, 6.6), (-4.4, -3.3), (z - 0.25, z), "#E09A50", tex="wood", c2=w2, ts=2)
    cols = [("#FF5A3C", "#A81D55"), (TEAL, TEAL2), (SUN, SUN2), ("#5AA0F0", "#2A4FB8"), ("#4F7BF0", "#3A2FA8"), ("#FF6FA8", "#A81FA0"), (PAPER, CREAM2)]
    x, i = -6.4, 0
    while x < 6.2:
        w = (0.75, 0.55, 0.9, 0.6, 0.7)[i % 5]
        c, c2 = cols[(i * 3) % 7]
        h = (1.55, 1.3, 1.7, 1.4)[i % 4]
        if i % 6 != 5:
            block(m, (x, x + w - 0.06), (-4.3, -3.45), (4.7, 4.7 + h), c, tex="cloth", c2=c2, ts=2)
        x += w
        i += 1
    for k, x in enumerate((-4.6, -3.9, -3.2, 2.5, 3.2, 3.9, 4.6)):  # lower shelf
        c, c2 = cols[(k * 2 + 1) % 7]
        block(m, (x - 0.32, x + 0.32), (-4.3, -3.45), (2.6, (4.0, 3.8, 4.15)[k % 3]), c, tex="cloth", c2=c2, ts=2)
    # pillars of books
    for s in (-1, 1):
        z = 0.4
        for k in range(7):
            h = (1.0, 0.85, 1.05, 0.8, 0.95, 0.85, 0.95)[k]
            c, c2 = cols[(k * 2 + (s > 0) * 3) % 6]
            book(m, s * 6.6 + (0.1, -0.12, 0.08, -0.05, 0.12, -0.1, 0)[k], 0.65, z, 2.3, 2.1, h, c, c2, s * (6, -9, 4, 11, -7, 8, 0)[k])
            z += h
    # the giant open monster book
    with moved(m, (0, -2.0, 9.0), (-27, 0, 0)):
        for s in (-1, 1):
            m.plate((0, 0, 0), [(0, -0.45), (s * 7.7, -0.15), (s * 7.7, 0.25), (0, 0.2)], 8.0, f, tex="fur", c2=f2, ts=3)
            m.plate((0, -0.3, 0), [(0, 0.1), (s * 7.1, 0.15), (s * 7.1, 0.75), (s * 2.1, 1.4), (s * 0.8, 1.15)], 6.6, "#FFEFD0", tex="skin", c2="#F3CC98", ts=1.5)  # front edge stops behind the sign frame
            pz = lambda x: 1.4 - (abs(x) - 2.1) * 0.13
            on = lambda x, y, up=0.04: (s * x, y, pz(x) + up)
            # page art
            if s > 0:
                body = [(4.6 + 1.75 * a, 0.35 - 1.75 * b) for a, b in ngon(1, 12)]
                decal(m, [on(4.6 + 2.2 * a, 0.2 - 2.6 * b, 0.03) for a, b in octo(1, 1, 0.2)], "#FFD98A", tex="skin", c2="#F0A060")
                for q in (-1, 1):
                    decal(m, [on(4.6 + q * 0.7, -0.9, 0.05), on(4.6 + q * 1.55, -2.1, 0.05), on(4.6 + q * 1.5, -0.4, 0.05)], "#FF5A3C", tex="skin")
                decal(m, [on(a, b, 0.06) for a, b in body], "#35C0B0", tex="skin", c2="#1C6FC0")
                for q in (-1, 1):
                    decal(m, [on(4.6 + q * 0.7 + 0.52 * a, -0.05 - 0.52 * b, 0.08) for a, b in ngon(1, 8, 22)], "#FFFFFF", tex="glow")
                    decal(m, [on(4.6 + q * 0.62 + 0.24 * a, 0.05 - 0.24 * b, 0.1) for a, b in ngon(1, 6)], INK, tex="glow")
                decal(m, [on(3.6, 0.75, 0.08), on(5.6, 0.75, 0.08), on(5.1, 1.5, 0.08), on(4.1, 1.5, 0.08)], "#5A1140", tex="glow")
                for q in (3.95, 4.6, 5.25):
                    decal(m, [on(q - 0.22, 0.74, 0.1), on(q + 0.22, 0.74, 0.1), on(q, 1.12, 0.1)], "#FFFFFF", tex="glow")
            else:
                for k in range(6):  # lines of writing
                    y0 = -2.5 + 0.62 * k
                    x1 = (6.5, 6.5, 5.6, 6.5, 6.2, 4.8)[k]
                    c = "#FF5A3C" if k == 0 else "#8A5AB8"
                    decal(m, [on(2.5, y0), on(x1, y0), on(x1, y0 + (0.42 if k == 0 else 0.24)), on(2.5, y0 + (0.42 if k == 0 else 0.24))], c, tex="plain")
                decal(m, [on(5.0 + 0.62 * a, 2.35 - 0.5 * b, 0.05) for a, b in ngon(1, 8)], ORANGE, tex="skin", c2=ORANGE2)
                for q in (-1, 0, 1):
                    decal(m, [on(5.0 + q * 0.58 + 0.24 * a, 1.55 + abs(q) * 0.2 - 0.3 * b, 0.05) for a, b in ngon(1, 6)], ORANGE, tex="skin", c2=ORANGE2)
            for k in range(3):  # teeth round the cover
                m.cone((s * (4.05 + 1.15 * k), 3.8, 0.75), 0.36, 1.15, PAPER, rot=(-14, 0, 0), sides=4, tex="bone", c2="#D89A60")
            for k in range(3):
                m.cone((s * 7.5, 1.9 - 2.2 * k, 0.85), 0.36, 1.1, PAPER, rot=(0, s * 14, 0), sides=4, tex="bone", c2="#D89A60")
            for y in (-3.75, 3.75):  # gold corners
                m.plate((s * 7.35, y, 0.03), octo(0.6, 0.42, 0.18), 0.8, SUN, tex="metal", c2=SUN2)
            m.eye((s * 1.35, -3.55, 1.95), 1.15, look=(s * 0.12, 1, 0.95), iris="#FF7A1F", lid=f, lid_open=0.95)
        m.ball((0, -3.75, 0.9), (2.9, 0.7, 0.95), f, tex="fur", c2=f2, ts=3, soft="brow")
        # tongue bookmark
        bm = bmesh.new()
        rows = [(-3.0, 1.1, 0.42), (0.0, 1.25, 0.55), (1.6, 1.55, 0.75), (2.5, 2.0, 0.88), (3.1, 2.7, 0.8), (3.05, 3.4, 0.6), (2.65, 3.7, 0.25)]
        ring = [[bm.verts.new((x * ww, y + yy, z)) for x, yy in ((-1, 0), (0, 0.18), (1, 0), (0, -0.18))] for y, z, ww in rows]
        skin_rings(bm, ring)
        m._add(bm, (0, 0, 0), (0, 0, 0), "#FF4F6E", tex="skin", c2="#A81D70", ts=2, smooth=False)
    sign(m, (0, 2.2, 7.7), 6.2, 1.5, SUN, SUN2)
    # desk
    block(m, (-4.9, 4.9), (3.35, 4.6), (0.4, 2.5), w1, tex="wood", c2=w2, ts=2)
    for x in (-3.2, 0, 3.2):
        m.box((x, 4.62, 1.45), (2.5, 0.24, 1.5), "#E09A50", bevel=0.1, tex="wood", c2=w2, ts=2)
    m.box((0, 3.95, 2.7), (10.4, 2.0, 0.42), "#B8322E", bevel=0.12, tex="cloth", c2="#6E1830", ts=2)
    # open catalogue, slime in a jar, magnifying glass
    with moved(m, (2.4, 4.0, 2.95), (-8, 0, 10)):
        block(m, (-1.15, 1.15), (-0.75, 0.75), (-0.05, 0.1), "#FF5A3C", tex="cloth", c2="#A81D55")
        for s in (-1, 1):
            m.plate((0, 0, 0), [(0, 0.08), (s * 1.05, 0.08), (s * 1.05, 0.22), (s * 0.4, 0.34), (0, 0.2)], 1.35, PAPER, tex="skin", c2="#F3CC98")
    turn(m, (-3.5, 3.9, 2.9), [(0.62, 0), (0.72, 0.2), (0.72, 1.0), (0.5, 1.25)], "#7DE0F5", sides=8, tex="goo", c2="#1C7FD6", ts=2)
    turn(m, (-3.5, 3.9, 4.1), [(0.6, 0), (0.6, 0.25), (0.45, 0.32)], SUN, sides=8, tex="metal", c2=SUN2)
    for s in (-1, 1):
        eyeball(m, (-3.5 + s * 0.27, 4.52, 3.6), 0.24, u=7, v=5, iris="#7A2BD6")
    m.torus((-1.5, 4.0, 3.02), 0.55, 0.12, SUN, sides=10, ring=4, tex="metal", c2=SUN2)
    decal(m, [(-1.5 + 0.5 * a, 4.0 + 0.5 * b, 3.03) for a, b in ngon(1, 10)], "#BDF0FF", tex="glow")
    m.tube([(-1.1, 4.4, 3.02), (-0.55, 4.85, 3.02)], 0.15, w2, sides=5, curve=False, tex="wood")


# ------------------------------------------------------------------ rewards
@S.model(tris=2200, res=1024)
def ShopRewards(m):
    """A new day: sunrise shell over the daily chest, with seven day pads round its pedestal."""
    m.piece("Body")
    v, v2, g, g2 = "#F09A1E", "#B04A1C", "#FFC928", "#F0801E"
    turn(m, (0, 0, 0), [(8.9, 0), (8.9, 0.14), (0, 0.14)], FOOT, sides=20, sq=(1, 0.66), tex="plain")
    turn(m, (0, 0, 0), [(8, 0), (8, 0.4), (7.75, 0.55)], v, sides=20, sq=(1, 0.625), tex="stone", c2=v2, ts=2)
    decal(m, [(7.3 * x, 4.45 * y, 0.57) for x, y in ngon(1, 20, 9)], "#FFE9A8", tex="stone", c2="#F0B050", ts=2)
    cy = -0.35
    turn(m, (0, cy, 0.5), [(4.0, 0), (4.0, 0.55), (3.8, 0.75)], CREAM, sides=16, tex="stone", c2=CREAM2, ts=2)
    turn(m, (0, cy, 1.2), [(3.5, 0), (3.5, 0.6), (3.3, 0.8)], "#FFC232", sides=16, tex="stone", c2="#E0701E", ts=2)
    # sunrise shell: rays fan out from behind the chest and lean over it
    n = 11
    rows = [(0.0, -4.3), (3.6, -4.55), (6.3, -4.0), (8.1, -2.9), (8.9, -1.5)]

    def ray(j, r, y):
        a = rad(-6 + 192 * j / n)
        return Vector((0.82 * r * math.cos(a), y, 0.45 if j in (0, n) else 1.3 + 1.13 * r * math.sin(a)))

    # plinth that carries the shell behind the round deck
    half = [(7.45, -1.2), (7.45, -1.9), (6.95, -3.1), (5.4, -4.3), (3.0, -4.85)]
    slab(m, half + [(-x, y) for x, y in reversed(half)], 0, 0.53, v, tex="stone", c2=v2, ts=2)

    for w, (c, c2) in enumerate((("#FFE75A", "#FFA62E"), ("#FFA03A", "#F0552E"))):
        for face in (1, -1):
            bm = bmesh.new()
            for j in range(w, n, 2):
                for (r0, y0), (r1, y1) in zip(rows, rows[1:]):
                    q = [ray(j, r0, y0), ray(j, r1, y1), ray(j + 1, r1, y1), ray(j + 1, r0, y0)]
                    q = [p + Vector((0, -0.12 * (face < 0), 0)) for p in q]
                    q = [p for k, p in enumerate(q) if (p - q[k - 1]).length > 1e-4]
                    f = bm.faces.new([bm.verts.new(p) for p in q])
                    f.normal_update()
                    if f.normal.y * face < 0:
                        f.normal_flip()
            sheet(m, bm, c, tex="glow" if face > 0 else "skin", c2=c2, ts=2)
    rim = [ray(j, 8.9, -1.5) for j in range(n + 1)]
    m.tube(rim, 0.3, "#FFF0C8", sides=5, curve=False, tex="metal", c2=g2, ts=2)
    for j in range(1, n, 1):
        if j in (5, 6):
            continue
        orb(m, rim[j], 0.46, v, u=6, v=5, tex="metal", c2=v2)
    # gift bow on top
    b, b2 = "#FF4A3C", "#B0185A"
    with moved(m, (0, -1.7, 12.05), (14, 0, 0), 1.25):
        for s in (-1, 1):
            m.plate((0, 0, 0), [(s * 0.2, -0.3), (s * 1.5, -1.0), (s * 2.5, -0.75), (s * 2.7, 0.4), (s * 2.1, 1.25), (s * 1.2, 1.0), (s * 0.2, 0.3)], 1.1, b, bevel=0.14, tex="cloth", c2=b2, ts=2)
            m.plate((0, 0.57, 0), [(s * 0.7, -0.12), (s * 1.5, -0.55), (s * 2.1, -0.4), (s * 2.15, 0.35), (s * 1.75, 0.75), (s * 1.2, 0.55)], 0.06, b2, tex="cloth")
            m.plate((0, -0.25, 0), [(s * 0.1, 0), (s * 1.1, -1.9), (s * 2.0, -1.5), (s * 2.6, -2.1), (s * 0.7, 0.1)], 0.35, "#FF7A5C", tex="cloth", c2=b2, ts=2)
        m.box((0, 0.1, 0), (1.0, 1.35, 1.1), "#FF7A5C", bevel=0.25, tex="cloth", c2=b2, ts=2)
    sign(m, (0, -0.8, 10.1), 6.4, 1.6, v, v2, tex="metal")
    # the chest
    W, D, z0, z1 = 5.6, 3.6, 2.0, 4.3
    y0, y1 = cy - D / 2, cy + D / 2
    c, c2 = "#FF3F5E", "#A3127A"
    m.box((0, cy, (z0 + z1) / 2), (W, D, z1 - z0), c, bevel=0, tex="wood", c2=c2, ts=2)
    for s in (-1, 1):
        block(m, (s * 2.58 - 0.33, s * 2.58 + 0.33), (y0 - 0.12, y1 + 0.12), (z0, z1), g, tex="metal", c2=g2, ts=2)
    block(m, (-W / 2 - 0.12, W / 2 + 0.12), (y0 - 0.12, y1 + 0.12), (z0, z0 + 0.32), g, tex="metal", c2=g2, ts=2)
    block(m, (-W / 2 - 0.12, W / 2 + 0.12), (y0 - 0.12, y1 + 0.12), (z1 - 0.25, z1), g, tex="metal", c2=g2, ts=2)
    decal(m, [(x * (W / 2 - 0.3), cy + y * (D / 2 - 0.3), z1 + 0.03) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], "#8A1440", tex="cloth", c2="#4A0F3C", ts=2)
    orb(m, (0, cy, z1 - 0.1), 1, "#FFD93B", u=10, v=6, sq=(2.45, 1.5, 0.85), tex="scales", c2=g2, ts=2)
    for x, y, z, a, col, col2 in ((-1.25, 0.35, 0.3, -20, "#38E0FF", "#2A5BF0"), (0.15, 0.7, 0.35, 8, "#FF4FD0", "#8A1BE0"), (1.3, 0.3, 0.3, 24, "#FF7A3C", "#D42B3A")):
        m.lathe((x, cy + y, z1 + z), [(0.0, -0.4), (0.5, 0.25), (0.32, 0.5), (0, 0.5)], col, rot=(-25, a, 0), sides=6, tex="crystal", c2=col2, smooth=False)
    with moved(m, (0, y0, z1), (62, 0, 0)):
        lid = [(0, 0), (D, 0), (D, 0.55), (D * 0.78, 1.25), (D * 0.22, 1.25), (0, 0.55)]
        prism(m, lid, -W / 2, W / 2, c, tex="wood", c2=c2, ts=2)
        big = [(-0.12, 0), (D + 0.12, 0), (D + 0.12, 0.6), (D * 0.8, 1.4), (D * 0.2, 1.4), (-0.12, 0.6)]
        for s in (-1, 1):
            prism(m, big, s * 2.25, s * 2.92, g, tex="metal", c2=g2, ts=2)
        block(m, (-W / 2 - 0.1, W / 2 + 0.1), (D - 0.2, D + 0.12), (0, 0.4), g, tex="metal", c2=g2, ts=2)
        decal(m, [(x, y, -0.03) for x, y in ((-2.5, 0.3), (2.5, 0.3), (2.5, D - 0.3), (-2.5, D - 0.3))], "#FFB0F0", n=(0, 0, -1), tex="glow")
    m.plate((0, y1 + 0.2, 3.2), star(1.0, 0.55), 0.3, "#FFF0A8", tex="metal", c2=g2)
    # seven day pads, the last one is the big day
    for k in range(7):
        a = 72 - 24 * k
        r = 0.72 if k == 6 else 0.56
        p = Vector((6.0 * math.sin(rad(a)), 0.15 + 4.05 * math.cos(rad(a)), 0.5))
        col, cc = (g, g2) if k == 6 else ((TEAL, TEAL2) if k % 2 else ("#FF5A3C", "#B0185A"))
        turn(m, p, [(r + 0.1, 0), (r + 0.1, 0.35), (r, 0.45)], col, sides=8, tex="metal", c2=cc)
        decal(m, flat(star(r * 0.8, 0.5) if k == 6 else ngon(r * 0.62, 6), p.x, p.y, 0.98), "#FFF6C8", tex="glow")
    # presents waiting on both sides
    gift(m, (5.6, -1.2, 0.55), (1.9, 1.8, 1.8), "#36B8FF", "#2A5BF0", SUN, 12)
    gift(m, (-5.6, -1.1, 0.55), (1.9, 1.8, 1.5), "#FF5A3C", "#B0185A", SUN, -14)


# ------------------------------------------------------------------ pass
def cup(m, at, s, c, c2, sides=10, badge=None):
    with moved(m, at, s=s):
        turn(m, (0, 0, 0), [(0.8, 0), (0.8, 0.3), (0.3, 0.55), (0.22, 1.0), (0.75, 1.45), (1.1, 2.2), (1.2, 2.9), (1.0, 2.9), (0.8, 2.3), (0, 2.1)], c, sides=sides, tex="metal", c2=c2, ts=2)
        for q in (-1, 1):
            m.tube([(q * 1.05, 0, 2.6), (q * 1.75, 0, 2.55), (q * 1.6, 0, 1.75), (q * 0.75, 0, 1.55)], 0.16, c, sides=5, curve=False, tex="metal", c2=c2)
        if badge:
            m.plate((0, 1.1, 2.2), star(0.62, 0.5), 0.35, badge, tex="metal", c2=c2)


@S.model(tris=2200, res=1024)
def ShopPass(m):
    """A stairway of prizes: the track climbs from the visitor's left to the grand cup on the right."""
    m.piece("Body")
    ghost(m)
    deck(m, NAVY, NAVY2, "#8FB4F0", "#5A74D0", ftex="stone")
    g, g2 = "#FFC928", "#F0801E"
    # (x from, x to, top, colour, richer colour): +X is the visitor's left
    steps = [(8.0, 6.2, 2.0, "#8CC4FF", "#4A8CF0"), (6.2, 4.4, 3.8, "#6AACFF", "#3A74E8"), (4.4, 2.7, 5.6, "#4A92FA", "#2A5CDC"), (2.7, -2.7, 7.4, "#2F78F4", "#2348C4"), (-2.7, -5.0, 9.0, "#2862E0", "#2038A8"), (-5.0, -8.0, 10.4, "#2250C8", "#1E2C90")]
    for i, (a, b, top, c, c2) in enumerate(steps):
        x0, x1, yf = min(a, b), max(a, b), 1.7 if i == 3 else 1.1
        block(m, (x0, x1), (-4.7, yf - 0.15), (6.7 if i == 3 else 0.4, top - 0.4), shade(c, 0.86), tex="brick", c2=c2, ts=1.6)
        block(m, (x0 - 0.04, x1 + 0.04), (-4.9, yf), (top - 0.45, top), c, tex="skin", c2=c2, ts=2)
        # arrows run up the track
        xs = (x0 + x1) / 2
        for d in ((-1.7, 0, 1.7) if i == 3 else (0,)):
            decal(m, [(xs + d - 0.8 * p, -0.35 + 0.8 * q, top + 0.03) for q, p in CHEVRON], PAPER, tex="glow")
    block(m, (-2.75, 2.75), (-4.7, -4.2), (0.4, 6.8), "#3F62C8", tex="brick", c2=NAVY2, ts=1.6)
    # prizes
    with moved(m, (7.1, -2.6, 2.0)):
        turn(m, (0, 0, 0), [(0.7, 0), (0.6, 0.4)], CREAM, sides=8, tex="stone", c2=CREAM2)
        m.plate((0, 0, 1.4), star(1.15, 0.5), 0.5, "#F08A4A", tex="metal", c2="#B0304A")
    with moved(m, (5.3, -2.6, 3.8)):
        turn(m, (0, 0, 0), [(0.7, 0), (0.6, 0.4)], CREAM, sides=8, tex="stone", c2=CREAM2)
        m.lathe((0, 0, 0.35), [(0.15, 0), (0.75, 0.95), (0.5, 1.4), (0, 1.4)], "#4FE3FF", sides=6, tex="crystal", c2="#1C7FD6", smooth=False)
    cup(m, (3.55, -2.6, 5.6), 0.72, "#C9D6F5", STEEL2, sides=8)
    with moved(m, (0, -2.7, 7.4)):  # crown on a cushion
        m.box((0, 0, 0.4), (2.6, 2.2, 0.8), "#FF4F6E", bevel=0.25, tex="cloth", c2="#A81D70", ts=2)
        spin(m, (0, 0, 0), [(1.0, 0.7), (1.12, 1.45), (0.88, 1.45), (0.86, 0.7)], "#FFC928", sides=10, tex="glow")
        for k in range(5):
            m.cone(pol(1.0, 72 * k, 1.85), 0.38, 0.95, "#FFD84A", rot=(0, 0, 45 - 72 * k), sides=4, tex="glow")
            orb(m, pol(1.0, 72 * k, 2.35), 0.22, "#4FE3FF", u=5, v=4, tex="glow")
    with moved(m, (-3.85, -2.6, 9.0)):
        turn(m, (0, 0, 0), [(0.8, 0), (0.65, 0.45)], CREAM, sides=8, tex="stone", c2=CREAM2)
        m.plate((0, 0, 1.45), star(1.2, 0.5), 0.5, "#FFF0A8", tex="metal", c2=g2)
    cup(m, (-6.5, -2.3, 10.4), 1.2, g, g2, sides=10, badge="#FF4F6E")
    # medals on the low steps, bolts on the outer wall, lamps along the track
    for x, z, c, c2 in ((7.1, 1.0, "#F08A4A", "#B0304A"), (5.3, 2.4, "#C9D6F5", STEEL2), (3.55, 4.0, g, g2)):
        turn(m, (x, 0.93, z), [(0.62, 0), (0.62, 0.14), (0.48, 0.24)], c, axis="y", sides=8, tex="metal", c2=c2)
        decal(m, front(star(0.36, 0.5), x, 1.2, z), PAPER, n=(0, 1, 0), tex="glow")
    m.plate((-3.85, 1.0, 7.6), star(0.62, 0.5), 0.3, PAPER, tex="metal", c2=g2)
    for y in (-3.5, -0.3):
        block(m, (-8.12, -7.9), (y - 1.0, y + 1.0), (1.4, 8.8), NAVY, tex="metal", c2=NAVY2, ts=2)
        for z in (2.6, 5.1, 7.6):
            decal(m, [(-8.15, y + 0.62 * a, z + 0.62 * b) for a, b in CHEVRON], g, n=(-1, 0, 0), tex="glow")
    for x, z in ((7.8, 2.0), (6.0, 3.8), (4.2, 5.6), (2.45, 7.4), (-2.95, 9.0), (-5.25, 10.4)):
        turn(m, (x, 0.75, z), [(0.2, 0), (0.2, 0.55)], CREAM, sides=5, tex="metal", c2=CREAM2)
        orb(m, (x, 0.75, z + 0.78), 0.36, "#FFF0A0", u=6, v=4, tex="glow")
    # prize windows in the tall steps
    for x, z, w, h in ((-6.5, 7.3, 1.9, 1.9), (-6.5, 4.6, 1.9, 1.9), (-3.85, 4.6, 1.4, 1.9)):
        m.plate((x, 0.98, z), octo(w / 2 + 0.25, h / 2 + 0.25, 0.3), 0.3, g, tex="metal", c2=g2, ts=2)
        decal(m, front(octo(w / 2, h / 2, 0.2), x, 1.15, z), "#2C2A78", n=(0, 1, 0), tex="glow")
    m.plate((-6.5, 1.2, 7.3), star(0.75, 0.5), 0.2, SUN, tex="glow")
    decal(m, front(BOLT, -6.5, 1.2, 4.6, 0.8), "#7DF5E4", n=(0, 1, 0), tex="glow")
    decal(m, front([(0, -0.75), (0.75, 0.15), (0.5, 0.65), (0.12, 0.5), (0, 0.3), (-0.12, 0.5), (-0.5, 0.65), (-0.75, 0.15)], -3.85, 1.2, 4.6), "#FF7A5C", n=(0, 1, 0), tex="glow")
    sign(m, (0, 2.0, 7.85), 5.6, 1.6, NAVY, NAVY2)
    for s in (-1, 1):  # posts under the landing
        turn(m, (s * 2.75, 1.35, 0.4), [(0.45, 0), (0.45, 0.5), (0.28, 0.75), (0.28, 6.3)], CREAM, sides=6, tex="metal", c2=CREAM2)
    # ticket counter
    block(m, (-4.6, 4.6), (3.3, 4.6), (0.4, 2.5), NAVYL, tex="metal", c2=NAVY2, ts=2)
    for i in range(8):  # chequered finish line
        for j in range(2):
            if (i + j) % 2 == 0:
                x = -4.6 + 1.15 * i
                decal(m, [(x, 4.63, 0.9 + 0.65 * j), (x + 1.15, 4.63, 0.9 + 0.65 * j), (x + 1.15, 4.63, 1.55 + 0.65 * j), (x, 4.63, 1.55 + 0.65 * j)], PAPER, n=(0, 1, 0), tex="skin", c2=CREAM2)
    m.box((0, 3.95, 2.7), (9.8, 2.0, 0.42), ORANGE, bevel=0.12, tex="wood", c2=ORANGE2, ts=2)
    # ticket roll, service bell, a stack of passes
    turn(m, (3.2, 3.95, 3.75), [(0.3, -0.55), (0.85, -0.5), (0.85, 0.5), (0.3, 0.55)], "#FF7A5C", axis="x", sides=10, tex="stripes", c2="#C4185A", ts=2)
    block(m, (2.8, 3.6), (4.55, 5.02), (2.9, 3.0), "#FF7A5C", tex="skin", c2="#C4185A")
    turn(m, (0.2, 4.1, 2.9), [(0.62, 0), (0.62, 0.12), (0.5, 0.42), (0.18, 0.62), (0.18, 0.8)], g, sides=9, tex="metal", c2=g2)
    for k, (c, c2) in enumerate(((TEAL, TEAL2), ("#FFD23A", "#FF8A1F"), ("#9A5BF0", "#4A2AB0"))):
        with moved(m, (-3.0, 3.95, 2.92 + 0.2 * k), (0, 0, 14 * k - 10)):
            block(m, (-0.85, 0.85), (-0.55, 0.55), (0, 0.2), c, tex="skin", c2=c2)
    decal(m, [(-3.0 + 0.4 * a, 3.95 - 0.4 * b, 3.54) for a, b in star(1, 0.5)], PAPER, tex="glow")


S.run()
print("KIT signs", SIGNS)
