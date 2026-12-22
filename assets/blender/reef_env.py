"""Tidal Trench world kit: dark teal seabed, pale pearl and seafoam decks with coral rims, sunken temple stone.

The monsters here are saturated red, pink, purple, orange and lime, so every surface a player stands on is
pale and cool, the ground is dark and calm, and the loud coral colours stay on rims, sides and props.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from kit import shade
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

S = kit.Set("reef_env")
PEARL, MINT, FOAM = "#FFF6E6", "#BDF7E2", "#5FD9C4"
CORAL, CORAL2 = "#FF7B45", "#E22C5C"
PINK, PINK2 = "#FF62A6", "#A828B4"
VIOLET, VIOLET2 = "#9366F5", "#4526B0"
MARBLE, MARBLE2 = "#BFEBE2", "#3E93B4"
GOLD, GOLD2 = "#FFCB3D", "#D9661C"
CYAN = "#5CF7F0"
LILAC = "#A981FF"


# ---------------------------------------------------------------------- helpers
def _closed_tree(ob, plain=kit._tree):
    """The kit hides faces that lie inside other shapes and assumes every shape is closed. Decks and skirts here are
    open sheets, which would swallow everything below them, so open shapes never hide anything."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    shut = all(e.is_manifold for e in bm.edges)
    bm.free()
    return plain(ob) if shut else BVHTree.FromPolygons([(0, 0, -999), (1, 0, -999), (0, 1, -999)], [(0, 1, 2)])


kit._tree = _closed_tree


def _culled_render(self, *a, plain=kit.Set._render, **kw):
    """Roblox hides back faces, so the previews must too, or an inside-out sheet goes unnoticed."""
    import bpy

    bpy.context.scene.display.shading.show_backface_culling = True
    return plain(self, *a, **kw)


kit.Set._render = _culled_render


