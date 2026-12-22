"""Arsenal: toy blasters and the objects that abilities throw, plant and spin. Muzzles point +Y, joints sit in the grip."""

import math
import os
import sys

import bmesh
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import INK, shade

S = kit.Set("arsenal")
CREAM, NAVY, GOLD, EMBER = "#FFF0CF", "#3D3F8F", "#FFBC2E", "#E0562B"

# Hard-surface shapes here are smooth-shaded with sharp creases ("crisp"). The kit paints edge highlights
# only on fully flat shapes, so crisp parts get theirs switched on here.
_paint_rigid = kit._paint_rigid


def _paint_crisp(part, painter):
    _paint_rigid(part, painter)
    if part.get("crisp"):
        me = part["ob"].data
        dims = [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)]
        w = min(painter.radius * 0.06, min(dims) * 0.16)
        for d in me.attributes["Edge"].data:
            d.value = w


kit._paint_rigid = _paint_crisp

# The kit repairs face directions with normals that went stale in the move and turn just before, so some shapes end up
# inside out: they bake black and would be invisible in Roblox. Refresh the normals first, then check the result
# (a closed shape with negative volume is inside out).
_add = kit.Model._add


def _add_outward(self, bm, loc, rot, color, **kw):
    bm.transform(Matrix.Translation(Vector(loc)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4())
    bm.normal_update()
    _add(self, bm, (0, 0, 0), (0, 0, 0), color, **kw)
    part = self.pieces[self.current]["parts"][-1]
    me = part["ob"].data
    vol = 0.0
    for f in me.polygons:
        q = [me.vertices[i].co for i in f.vertices]
        vol += sum(q[0].dot(b.cross(c)) for b, c in zip(q[1:], q[2:]))
    if vol < 0:
        print(f"KIT   {self.name}: turned an inside-out {part['tex']} part ({len(me.polygons)} faces)")
        me.flip_normals()
    seen = set()
    for f in me.polygons:  # two neighbours walking the same edge the same way = one of them faces inwards
        for e in zip(f.vertices, list(f.vertices[1:]) + [f.vertices[0]]):
            if e in seen:
                print(f"KIT WARNING {self.name}: mixed face directions in a {part['tex']} part")
                return self
            seen.add(e)
    return self


kit.Model._add = _add_outward

# extrusion directions for cut(): local z becomes ...
UP, FWD, RIGHT, LEFT = (0, 0, 0), (90, 0, 180), (90, 0, 90), (90, 0, -90)


# ------------------------------------------------------------------ helpers
def rad(a):
    return math.radians(a)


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


def skin_rings(bm, rings, caps=True):
    for a, b in zip(rings, rings[1:]):
        n = max(len(a), len(b))
        for i in range(n):
            j = (i + 1) % n
            q = list(dict.fromkeys([a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]))
            if len(q) >= 3:
                bm.faces.new(q)
    if caps:
        for r in (rings[0], rings[-1]):
            if len(r) > 2:
                bm.faces.new(r)


def turn(m, loc, profile, color, axis="y", sides=12, squash=(1, 1), spin=0, angle=33, rot=None, **kw):
    """Lathe along an axis with crisp rims. profile = (radius, distance along the axis)."""
    bm, rings = bmesh.new(), []
    for r, z in profile:
        if r < 1e-3:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * squash[0] * math.cos(2 * math.pi * i / sides + rad(spin)), r * squash[1] * math.sin(2 * math.pi * i / sides + rad(spin)), z)) for i in range(sides)])
    skin_rings(bm, rings)
    rot = rot or {"z": (0, 0, 0), "y": (-90, 0, 0), "x": (0, 90, 0)}[axis]
    m._add(bm, loc, rot, color, **kw)
    return crisp(m, angle)


def loft(m, secs, color, ch=0.16, x=0.0, **kw):
    """Gun body along Y from (y, half width, z low, z high) sections with cut corners."""
    bm, rings = bmesh.new(), []
    for y, w, a, b in secs:
        c = min(ch, w * 0.8, (b - a) * 0.42)
        pts = [(w, a + c), (w, b - c), (w - c, b), (c - w, b), (-w, b - c), (-w, a + c), (c - w, a), (w - c, a)]
        rings.append([bm.verts.new((x + px, y, pz)) for px, pz in pts])
    skin_rings(bm, rings)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    return crisp(m)


