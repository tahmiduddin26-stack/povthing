"""Candy Chaos world kit: cakes, biscuits, jelly and sugar on pale pink icing.

The monsters here are loud (hot pink, purple, blue, red, chocolate), so the ground is a calm dusty rose and every
standing top is icing white or pale biscuit with one clear motif. Strong colour stays on rims, drips and sides.
"""

import math
import os
import random
import sys

import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import shade

S = kit.Set("candy_env")

# colour, richer second colour
ICING = ("#FFF4E8", "#FFA6CB")
PINK = ("#FF4C9E", "#C21C9A")
ROSE = ("#FF9CC2", "#F0609E")
MINT = ("#35D6BC", "#128FBE")
CHOCO = ("#7E4026", "#4A1832")
CHERRY = ("#F2264C", "#A20A62")
LEMON = ("#FFD63A", "#FF8F2A")
BISCUIT = ("#EDB061", "#C4602F")
SPONGE = ("#FFDC90", "#F09A55")
GROUND = ("#D488A4", "#BE6C9A")
TURNED = ("#FFF4E8", "#FFC6DA")  # icing smoothed on a turntable: pale rings
ALL = [CHERRY, MINT, LEMON, PINK, ICING]


# ------------------------------------------------------------------ kit workarounds (this script only)
# Open shells (no hidden undersides) save a third of the triangles, but the kit's "is it buried" test needs closed
# shapes: an open top would delete everything below it. Open parts are therefore invisible to that test.
_kit_tree, _KitPainter, LIGHT = kit._tree, kit.Painter, {}


def _tree(ob):
    if ob.data.get("open"):
        return BVHTree.FromPolygons([(0, 0, -999), (1, 0, -999), (0, 1, -999)], [(0, 1, 2)])
    return _kit_tree(ob)


class _Painter(_KitPainter):
    """The painted light gets darker towards the floor. Stacked columns need it even: LIGHT["height"] = 0.01."""

    def __init__(self, radius, height):
        super().__init__(radius, LIGHT.pop("height", height))


kit._tree, kit.Painter = _tree, _Painter


# ------------------------------------------------------------------ mesh helpers
def rad(a):
    return math.radians(a)


def place(loc=(0, 0, 0), rot=(0, 0, 0)):
    return Matrix.Translation(Vector(loc)) @ Euler([rad(a) for a in rot]).to_matrix().to_4x4()


def look(loc, normal, spin=0):
    """Matrix whose Z axis is the surface normal."""
    k = Vector(normal).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4() @ Matrix.Rotation(rad(spin), 4, "Z")
    k.translation = Vector(loc)
    return k