def put(m, bm, loc, rot, color, centre=None, **kw):
    """m._add re-guesses which side of a face is out, which fails on open sheets. This keeps the side the caller
    built, or with centre = a point in local space turns every face away from it."""
    bm.normal_update()
    if centre is not None:
        for f in bm.faces:
            if f.normal.dot(f.calc_center_median() - Vector(centre)) < 0:
                f.normal_flip()
    R = Euler([math.radians(a) for a in rot]).to_matrix()
    want = [R @ f.normal for f in bm.faces]
    m._add(bm, loc, rot, color, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    b = bmesh.new()
    b.from_mesh(me)
    b.normal_update()
    for f, w in zip(b.faces, want):
        if f.normal.dot(w) < 0:
            f.normal_flip()
    b.to_mesh(me)
    b.free()
    return m


def aim(d):
    """Rotation (degrees) that points a shape's Z axis along d."""
    return tuple(math.degrees(a) for a in Vector(d).to_track_quat("Z", "Y").to_euler())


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


def ring(outline, k, z, at=(0, 0)):
    return [(x * k + at[0], y * k + at[1], z) for x, y in outline]


def grown(outline, d):
    """Outline moved outwards by d studs (inwards if negative)."""
    n, out = len(outline), []
    for i in range(n):
        a, b, c = Vector(outline[i - 1]), Vector(outline[i]), Vector(outline[(i + 1) % n])
        t = ((b - a).normalized() + (c - b).normalized()).normalized()
        out.append((b.x + t.y * d, b.y - t.x * d))
    return out


def loft(m, rings, color, per=0, top=False, bottom=False, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Skin a stack of anticlockwise rings, outside from bottom to top and then down the inside. A list of (color, c2) with per = n paints stripes n points wide."""
    cols = color if isinstance(color, list) else [(color, kw.pop("c2", None))]
    kw.setdefault("smooth", False)
    n = len(rings[0])
    for ci, (c, c2) in enumerate(cols):
        bm = bmesh.new()
        rows = [[bm.verts.new(p) for p in r] for r in rings]
        for a, b in zip(rows, rows[1:]):
            for i in range(n):
                if len(cols) == 1 or (i // per) % len(cols) == ci:
                    j = (i + 1) % n
                    bm.faces.new((a[i], a[j], b[j], b[i]))
        if ci == 0 and top:
            bm.faces.new(rows[-1])
        if ci == 0 and bottom:
            bm.faces.new(rows[0][::-1])
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        put(m, bm, loc, rot, c, c2=c2, **kw)
    return m


def face_up(m, want=(0, 0, 1)):
    """Open sheets can come out upside down: flip the last part if it does."""
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    if sum((f.normal * f.area for f in me.polygons), Vector()).dot(Vector(want)) < 0:
        me.flip_normals()


def sheet(m, pts, color, want=(0, 0, 1), **kw):
    """One flat polygon, pts = list of (x, y, z)."""
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(p) for p in pts])
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    face_up(m, want)


def deck(m, outline, z, bands, hub=None, at=(0, 0), **kw):
    """Flat, level standing surface made of inlaid colours that never overlap.
    bands = [(outer k, inner k, [(color, c2), ...], points per colour)], hub = (k, color, c2)."""
    n = len(outline)
    kw.setdefault("tex", "shell")
    for ko, ki, cols, per in bands:
        for ci, (c, c2) in enumerate(cols):
            bm = bmesh.new()
            for i in range(n):
                if (i // per) % len(cols) != ci:
                    continue
                j = (i + 1) % n
                q = [(outline[i], ko), (outline[j], ko), (outline[j], ki), (outline[i], ki)]
                bm.faces.new([bm.verts.new((p[0] * k + at[0], p[1] * k + at[1], z)) for p, k in q])
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
            m._add(bm, (0, 0, 0), (0, 0, 0), c, c2=c2, smooth=False, **kw)
            face_up(m)
    if hub:
        k, c, c2 = hub
        sheet(m, ring(outline, k, z, at), c, c2=c2, **kw)


def bead(m, p, r, color=CYAN, n=(0, 0, 1), h=0.5, sides=6, tex="glow", steps=1, **kw):
    """Glowing dot, barnacle or pebble sitting on a surface: 6 tris (steps=1) or 18 (steps=2)."""
    n = Vector(n).normalized()
    prof = [(r, -r * 0.25), (0, r * h)] if steps == 1 else [(r, -r * 0.25), (r * 0.72, r * h * 0.75), (0, r * h)]
    bm = bmesh.new()
    rows = [[bm.verts.new((q * math.cos(2 * math.pi * i / sides), q * math.sin(2 * math.pi * i / sides), z)) for i in range(sides)] if q else [bm.verts.new((0, 0, z))] for q, z in prof]
    for a, b in zip(rows, rows[1:]):
        for i in range(sides):
            bm.faces.new(list(dict.fromkeys([a[i], a[(i + 1) % sides], b[(i + 1) % len(b)], b[i % len(b)]])))
    m._add(bm, p, aim(n), color, tex=tex, **kw)
    face_up(m, n)


def cup(m, p, r, h, color, c2=None, n=(0, 0, 1), hole="#4A2470", sides=6, top=0.7, tex="bone"):
    """Barnacle or small tube sponge: tapered ring with a dark or glowing mouth. 5 x sides tris."""
    rot = aim(n)
    m.lathe(p, [(r, -h * 0.15), (r * top, h), (r * top * 0.6, h * 0.97)], color, rot=rot, sides=sides, tex=tex, c2=c2, smooth=False)
    # lathe caps its ends: recolour the mouth by laying the hole just over the cap
    q = Matrix.Translation(Vector(p)) @ Vector(n).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
    sheet(m, [tuple(q @ Vector((r * top * 0.62 * math.cos(2 * math.pi * i / sides), r * top * 0.62 * math.sin(2 * math.pi * i / sides), h * 1.0))) for i in range(sides)], hole, want=n, tex="glow")


def orb(m, loc, r, color, u=8, v=6, **kw):
    """Round ball, 2 * u * (v - 1) tris. r = radius or (rx, ry, rz)."""
    r = (r, r, r) if not hasattr(r, "__len__") else r
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1)
    bmesh.ops.scale(bm, vec=r, verts=bm.verts)
    return m._add(bm, loc, (0, 0, 0), color, **kw)


def rope(m, pts, radii, color, sides=6, steps=2, flat=1.0, caps=True, **kw):
    """Like m.tube, but the ring frame is carried along, so bends that pass through vertical do not pinch."""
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
    bm = bmesh.new()
    rings, x = [], None
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        if x is None:
            x = d.cross(Vector((0.013, 0.021, 1)))
        x = (x - d * x.dot(d)).normalized()
        y = d.cross(x)
        if R[i] < 0.02 and rings:
            rings.append([bm.verts.new(p)])
            continue
        rings.append([bm.verts.new(p + (x * math.cos(2 * math.pi * j / sides) + y * math.sin(2 * math.pi * j / sides) * flat) * R[i]) for j in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for j in range(sides):
            q = list(dict.fromkeys([a[j % len(a)], a[(j + 1) % sides % len(a)], b[(j + 1) % sides % len(b)], b[j % len(b)]]))
            if len(q) >= 3:
                bm.faces.new(q)
    if caps:
        for r in (rings[0], rings[-1]):
            if len(r) > 2:
                bm.faces.new(r)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    return P, R


def scallop(m, loc, R, n, colors, bulge=0.8, rot=(0, 0, 0), span=150, sx=1.0, back=0.6, edge=0.1, wave=0.3, **kw):
    """Fan shell standing on its hinge, facing +Y, n ribs, one colour per rib in turn. 6n tris a side; back = bulge of the
    rear side as a share of the front one, 0 leaves the rear open."""
    kw.setdefault("tex", "skin")
    N = 2 * n
    for ci, (c, c2) in enumerate(colors):
        bm = bmesh.new()
        for side, b in ((1, bulge), (-1, bulge * back)):
            if b == 0:
                continue
            hub = bm.verts.new((0, side * edge * 0.6, 0))
            mid, out = [], []
            for i in range(N + 1):
                a, peak = math.radians(-span / 2 + span * i / N), i % 2
                u, v = math.sin(a) * sx, math.cos(a)
                q = 1.0 if peak else 0.9
                taper = 0.15 if i in (0, N) else 1  # both halves share the rim and meet at the sides: no slits
                out.append(bm.verts.new((u * R * q, 0, v * R * q)))
                mid.append(bm.verts.new((u * R * 0.6, side * b * taper * (1 if peak else 1 - wave), v * R * 0.6)))
            for i in range(N):
                if (i // 2) % len(colors) != ci:
                    continue
                for q in ((hub, mid[i], mid[i + 1]), (mid[i], out[i], out[i + 1], mid[i + 1])):
                    bm.faces.new(q[::side])
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        put(m, bm, loc, rot, c, c2=c2, smooth=False, **kw)


def wheel(m, loc, R, n, colors, bulge, side):
    """Round scallop shell facing along X (side = -1 left, +1 right), with a gold hub. 10n + hub tris."""
    N = 2 * n
    at = lambda i, q, x: (x * side, math.cos(2 * math.pi * i / N) * q, math.sin(2 * math.pi * i / N) * q)
    for ci, (c, c2) in enumerate(colors):
        bm = bmesh.new()
        for i in range(N):
            if (i // 2) % len(colors) != ci:
                continue
            a, b = (1.0 if i % 2 else 0.88), (0.88 if i % 2 else 1.0)
            hub = bm.verts.new((bulge * side, 0, 0))
            m0, m1 = bm.verts.new(at(i, R * 0.6, bulge * (0.95 if i % 2 else 0.7))), bm.verts.new(at(i + 1, R * 0.6, bulge * (0.7 if i % 2 else 0.95)))
            o0, o1 = bm.verts.new(at(i, R * a, 0.1)), bm.verts.new(at(i + 1, R * b, 0.1))
            k0, k1 = bm.verts.new(at(i, R * a * 0.96, -0.35)), bm.verts.new(at(i + 1, R * b * 0.96, -0.35))
            bm.faces.new((hub, m0, m1))
            bm.faces.new((m0, o0, o1, m1))
            bm.faces.new((o0, k0, k1, o1))
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        put(m, bm, loc, (0, 0, 0), c, centre=(0, 0, 0), c2=c2, smooth=False, tex="skin")
    sheet(m, [tuple(Vector(loc) + Vector(at(i, R * (1.0 if i % 2 else 0.88) * 0.96, -0.35))) for i in range(N)], colors[1][0], want=(-side, 0, 0), c2=colors[1][1], tex="skin")
    bead(m, (loc[0] + side * bulge * 0.9, loc[1], loc[2]), R * 0.26, GOLD, n=(side, 0, 0), h=0.7, tex="metal", c2=GOLD2)


def star(m, p, r, h, color, spin=0, n=5, inner=0.42, up=(0, 0, 1), droop=0.0, back=False, **kw):
    """Low starfish: 2n tris. up = the way it faces, droop = how far the arm tips sink,
    back = close the underside (2n more tris) where the arms stand clear of what they sit on."""
    bm = bmesh.new()
    top = bm.verts.new((0, 0, h))
    vs = [bm.verts.new((math.cos(a) * q, math.sin(a) * q, -droop if q == r else 0)) for a, q in ((math.radians(spin) + math.pi * i / n, r if i % 2 == 0 else r * inner) for i in range(2 * n))]
    for i in range(2 * n):
        bm.faces.new((top, vs[i], vs[(i + 1) % (2 * n)]))
    if back:
        low = bm.verts.new((0, 0, -0.1))
        for i in range(2 * n):
            bm.faces.new((low, vs[(i + 1) % (2 * n)], vs[i]))
    m._add(bm, p, aim(up) if up != (0, 0, 1) else (0, 0, 0), color, smooth=False, **kw)
    if not back:
        face_up(m, up)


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
        out = [p for k, p in enumerate(poly) if (p - poly[k - 1]).length > 0.18]
        cells.append(out)
    return cells


def Euler_deg(x, y, z):
    return (Matrix.Rotation(math.radians(z), 4, "Z") @ Matrix.Rotation(math.radians(y), 4, "Y") @ Matrix.Rotation(math.radians(x), 4, "X"))


# ---------------------------------------------------------------------- ground
@S.model(tris=300, res=1024)
def ReefTile(m):
    """Sand ripples cross every edge at -12, -4, 4 and 12, mirrored about the middle, so any edge meets any other edge."""
    sand, deep = "#1C6A82", "#134F6E"
    m.piece("Body")
    h = 16
    sheet(m, [(-h, -h, 2), (h, -h, 2), (h, h, 2), (-h, h, 2)], sand, tex="bone", c2=deep, ts=2.2, smooth=True)
    for a, b in (((-h, -h), (h, -h)), ((h, -h), (h, h)), ((h, h), (-h, h)), ((-h, h), (-h, -h))):
        sheet(m, [(*a, 0), (*b, 0), (*b, 2), (*a, 2)], deep, want=(a[0] + b[0], a[1] + b[1], 0), tex="stone", c2="#0B3350", ts=3, smooth=True)

    def ripple(p0, p1, p2, p3, segs, lit, w0=3.0, w1=3.9, hgt=0.2):
        """lit = +1 if the bright slope is on the left of the path, -1 on the right."""
        P = [Vector(p) for p in (p0, p1, p2, p3)]
        rows = []
        for i in range(segs + 1):
            t = i / segs
            c = P[0] * (1 - t) ** 3 + P[1] * 3 * t * (1 - t) ** 2 + P[2] * 3 * t * t * (1 - t) + P[3] * t**3
            d = ((P[1] - P[0]) * (1 - t) ** 2 + (P[2] - P[1]) * 2 * t * (1 - t) + (P[3] - P[2]) * t * t).normalized()
            left = Vector((-d.y, d.x)) * lit
            w = w0 + (w1 - w0) * math.sin(math.pi * t)
            rows.append(((c + left * w * 0.62).to_3d() + Vector((0, 0, 1.985)), (c - left * w * 0.12).to_3d() + Vector((0, 0, 2 + hgt)), (c - left * w * 0.38).to_3d() + Vector((0, 0, 1.985))))
        for a, b, col, c2 in ((0, 1, "#2B8BA0", "#1C6F8C"), (1, 2, "#104763", "#0D3B58")):
            bm = bmesh.new()
            va, vb = [bm.verts.new(r[a]) for r in rows], [bm.verts.new(r[b]) for r in rows]
            for i in range(segs):
                bm.faces.new((va[i], va[i + 1], vb[i + 1], vb[i]))
            m._add(bm, (0, 0, 0), (0, 0, 0), col, tex="bone", c2=c2, ts=2.2, smooth=True)
            face_up(m)

    for s in (1, -1):  # two nests of ripples around opposite corners
        for x, k, segs, lit in ((-12, 2.3, 4, 1), (-4, 6, 7, 1), (4, 6.5, 10, -1)):
            ripple((s * x, -s * h), (s * x, s * (-h + k)), (s * (-h + k), s * x), (-s * h, s * x), segs, lit)
        ripple((s * 12, -s * h), (s * 12, s * (-h + 2.3)), (s * (h - 2.3), -s * 12), (s * h, -s * 12), 4, -1)
    star(m, (5.6, -6.2, 1.99), 1.5, 0.26, "#5D6FB8", spin=20, tex="spots", c2="#3F4C98", ts=5)
    star(m, (-7.4, 8.6, 1.99), 1.15, 0.24, "#3E8FB0", spin=50, tex="spots", c2="#2A6B96", ts=5)
    for x, y, r in ((-0.6, 0.9, 0.42), (0.7, -0.4, 0.3), (9.6, -11.4, 0.34), (-11.2, 11.6, 0.4), (-9.0, -8.6, 0.28), (8.8, 9.0, 0.32)):
        bead(m, (x, y, 2.0), r, "#3CC4C8", h=0.55)


# ---------------------------------------------------------------------- platforms
@S.model(tris=500)
def ReefCap(m):
    """Table coral shelf: pale ringed top, coral rim, pink frill below."""
    m.piece("Body")
    o = lobes(12, 6.15, 0.11, square=3.4)
    loft(m, [ring(o, 0.6, 1.45), ring(o, 0.98, 2.05), ring(o, 1.0, 2.5), ring(o, 0.915, 3.0)], CORAL, tex="skin", c2=CORAL2)
    deck(m, o, 3.0, [(0.915, 0.56, [(PEARL, "#F9C9B8"), (MINT, FOAM)], 3)], hub=(0.56, PEARL, "#A8EBD8"))
    f = lobes(12, 5.2, 0.16, k=2, square=3.0, phase=0)
    loft(m, [ring(f, 0.7, 0.55), ring(f, 1.0, 1.15), ring(f, 0.74, 1.95)], PINK, tex="skin", c2=PINK2)
    c = lobes(12, 4.4, 0.0, k=1)
    loft(m, [ring(c, 1, 0), ring(c, 1, 1.0)], MARBLE, tex="stone", c2=MARBLE2)
    for i in range(0, 12, 2):
        a = 2 * math.pi * (i + 1.0) / 12
        r = 6.15 / (abs(math.cos(a)) ** 3.4 + abs(math.sin(a)) ** 3.4) ** (1 / 3.4) * 0.965
        bead(m, (math.cos(a) * r, math.sin(a) * r, 2.76), 0.32, n=(math.cos(a), math.sin(a), 1.2), h=0.6)


@S.model(tris=250)
def ReefColumn(m):
    """Fluted temple drum with the same marble band at both ends."""
    m.piece("Body")
    fl = lobes(12, 4.3, 0.12, k=2)
    loft(m, [ring(fl, 1, 0.6), ring(fl, 1, 7.4)], MARBLE, tex="stone", c2=MARBLE2)
    b = lobes(12, 4.5, 0.0, k=1)
    loft(m, [ring(b, 1, 0), ring(b, 1, 0.68), ring(b, 0.8, 1.0)], "#8FD6D2", tex="stone", c2="#2F7FA6")
    loft(m, [ring(b, 0.8, 7.0), ring(b, 1, 7.32), ring(b, 1, 8)], "#8FD6D2", top=True, tex="stone", c2="#2F7FA6")
    for a, z, R, spin, c, c2 in ((90, 5.0, 1.75, 90, CORAL, CORAL2), (30, 2.6, 1.35, 20, PINK, PINK2), (210, 3.4, 1.6, 60, CORAL, CORAL2), (330, 4.8, 1.4, 40, PINK, PINK2)):
        q = math.radians(a)
        d = (math.cos(q), math.sin(q), 0.0)
        star(m, (d[0] * 4.28, d[1] * 4.28, z), R, 0.42, c, spin=spin, up=d, droop=0.3, back=a != 330, tex="spots", c2=c2, ts=2.2)
    for a, z, r in ((62, 5.9, 0.36), (118, 2.5, 0.36), (240, 5.6, 0.36), (150, 4.6, 0.36)):
        q = math.radians(a)
        bead(m, (math.cos(q) * 4.12, math.sin(q) * 4.12, z), r, n=(math.cos(q), math.sin(q), 0.1), h=0.7)


@S.model(tris=800)
def ReefTower(m):
    """Giant shell throne: flat pearl floor in a ribbed bowl, a scallop fan behind it and pearls on the front corners."""
    m.piece("Body")
    c = lobes(12, 4.5, 0.0, k=1)
    loft(m, [ring(c, 1, 0), ring(c, 1, 0.8), ring(c, 0.9, 1.9)], MARBLE, tex="stone", c2=MARBLE2)
    o = lobes(12, 7.05, 0.1, square=3.8)
    loft(m, [ring(o, 0.52, 1.5), ring(o, 0.82, 2.9), ring(o, 0.98, 4.5), ring(o, 1.0, 5.3)], [(PINK, PINK2), ("#FFE3E8", "#F58FC0")], per=3, tex="skin")
    loft(m, [ring(o, 1.0, 5.3), ring(o, 1.02, 5.7), ring(o, 0.93, 6.0)], CORAL, tex="skin", c2=CORAL2)
    deck(m, o, 6.0, [(0.93, 0.5, [(MINT, FOAM), (PEARL, "#F9C9B8")], 3)], hub=(0.5, PEARL, "#A8EBD8"))
    scallop(m, (0, -5.9, 5.5), 3.52, 7, [(VIOLET, VIOLET2), ("#F3D9FF", "#B27BF0")], bulge=0.75, sx=1.35, rot=(10, 0, 0), tex="shell", ts=2)
    m.box((0, -5.9, 5.95), (2.6, 0.9, 0.6), GOLD, bevel=0.15, tex="metal", c2=GOLD2)
    for s in (-1, 1):
        orb(m, (s * 5.5, 5.5, 6.55), 0.98, "#EDB4F2", u=7, v=5, tex="goo", c2="#8C78FF", ts=1.4)
        for x, y in ((6.65, -3.2), (6.75, 0), (6.65, 3.2)):  # on the lobe peaks, lying flat on the slope of the rim
            bead(m, (s * x, y, 5.86), 0.3, n=(s * 0.45, 0, 1), h=0.6)


@S.model(tris=500)
def ReefWall(m):
    """Sunken temple wall with a battlement of scallop shells. The section is the same along X, so copies join up."""
    m.piece("Body")
    prof = [(2.45, 0), (2.45, 1.0), (2.05, 1.3), (2.0, 4.1), (2.4, 4.4), (2.4, 5.1), (2.1, 5.35)]

    def band(rows, color, **kw):
        for sgn in (1, -1):
            bm = bmesh.new()
            vs = [[bm.verts.new((x, sgn * y, z)) for x in (-8, 8)] for y, z in rows]
            for a, b in zip(vs, vs[1:]):
                bm.faces.new((a[0], a[1], b[1], b[0]))
            m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **kw)
            face_up(m, (0, sgn, 0.2))

    band(prof[:3], "#7CC7CC", tex="stone", c2="#2C719C")
    band(prof[2:4], MARBLE, tex="brick", c2="#3A86AC", ts=1.5)
    band(prof[3:], "#8FD6D2", tex="stone", c2="#2F7FA6")
    for x in (-8, 8):
        sheet(m, [(x, y, z) for y, z in prof] + [(x, -y, z) for y, z in prof[::-1]], "#5FA9BE", want=(x, 0, 0), tex="stone", c2="#2C719C")
    sheet(m, [(-8, -2.1, 5.35), (8, -2.1, 5.35), (8, 2.1, 5.35), (-8, 2.1, 5.35)], "#A9E3DA", tex="stone", c2="#3E93B4")
    for x, cols in ((-5.33, [(PEARL, "#E8B7E6"), (VIOLET, VIOLET2)]), (0, [(PEARL, "#FFB59A"), (PINK, PINK2)]), (5.33, [(PEARL, "#E8B7E6"), (VIOLET, VIOLET2)])):
        scallop(m, (x, 0, 4.95), 4.05, 5, cols, bulge=1.05, sx=0.7, back=1.0, span=160, tex="shell", ts=2)
    # starfish and hanging weed on the side that faces the arena
    star(m, (-4.0, 2.08, 2.7), 1.15, 0.35, PINK, spin=100, up=(0, 1, 0.12), droop=0.12, tex="spots", c2=PINK2, ts=2.5)
    star(m, (5.4, 2.08, 2.5), 0.95, 0.3, CORAL, spin=60, up=(0, 1, 0.12), droop=0.1, tex="spots", c2=CORAL2, ts=2.5)
    for x, w, L in ((-6.6, 0.8, 2.6), (-1.0, 0.9, 3.0), (1.0, 0.7, 2.0), (3.4, 0.85, 2.7)):
        m.plate((x, 2.44, 5.15), [(-w / 2, 0), (-w * 0.35, -L * 0.45), (-w * 0.55, -L * 0.72), (0.1, -L), (w * 0.4, -L * 0.6), (w * 0.5, 0)], 0.14, "#2FBF94", rot=(-3, 0, 0), tex="leaf", c2="#136E80", ts=1.5)
    for s in (-1, 1):
        for x, h, q in ((s * 2.67, 1.3, 0.55), (s * 2.67 + 0.85 * s, 0.8, 0.42)):
            cup(m, (x, 1.35, 5.3), q, h, CORAL, CORAL2, n=(0.1 * s, 0.25, 1), hole=CYAN, sides=5, top=1.15, tex="skin")
    for x, z in ((-2.4, 3.4), (2.2, 3.3), (7.2, 3.5)):
        bead(m, (x, 2.03, z), 0.3, n=(0, 1, 0.15), h=0.6)


@S.model(tris=500)
def ReefBouncer(m):
    """Barrel sponge with a fat springy cushion on top."""
    m.piece("Body")
    o = lobes(9, 3.95, 0.13)
    loft(m, [ring(o, 0.8, 0), ring(o, 1.0, 0.7), ring(o, 0.98, 1.5), ring(o, 0.82, 1.85), ring(o, 0.73, 0.6)], [(CORAL, CORAL2)], per=3, tex="goo", ts=1.4)
    sheet(m, ring(o, 0.73, 0.6), "#8E1F4A", tex="goo", c2="#5B1240")  # floor of the bowl, seen whenever the pad jumps
    for i in range(9):
        a = 2 * math.pi * (i + 1) / 9
        bead(m, (math.cos(a) * 3.86, math.sin(a) * 3.86, 1.1), 0.3, n=(math.cos(a), math.sin(a), 0.5), h=0.6)
    m.piece("Extra", joint=(0, 0, 0.9))
    c = lobes(16, 3.0, 0.0, k=1)
    loft(m, [ring(c, 0.8, 0.9), ring(c, 1.05, 2.0), ring(c, 0.96, 2.6), ring(c, 0.82, 2.85)], "#7BEBD2", bottom=True, tex="spots", c2="#2FB5B8", ts=1.6)
    deck(m, c, 2.85, [(0.82, 0.58, [(PEARL, "#F9C9B8")], 1), (0.58, 0.3, [(PINK, PINK2)], 1)], hub=(0.3, CYAN, FOAM), tex="skin")


@S.model(tris=400)
def ReefMover(m):
    """Driftwood raft on two striped rollers, coral arrows painted both ways."""
    m.piece("Body")
    ends = (3.95, 3.7, 3.9, 3.75, 4.0, 3.72, 3.92)
    for i, e in enumerate(ends):
        x, w, f = -4.92 + i * 1.64, 0.79, 3.95 - (ends[-1 - i] - 3.7)
        q = [(x - w, -f), (x + w, -f), (x + w, e), (x - w, e)]
        c, c2 = (("#F4E0BA", "#D9AE7C"), ("#E6CB9A", "#C48F68"))[i % 2]
        loft(m, [ring(q, 1, 1.35), ring(q, 1, 1.85), ring(grown(q, -0.13), 1, 2.0)], c, top=True, tex="wood", c2=c2, ts=0.8)
    for s in (-1, 1):
        r = lobes(8, 0.95, 0.0, k=1)
        y = s * 2.55
        loft(m, [[(x, y + a, 0.878 + b) for a, b in r] for x in (-5.0, 5.0)], PINK, tex="skin", c2=PINK2)
        for e in (-1, 1):
            loft(m, [[(e * x, y + e * a * k, 0.878 + b * k) for a, b in r] for x, k in ((5.0, 1), (5.75, 1), (6.2, 0.55))], PEARL, top=True, tex="skin", c2="#F9C9B8")
        m.box((0, y, 2.02), (11.6, 0.36, 0.14), "#2FB38E", bevel=0, tex="cloth", c2="#14707C")
    for s in (-1, 1):
        for x in (1.0, 2.7):
            sheet(m, [(s * x, 1.5, 2.012), (s * (x + 1.0), 1.5, 2.012), (s * (x + 2.2), 0, 2.012), (s * (x + 1.0), -1.5, 2.012), (s * x, -1.5, 2.012), (s * (x + 1.2), 0, 2.012)], CORAL, tex="skin", c2=CORAL2)
    star(m, (0, 0, 2.005), 0.72, 0.1, CYAN, n=8, inner=0.55, tex="glow")


@S.model(tris=350)
def ReefCrumble(m):
    """Bleached dead coral, split into loose pieces over a dark hollow."""
    m.piece("Body")
    o = lobes(12, 4.0, 0.0, k=1, square=3.6)
    seeds = [(0.3, 0.2), (2.6, 1.9), (0.2, 3.0), (-2.5, 2.2), (-3.0, -0.6), (-1.6, -2.7), (1.4, -2.6), (3.1, -0.7)]
    for i, cell in enumerate(shards(o, seeds, 0.34)):
        c, c2 = (("#F6EEDF", "#A78FC0"), ("#E6DDE6", "#9079B4"), ("#FFF3E4", "#C79AB4"))[i % 3]
        z = 2.0 - (0.0, 0.05, 0.0, 0.07, 0.03, 0.0, 0.06, 0.0)[i]
        loft(m, [ring(cell, 1, 0.75 + 0.12 * (i % 3)), ring(cell, 1, z - 0.2), ring(grown(cell, -0.16), 1, z)], c, top=True, tex="stone", c2=c2, ts=1.3)
    k = lobes(9, 3.3, 0.0, k=1)
    loft(m, [ring(k, 0.7, 0), ring(k, 1.05, 1.3)], "#5B2F86", top=True, tex="stone", c2="#2A1450")
    for x, y, h, q in ((2.9, 2.9, 0.9, 0.55), (-2.9, 2.6, 1.0, 0.6), (-2.8, -2.7, 0.9, 0.55), (2.7, -2.8, 1.0, 0.6)):
        m.cyl((x, y, h / 2), q * 0.8, h, "#D9CBE0", sides=6, top=q, bevel=0, tex="bone", c2="#8F78B0", smooth=False)


@S.model(tris=800)
def ReefCannon(m):
    """Verdigris treasure cannon on a gold-heaped carriage with shell wheels. Aims forward and up."""
    m.piece("Body")
    m.box((0, -0.5, 1.35), (4.9, 6.4, 1.1), "#A8653C", bevel=0.12, tex="wood", c2="#5F2B3A")
    for s in (-1, 1):
        cheek = [(-3.7, 0.0), (-2.5, 0.0), (-1.9, 1.0), (2.9, 1.0), (3.1, 2.3), (1.3, 4.0), (-1.1, 4.0), (-1.9, 2.9), (-3.7, 2.3)]
        m.plate((s * 2.65, 0, 0), cheek, 0.65, "#C27B45", rot=(0, 0, 90), tex="wood", c2="#6E3340")
        m.cyl((s * 2.45, 0.1, 3.4), 0.62, 1.5, GOLD, rot=(0, 90, 0), sides=7, bevel=0, tex="metal", c2=GOLD2, smooth=False)
        for y, R in ((1.5, 1.9),):
            wheel(m, (s * 3.0, y, R), R, 8, [(PEARL, "#FFB59A"), (PINK, PINK2)], 0.75, s)
    heap = lobes(8, 1.0, 0.0, k=1)
    loft(m, [[(x * 1.9 * k, 2.55 + y * 0.95 * k, z) for x, y in heap] for k, z in ((1.0, 1.7), (0.8, 2.15), (0.35, 2.4))], GOLD, top=True, tex="scales", c2=GOLD2, ts=2.4)
    m.crystal((0.75, 2.75, 2.2), 0.34, 0.9, "#4FE8FF", c2="#2470E0", rot=(-15, 25, 0), sides=5)
    m.crystal((-0.7, 2.6, 2.2), 0.3, 0.8, "#FF5FA0", c2="#A01C8C", rot=(-10, -25, 0), sides=5)
    m.piece("Head", joint=(0, 0.1, 3.4))
    at, rot = (0, 0.1, 3.4), (-42, 0, 0)
    g, g2 = "#4FE3C8", "#2380B8"
    c = lobes(12, 1.0, 0.0, k=1, phase=0)
    m.lathe(at, [(0, -2.75), (0.6, -2.5), (0.5, -2.1)], GOLD, rot=rot, sides=6, tex="metal", c2=GOLD2, smooth=False)
    loft(m, [ring(c, q, z) for q, z in ((0.9, -2.15), (1.95, -1.6), (2.05, 1.5), (1.9, 2.65))], g, bottom=True, loc=at, rot=rot, tex="metal", c2=g2)
    for z, R in ((-1.0, 2.24), (1.5, 2.12)):
        loft(m, [ring(c, q, z + d) for q, d in ((1.92, -0.36), (R, 0.0), (1.92, 0.36))], GOLD, loc=at, rot=rot, tex="metal", c2=GOLD2)
    f = lobes(7, 2.75, 0.1, k=3)
    loft(m, [ring(f, 0.66, 2.3), ring(f, 1.0, 3.25), ring(f, 0.86, 3.6), ring(f, 0.62, 2.35)], CORAL, loc=at, rot=rot, tex="skin", c2=CORAL2)
    loft(m, [ring(c, 1.85, 2.55), ring(c, 1.75, 0.9)], VIOLET, loc=at, rot=rot, tex="metal", c2=VIOLET2)
    loft(m, [ring(c, 1.76, 0.95)], CYAN, top=True, loc=at, rot=rot, tex="glow")


# ---------------------------------------------------------------------- props
def tilt(m, first, M):
    """Transform every part of the current piece added since index first."""
    for q in m.pieces[m.current]["parts"][first:]:
        q["ob"].data.transform(M)


def mound(m, r, h, color="#3795A6", c2="#1C6F8C", n=9, at=(0, 0), sy=1.0, seed=1, **kw):
    """Heap of sand or rock to stand things in."""
    o = [(math.cos(2 * math.pi * i / n) * (1 + 0.06 * math.sin(i * 2.7 + seed)), math.sin(2 * math.pi * i / n) * sy * (1 + 0.06 * math.sin(i * 2.7 + seed))) for i in range(n)]
    kw.setdefault("tex", "bone")
    kw.setdefault("ts", 1.2)
    loft(m, [ring(o, r, 0, at), ring(o, r * 0.82, h * 0.6, at), ring(o, r * 0.4, h, at)], color, top=True, c2=c2, **kw)


@S.model(tris=500)
def ReefPropCoralTree(m):
    """Tall staghorn coral: thick pink arms with pale cream growing tips."""
    m.piece("Body")
    body = "#FF6BA0"
    kw = dict(tex="goo", c2="#A92CCB", soft="b", caps=True, ts=1.3)
    rope(m, [(0, 0, -0.2), (0.25, 0, 2.2), (0, 0.2, 4.6)], [1.35, 0.95, 0.9], body, **kw)
    arms = [
        ((0, 0.2, 4.0), (-1.2, 0.5, 6.4), (-1.5, 0.3, 9.6), 0.55, (-2.9, 0.9, 8.3)),
        ((0, 0.2, 4.0), (1.2, 0.0, 6.6), (1.4, 0.2, 11.2), 0.6, (2.9, -0.5, 9.3)),
        ((0.1, 0.0, 2.3), (2.7, 0.9, 3.8), (3.9, 1.2, 6.4), 0.55, (2.6, 2.1, 6.0)),
        ((0.1, 0.0, 2.7), (-2.7, -0.8, 4.3), (-4.0, -1.0, 7.0), 0.55, (-2.7, -2.2, 6.6)),
        ((0, 0.2, 3.4), (-0.6, 2.3, 4.9), (-0.9, 3.4, 7.4), 0.52, None),
        ((0, 0.0, 3.8), (0.7, -2.1, 5.4), (1.0, -3.1, 8.0), 0.52, None),
    ]

    def tip(p, d, q):
        m.ball(Vector(p) + d * 0.1, (q * 1.25, q * 1.25, q * 1.5), "#FFF1CC", rot=aim(d), tex="skin", c2="#FFB06A", soft="b")

    for a, b, c, q, fork in arms:
        a, b, c = Vector(a), Vector(b), Vector(c)
        rope(m, [a, b, c], [q * 1.35, q * 1.15, q], body, **kw)
        tip(c, (c - b).normalized(), q)
        if fork:
            root = b.lerp(c, 0.18)
            rope(m, [root, Vector(fork)], [q, q * 0.88], body, **kw)
            tip(fork, (Vector(fork) - root).normalized(), q * 0.88)
    mound(m, 2.7, 1.0, "#5E84C4", "#37479C", n=8, tex="stone")
    for x, y, z, n in ((0.85, 0.55, 1.6, (1, 0.6, 0.3)), (-0.2, 0.88, 2.4, (-0.3, 1, 0.2)), (-0.6, -0.55, 1.9, (-1, -0.8, 0.2))):
        bead(m, (x, y, z), 0.32, n=n, h=0.7)


@S.model(tris=500)
def ReefPropTubes(m):
    """Cluster of tube sponges with glowing throats."""
    m.piece("Body")
    mound(m, 2.5, 0.8, "#5E84C4", "#37479C", tex="stone", seed=3)
    tubes = [((0.1, -0.3), 6.2, 1.05, (0.05, -0.08), LILAC, VIOLET2), ((-1.35, 0.4), 4.5, 0.85, (-0.25, 0.1), PINK, PINK2), ((1.3, 0.5), 5.1, 0.88, (0.28, 0.12), LILAC, VIOLET2),
             ((0.1, 1.45), 3.2, 0.78, (0.0, 0.35), PINK, PINK2), ((-0.9, -1.4), 3.7, 0.75, (-0.2, -0.3), PINK, PINK2)]
    for (x, y), h, q, (dx, dy), c, c2 in tubes:
        rot, o = aim((dx, dy, 1)), lobes(8, 1.0, 0.0, k=1)
        loc = (x, y, 0.2)
        loft(m, [ring(o, q * 0.62, 0), ring(o, q * 0.78, h * 0.55), ring(o, q * 1.08, h * 0.95)], c, loc=loc, rot=rot, tex="spots", c2=c2, ts=1.6)
        loft(m, [ring(o, q * 1.08, h * 0.95), ring(o, q * 0.98, h * 1.03), ring(o, q * 0.7, h * 0.99), ring(o, q * 0.54, h * 0.84)], "#FFC9E6" if c == LILAC else "#FFE3D0", loc=loc, rot=rot, tex="skin", c2=PINK if c == LILAC else CORAL)
        loft(m, [ring(o, q * 0.56, h * 0.87)], CYAN, top=True, loc=loc, rot=rot, tex="glow")


@S.model(tris=500)
def ReefPropAnchor(m):
    """Old ship's anchor standing in the sand, leaning back so its whole outline faces the camera. Rusty, with barnacles."""
    m.piece("Body")
    st, ru = "#86A6F0", "#CF4A10"
    first = len(m.pieces["Body"]["parts"])
    m.box((0, 0, 4.4), (0.95, 0.8, 6.8), st, bevel=0.16, taper=0.8, tex="bone", c2=ru, ts=0.8)
    m.torus((0, 0, 8.45), 0.85, 0.25, st, rot=(90, 0, 0), sides=10, ring=4, tex="bone", c2=ru, ts=0.8, smooth=False)
    for s in (-1, 1):  # two halves: a face whose middle lies inside the shank would be dropped as hidden
        m.box((s * 1.35, 0, 7.0), (2.3, 0.62, 0.7), "#C98A52", bevel=0, tex="wood", c2="#74394A")
        m.box((s * 2.35, 0, 7.0), (0.5, 0.85, 0.95), GOLD, bevel=0.1, tex="metal", c2=GOLD2)
    rope(m, [(-3.0, 0, 3.1), (-2.45, 0, 1.75), (0, 0, 0.75), (2.45, 0, 1.75), (3.0, 0, 3.1)], [0.32, 0.5, 0.72, 0.5, 0.32], st, sides=6, steps=2, smooth=False, tex="bone", c2=ru, ts=0.8)
    for s in (-1, 1):  # arrowhead: tip, outer edge, outer barb, notch, inner barb
        m.plate((0, 0, 0), [(s * 3.5, 4.75), (s * 3.85, 3.3), (s * 3.75, 2.25), (s * 2.85, 2.6), (s * 1.75, 3.0)], 0.95, st, tex="bone", c2=ru, ts=0.8)
    tilt(m, first, Matrix.Translation((-0.7, 0.5, 0.1)) @ Euler_deg(22, 12, 10))
    mound(m, 3.35, 1.25, at=(-0.5, 0.35), sy=0.92)
    for x, y, z, q, h in ((0.8, 1.95, 0.82, 0.55, 0.95), (1.55, 1.6, 0.74, 0.4, 0.65)):
        cup(m, (x, y, z), q, h, PEARL, "#E8A6C9", n=(0.2, 0.35, 1), sides=5)
    star(m, (-0.95, 1.9, 1.15), 1.2, 0.36, CORAL, spin=30, up=(-0.05, 0.4, 1), droop=0.12, tex="spots", c2=CORAL2, ts=2)


@S.model(tris=500)
def ReefPropNautilus(m):
    """Giant striped nautilus shell, tipped back so its spiral faces the camera."""
    m.piece("Body")
    first = len(m.pieces["Body"]["parts"])
    per, turns, end = 11, 1.95, 2.75
    n = round(per * turns)

    def section(i, k=1.0, push=0.0, sides=6):
        a = 2 * math.pi * (i - n) / per  # 0 at the mouth, going back towards the centre
        q = end * 2.25 ** (a / (2 * math.pi))
        out, up, on = Vector((math.cos(a), math.sin(a), 0)), Vector((0, 0, 1)), Vector((-math.sin(a), math.cos(a), 0))
        c = out * q + on * push + up * 0.45 * (1 - q / end)
        return [tuple(c + (up * math.cos(t) + out * math.sin(t)) * q * 0.42 * k) for t in (2 * math.pi * (j + 0.5) / sides for j in range(sides))]

    tones = [("#FFEFD2", "#FFC58E"), ("#FFEFD2", "#FFC58E"), (CORAL, CORAL2)]
    for i in range(n):
        c, c2 = tones[i % 3]
        loft(m, [section(i), section(i + 1)], c, tex="bone", c2=c2)
    loft(m, [section(n), section(n, 1.24, 0.35), section(n, 0.86, 0.42), section(n, 0.72, -0.1)], "#FFD3E6", tex="skin", c2=PINK)
    loft(m, [section(n, 0.73, -0.08)], "#6A2C9E", top=True, tex="glow")
    q = Vector((0, 0, 0.45))
    bead(m, q, 0.85, CORAL, h=0.6, steps=2, sides=6, tex="bone", c2=CORAL2)
    tilt(m, first, Matrix.Translation((0, -0.2, 1.85)) @ Euler_deg(-34, 0, 0) @ Matrix.Rotation(math.radians(20), 4, "Z"))
    mound(m, 3.7, 0.95, sy=0.8, at=(0, 0.1))
    for x, y, q, h, c, c2 in ((-2.6, 1.6, 0.55, 1.2, PINK, PINK2), (-1.95, 2.1, 0.42, 0.75, PINK, PINK2)):
        cup(m, (x, y, 0.4), q, h, c, c2, n=(-0.2, 0.25, 1), hole=CYAN, sides=5, top=1.15, tex="skin")


@S.model(tris=500)
def ReefPropAmphora(m):
    """Sunken pottery: one jar standing, one tipped over and spilling pearls."""
    m.piece("Body")
    clay, clay2 = "#FFC78F", "#C8583C"

    def jar(M, k, sides=9, tipped=False):
        first = len(m.pieces["Body"]["parts"])
        o = lobes(sides, 1.0, 0.0, k=1)
        at = lambda *q: [ring(o, a * k, z * k) for a, z in q]
        loft(m, at((0.45, 0.0), (0.95, 0.75), (1.22, 1.5)), clay, bottom=tipped, tex="bone", c2=clay2)
        loft(m, at((1.22, 1.5), (1.2, 2.05)), LILAC, tex="scales", c2=VIOLET2, ts=0.8)
        loft(m, at((1.2, 2.05), (0.62, 2.85), (0.55, 3.15), (0.85, 3.45), (0.6, 3.5)), clay, tex="bone", c2=clay2)
        loft(m, at((0.6, 3.5), (0.36, 2.9)), "#5B2F86", top=True, tex="plain")
        for s in () if tipped else (-1, 1):
            rope(m, [(s * 0.52 * k, 0, 3.05 * k), (s * 1.3 * k, 0, 3.0 * k), (s * 0.95 * k, 0, 1.95 * k)], 0.15 * k, clay, sides=4, steps=2, caps=False, tex="bone", c2=clay2)
        tilt(m, first, M)

    jar(Matrix.Translation((-1.35, -0.6, 0.15)) @ Euler_deg(6, -8, 25), 1.12)
    jar(Matrix.Translation((0.7, -1.2, 1.32)) @ Euler_deg(-97, 0, -38), 0.98, sides=8, tipped=True)
    mound(m, 3.0, 0.5, sy=0.9, seed=2, n=7)
    star(m, (-0.55, 1.5, 0.45), 0.95, 0.3, PINK, spin=15, up=(-0.03, 0.15, 1), droop=0.06, tex="spots", c2=PINK2, ts=2)
    for x, y, q in ((2.3, 1.9, 0.42), (1.75, 2.45, 0.34), (2.9, 1.4, 0.34)):
        orb(m, (x, y, q * 0.9 + 0.1), q, "#FFE9F4", u=6 if q > 0.4 else 5, v=4, tex="skin", c2="#D9A2F2")


S.run()