def post(m, secs, color, ch=0.12, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Upright block from (z, centre y, half width, half depth) sections with cut corners: grips, pillars, heads."""
    bm, rings = bmesh.new(), []
    for z, y, w, d in secs:
        c = min(ch, w * 0.8, d * 0.8)
        pts = [(w, y - d + c), (w, y + d - c), (w - c, y + d), (c - w, y + d), (-w, y + d - c), (-w, y - d + c), (c - w, y - d), (w - c, y - d)]
        rings.append([bm.verts.new((px, py, z)) for px, py in pts])
    skin_rings(bm, rings)
    m._add(bm, loc, rot, color, **kw)
    return crisp(m)


def inset(pts, c):
    """Move a closed outline inwards by c (mitred)."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    s = 1 if area > 0 else -1
    out = []
    for i, p in enumerate(pts):
        a, b = Vector(pts[i - 1]), Vector(pts[(i + 1) % len(pts)])
        d1, d2 = (Vector(p) - a).normalized(), (b - Vector(p)).normalized()
        n1, n2 = Vector((-d1.y, d1.x)) * s, Vector((-d2.y, d2.x)) * s
        n = n1 + n2
        k = c * 2 / max(n.length_squared, 0.5)
        out.append((p[0] + n.x * k, p[1] + n.y * k))
    return out


def cut(m, loc, outline, depth, color, rot=UP, ch=0.0, dome=None, **kw):
    """Cut-out from an (x, y) outline pushed out along rot, top rim chamfered by ch.
    dome = height of a centre point above the top: turns stars and leaves into faceted badges."""
    bm = bmesh.new()
    rings = [[bm.verts.new((*p, 0)) for p in outline], [bm.verts.new((*p, depth - ch)) for p in outline]]
    if ch:
        rings.append([bm.verts.new((*p, depth)) for p in inset(outline, ch)])
    if dome is not None:
        cx, cy = sum(p[0] for p in outline) / len(outline), sum(p[1] for p in outline) / len(outline)
        rings.append([bm.verts.new((cx, cy, depth + dome))])
    skin_rings(bm, rings)
    bm.normal_update()  # new faces have no normal yet, and without one concave outlines are filled wrongly
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def star(r, inner=0.5, n=5, spin=90):
    return [(math.cos(rad(spin + 180 * i / n)) * r * (inner if i % 2 else 1), math.sin(rad(spin + 180 * i / n)) * r * (inner if i % 2 else 1)) for i in range(n * 2)]


BOLT = [(0.08, 0.5), (-0.3, -0.06), (-0.03, -0.06), (-0.12, -0.5), (0.3, 0.1), (0.04, 0.1), (0.26, 0.5)]


def bolt(k, sx=1.0):
    return [(x * k * sx, y * k) for x, y in BOLT]


def orb(m, loc, r, color, u=10, v=7, squash=(1, 1, 1), rot=(0, 0, 0), **kw):
    """Round ball for 2 * u * (v - 1) tris."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bmesh.ops.scale(bm, vec=squash, verts=bm.verts)
    return m._add(bm, loc, rot, color, **kw)


def lens(m, loc, r, color, axis="y", sides=10, bulge=0.3, depth=0.3, **kw):
    """Shallow glass dome closed by a point behind it."""
    kw.setdefault("tex", "glow")
    return turn(m, loc, [(0, -r * depth), (r, 0), (r * 0.62, r * bulge * 0.75), (0, r * bulge)], color, axis=axis, sides=sides, angle=60, **kw)


def eyeball(m, loc, r, look=(0, 1, 0.75), iris="#3A2A6B", white="#FFFFFF", size=0.7, u=10, v=7):
    d = Vector(look).normalized()
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bm.transform(d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    return m._add(bm, loc, (0, 0, 0), white, tex="eye", c2=iris, eye={"c": Vector(loc), "d": d, "size": size, "slit": False, "pupil": kit._lin(INK)})


def grip(m, y, color, top=1.1, lean=0.24, w=0.23, d=0.33, guard=None, reach=0.85, trig=GOLD, **kw):
    """Slanted handle standing on Z = 0 (top at y), a chunky trigger, and an optional trigger guard loop."""
    kw.setdefault("tex", "cloth")
    post(m, [(0, y - lean, w * 1.05, d * 1.08), (0.16, y - lean * 0.9, w * 1.12, d * 1.14), (0.32, y - lean * 0.75, w * 0.95, d * 0.92), (top, y, w, d)], color, ch=0.1, **kw)
    m.box((0, y + d + 0.12, top - 0.26), (0.16, 0.16, 0.4), trig, rot=(-14, 0, 0), bevel=0)
    if guard:
        m.tube([(0, y + reach, top - 0.05), (0, y + reach - 0.08, top - 0.52), (0, y + reach * 0.62, top - 0.66), (0, y - lean * 0.4 + d * 0.8, top - 0.6)], 0.085, guard, sides=5, curve=False, tex="metal")
    return m


# ------------------------------------------------------------------ blasters
@S.model(tris=800)
def GunPopper(m):
    """Starter pop pistol: a gumball in a fat muzzle, bubble tank on top."""
    o = "#FF7A24"
    m.piece("Body", joint=(0, -0.5, 0.6))
    grip(m, -0.5, "#5A48B8", c2="#352A7E", guard=CREAM, reach=0.95)
    loft(m, [(-1.42, 0.3, 1.05, 1.62), (-1.2, 0.46, 0.92, 1.84), (0.15, 0.5, 0.9, 1.92), (0.5, 0.42, 0.98, 1.82)], o, ch=0.18, c2="#FFC02E", tex="spots", ts=1.5)
    turn(m, (0, 0.4, 1.4), [(0.4, 0), (0.4, 0.42), (0.6, 0.72), (0.7, 0.92), (0.7, 1.1), (0.52, 1.1), (0.4, 0.8), (0, 0.75)], CREAM, c2="#FF9A3C", tex="stripes", ts=1.15)
    m.torus((0, 0.8, 1.4), 0.43, 0.13, "#1FC2B4", rot=(90, 0, 0), sides=12, ring=5, tex="metal", c2="#0F7FA0")
    orb(m, (0, 1.32, 1.4), 0.43, "#FF4F93", u=9, v=6, tex="goo", c2="#C81F8A", ts=1.4)
    # bubble tank
    turn(m, (0, -0.42, 1.8), [(0.62, 0), (0.7, 0.12), (0.7, 0.28), (0.56, 0.34)], CREAM, axis="z", c2="#F0A868")
    orb(m, (0, -0.42, 2.2), 0.6, "#35D3F2", u=11, v=8, squash=(1, 1, 0.95), tex="goo", c2="#6B4DF0", ts=1.5)
    turn(m, (0, -0.42, 2.7), [(0.2, 0), (0.2, 0.12), (0, 0.16)], GOLD, axis="z", sides=8, tex="metal", c2=EMBER)
    # pull-back plunger
    turn(m, (0, -1.85, 1.35), [(0.13, 0.1), (0.13, 0.5)], "#C9D2F2", sides=6, tex="metal")
    orb(m, (0, -1.8, 1.35), 0.24, GOLD, u=8, v=6, tex="plain", c2=EMBER)
    m.mirror(lambda s: turn(m, (s * 0.44, -0.75, 1.42), [(0.24, 0), (0.24, 0.12 * s), (0, 0.16 * s)], "#1FC2B4", axis="x", sides=8, tex="metal", c2="#0F7FA0"))


@S.model(tris=800)
def GunScatter(m):
    """Blunderbuss with a huge squashed trumpet bell and a powder keg laid across it."""
    r, rc = "#EE3B3B", "#8C1A66"
    m.piece("Body", joint=(0, -0.75, 0.6))
    grip(m, -0.75, "#B96A34", c2="#7A2F2A", tex="wood", guard=GOLD, reach=0.9)
    loft(m, [(-2.05, 0.3, 0.78, 1.5), (-1.85, 0.34, 0.72, 1.6), (-1.35, 0.22, 1.05, 1.55), (-0.9, 0.28, 1.05, 1.6)], "#B96A34", ch=0.12, tex="wood", c2="#7A2F2A")
    m.box((0, -2.08, 1.15), (0.66, 0.2, 0.92), GOLD, bevel=0, tex="metal", c2=EMBER)
    loft(m, [(-1.05, 0.34, 1.0, 1.66), (-0.8, 0.44, 0.92, 1.78), (0.1, 0.44, 0.95, 1.78), (0.4, 0.34, 1.05, 1.68)], "#3E57C9", ch=0.14, tex="metal", c2="#2A2C86")
    sq = (1.22, 0.82)
    turn(m, (0, 0.2, 1.36), [(0.34, 0), (0.42, 0.35), (0.62, 0.8), (1.0, 1.25), (1.26, 1.5), (1.18, 1.52), (0.62, 0.98), (0, 0.9)], r, sides=14, squash=sq, tex="metal", c2=rc)
    m.torus((0, 0, 0), 1.2, 0.13, GOLD, sides=14, ring=4, tex="metal", c2=EMBER)
    p = m.pieces["Body"]["parts"][-1]["ob"].data
    p.transform(Matrix.Translation((0, 1.72, 1.36)) @ Matrix.Diagonal((sq[0], 1, sq[1], 1)) @ Matrix.Rotation(rad(90), 4, "X"))
    m.torus((0, 0, 0), 0.47, 0.1, GOLD, sides=10, ring=4, tex="metal", c2=EMBER)
    p = m.pieces["Body"]["parts"][-1]["ob"].data
    p.transform(Matrix.Translation((0, 0.6, 1.36)) @ Matrix.Diagonal((1.15, 1, 0.9, 1)) @ Matrix.Rotation(rad(90), 4, "X"))
    turn(m, (0, 0.24, 1.36), [(0, 0.8), (0.66, 1.0), (0, 1.0)], "#5E1240", sides=10, squash=sq, tex="glow")
    for a in range(5):
        m.cone((0.4 * math.cos(rad(a * 72 + 90)), 1.36, 1.36 + 0.27 * math.sin(rad(a * 72 + 90))), 0.17, 0.3, "#FFD84A", rot=(-90, 0, 0), sides=6, tex="glow")
    # keg across the top
    turn(m, (0, -0.35, 2.0), [(0.42, -0.62), (0.52, -0.3), (0.52, 0.3), (0.42, 0.62)], "#D98A45", axis="x", sides=10, angle=50, tex="wood", c2="#8E3E2C")
    for s in (-1, 1):
        turn(m, (s * 0.6, -0.35, 2.0), [(0.5, -0.06), (0.5, 0.16), (0.36, 0.2), (0, 0.2)] if s > 0 else [(0.5, 0.06), (0.5, -0.16), (0.36, -0.2), (0, -0.2)], GOLD, axis="x", sides=10, tex="metal", c2=EMBER)
        turn(m, (s * 0.78, -0.35, 2.0), [(0.22, 0), (0.12, 0.1 * s), (0, 0.1 * s)], r, axis="x", sides=6, c2=rc)
    m.box((0, 0.2, 0.86), (0.5, 0.75, 0.34), "#B96A34", bevel=0, tex="wood", c2="#7A2F2A")


@S.model(tris=800)
def GunBuzz(m):
    """Rapid blaster shaped like a fat bee flying forwards; three barrels are its tongue."""
    y, yc, k, kc = "#FFC91F", "#F07A14", "#4A2F63", "#2B1840"
    m.piece("Body", joint=(0, -0.7, 0.55))
    grip(m, -0.7, k, c2=kc, top=1.0, trig="#FF7A24")
    prof = [(0, -1.98), (0.34, -1.88), (0.58, -1.58), (0.72, -1.2), (0.76, -0.8), (0.7, -0.4), (0.58, -0.02), (0.44, 0.25)]
    for i, (c, c2) in enumerate(((k, kc), (y, yc), (k, kc), (y, yc), (k, kc), (y, yc))):
        a = prof[0:3] if i == 0 else prof[i + 1 : i + 3]
        pump = 1.0 if c == y else 0.95
        turn(m, (0, 0, 1.42), [(r * pump, t) for r, t in a], c, sides=10, angle=50, tex="fur" if c == y else "plain", c2=c2, ts=0.8)
    orb(m, (0, 0.52, 1.46), 0.56, y, u=9, v=6, squash=(1.05, 0.85, 0.95), tex="fur", c2=yc, ts=0.8)
    for s in (-1, 1):
        eyeball(m, (s * 0.36, 0.72, 1.72), 0.3, look=(s * 0.25, 0.8, 0.8), iris="#D8453A", u=8, v=5)
        m.tube([(s * 0.18, 0.4, 1.9), (s * 0.3, 0.62, 2.35), (s * 0.42, 1.0, 2.45)], [0.08, 0.07, 0.07], k, sides=4, curve=False)
        orb(m, (s * 0.43, 1.06, 2.45), 0.15, "#FF7A24", u=6, v=5, tex="glow")
        for (px, py, ln, wd, a) in ((0.25, -0.15, 1.75, 0.8, 18), (0.25, -0.6, 1.3, 0.62, -22)):
            w = [(0, -0.1), (ln * 0.45, -wd * 0.42), (ln * 0.85, -wd * 0.4), (ln, 0), (ln * 0.8, wd * 0.42), (ln * 0.4, wd * 0.36), (0, 0.12)]
            ca, sa = math.cos(rad(a)), math.sin(rad(a))
            cut(m, (s * px, py, 2.02), [(s * (x * ca - t * sa), x * sa + t * ca) for x, t in w][:: s], 0.09, "#D9F5FF", rot=(0, -s * 14, 0), tex="leaf", c2="#7FB8FF")
    for a in (90, 210, 330):
        turn(m, (0.22 * math.cos(rad(a)), 0.85, 1.34 + 0.22 * math.sin(rad(a))), [(0.15, 0), (0.15, 0.95), (0, 0.8)], "#8E93C8", sides=6, tex="metal", c2="#4E4C93")
    turn(m, (0, 1.42, 1.34), [(0.4, 0), (0.46, 0.05), (0.46, 0.2), (0.4, 0.25)], "#FF7A24", sides=10, tex="metal", c2="#C22E3C")
    # honeycomb drum
    turn(m, (0, -0.02, 0.72), [(0.55, -0.32), (0.55, 0.32)], "#FFA51F", axis="x", sides=6, spin=30, tex="goo", c2="#D9521A")


@S.model(tris=800)
def GunRanger(m):
    """Telescope rifle: focusing lenses step down along a long thin barrel."""
    v, vc, mint = "#9B62FF", "#4527A8", "#7DFFDC"
    m.piece("Body", joint=(0, -0.63, 0.7))
    grip(m, -0.7, NAVY, c2="#25245E", guard=GOLD, reach=0.9)
    loft(m, [(-2.5, 0.2, 0.62, 1.5), (-2.3, 0.25, 0.56, 1.58), (-1.75, 0.16, 1.02, 1.5), (-1.1, 0.22, 1.05, 1.55)], "#FFD79A", ch=0.1, tex="wood", c2="#D9713F")
    m.box((0, -2.52, 1.06), (0.5, 0.2, 1.05), v, bevel=0.06, c2=vc)
    loft(m, [(-1.3, 0.24, 1.02, 1.6), (-1.0, 0.38, 0.95, 1.78), (0.35, 0.36, 1.0, 1.72), (0.75, 0.22, 1.14, 1.58)], v, ch=0.16, tex="scales", c2="#5A2BD0", ts=1.5)
    turn(m, (0, 0.6, 1.36), [(0.23, 0), (0.2, 1.7), (0.33, 1.82), (0.33, 2.05), (0.2, 2.05), (0, 1.9)], CREAM, sides=8, tex="stripes", c2="#FF6F9C", ts=1.8)
    m.crystal((0, 2.45, 1.36), 0.18, 0.5, mint, rot=(-90, 0, 0), sides=5, tex="glow")
    for t, r in ((1.0, 0.74), (1.52, 0.58), (2.0, 0.44)):
        m.torus((0, t, 1.36), r, 0.09, GOLD, rot=(90, 0, 0), sides=10, ring=4, tex="metal", c2=EMBER)
        turn(m, (0, t, 1.36), [(0, -0.1), (r, 0), (0, 0.1)], mint, sides=10, angle=60, tex="crystal", c2="#25A8D8")
    # scope
    turn(m, (0, -1.0, 2.12), [(0.3, 0), (0.3, 0.2), (0.22, 0.32), (0.22, 0.85), (0.36, 1.1), (0.36, 1.4)], "#4F66E0", sides=10, tex="metal", c2="#3030A0")
    lens(m, (0, 0.4, 2.12), 0.31, mint, sides=8)
    for t in (-0.6, -0.05):
        m.box((0, t, 1.84), (0.2, 0.22, 0.34), GOLD, bevel=0, tex="metal", c2=EMBER)
    for part in m.pieces["Body"]["parts"]:  # stout toy, not a sniper rifle
        part["ob"].data.transform(Matrix.Diagonal((1.2, 0.9, 1.16, 1)))


@S.model(tris=800)
def GunBoomtube(m):
    """Shoulder tube with a grumpy rocket poking out of it and a flared exhaust behind."""
    b, bc, r, rc, z = "#2F92F5", "#3B36C4", "#FF5038", "#B81D5E", 1.5
    m.piece("Body", joint=(0, -0.45, 0.6))
    grip(m, -0.45, "#4A4F9E", c2="#2B2A6B", trig="#FFC63A")
    m.box((0, 0.42, 0.62), (0.4, 0.42, 0.7), "#4A4F9E", bevel=0.09, taper=1.1, tex="cloth", c2="#2B2A6B")
    turn(m, (0, 0, z), [(0.62, -1.55), (0.62, 0.85)], b, tex="metal", c2=bc)
    for t in (-1.15, -0.2):
        turn(m, (0, t, z), [(0.68, 0), (0.68, 0.2)], GOLD, tex="metal", c2=EMBER)
    turn(m, (0, 0.62, z), [(0.72, 0), (0.8, 0.1), (0.8, 0.5), (0.64, 0.5), (0.5, 0.2)], "#FFC63A", tex="stripes", c2="#3A2A5E", ts=1.4)
    # exhaust
    turn(m, (0, -1.5, z), [(0.6, 0), (0.7, -0.2), (0.98, -0.72), (0.98, -0.86), (0.84, -0.86), (0.5, -0.4), (0, -0.36)], "#FF9A2B", tex="stripes", c2="#F0503A", ts=1.3)
    turn(m, (0, -1.5, z), [(0, -0.3), (0.62, -0.6), (0, -0.52)], "#FFE066", sides=8, tex="glow")
    # rocket
    turn(m, (0, 1.0, z), [(0.54, 0), (0.6, 0.5), (0.58, 0.92), (0.44, 1.2), (0, 1.3)], r, sides=12, angle=60, tex="skin", c2=rc)
    for s in (-1, 1):
        eyeball(m, (s * 0.28, 1.5, z + 0.38), 0.27, look=(s * 0.1, 0.75, 0.85), iris="#1F8FE0", u=9, v=6)
        m.box((s * 0.3, 1.42, z + 0.66), (0.54, 0.2, 0.14), "#7A1650", rot=(-20, -s * 12, s * 24), bevel=0)
    turn(m, (0, 2.2, z - 0.02), [(0, -0.3), (0.43, 0), (0, 0.1)], "#4A0F2E", rot=(-78, 0, 0), sides=10, squash=(1.05, 0.62), angle=60, tex="glow")
    m.teeth((0, 2.3, z + 0.12), 0.6, 4, 0.3, bow=0.06)
    # sight and handle
    m.box((-0.72, 0.1, z + 0.42), (0.34, 0.75, 0.5), "#3FD1B5", bevel=0.08, tex="metal", c2="#1A7FA0")
    lens(m, (-0.72, 0.48, z + 0.42), 0.17, "#F4FF9A", sides=6)
    m.tube([(0, -0.95, z + 0.55), (0, -0.85, z + 0.95), (0, -0.35, z + 0.95), (0, -0.25, z + 0.55)], 0.1, "#3FD1B5", sides=6, curve=False, tex="metal", c2="#1A7FA0")


def ridges(r, t0, t1, n, dip=0.72):
    """Lathe profile of a wound coil."""
    out, h = [(r * dip, t0)], (t1 - t0) / n
    for i in range(n):
        out += [(r, t0 + h * (i + 0.5)), (r * dip, t0 + h * (i + 1))]
    return out


@S.model(tris=800)
def GunZapcoil(m):
    """Tuning-fork coil gun: a live spark hangs between two prongs, a tesla coil stands on the back."""
    b, bc, cu, cc, z = "#4C5CF0", "#3A1FA8", "#FF9142", "#B0304E", 1.35
    m.piece("Body", joint=(0, -0.7, 0.6))
    grip(m, -0.7, "#8A3FD8", c2="#4A1F9E", guard=cu, reach=0.9, tex="scales", ts=1.4)
    loft(m, [(-1.7, 0.32, 0.95, 1.6), (-1.45, 0.48, 0.88, 1.8), (-0.1, 0.5, 0.9, 1.82), (0.2, 0.36, 1.0, 1.7)], b, ch=0.16, tex="metal", c2=bc)
    turn(m, (0, 0.1, z), ridges(0.56, 0, 0.95, 4), cu, sides=9, angle=36, tex="metal", c2=cc)
    turn(m, (0, 1.0, z), [(0.52, 0), (0.52, 0.2)], b, sides=10, tex="metal", c2=bc)
    lens(m, (0, 1.2, z), 0.4, "#33E1FF", sides=8, bulge=0.35)
    for s in (-1, 1):
        m.tube([(s * 0.3, 1.02, z), (s * 0.82, 1.22, z), (s * 0.95, 1.75, z), (s * 0.72, 2.35, z)], [0.2, 0.22, 0.19, 0.14], "#D3DCFA", sides=5, curve=False, tex="metal", c2="#7F86D0")
        turn(m, (s * 0.76, 2.28, z), [(0.2, -0.1), (0.2, 0.1), (0, 0.42)], cu, sides=5, rot=(-90, 0, s * 22), tex="metal", c2=cc)
        cut(m, (s * 0.52, 1.8, z - 0.05), bolt(0.85), 0.12, "#FFF27A", rot=(0, 0, 90 + s * 10), tex="glow")
        m.box((s * 0.5, -0.85, 1.32), (0.16, 0.9, 0.42), "#33E1FF", bevel=0, tex="glow")
    orb(m, (0, 1.8, z), 0.36, "#8DF6FF", u=8, v=5, tex="goo", c2="#FFFFFF", ts=1.4)
    # tesla coil
    turn(m, (0, -0.95, 1.75), [(0.44, 0), (0.44, 0.14)] + ridges(0.3, 0.14, 0.78, 2), cu, axis="z", sides=7, angle=36, tex="metal", c2=cc)
    m.torus((0, -0.95, 2.6), 0.42, 0.18, "#D3DCFA", sides=10, ring=4, tex="metal", c2="#7F86D0")
    orb(m, (0, -0.95, 2.68), 0.27, "#8DF6FF", u=8, v=5, tex="glow")
    cut(m, (0, -0.22, 1.78), bolt(0.78), 0.12, "#FFE23D", rot=(0, 0, 0), tex="glow")


@S.model(tris=800)
def GunFrostray(m):
    """Snowflake dish with a long ice needle; two cryo bottles strapped on behind."""
    w, wc, bl, z = "#F2F8FF", "#8DB6F5", "#3E8DFF", 1.4
    m.piece("Body", joint=(0, -0.65, 0.6))
    grip(m, -0.65, "#FF6F61", c2="#B82F6E", guard="#D3DCFA", reach=0.9, trig="#FFD23C")
    loft(m, [(-1.5, 0.3, 1.0, 1.65), (-1.25, 0.46, 0.92, 1.82), (0.2, 0.46, 0.95, 1.85), (0.65, 0.3, 1.08, 1.72)], w, ch=0.18, tex="stone", c2="#5F9DFF", ts=1.2)
    turn(m, (0, 0.5, z), [(0.25, 0), (0.72, 0.22), (1.1, 0.62), (1.16, 0.74), (1.02, 0.76), (0.5, 0.42), (0, 0.36)], bl, sides=12, angle=40, tex="metal", c2="#3A36C8")
    turn(m, (0, 0.5, z), [(0, 0.3), (0.55, 0.4), (0.98, 0.74), (0.55, 0.5), (0, 0.46)], "#A9F4FF", sides=12, angle=20, tex="crystal", c2="#4FB6FF")
    m.crystal((0, 0.85, z), 0.24, 1.6, "#B9F5FF", rot=(-90, 0, 0), sides=6, tex="crystal", c2="#6FD9FF")
    turn(m, (0, 1.12, z), [(0.24, 0), (0.42, 0.08), (0.42, 0.2), (0, 0.3)], "#FF6F61", sides=8, tex="metal", c2="#B82F6E")
    for i in range(6):
        a = i * 60
        ca, sa = math.cos(rad(a)), math.sin(rad(a))
        m.crystal((ca * 1.02, 1.14, z + sa * 1.02), 0.2, 0.78 if i % 3 == 0 else 0.52, "#96EAFF", rot=(0, 90 - a, 0), sides=4, c2="#3E7BFF")
    for s in (-1, 1):
        e = (-90, 0, s * 14)
        turn(m, (s * 0.4, -0.35, 2.02), [(0.2, -1.22), (0.33, -1.05), (0.33, -0.2), (0.2, 0.02)], "#49C8FF", sides=8, rot=e, angle=50, tex="goo", c2="#3B58E8", ts=1.5)
        turn(m, (s * 0.4, -0.35, 2.02), [(0.37, -0.72), (0.37, -0.52)], w, sides=8, rot=e, c2=wc)
    for t, h, r in ((0.28, 0.62, 0.2), (-0.1, 0.85, 0.24), (-0.5, 0.6, 0.2)):
        m.crystal((0, t, 1.72), r, h, "#7FE4FF", rot=(24, 0, 0), sides=5, c2="#3E6BFF")


@S.model(tris=800)
def GunStarcannon(m):
    """The premium one: a gold star body, a night-sky barrel, a star-shaped muzzle and a crescent stock."""
    g, gc, p, pc, z = "#FFBE2E", "#F0702E", "#6A34F0", "#FFB3F4", 1.4
    m.piece("Body", joint=(0, -0.7, 0.6))
    grip(m, -0.7, "#4A2BB0", c2="#2A1670", guard=g, reach=0.92, trig="#FF5FB8")
    turn(m, (0, -1.35, z), [(0.3, 0), (0.48, 0.15), (0.48, 1.3), (0.42, 1.9), (0.4, 2.7), (0.3, 2.85)], p, sides=12, angle=40, tex="spots", c2=pc, ts=2.4)
    for t, r in ((-1.3, 0.54), (0.35, 0.53), (0.85, 0.5)):
        turn(m, (0, t, z), [(r * 0.9, 0), (r, 0.05), (r, 0.17), (r * 0.9, 0.22)], g, sides=12, tex="metal", c2=gc)
    # star muzzle
    bm, rings = bmesh.new(), []
    for y, r, k in ((1.25, 0.6, 0.72), (1.95, 1.12, 0.56), (2.08, 1.12, 0.56), (2.08, 0.9, 0.56), (1.6, 0.45, 0.6)):
        rings.append([bm.verts.new((x, y, z + t)) for x, t in star(r, k)])
    skin_rings(bm, rings)
    m._add(bm, (0, 0, 0), (0, 0, 0), g, tex="metal", c2=gc, smooth=False)
    cut(m, (0, 1.62, z), star(0.62, 0.55), 0.1, "#FFB8F0", rot=FWD, dome=0.12, tex="glow")
    # star body
    cut(m, (0, -0.35, 1.72), star(1.25, 0.52), 0.26, g, ch=0.1, dome=0.24, tex="metal", c2=gc)
    turn(m, (0, -0.35, 2.0), [(0.4, 0), (0.4, 0.16), (0.24, 0.34)], "#FF5FC4", axis="z", sides=6, angle=10, tex="crystal", c2="#A021E0")
    # crescent stock, tips backwards
    n, out = 7, []
    for i in range(n + 1):
        a = rad(-10 + 200 * i / n)
        out.append((0.98 * math.cos(a), 0.98 * math.sin(a)))
    for i in range(n - 1, 0, -1):
        a = rad(-10 + 200 * i / n)
        out.append((0.74 * math.cos(a), -0.28 + 0.7 * math.sin(a)))
    cut(m, (0, -2.2, 1.24), out, 0.42, "#FFF0A6", ch=0.1, tex="glow", c2="#FFB0DC")


# ------------------------------------------------------------------ ability objects
@S.model(tris=500)
def ArmOrbitSaw(m):
    """Hooked saw blade that circles the player, lying flat."""
    n, R = 10, 1.32
    m.piece("Body", joint=(0, 0, 0.25))
    out, step = [], 360 / 10
    for i in range(n):
        out += [(R * math.cos(rad(i * step)), R * math.sin(rad(i * step))), (1.95 * math.cos(rad((i + 0.86) * step)), 1.95 * math.sin(rad((i + 0.86) * step)))]
    bm = bmesh.new()
    inner = [(1.08 * math.cos(rad(i * step / 2 + 8)), 1.08 * math.sin(rad(i * step / 2 + 8))) for i in range(n * 2)]
    skin_rings(bm, [[bm.verts.new((*p, z)) for p in ps] for ps, z in ((inner, 0.05), (out, 0.22), (inner, 0.4))])
    m._add(bm, (0, 0, 0), (0, 0, 0), "#D6E0FF", tex="metal", c2="#7480D8", smooth=False)
    turn(m, (0, 0, 0), [(1.0, 0.0), (1.0, 0.44), (0.9, 0.54), (0, 0.54)], "#FF6A2B", axis="z", sides=16, tex="metal", c2="#C21F55")
    for i in range(5):  # swirl
        a = i * 72
        pts = [(0.4, a), (0.9, a + 34), (0.86, a + 62), (0.62, a + 48)]
        cut(m, (0, 0, 0.5), [(r * math.cos(rad(t)), r * math.sin(rad(t))) for r, t in pts], 0.12, CREAM, c2="#FFB36B", tex="bone")
    turn(m, (0, 0, 0.5), [(0.5, 0), (0.5, 0.14), (0.38, 0.22), (0, 0.22)], "#3B3F9C", axis="z", sides=10, tex="metal", c2="#22215E")
    turn(m, (0, 0, 0.68), [(0.32, 0), (0.24, 0.14), (0, 0.2)], "#58FFE0", axis="z", sides=10, angle=60, tex="glow")


@S.model(tris=700)
def ArmTurret(m):
    """Little deployable robot turret: tripod foot, round head, one big lens, two barrels."""
    o, oc, nv, nc, t = "#FF7A24", "#D42F52", "#4A56C8", "#2A2A80", "#52F5DC"
    m.piece("Body", joint=(0, 0, 0))
    turn(m, (0, 0, 0), [(0.86, 0.14), (0.86, 0.36), (0.5, 0.52), (0.36, 0.7), (0.36, 1.25)], nv, axis="z", sides=10, tex="metal", c2=nc)
    turn(m, (0, 0, 0.92), [(0.44, 0), (0.44, 0.16)], GOLD, axis="z", sides=10, tex="metal", c2=EMBER)
    for a in (90, 210, 330):
        ca, sa = math.cos(rad(a)), math.sin(rad(a))
        m.box((ca * 1.0, sa * 1.0, 0.2), (0.85, 0.5, 0.4), o, rot=(0, 0, a), bevel=0, taper=(0.7, 0.8), tex="stripes", c2="#FFD23C", ts=1.4)
    m.piece("Head", joint=(0, 0, 1.2))
    turn(m, (0, 0, 1.2), [(0.5, 0), (0.9, 0.22), (0.98, 0.56), (0.82, 0.96), (0.54, 1.17), (0, 1.24)], o, axis="z", sides=12, angle=50, tex="metal", c2=oc)
    turn(m, (0, 0, 2.32), [(0.46, 0), (0.46, 0.14), (0.3, 0.2)], CREAM, axis="z", sides=10, c2="#F0A868")
    turn(m, (0, 0, 2.46), [(0.28, 0), (0.24, 0.18), (0, 0.28)], t, axis="z", sides=8, angle=70, tex="glow")
    turn(m, (0, 0.62, 1.82), [(0.5, 0), (0.56, 0.2), (0.5, 0.4), (0.4, 0.4)], CREAM, rot=(-68, 0, 0), sides=12, tex="plain", c2="#F0A868")
    eyeball(m, (0, 0.88, 1.93), 0.42, look=(0, 1, 0.45), iris="#0FA8B8", u=10, v=6, size=0.75)
    for s in (-1, 1):
        turn(m, (s * 0.98, 0.0, 1.72), [(0.34, -0.36), (0.38, -0.28), (0.38, 0.3), (0.26, 0.4)], nv, sides=7, tex="metal", c2=nc)
        turn(m, (s * 0.98, 0.35, 1.72), [(0.2, 0), (0.2, 0.8), (0.3, 0.86), (0.3, 1.12), (0.2, 1.12), (0, 0.9)], "#C9D4FA", sides=7, tex="metal", c2="#7480D8")
        lens(m, (s * 0.98, 1.3, 1.72), 0.2, "#FFE25A", sides=6)
    m.box((0, -0.86, 1.78), (0.9, 0.5, 0.62), nv, bevel=0.08, tex="metal", c2=nc)


@S.model(tris=700)
def ArmStrikeRocket(m):
    """Fat cartoon rocket diving nose first; the camera sees its fins and flame."""
    r, rc, b, bc = "#FF4A3D", "#B01A66", "#3FA6FF", "#2D49DB"
    m.piece("Body", joint=(0, 0, 2.6))
    turn(m, (0, 0, 0), [(0, 0), (0.26, 0.16), (0.56, 0.75), (0.76, 1.4), (0.8, 1.75)], r, axis="z", sides=12, angle=60, tex="skin", c2=rc)
    turn(m, (0, 0, 0), [(0.87, 1.66), (0.87, 1.9)], GOLD, axis="z", sides=12, tex="metal", c2=EMBER)
    turn(m, (0, 0, 0), [(0.8, 1.8), (0.82, 2.3), (0.8, 3.2), (0.6, 3.85)], CREAM, axis="z", sides=12, angle=50, tex="metal", c2="#FFA04D")
    for t in (2.95,):
        turn(m, (0, 0, 0), [(0.86, t), (0.86, t + 0.26)], "#FF7A24", axis="z", sides=12, tex="metal", c2=rc)
    turn(m, (0, 0, 0), [(0.5, 3.7), (0.78, 4.2), (0.78, 4.36), (0.64, 4.36), (0.42, 4.05), (0, 4.05)], "#6A72D8", axis="z", sides=10, tex="metal", c2="#34328C")
    for k in range(4):
        fin = [(0.6, 1.95), (0.6, 3.7), (1.35, 4.2), (2.05, 4.45), (2.05, 3.4), (1.5, 2.45)]
        tip = [(1.62, 3.9), (1.62, 4.4), (2.13, 4.58), (2.13, 3.75)]
        for outline, w, col, kw in ((fin, 0.36, b, dict(ch=0.06, c2="#2C62F0")), (tip, 0.5, r, dict(c2=rc))):
            a = rad(45 + k * 90)  # cut() pushes the fin out to one side of its plane: bring it back to the middle
            cut(m, (-math.sin(a) * w / 2, math.cos(a) * w / 2, 0), outline, w, col, rot=(90, 0, 45 + k * 90), tex="metal", **kw)
    turn(m, (0, 0, 4.05), [(0.4, 0), (0.5, 0.45), (0.3, 1.0), (0, 1.75)], "#FFE24A", axis="z", sides=8, spin=10, angle=20, tex="glow")
    for i in range(4):
        a = rad(i * 90)
        m.tube([(0.36 * math.cos(a), 0.36 * math.sin(a), 4.1), (0.72 * math.cos(a), 0.72 * math.sin(a), 4.7), (0.62 * math.cos(a + 0.5), 0.62 * math.sin(a + 0.5), 5.3)], [0.2, 0.24, 0], "#FF7A1F", sides=5, curve=False, tex="glow")
    cut(m, (0, 0.74, 2.62), star(0.52), 0.18, "#FFC63A", rot=(92, 0, 180), dome=0.08, tex="metal", c2=EMBER)


@S.model(tris=700)
def ArmSpikeTrap(m):
    """Square floor plate with hazard edge and nine fat spikes standing up out of their sockets."""
    m.piece("Body", joint=(0, 0, 0))
    def sq(w, c):
        return [(w, -w + c), (w, w - c), (w - c, w), (c - w, w), (-w, w - c), (-w, c - w), (c - w, -w), (w - c, -w)]
    cut(m, (0, 0, 0), sq(1.85, 0.5), 0.3, "#FFC21F", ch=0.12, tex="metal", c2=EMBER)
    # hazard bars: one slanted band each, folded over the rim's top, bevel and outer face, the same on all four sides
    for side in range(4):
        for t in (-0.9, -0.3, 0.3, 0.9):
            bm = bmesh.new()
            ends = [[bm.verts.new((t + w + 0.6 * (o - z - 1.45), o, z)) for o, z in ((1.36, 0.34), (1.747, 0.34), (1.89, 0.197), (1.89, 0))] for w in (-0.15, 0.15)]
            skin_rings(bm, ends)
            m._add(bm, (0, 0, 0), (0, 0, side * 90), "#4A2A78", tex="metal", c2="#35205E", smooth=False)
    cut(m, (0, 0, 0.26), sq(1.42, 0.4), 0.18, "#6D74C9", ch=0.08, tex="metal", c2="#3B2F92")
    for x, y, h, r in [(0, 0, 1.75, 0.36)] + [(sx * 0.92, sy * 0.92, 1.0, 0.27) for sx in (-1, 1) for sy in (-1, 1)] + [(0, 0.95, 1.25, 0.3), (0, -0.95, 1.25, 0.3), (0.95, 0, 1.25, 0.3), (-0.95, 0, 1.25, 0.3)]:
        e = (-y * 9, x * 9, 0)
        turn(m, (x, y, 0.4), [(r * 1.4, 0), (r * 1.25, 0.12)], "#3A2466", axis="z", sides=6, tex="glow")
        turn(m, (x, y, 0.4), [(r, 0), (r * 0.86, h * 0.42), (0, h)], "#E8EEFF", sides=6, rot=e, tex="metal", c2="#8E86E0")
        turn(m, (x + math.sin(rad(e[1])) * h * 0.62, y - math.sin(rad(e[0])) * h * 0.62, 0.4 + h * 0.62), [(r * 0.64, 0), (0, h * 0.4)], "#FF3D5E", sides=6, rot=e, tex="glow")


def sweep(m, pts, widths, z0, z1, color, loc=(0, 0, 0), edge=0.62, **kw):
    """Flat ribbon lying on the ground plane with bevelled long edges (boomerangs, galaxy arms)."""
    bm, rings = bmesh.new(), []
    ps = [Vector((*p, 0)) for p in pts]
    for i, (q, w) in enumerate(zip(ps, widths)):
        d = (ps[min(i + 1, len(ps) - 1)] - ps[max(i - 1, 0)]).normalized()
        n, mid = Vector((-d.y, d.x, 0)), (z0 + z1) / 2
        if w < 1e-3:
            rings.append([bm.verts.new(q + Vector((0, 0, mid)))])
        else:
            rings.append([bm.verts.new(q + n * w / 2 * k + Vector((0, 0, h))) for k, h in ((1, mid), (edge, z1), (-edge, z1), (-1, mid), (-edge, z0), (edge, z0))])
    skin_rings(bm, rings)
    kw.setdefault("smooth", False)
    return m._add(bm, loc, (0, 0, 0), color, **kw)


@S.model(tris=400)
def ArmBoomerang(m):
    """Chunky carved boomerang with painted tips and a gem at the elbow, lying flat."""
    m.piece("Body", joint=(0, 0, 0.25))
    P = lambda t: (1.95 * math.sin(t * 1.12) * (1 + 0.1 * t * t), 0.95 - 2.05 * abs(t) ** 1.7)
    W = lambda t: 0.98 - 0.26 * abs(t)
    def part(a, b, n, color, grow=1.0, dz=0.0, **kw):
        ts = [a + (b - a) * i / n for i in range(n + 1)]
        sweep(m, [P(t) for t in ts], [W(t) * grow for t in ts], 0.04 - dz, 0.46 + dz, color, **kw)
    part(-0.62, 0.62, 6, "#F08A3C", tex="wood", c2="#A8323E", ts=0.9)
    for s in (-1, 1):
        ts = [0.62, 0.8, 0.96, 1.05]
        sweep(m, [P(s * t) for t in ts], [W(0.62), W(0.8) * 1.04, W(0.96) * 0.86, 0.3], 0.04, 0.46, "#12C8B8", tex="scales", c2="#1C5FC8", ts=1.1)
        part(s * 0.58, s * 0.68, 1, CREAM, 1.14, 0.04, tex="bone", c2="#FFB36B")
        part(s * 0.3, s * 0.4, 1, "#FFD23C", 1.1, 0.03, tex="metal", c2=EMBER)
    cut(m, (0, 0.93, 0.44), star(0.46), 0.14, "#FFD23C", ch=0.04, dome=0.06, tex="metal", c2=EMBER)
    turn(m, (0, 0.93, 0.58), [(0.2, 0), (0.12, 0.12), (0, 0.14)], "#FF4F93", axis="z", sides=6, angle=10, tex="glow")


@S.model(tris=700)
def ArmGooGrenade(m):
    """Round flask of living goo: something in there is looking out. Lever, ring pin, goo spilling over."""
    g, gc, v, vc = "#9BF03A", "#17A56B", "#9A4BEA", "#4A1FA0"
    m.piece("Body", joint=(0, 0, 0.95))
    turn(m, (0, 0, 0), [(0.62, 0), (0.7, 0.16), (0.5, 0.3)], v, axis="z", sides=12, tex="metal", c2=vc)
    orb(m, (0, 0, 1.05), 0.98, g, u=12, v=9, squash=(1, 1, 0.92), tex="goo", c2=gc, ts=1.5)
    turn(m, (0, 0, 0), [(0.6, 1.84), (0.6, 2.05), (0.48, 2.12), (0.42, 2.3), (0.5, 2.36), (0.5, 2.52), (0.36, 2.6), (0, 2.6)], v, axis="z", sides=10, tex="metal", c2=vc)
    # one spill: a collar round the neck and drips that run from it down the ball
    goo = dict(tex="goo", c2="#4FD04A", soft="drip")
    m.ball((0, 0, 1.78), (0.82, 0.82, 0.2), "#C9FF5A", **goo)
    for a, end in ((38, 80), (150, 66), (212, 84), (-75, 64), (-20, 58)):
        a, path = rad(a), []
        for t in (36, (36 + end) / 2, end):  # degrees down from the top of the ball
            path.append((0.99 * math.sin(rad(t)) * math.cos(a), 0.99 * math.sin(rad(t)) * math.sin(a), 1.05 + 0.91 * math.cos(rad(t))))
        m.tube(path, [0.24, 0.16, 0.18], "#C9FF5A", **goo)
        m.ball(path[-1], (0.21, 0.21, 0.24), "#C9FF5A", **goo)
    eyeball(m, (-0.08, 0.66, 1.28), 0.46, look=(0, 0.8, 0.65), iris="#FF4F93", size=0.72, u=11, v=7)
    m.ball((0.45, 0.72, 0.72), 0.14, "#E9FFB0", detail=1, tex="glow")
    m.ball((-0.55, 0.68, 0.7), 0.1, "#E9FFB0", detail=1, tex="glow")
    # lever and pin
    m.tube([(0.1, 0, 2.62), (0.62, 0, 2.6), (1.05, 0, 2.0), (1.16, 0, 1.2)], [0.13, 0.15, 0.14, 0.12], GOLD, sides=5, curve=False, tex="metal", c2=EMBER)
    m.torus((-0.78, 0.0, 2.3), 0.3, 0.075, GOLD, rot=(70, 0, 20), sides=9, ring=4, tex="metal", c2=EMBER)


@S.model(tris=700)
def ArmDrone(m):
    """Bumble-round helper drone: one eye, a belly blaster and two ring fans."""
    w, wc, t, tc = "#FFF3DC", "#FFB36B", "#18C7BC", "#1B62C4"
    m.piece("Body", joint=(0, 0, 1.0))
    orb(m, (0, 0, 1.05), 0.86, w, u=12, v=8, squash=(1, 1.05, 0.95), tex="plain", c2=wc)
    turn(m, (0, -0.05, 1.05), [(0.9, 0.22), (0.92, 0.34), (0.68, 0.72), (0.32, 0.92), (0, 0.96)], t, axis="z", sides=12, angle=50, tex="metal", c2=tc)
    turn(m, (0, 0.5, 1.14), [(0.44, 0), (0.54, 0.3), (0.5, 0.42), (0.4, 0.42)], "#4A56C8", rot=(-66, 0, 0), sides=10, tex="metal", c2="#2A2A80")
    eyeball(m, (0, 0.78, 1.24), 0.42, look=(0, 0.85, 0.6), iris="#FF7A24", u=10, v=7, size=0.75)
    turn(m, (0, 0.2, 0.32), [(0.17, 0), (0.17, 0.7), (0.26, 0.8), (0.26, 1.0), (0, 0.86)], "#C9D4FA", sides=7, tex="metal", c2="#7480D8")
    m.box((0, 0.1, 0.3), (0.4, 0.6, 0.6), "#4A56C8", bevel=0, taper=1.2, tex="metal", c2="#2A2A80")
    arc = [(1.2, 52), (1.36, 80), (1.5, 110), (1.62, 140), (1.05, 158), (0.8, 150), (0.8, 100), (0.8, 52)]
    cut(m, (-0.13, 0, 1.0), [(q * math.cos(rad(a)), q * math.sin(rad(a))) for q, a in arc], 0.26, "#FF7A24", rot=RIGHT, tex="stripes", c2="#FFD23C", ts=1.5)
    for s in (-1, 1):
        m.piece("Wing" + ("L" if s < 0 else "R"), joint=(s * 0.8, 0, 1.25))
        x = s * 1.62
        m.box((s * 1.15, 0, 1.2), (1.0, 0.26, 0.16), "#4A56C8", bevel=0, tex="metal", c2="#2A2A80")
        m.torus((x, 0, 1.32), 0.7, 0.13, "#FF7A24", sides=11, ring=4, tex="stripes", c2="#FFD23C", ts=1.2)
        turn(m, (x, 0, 1.2), [(0.2, 0), (0.2, 0.22), (0, 0.32)], t, axis="z", sides=6, tex="metal", c2=tc)
        for k in range(3):
            a = k * 120 + 20
            bl = [(0.1, -0.09), (0.64, -0.2), (0.66, 0.12), (0.1, 0.1)]
            ca, sa = math.cos(rad(a)), math.sin(rad(a))
            cut(m, (x, 0, 1.3), [(px * ca - py * sa, px * sa + py * ca) for px, py in bl], 0.07, "#BDF6FF", tex="glow")


@S.model(tris=700)
def ArmTotem(m):
    """Thunder totem: three carved heads, spread wings, a storm orb held between lightning horns."""
    A, B, C = ("#8A55E8", "#4323A0"), ("#FF7A3A", "#B8265A"), ("#1FC2B4", "#1B5FB0")
    y = "#FFE24A"
    m.piece("Body", joint=(0, 0, 0))
    post(m, [(0, 0, 1.02, 0.98), (0.2, 0, 1.06, 1.02), (1.35, 0, 0.92, 0.88), (1.45, 0, 0.8, 0.76)], A[0], ch=0.24, tex="wood", c2=A[1])
    post(m, [(1.4, 0, 0.86, 0.82), (1.55, 0, 0.98, 0.94), (2.75, 0, 0.9, 0.86), (2.9, 0, 0.78, 0.74)], B[0], ch=0.24, tex="wood", c2=B[1])
    post(m, [(2.85, 0, 0.82, 0.78), (3.0, 0, 0.92, 0.88), (3.85, 0, 0.8, 0.76), (4.0, 0, 0.6, 0.56)], C[0], ch=0.24, tex="wood", c2=C[1])
    for s in (-1, 1):
        for z, w, h, k in ((2.4, 0.42, 0.26, 24), (0.95, 0.36, 0.24, -14)):
            m.box((s * 0.42, 0.88, z), (w, 0.2, h), y, rot=(8, s * k, 0), bevel=0, tex="glow")
        m.box((s * 0.44, 0.92, 2.64), (0.62, 0.3, 0.16), "#8E1F57", rot=(0, s * 24, 0), bevel=0, tex="wood", c2="#4A1040")
        eyeball(m, (s * 0.36, 0.76, 3.55), 0.25, look=(s * 0.1, 0.8, 0.75), iris="#FF7A24", u=8, v=5)
        wing = [(0.5, -0.45), (1.35, -0.75), (1.5, -0.25), (2.05, -0.3), (2.05, 0.25), (2.6, 0.45), (2.4, 1.0), (1.3, 0.75), (0.5, 0.35)]
        cut(m, (0, -0.1, 2.3), [(s * a, b) for a, b in wing][::s], 0.28, C[0], rot=(118, 0, 0), ch=0.06, tex="feather", c2=C[1])
        co, si = math.cos(rad(-s * 34)), math.sin(rad(-s * 34))
        horn = [(x * co - t * si, x * si + t * co + 0.05) for x, t in bolt(1.9, -s)]
        cut(m, (s * 0.92, 0.05, 4.62), horn, 0.3, GOLD, rot=(125, 0, 0), ch=0.06, tex="metal", c2=EMBER)
    m.cone((0, 1.0, 2.02), 0.26, 0.6, GOLD, rot=(-128, 0, 0), sides=4, tex="metal", c2=EMBER)
    m.box((0, 0.98, 0.5), (1.1, 0.16, 0.4), "#2F0F4A", rot=(5, 0, 0), bevel=0, tex="glow")
    for i in range(4):
        m.tooth((-0.36 + i * 0.24, 1.06, 0.56), 0.11, 0.28)
    turn(m, (0, 0, 3.92), [(0.42, 0), (0.62, 0.24), (0.54, 0.26)], GOLD, axis="z", sides=10, tex="metal", c2=EMBER)
    orb(m, (0, 0, 4.42), 0.48, "#7DF3FF", u=10, v=7, tex="goo", c2="#3F7BFF", ts=1.4)


@S.model(tris=600)
def ArmFrostOrb(m):
    """Frozen core inside a snowflake of ice blades."""
    c, c2, z = "#8FEAFF", "#2F62FF", 1.45
    m.piece("Body", joint=(0, 0, z))
    orb(m, (0, 0, z), 0.82, "#6FE3FF", u=12, v=8, tex="goo", c2="#3568F0", ts=1.3)
    for i in range(6):
        a = i * 60 + 30
        ca, sa = math.cos(rad(a)), math.sin(rad(a))
        m.crystal((ca * 0.6, sa * 0.6, z), 0.3, 1.55, c, rot=(0, 90, a), sides=5, c2=c2)
        for k in (-1, 1):
            m.crystal((ca * 1.25, sa * 1.25, z), 0.15, 0.66, "#BDF3FF", rot=(0, 90, a + k * 52), sides=4, c2="#6FB4FF")
    for i in range(3):
        a = i * 120
        m.crystal((0.42 * math.cos(rad(a)), 0.42 * math.sin(rad(a)), z + 0.4), 0.2, 0.75, "#C9F6FF", rot=(0, 42, a), sides=5, c2=c2)
    m.crystal((0, 0, z + 0.55), 0.3, 1.0, c, sides=6, c2=c2)
    m.crystal((0, 0, z - 0.55), 0.3, z - 0.55, c, rot=(180, 0, 0), sides=6, c2=c2)


@S.model(tris=600)
def ArmBlackHole(m):
    """Dark ball eating a spiral of hot light."""
    z = 0.82
    m.piece("Body", joint=(0, 0, z))
    orb(m, (0, 0, z), 0.8, "#2B1160", u=12, v=8, tex="plain", c2="#120630")

    def arms(n, r0, r1, sweep, spin, z0, rise, color, k=5, **kw):
        """Galaxy arms: ridged horns curling out of the disc and tapering to a point."""
        bm = bmesh.new()
        for i in range(n):
            rings = []
            for j in range(k + 1):
                t = j / k
                g = rad(spin + i * 360 / n + sweep * t)
                ro, ri = r0 + (r1 - r0) * t, r0 * 0.7 + (r1 - r0 * 0.7) * t ** 1.25
                pts = [(ro, z0), (ro * 0.4 + ri * 0.6, z0 + rise * (1 - 0.6 * t)), (ri, z0)] if j < k else [(r1, z0)]
                rings.append([bm.verts.new((r * math.cos(g), r * math.sin(g), h)) for r, h in pts])
            skin_rings(bm, rings)
        m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)

    arms(5, 1.3, 2.45, 118, 0, z - 0.14, 0.24, "#8A3DFF", tex="shell", c2="#FF5FD0", ts=1.3)
    arms(5, 1.3, 2.0, 100, 30, z - 0.08, 0.2, "#FF3F86", tex="shell", c2="#FFB03D", ts=1.3)
    turn(m, (0, 0, z), [(0.9, -0.16), (1.36, 0.04), (1.24, 0.2), (0.7, 0.3)], "#FFA82E", axis="z", sides=16, tex="shell", c2="#FFF0A0", ts=1.6)
    m.torus((0, 0, z + 0.26), 0.83, 0.1, "#FFFBE0", sides=16, ring=4, tex="glow")


S.run()