def mesh(m, verts, faces, col, M=None, smooth=False, solid=False, **kw):
    """Part from raw verts and faces, keeping my own face directions (outside = counter-clockwise)."""
    verts = [tuple(M @ Vector(v)) if M else tuple(v) for v in verts]
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    kw.setdefault("c2", col[1])
    m._add(bm, (0, 0, 0), (0, 0, 0), col[0], smooth=smooth, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    me.clear_geometry()
    me.from_pydata(verts, [], faces)
    me.update()
    for f in me.polygons:
        f.use_smooth = smooth
    if not solid:
        me["open"] = 1
    return m


def bridge(ia, ib):
    """Faces between ring ia (outer or lower) and ring ib (inner or upper); counts may differ."""
    na, nb = len(ia), len(ib)
    if nb == 1:
        return [(ia[i], ia[(i + 1) % na], ib[0]) for i in range(na)]
    if na == 1:
        return [(ia[0], ib[(i + 1) % nb], ib[i]) for i in range(nb)]
    if na == nb:
        return [(ia[i], ia[(i + 1) % na], ib[(i + 1) % nb], ib[i]) for i in range(na)]
    out, i, j = [], 0, 0
    while i < na or j < nb:
        if j >= nb or (i < na and (i + 1) / na <= (j + 1) / nb):
            out.append((ia[i % na], ia[(i + 1) % na], ib[j % nb]))
            i += 1
        else:
            out.append((ia[i % na], ib[(j + 1) % nb], ib[j % nb]))
            j += 1
    return out


def loft(m, rings, col, top=False, bottom=False, M=None, **kw):
    """Skin over rings listed from low/outside to high/inside, each counter-clockwise seen from above."""
    verts, idx, faces = [], [], []
    for r in rings:
        idx.append(list(range(len(verts), len(verts) + len(r))))
        verts += r
    for a, b in zip(idx, idx[1:]):
        faces += bridge(a, b)
    if top and len(idx[-1]) > 2:
        faces.append(tuple(idx[-1]))
    if bottom and len(idx[0]) > 2:
        faces.append(tuple(reversed(idx[0])))
    return mesh(m, verts, faces, col, M, **kw)


def ring(r, z, n, start=0.0):
    """n = number of even points, or a list of positions 0..1 round the circle."""
    ts = n if hasattr(n, "__len__") else [i / n for i in range(n)]
    return [(r * math.cos(rad(start) + 2 * math.pi * t), r * math.sin(rad(start) + 2 * math.pi * t), z) for t in ts]


def squircle(h, r, n, z=0.0, d=None):
    """Points round a rounded rectangle (half sizes h, d) starting at +X. n = count, or a list of positions 0..1."""
    d = d or h
    seg = [((h, -d + r), (h, d - r)), ((h - r, d), (-h + r, d)), ((-h, d - r), (-h, -d + r)), ((-h + r, -d), (h - r, -d))]
    corner = [(h - r, d - r, 0), (-h + r, d - r, 90), (-h + r, -d + r, 180), (h - r, -d + r, 270)]
    pts = []
    for k in range(4):
        u, v = (Vector(p) for p in seg[k])
        cx, cy, s = corner[k]
        pts += [u.lerp(v, i / 24) for i in range(24)]
        pts += [Vector((cx + r * math.cos(rad(s + 90 * i / 24)), cy + r * math.sin(rad(s + 90 * i / 24)))) for i in range(24)]
    pts = pts[12:] + pts[:12]  # start in the middle of the +X side
    dist = [0]
    for u, v in zip(pts, pts[1:] + pts[:1]):
        dist.append(dist[-1] + (v - u).length)
    out, j = [], 0
    for t in n if hasattr(n, "__len__") else [i / n for i in range(n)]:
        t *= dist[-1]
        while dist[j + 1] < t:
            j += 1
        u, v = pts[j], pts[(j + 1) % len(pts)]
        p = u.lerp(v, (t - dist[j]) / max(1e-6, dist[j + 1] - dist[j]))
        out.append((p.x, p.y, z))
    return out


def grow(pts, d, z=None):
    """Push a ring outwards by d (number or one per point), optionally at a new height (number or list)."""
    n, out = len(pts), []
    for i, p in enumerate(pts):
        u, v = Vector(p[:2]) - Vector(pts[i - 1][:2]), Vector(pts[(i + 1) % n][:2]) - Vector(p[:2])
        t = (u.normalized() + v.normalized()).normalized()
        k = d[i] if hasattr(d, "__len__") else d
        h = p[2] if z is None else z[i] if hasattr(z, "__len__") else z
        out.append((p[0] + t.y * k, p[1] - t.x * k, h))
    return out


def drips(n, seed, short=0.6, long=(1.0, 1.9)):
    """n drips as (positions 0..1, lengths): each one is a steep-sided tongue, then a flat gap."""
    rnd, ts, lens = random.Random(seed), [], []
    for i in range(n):
        w, k = rnd.uniform(0.4, 0.56), rnd.uniform(*long)
        for t, x in ((0.0, short), (0.13, k), (0.13 + w, k * rnd.uniform(0.84, 1.0)), (0.26 + w, short + rnd.uniform(0, 0.08))):
            ts.append((i + t) / n)
            lens.append(x)
    return ts, lens


def icing(m, outline, zt, lens, col, hole=None, bev=0.3, lip=0.4, **kw):
    """Thick icing poured over a cake: flat top at zt, rounded shoulder, drips running down the side."""
    fat = [0.0 if x < min(lens) + 0.2 else 0.1 for x in lens]
    rings = [
        grow(outline, -lip, [zt - x + 0.12 for x in lens]),
        grow(outline, fat, [zt - x for x in lens]),
        grow(outline, 0, zt - bev),
        grow(outline, -bev, zt),
    ]
    if hole:
        rings.append(hole)
    return loft(m, rings, col, top=not hole, **kw)


def swirl(m, radii, n, twist, cols, M=None, bulge=0.0, rim=None, z=0.0, texes=("skin",), **kw):
    """Peppermint pinwheel: n curved sectors in repeating colours.
    rim = extra (radius, z) rings that carry the stripes round the edge."""
    levels = [(0.0, z + bulge)] + [(r, z + bulge * (1 - (r / radii[-1]) ** 2)) for r in radii] + list(rim or [])
    for c, col in enumerate(cols):
        verts, faces = [], []
        for s in range(c, n, len(cols)):
            rows = []
            for i, (r, h) in enumerate(levels):
                a = 360 * s / n + twist * min(i, len(radii))
                pts = [(r * math.cos(rad(a + 360 / n * t)), r * math.sin(rad(a + 360 / n * t)), h) for t in ((0, 1) if i else (0,))]
                rows.append(list(range(len(verts), len(verts) + len(pts))))
                verts += pts
            faces.append((rows[0][0], rows[1][0], rows[1][1]))
            for a, b in zip(rows[1:], rows[2:]):
                faces.append((a[0], b[0], b[1], a[1]))
        mesh(m, verts, faces, col, M, tex=texes[c % len(texes)], **kw)
    return m


def rope(m, levels, lobes, cols, per=3, groove=0.12, turn=1, M=None, texes=("skin", "skin"), **kw):
    """Twisted barley-sugar column: levels = (radius, z) from low to high, one step of twist per level."""
    n = lobes * per
    step = 360 / n * turn
    for c in range(len(cols)):
        verts, faces = [], []
        for l in range(c, lobes, len(cols)):
            for j, (r, z) in enumerate(levels):
                for i in range(per + 1):
                    a = rad((l * per + i) * 360 / n + j * step)
                    k = r * (1 - groove) if i in (0, per) else r
                    verts.append((k * math.cos(a), k * math.sin(a), z))
            base = len(verts) - len(levels) * (per + 1)
            for j in range(len(levels) - 1):
                for i in range(per):
                    p = base + j * (per + 1) + i
                    faces.append((p, p + 1, p + per + 2, p + per + 1))
        mesh(m, verts, faces, cols[c], M, smooth=True, tex=texes[c % len(texes)], **kw)
    return m


def sprinkles(m, items, size=(1.0, 0.34, 0.16), **kw):
    """items = (matrix, colour): little pills lying on a surface, 6 triangles each, one part per colour."""
    by = {}
    for M, col in items:
        by.setdefault(col, []).append(M)
    l, w, h = size[0] / 2, size[1] / 2, size[2]
    for col, ms in by.items():
        verts, faces = [], []
        for M in ms:
            b = len(verts)
            verts += [tuple(M @ Vector(p)) for p in ((-l, -w, -0.02), (l, -w, -0.02), (l, w, -0.02), (-l, w, -0.02), (-l * 0.72, 0, h), (l * 0.72, 0, h))]
            faces += [(b, b + 1, b + 5, b + 4), (b + 2, b + 3, b + 4, b + 5), (b + 1, b + 2, b + 5), (b + 3, b, b + 4)]
        mesh(m, verts, faces, col, **kw)
    return m


def gumdrop(m, loc, r, h, col, n=10, rot=(0, 0, 0), **kw):
    kw.setdefault("tex", "skin")
    prof = [(1.0, 0.0), (0.98, 0.14), (0.74, 0.84), (0.56, 0.97)]
    return loft(m, [ring(r * a, h * b, n) for a, b in prof] + [[(0, 0, h)]], col, M=place(loc, rot), smooth=True, **kw)


def pearls(m, items, r, n=6, **kw):
    """items = (matrix, colour): half balls sitting on a surface, 3 * n triangles each, one part per colour."""
    by = {}
    for M, col in items:
        by.setdefault(col, []).append(M)
    for col, ms in by.items():
        verts, faces = [], []
        for M in ms:
            b = len(verts)
            verts += [tuple(M @ Vector(p)) for p in ring(r, 0, n) + ring(r * 0.72, r * 0.68, n, start=180 / n) + [(0, 0, r)]]
            for i in range(n):
                j = (i + 1) % n
                faces += [(b + i, b + j, b + n + i), (b + j, b + n + j, b + n + i), (b + n + i, b + n + j, b + 2 * n)]
        mesh(m, verts, faces, col, smooth=True, **kw)
    return m


def glint(m, M, w, h, col=("#FFFFFF", "#FFFFFF"), up=0.05):
    """Painted shine: a small white lozenge just above a glossy surface."""
    return mesh(m, [(-w, 0, up), (-w * 0.5, -h, up), (w * 0.5, -h, up), (w, 0, up), (w * 0.5, h, up), (-w * 0.5, h, up)], [(0, 1, 2, 3, 4, 5)], col, M, tex="glow")


def shine(m, prof, arcs):
    """White gloss on a round shoulder: prof = two (radius, z) just above the surface, arcs = (start, length) in degrees."""
    verts, faces = [], []
    (r0, z0), (r1, z1) = prof
    for a0, arc in arcs:
        b, n = len(verts), max(1, round(arc / 13))
        for i in range(n + 1):
            a, t = rad(a0 + arc * i / n), 0.5 if 0 < i < n else 0.18 if n > 1 else 0.4
            for s in (-t, t):
                q = 0.5 + s
                rr, z = r0 + (r1 - r0) * q, z0 + (z1 - z0) * q
                verts.append((rr * math.cos(a), rr * math.sin(a), z))
        faces += [(b + i * 2, b + i * 2 + 2, b + i * 2 + 3, b + i * 2 + 1) for i in range(n)]
    return mesh(m, verts, faces, ("#FFFFFF", "#FFFFFF"), tex="glow")


def cherry(m, loc, r, n=6):
    x, y, z = loc
    loft(m, [ring(r * 0.88, r * 0.3, n), ring(r, r * 0.85, n), ring(r * 0.68, r * 1.48, n), [(0, 0, r * 1.66)]], CHERRY, M=place(loc), smooth=True, tex="skin", ts=0.8)
    a, b, w = Vector((x, y, z + r * 1.5)), Vector((x + r * 0.45, y - r * 0.35, z + r * 2.35)), r * 0.13
    loft(m, [[(a.x + w * c, a.y + w * d, a.z) for c, d in ((1, 0), (-0.5, 0.87), (-0.5, -0.87))], [(b.x + w * c, b.y + w * d, b.z) for c, d in ((1, 0), (-0.5, 0.87), (-0.5, -0.87))]], ("#6CC23C", "#2E8E4A"), top=True)
    glint(m, look((x - r * 0.38, y + r * 0.38, z + r * 1.5), (-0.5, 0.5, 0.8), 45), r * 0.26, r * 0.15, up=0.09 * r)
    return m


def dollop(m, loc, r, h, col, lobes=5, **kw):
    """Star-nozzle cream peak: lobed rings that twist as they climb."""
    rings = []
    for i, (a, b) in enumerate(((1.0, 0.0), (0.98, 0.3), (0.56, 0.68))):
        rings.append([(x * (0.76 if k % 2 else 1), y * (0.76 if k % 2 else 1), z) for k, (x, y, z) in enumerate(ring(r * a, h * b, lobes * 2, start=24 * i))])
    return loft(m, rings + [[(0, 0, h)]], col, M=place(loc), smooth=True, tex="skin", **kw)


# ------------------------------------------------------------------ ground, wall, platforms
@S.model(tris=300, res=1024)
def CandyTile(m):
    m.piece("Body")
    h = 16.0
    sq = [(-h, -h), (h, -h), (h, h), (-h, h)]
    mesh(m, [(x, y, 2.0) for x, y in sq], [(0, 1, 2, 3)], GROUND, smooth=True, tex="skin", ts=5)
    loft(m, [[(x, y, 1.3) for x, y in sq], [(x, y, 2.0) for x, y in sq]], ROSE, tex="plain", ts=5)
    loft(m, [[(x, y, 0.0) for x, y in sq], [(x, y, 1.3) for x, y in sq]], SPONGE, tex="skin", ts=8)
    # icing smoothed with a wide knife: low, even, blunt ripples in one sweep (closed rings look like a face or target)
    pale = ("#DB97AF", "#C87CA4")
    verts, faces, keep, w, n = [], [], [], 1.3, 9
    for r, start, arc in ((18.5, 24, 40), (25.0, 33, 42), (31.5, 14, 42), (38.0, 35, 25)):
        b, tip = len(verts), math.degrees(w / r)
        steps = [0, tip * 0.35] + [tip + (arc - 2 * tip) * i / 5 for i in range(6)] + [arc - tip * 0.35, arc]
        for i, t in enumerate(steps):
            d, e = Vector((math.cos(rad(start + t)), math.sin(rad(start + t)))), min(i, n - i)
            c, k = Vector((-20, -20)) + d * r, w * (0.42, 0.8, 1)[min(e, 2)]
            keep.append(c)
            verts += [(*(c - d * k), 2.005), (*c, 2.0 + (0.01, 0.09, 0.14)[min(e, 2)]), (*(c + d * k), 2.005)]
        for i in range(n):
            q = b + i * 3
            faces += [(q + 3, q, q + 1, q + 4), (q + 4, q + 1, q + 2, q + 5)]
    mesh(m, verts, faces, pale, smooth=True, tex="skin", ts=5)
    rnd = random.Random(11)
    cols = [("#F3DDA6", "#E8B878"), ("#A9D6CE", "#7DB8CC"), ("#F9E2DE", "#F2C6D0"), ("#D683A1", "#B85A92")]
    pts, items = [], []
    while len(pts) < 21:
        p = Vector((rnd.uniform(-14.6, 14.6), rnd.uniform(-14.6, 14.6)))
        if all((p - q).length > 4.4 for q in pts) and all((p - q).length > 2.7 for q in keep):
            pts.append(p)
            items.append((place((p.x, p.y, 2.0), (0, 0, rnd.uniform(0, 180))), cols[len(pts) % 4]))
    sprinkles(m, items, size=(1.5, 0.52, 0.22))


@S.model(tris=500)
def CandyWall(m):
    m.piece("Body")
    y0, zt = 1.95, 5.9
    dark = (shade(CHOCO[0], 0.72), "#32102A")
    e = 7.95  # the end faces stay behind the icing's own end faces, or the two flicker
    box = [(-e, y0, 0), (e, y0, 0), (e, y0, zt), (-e, y0, zt), (-e, -y0, 0), (e, -y0, 0), (e, -y0, zt), (-e, -y0, zt)]
    mesh(m, box, [(1, 0, 3, 2), (4, 5, 6, 7)], dark, tex="plain")
    mesh(m, box, [(0, 4, 7, 3), (5, 1, 2, 6)], ("#96502E", "#5C1E3A"), tex="skin", ts=0.9)
    verts, faces = [], []

    def pillow(x0, x1, z0, z1, s, g=0.12, b=0.42, d=0.42):
        k = len(verts)
        for inset, y in ((g, y0), (g + b, y0 + d)):
            verts.extend([(x0 + inset, s * y, z0 + inset), (x1 - inset, s * y, z0 + inset), (x1 - inset, s * y, z1 - inset), (x0 + inset, s * y, z1 - inset)])
        fs = [(4, 5, 6, 7)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
        faces.extend([tuple(k + i for i in (f if s < 0 else reversed(f))) for f in fs])

    for i in range(4):
        x = -8 + 4 * i
        pillow(x, x + 4, 0.0, 2.75, 1)
        pillow(x, x + 4, 2.75, 5.5, 1)
        pillow(x, x + 4, 0.0, 5.5, -1)
    mesh(m, verts, faces, ("#96502E", "#5C1E3A"), tex="skin", ts=0.9)
    # icing poured along the top, same height at both ends so neighbours join
    front = [(-8, 0.95), (-7.2, 0.95), (-6.9, 2.3), (-5.6, 2.1), (-5.3, 0.95), (-3.7, 0.95), (-3.4, 1.7), (-2.5, 1.75), (-2.2, 0.95), (-0.6, 0.95), (-0.3, 2.75), (1.2, 2.55), (1.5, 0.95), (3.4, 0.95), (3.7, 2.0), (4.9, 1.85), (5.2, 0.95), (8, 0.95)]
    back = [0.95, 0.95, 1.6, 1.7, 0.95, 0.95, 2.4, 2.3, 0.95, 0.95, 1.8, 1.7, 0.95, 0.95, 2.6, 2.5, 0.95, 0.95]
    top, sh = 6.3, 5.95
    rows = [[(x, 1.9, top - a + 0.1), (x, 2.5, top - a), (x, 2.5, sh), (x, 2.1, top), (x, -2.1, top), (x, -2.5, sh), (x, -2.5, top - b)] for (x, a), b in zip(front, back)]
    faces = [(i * 7 + j, i * 7 + j + 1, i * 7 + j + 8, i * 7 + j + 7) for i in range(len(rows) - 1) for j in range(6)] + [tuple(reversed(range(7))), tuple(range((len(rows) - 1) * 7, len(rows) * 7))]
    mesh(m, [v for r in rows for v in r], faces, ICING, tex="goo", ts=1.4)
    for x, r, h, c, t in ((-5.3, 1.65, 2.3, PINK, 7), (0, 1.9, 2.8, MINT, 0), (5.3, 1.6, 2.1, LEMON, -7)):
        gumdrop(m, (x, 0, 6.15), r, h, (c[0], shade(c[0], 1.75)), n=9, rot=(0, t, 0), ts=2.6)


@S.model(tris=500)
def CandyCap(m):
    m.piece("Body")
    n = 16
    loft(m, [ring(5.2, 0, n), ring(5.2, 0.95, n)], CHOCO, tex="spots", ts=2.6)
    loft(m, [ring(5.15, 0.8, n), ring(5.5, 1.0, n), ring(5.15, 1.25, n)], ICING, smooth=True)
    loft(m, [ring(5.2, 1.15, n), ring(5.2, 2.4, n)], SPONGE, tex="spots", ts=2.2)
    ts, lens = drips(8, 5, 0.6, (1.15, 1.8))
    icing(m, ring(5.9, 0, ts), 3.0, lens, MINT, hole=ring(4.9, 3.0, ts), bev=0.3, tex="goo", ts=1.3)
    loft(m, [ring(4.9, 3.0, ts), ring(3.9, 3.0, 12)], TURNED, smooth=True, tex="shell", ts=1.5)
    swirl(m, [1.35, 2.7, 3.9], 12, 20, (ROSE, ICING), z=3.0, smooth=True, texes=("goo", "plain"), ts=1.4)
    items = [(look((5.25 * math.cos(rad(i * 40 + 9)), 5.25 * math.sin(rad(i * 40 + 9)), 3.0), (0, 0, 1), i * 77), (LEMON, PINK, ICING)[i % 3]) for i in range(9)]
    sprinkles(m, items, size=(0.72, 0.28, 0.07))


@S.model(tris=250)
def CandyColumn(m):
    LIGHT["height"] = 0.01  # even light from top to bottom: columns stack
    m.piece("Body")
    rope(m, [(4.5, 8 * j / 6) for j in range(7)], 6, (CHERRY, ICING), per=3, groove=0.13, ts=1.4, texes=("goo", "skin"))
    loft(m, [[(4.5 * (1 if i % 3 else 0.87) * math.cos(rad(i * 20)), 4.5 * (1 if i % 3 else 0.87) * math.sin(rad(i * 20)), 8.0) for i in range(18)]], ROSE, top=True)


@S.model(tris=800)
def CandyTower(m):
    m.piece("Body")
    lo, hi = squircle(6.95, 2.8, 20), squircle(5.9, 2.4, 16)
    loft(m, [grow(lo, 0, 0), grow(lo, 0, 1.8), grow(lo, -0.3, 2.1), grow(lo, -1.8, 2.1)], CHOCO, tex="spots", ts=2.2)
    loft(m, [grow(hi, 0, 2.0), grow(hi, 0, 5.2)], ROSE, tex="spots", ts=1.8)
    ts, lens = drips(7, 3, 0.75, (1.6, 3.1))
    icing(m, squircle(6.65, 2.7, ts), 6.0, lens, TURNED, bev=0.35, lip=0.5, tex="shell", ts=1.6)
    items = [(look((p[0], p[1], 2.1), (0, 0, 1)), (LEMON, MINT)[i % 2]) for i, p in enumerate(squircle(6.45, 2.6, [(i + 0.5) / 8 for i in range(8)]))]
    pearls(m, items, 0.5, n=5)
    for a in range(4):
        x, y = (4.5 if a in (0, 3) else -4.5), (4.5 if a < 2 else -4.5)
        dollop(m, (x, y, 5.95), 1.7, 1.9, PINK)
        cherry(m, (x, y, 7.0), 0.85, n=6)
    swirl(m, [1.35, 2.7, 4.0], 12, 20, (CHERRY, ICING), z=6.06, smooth=True, texes=("goo", "plain"), ts=1.4)
    loft(m, [ring(4.45, 6.0, 12), ring(3.98, 6.06, 12)], PINK, tex="goo")


@S.model(tris=500)
def CandyBouncer(m):
    m.piece("Body")
    n = 32

    def flute(r, z, k=0.26):
        return [(x * (1 - (k / r if i % 2 else 0)), y * (1 - (k / r if i % 2 else 0)), z) for i, (x, y, _) in enumerate(ring(r, z, n))]

    loft(m, [flute(3.2, 0), flute(4.0, 1.5), ring(3.9, 1.75, 16)], BISCUIT, tex="skin", ts=1.4)
    loft(m, [ring(3.9, 1.75, 16), ring(3.5, 1.85, 16), ring(3.1, 1.3, 16)], ICING, smooth=True)
    m.piece("Extra", joint=(0, 0, 1.0))
    k = 16
    loft(m, [ring(3.0, 1.0, k), ring(3.3, 1.8, k), ring(3.2, 2.5, k), ring(2.75, 2.9, k), ring(2.3, 3.0, k)], LEMON, smooth=True, tex="goo")
    loft(m, [ring(2.3, 3.0, k), ring(1.75, 3.0, k)], ICING, smooth=True)
    loft(m, [ring(1.75, 3.0, k)], CHERRY, top=True, smooth=True, tex="goo")
    star = [((1.35 if i % 2 == 0 else 0.62) * math.cos(rad(90 + 36 * i)), (1.35 if i % 2 == 0 else 0.62) * math.sin(rad(90 + 36 * i)), 3.04) for i in range(10)]
    loft(m, [star], ICING, top=True)
    shine(m, [(3.27, 2.5), (2.95, 2.8)], ((70, 40), (120, 12), (250, 30)))


def wheel(m, loc, r, w, side, cols, n=10, radii=(0.5, 0.86), axis="Y"):
    """Peppermint wheel; side = which way its striped face looks along its axis."""
    d = Vector((0, side, 0)) if axis == "Y" else Vector((side, 0, 0))
    M = look(Vector(loc) + d * w / 2, d)
    return swirl(m, [r * k for k in radii], n, 26, cols, M=M, bulge=w * 0.12, rim=[(r, -w * 0.2), (r, -w)], smooth=False)


@S.model(tris=400)
def CandyMover(m):
    m.piece("Body")
    out = squircle(5.95, 0.7, 12, d=3.4)
    top = grow(out, -0.16, 2.0)
    loft(m, [grow(out, -0.1, 0.1), grow(out, 0, 0.3), grow(out, 0, 0.75)], BISCUIT, tex="skin", ts=1.6)
    loft(m, [grow(out, -0.03, 0.72), grow(out, 0.14, 1.0), grow(out, -0.03, 1.28)], PINK, smooth=True, tex="skin")
    loft(m, [grow(out, 0, 1.25), grow(out, 0, 1.82), top], SPONGE, top=True, tex="skin", ts=1.6)
    verts, faces = [], []
    for x0, x1, y0, y1 in [(x - 0.1, x + 0.1, -3.2, 3.2) for x in (-4.4, -2.2, 0, 2.2, 4.4)] + [(-5.7, 5.7, y - 0.1, y + 0.1) for y in (-2.0, 0, 2.0)]:
        b = len(verts)
        verts += [(x0, y0, 2.025), (x1, y0, 2.025), (x1, y1, 2.025), (x0, y1, 2.025)]
        faces.append((b, b + 1, b + 2, b + 3))
    mesh(m, verts, faces, BISCUIT, smooth=True)
    for s in (-1, 1):
        for x, c in ((0.9, MINT), (2.7, MINT)):
            pts = [(x, -1.9), (x + 0.95, -1.9), (x + 2.35, 0), (x + 0.95, 1.9), (x, 1.9), (x + 1.4, 0)]
            pts = [(px * s, py * s) for px, py in pts]
            loft(m, [grow([(px, py, 0) for px, py in pts], 0.04, 2.0), [(px, py, 2.12) for px, py in pts]], c, top=True, tex="skin")
    for x in (-3.6, 3.6):
        for s in (-1, 1):
            wheel(m, (x, s * 3.6, 0.95), 0.95, 0.75, s, (CHERRY, ICING), n=8, radii=(0.85,))


@S.model(tris=350)
def CandyCrumble(m):
    m.piece("Body")
    loft(m, [ring(3.25, 0.0, 11), ring(3.35, 1.45, 11)], ("#FF2E4E", "#C00E58"), top=True, tex="goo")
    # two break points joined by a crack, three jagged cracks from each to the rim: shattered, not sliced like a pie
    hubs = [Vector((-1.0, 0.75)), Vector((1.15, -0.6))]
    link = [Vector((0.3, 0.55)), Vector((-0.1, -0.45))]  # bends on the way from hub 0 to hub 1
    cracks = [(52, 0, 1), (118, 0, -1), (196, 0, 1), (248, 1, -1), (318, 1, 1), (372, 1, -1)]  # rim angle, hub, side of the first bend
    rim = lambda a: 3.95 + 0.12 * math.sin(rad(a * 3 + 40)) - (0.75 if 280 < a % 360 < 300 else 0)
    pol = lambda a: Vector((math.cos(rad(a)), math.sin(rad(a)))) * rim(a)

    def bends(k):
        a, hub, s = cracks[k]
        p, d = hubs[hub], pol(a) - hubs[hub]
        side = Vector((-d.y, d.x)).normalized() * s
        return [p + d * 0.36 + side * 0.36, p + d * 0.66 - side * 0.36]

    chips = [[(0.35, 2.5, 0.42)], [(-2.35, 1.55, 0.46)], [(-1.45, -1.3, 0.52)], [(1.2, -2.35, 0.4)], [(2.85, -1.2, 0.42)], [(1.75, 1.15, 0.5)]]
    for i, (a, hub, _) in enumerate(cracks):
        j = (i + 1) % 6
        b, hub2 = cracks[j][0] + (360 if j == 0 else 0), cracks[j][1]
        n = max(2, round((b - a) / 26))
        pts = [hubs[hub]] + bends(i) + [pol(a + (b - a) * t / n) for t in range(n + 1)] + bends(j)[::-1]
        if hub2 != hub:
            pts += [hubs[hub2]] + (link[::-1] if hub == 0 else link)
        pts = grow([(p.x, p.y, 0) for p in pts], -0.2)
        cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        M = place((cx, cy, -0.32), (7, 9, 3)) @ place((-cx, -cy, 0)) if i == 4 else place()  # this piece has already dropped
        rings = [grow(pts, -0.05, 0.0), grow(pts, 0, 1.8), grow(pts, -0.16, 2.0)]
        rings = [[(q.x, q.y, max(0.0, q.z)) for q in (M @ Vector(p) for p in k)] for k in rings]
        loft(m, rings, (shade(BISCUIT[0], 1.12), BISCUIT[1]), top=True, tex="skin", ts=1.5)
        for k, (px, py, q) in enumerate(chips[i]):
            loft(m, [ring(q, 1.95, 5, start=i * 31 + k * 20), ring(q * 0.7, 2.08, 5, start=i * 31 + k * 20)], CHOCO, top=True, M=M @ place((px, py, 0)), tex="goo")


@S.model(tris=800)
def CandyCannon(m):
    m.piece("Body")
    base = squircle(2.35, 0.8, 12, d=3.5)
    loft(m, [grow(base, 0, 0), grow(base, 0, 0.55), grow(base, -0.18, 0.75)], BISCUIT, top=True, tex="skin", ts=1.4)
    for s in (-1, 1):
        side = [(-2.6, 0.6), (2.2, 0.6), (0.95, 3.5), (0.3, 4.0), (-0.6, 4.0), (-1.2, 3.4)]
        verts = [(s * x, y, z) for x in (2.02, 2.55) for y, z in side]
        k = len(side)
        faces = [tuple(range(k, 2 * k)), tuple(reversed(range(k)))] + [(i, (i + 1) % k, (i + 1) % k + k, i + k) for i in range(k)]
        mesh(m, verts, [f if s > 0 else tuple(reversed(f)) for f in faces], CHOCO, tex="wood", ts=0.8)
        wheel(m, (s * 2.95, -0.2, 1.75), 1.75, 0.75, s, (CHERRY, ICING), n=12, axis="X")
        loft(m, [ring(1.75, 0, 12, start=-52)], CHERRY, top=True, M=look((s * 2.575, -0.2, 1.75), (s, 0, 0)) @ place((0, 0, 0), (180, 0, 0)))  # corners meet the twisted rim
        pearls(m, [(look((s * 2.55, -0.15, 3.35), (s, 0, 0)), LEMON)], 0.5, n=6)
    pearls(m, [(place((x, y, 0.75 + 0.1 * z)), c) for x, y, z, c in ((-1.55, 2.75, 0, MINT), (-0.75, 2.9, 0, PINK), (1.5, 2.75, 0, LEMON))], 0.48, n=5, tex="skin")
    piv = (0, -0.15, 3.3)
    m.piece("Head", joint=piv)
    M = place(piv, (-42, 0, 0))
    rope(m, [(1.45, -1.9), (1.85, -1.1), (1.92, -0.1), (1.85, 0.9), (1.8, 1.9), (1.88, 2.8), (2.05, 3.5)], 8, (PINK, ICING), per=2, groove=0.07, M=M, ts=1.2)
    loft(m, [[(0, 0, -2.75)], ring(1.1, -2.45, 10), ring(1.6, -1.85, 10), ring(1.4, -1.55, 10)], MINT, M=M, smooth=True, tex="skin")
    k = 14
    loft(m, [ring(1.95, 3.35, k), ring(2.4, 3.5, k), ring(2.4, 4.0, k), ring(2.15, 4.2, k), ring(1.7, 4.15, k)], LEMON, M=M, tex="skin")
    loft(m, [ring(1.7, 4.15, k), ring(1.6, 2.1, k)], ("#B42A7C", "#6E1560"), M=M, smooth=True)
    loft(m, [ring(1.6, 2.1, k), [(0, 0, 2.35)]], MINT, M=M, smooth=True, tex="goo")
    pearls(m, [(M @ place((x, y, 2.2)), ICING) for x, y in ((0.75, 0.4), (-0.6, 0.75), (0.1, -0.8), (-0.85, -0.35))], 0.42, n=5)


# ------------------------------------------------------------------ decorations
@S.model(tris=500)
def CandyPropLollipops(m):
    LIGHT["height"] = 0.01  # even light, or the sticks turn black towards the foot
    m.piece("Body")
    loft(m, [ring(3.0, 0, 11), ring(2.9, 0.45, 11), ring(2.1, 0.95, 11), [(0, 0, 1.15)]], ICING, smooth=True, tex="skin")

    def lolly(foot, c, r, nrm, cols, n, stick):
        M = look(c, nrm)
        swirl(m, [r * 0.3, r * 0.62, r * 0.88], n, 24, cols, M=M, bulge=r * 0.12, rim=[(r, -r * 0.13), (r * 0.9, -r * 0.3)], smooth=True)
        loft(m, [ring(r * 0.9, r * 0.3, n)], ROSE, top=True, M=M @ place((0, 0, 0), (180, 0, 72)))  # same turn as the last swirl ring
        d = Vector(nrm).normalized()
        m.tube([foot, Vector(c) - d * r * 0.12], [r * 0.15, r * 0.13], stick[0], c2=stick[1], sides=6, curve=False, tex="glow")  # glow = no baked shade, which turned the feet black
        loft(m, [ring(r * 0.3, -0.12, 7), ring(r * 0.27, 0.22, 7), ring(r * 0.1, 0.34, 7)], (stick[1], stick[1]), M=place((foot[0], foot[1], 1.0)), smooth=True, tex="skin")

    lolly((-0.3, -0.3, 0.8), (-0.55, 0, 8.4), 2.8, (0.05, 0.8, 0.62), (PINK, ICING, LEMON, ICING, MINT, ICING), 18, ("#F6E6EC", "#FFD0E2"))
    lolly((1.3, 0.6, 0.8), (2.0, 1.1, 4.3), 1.55, (0.25, 0.8, 0.62), (CHERRY, ICING), 12, ("#F6E6EC", "#FFD0E2"))
    rnd = random.Random(3)
    items = [(look((2.35 * math.cos(rad(a)), 2.35 * math.sin(rad(a)), 0.8), (math.cos(rad(a)) * 0.45, math.sin(rad(a)) * 0.45, 1), rnd.uniform(0, 180)), ALL[i % 4]) for i, a in enumerate(range(20, 360, 45))]
    sprinkles(m, items, size=(0.62, 0.24, 0.14))


@S.model(tris=500)
def CandyPropGumball(m):
    m.piece("Body")
    n = 10
    loft(m, [ring(2.0, 0, n), ring(2.0, 0.45, n), ring(1.3, 0.85, n), ring(1.2, 1.7, n), ring(1.9, 2.95, n), ring(0.8, 3.1, n)], CHERRY, tex="goo")
    # a globe packed with gumballs: the pale core only peeks out between them
    c, r = Vector((0, 0, 4.6)), 1.8
    loft(m, [ring(r * math.cos(rad(e)), c.z + r * math.sin(rad(e)), n) for e in (-60, -20, 20, 60)], ("#C4ECF6", "#7CC4EA"), smooth=True)
    loft(m, [ring(1.25, 6.1, n), ring(1.25, 6.6, n), ring(0.7, 6.95, n)], CHERRY, top=True, tex="goo")
    pearls(m, [(look((0, 0, 6.9), (0, 0, 1)), LEMON)], 0.45)
    items = []
    row = lambda el, a: Vector((math.cos(rad(a)) * math.cos(rad(el)), math.sin(rad(a)) * math.cos(rad(el)), math.sin(rad(el))))
    for el, k, s, cols in ((-30, 7, 13, (MINT, PINK, LEMON, ICING, MINT, CHERRY, LEMON)), (4, 7, 39, (LEMON, ICING, CHERRY, MINT, PINK, LEMON, PINK)), (38, 6, 0, (CHERRY, MINT, PINK, LEMON, ICING, MINT))):
        for i in range(k):
            d = row(el, s + 360 * i / k)
            items.append((look(c + d * 1.55, d, i * 25), cols[i]))
    pearls(m, items, 0.75, n=5, tex="goo", ts=0.8)
    for a in (60, 120):
        d = (row(38, a) + Vector((-0.12, 0.05, 0.12))).normalized()
        glint(m, look(c + d * 2.27, d, 0), 0.2, 0.12)
    m.box((0, 1.4, 1.55), (1.15, 0.5, 1.25), LEMON[0], c2=LEMON[1], bevel=0.0, tex="metal")
    pearls(m, [(look((0, 1.65, 1.75), (0, 1, 0)), ICING)], 0.32)


@S.model(tris=500)
def CandyPropMacarons(m):
    m.piece("Body")
    n = 10
    for loc, rot, r, h, c in (((0, 0, 0), (0, 0, 0), 2.7, 2.1, PINK), ((0.25, -0.1, 2.0), (0, 5, 20), 2.35, 1.9, MINT), ((-0.1, 0.05, 3.85), (4, -8, 40), 2.0, 1.75, LEMON)):
        M, rough = place(loc, rot), dict(smooth=False, tex="fur", ts=1.4)
        loft(m, [ring(r * 0.84, 0, n), ring(r, h * 0.2, n)], c, M=M, smooth=True, tex="skin")
        loft(m, [ring(r * 0.99, h * 0.19, n), ring(r * 1.07, h * 0.28, n), ring(r * 0.9, h * 0.37, n)], c, M=M, **rough)
        loft(m, [ring(r * 0.95, h * 0.33, n), ring(r * 0.95, h * 0.55, n)], ICING, M=M, smooth=True, tex="skin")
        loft(m, [ring(r * 0.9, h * 0.51, n), ring(r * 1.07, h * 0.6, n), ring(r * 0.99, h * 0.69, n)], c, M=M, **rough)
        loft(m, [ring(r, h * 0.68, n), ring(r * 0.88, h * 0.86, n), ring(r * 0.5, h * 0.98, n), [(0, 0, h)]], c, M=M, smooth=True, tex="skin")
    cherry(m, (-0.3, 0.1, 5.4), 0.75, n=8)


@S.model(tris=500)
def CandyPropIceCream(m):
    m.piece("Body")
    g = dict(tex="goo", soft="i")
    m.ball((0, 0, 0.25), (2.7, 2.4, 0.42), MINT[0], c2=MINT[1], **g)
    for a, r, s in ((20, 2.5, 0.9), (95, 2.2, 0.8), (165, 2.6, 1.0), (235, 2.3, 0.75), (300, 2.4, 0.95)):
        m.ball((r * math.cos(rad(a)), r * math.sin(rad(a)), 0.2), (s, s, 0.3), MINT[0], c2=MINT[1], **g)
    m.ball((0, 0, 1.25), (2.1, 2.05, 1.5), MINT[0], c2=MINT[1], **g)
    M = place((0.15, -0.1, 2.35), (5, -9, 0)) @ Matrix.Scale(0.9, 4)
    k = 10
    for c in (0, 1):
        verts, faces = [], []
        levels = [(1.75, 0.1), (1.42, 0.95), (1.08, 1.8), (0.72, 2.65), (0.36, 3.4)]
        for j, (r, z) in enumerate(levels):
            verts += ring(r, z, k, start=18 * j)
        for j in range(4):
            for i in range(k):
                if (i + j) % 2 == c:
                    faces.append((j * k + i, j * k + (i + 1) % k, (j + 1) * k + (i + 1) % k, (j + 1) * k + i))
        mesh(m, verts, faces, (BISCUIT, SPONGE)[c], M, tex="skin")
    loft(m, [ring(0.36, 3.4, k, start=72), [(0, 0, 3.75)]], BISCUIT, M=M)
    loft(m, [ring(1.0, -0.1, k), ring(2.0, -0.08, k), ring(2.05, 0.3, k), ring(1.62, 0.42, k)], SPONGE, M=M, tex="skin")
    for i, (a, e) in enumerate(((10, 20), (70, 6), (120, 18), (160, 5), (200, 16), (260, 14), (320, 18))):
        d = Vector((math.cos(rad(a)) * math.cos(rad(e)), math.sin(rad(a)) * math.cos(rad(e)), math.sin(rad(e))))
        p = Vector((0, 0, 1.25)) + Vector((d.x * 2.1, d.y * 2.05, d.z * 1.5))
        loft(m, [ring(0.26, -0.05, 4, start=i * 30), ring(0.17, 0.12, 4, start=i * 30)], CHOCO, top=True, M=look(p, d))


@S.model(tris=500)
def CandyPropGumdrops(m):
    m.piece("Body")
    for x, y, r, h, c, t in ((-0.7, -0.4, 1.8, 2.9, PINK, (0, -3, 0)), (1.75, -0.35, 1.45, 2.1, MINT, (0, 6, 0)), (-2.75, 0.5, 1.15, 1.5, LEMON, (0, -7, 0))):
        gumdrop(m, (x, y, 0), r, h, (c[0], shade(c[0], 1.8)), n=12, rot=t, ts=2.0)
    # candy cane stuck in behind them: rings along a hook, colours by turns
    path = [(0.9 + 0.12 * i, -1.35, 0.2 + 0.78 * i) for i in range(6)]
    cx, cz = path[-1][0] - 0.95, path[-1][2]
    path += [(cx + 0.95 * math.cos(rad(a)), -1.35, cz + 0.95 * math.sin(rad(a))) for a in (45, 90, 135, 185)]
    for c, col in ((0, CHERRY), (1, ICING)):
        verts, faces, k = [], [], 6
        for i in range(c, len(path) - 1, 2):
            b = len(verts)
            for j in (i, i + 1):
                p, d = Vector(path[j]), (Vector(path[min(j + 1, len(path) - 1)]) - Vector(path[max(j - 1, 0)])).normalized()
                u = Vector((0, 1, 0)).cross(d).normalized()
                verts += [tuple(p + (u * math.cos(2 * math.pi * q / k) + Vector((0, 1, 0)) * -math.sin(2 * math.pi * q / k)) * 0.4) for q in range(k)]
            faces += [(b + q, b + q + k, b + (q + 1) % k + k, b + (q + 1) % k) for q in range(k)]
            if i + 2 == len(path):
                faces.append(tuple(b + k + q for q in reversed(range(k))))
        mesh(m, verts, faces, col, smooth=True, tex="goo" if c == 0 else "skin")
    # wrapped sweet in front
    M = place((0.5, 2.3, 0.62), (0, -10, -12))
    swirl(m, [0.55, 1.0], 12, 22, (CHERRY, ICING), M=M, bulge=0.5, rim=[(0.98, -0.3), (0.6, -0.62)], smooth=True)
    for s in (-1, 1):
        fan = [(0.7, 0, 0), (1.35, -0.55, 0.1), (1.95, -0.85, 0.0), (1.8, -0.4, 0.28), (2.15, 0, 0.05), (1.8, 0.4, 0.28), (1.95, 0.85, 0.0), (1.35, 0.55, 0.1)]
        v = [(x * s, y * s, z - 0.1) for x, y, z in fan] + [(1.2 * s, 0, 0.22), (1.2 * s, 0, -0.3)]
        f = [(i, (i + 1) % 8, 8) for i in range(8)] + [((i + 1) % 8, i, 9) for i in range(8)]
        mesh(m, v, f, ROSE, M, tex="cloth")


S.run()
