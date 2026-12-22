"""Station world kit: a working space station. White hull plates, orange safety paint, blue windows and solar cells, hazard stripes.
Straight cut corners everywhere (Cosmic Crater next door is round, pearl and violet).

COLOUR LANGUAGE  ground steel deck     safe tops white with an orange rim     bouncer = hazard frame + cyan gravity pad
                 mover = cargo sled with thrusters   crumble = torn hull plates over sparks   cannon = escape tube
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from mathutils import Euler, Matrix, Vector

S = kit.Set("station_env")

DECK, DECK2 = "#40486C", "#353C60"
DARK, DARK2 = "#2B3154", "#1C2040"
HULL, HULL2 = "#E6EAF3", "#A9B4D2"
GREY, GREY2 = "#A4AFCC", "#6C78A4"
ORG, ORG2 = "#FF7A22", "#D2401E"
YEL, YEL2 = "#FFC62E", "#F08A28"
SKY, SKY2 = "#4FD4FF", "#1F74E8"
CELL, CELL2 = "#2C62E0", "#1C2F9A"
RED, LIME, WHITE = "#FF3B4E", "#7CF26A", "#FFFFFF"


# ------------------------------------------------------------------ helpers
def hexmix(a, b, t):
    pa, pb = ([int(c.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)] for c in (a, b))
    return "#%02X%02X%02X" % tuple(int(round(x + (y - x) * t)) for x, y in zip(pa, pb))


class VCol:
    """A colour per vertex. The kit unpacks part["c"] once per vertex, in order, so this hands out the next one each time."""

    def __init__(self, cols):
        self.cols, self.i = [kit._lin(c) for c in cols], 0

    def __iter__(self):
        c = self.cols[self.i % len(self.cols)]
        self.i += 1
        return iter(c)

    def __getitem__(self, k):
        return sum(c[k] for c in self.cols) / len(self.cols)


def tint(m, cols):
    """Paint the last shape per vertex. cols = list in vertex order, or a function of the vertex position."""
    part = m.pieces[m.current]["parts"][-1]
    if callable(cols):
        cols = [cols(v.co) for v in part["ob"].data.vertices]
    part["c"] = VCol(cols)


def at(loc=(0, 0, 0), rot=(0, 0, 0)):
    return Matrix.Translation(Vector(loc)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4()


def side(az, dist, z=0.0):
    """Drawing board on a wall that faces az (0 = +Y, 90 = +X): x = right for the viewer, y = up, z = out."""
    a = math.radians(az)
    n = Vector((math.sin(a), math.cos(a), 0))
    u = Vector((0, 0, 1))
    M = Matrix((u.cross(n), u, n)).transposed().to_4x4()
    M.translation = n * dist + u * z
    return M


def rr(w, d, ch):
    """Rectangle with cut corners, 8 points (4 when ch is 0), counter-clockwise."""
    x, y = w / 2, d / 2
    if ch <= 0:
        return [(x, -y), (x, y), (-x, y), (-x, -y)]
    return [(x, -y + ch), (x, y - ch), (x - ch, y), (-x + ch, y), (-x, y - ch), (-x, -y + ch), (-x + ch, -y), (x - ch, -y)]


def ngon(r, n, turn=0.5):
    return [(r * math.cos(2 * math.pi * (i + turn) / n), r * math.sin(2 * math.pi * (i + turn) / n)) for i in range(n)]


def _place(m, bm, cols, want, **kw):
    """Add a mesh whose sides are cut apart (so its UV strips pack tightly) and make every face look the way it should."""
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), "#FFFFFF", **kw)
    tint(m, cols)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    bm = bmesh.new()
    bm.from_mesh(me)
    for f, n in zip(bm.faces, want):
        f.normal_update()
        if f.normal.dot(n) < 0:
            f.normal_flip()
    bm.to_mesh(me)
    bm.free()


def _normals(bm, sign=1):
    for f in bm.faces:
        f.normal_update()
    return [f.normal * sign for f in bm.faces]


def loft(m, rings, M=Matrix(), mid=None, cap=True, floor=True, **kw):
    """Stack of outlines [(points, z, colour)], one colour per ring, blended in between. mid = colour of the top's centre.
    A 4th entry on a ring is the colour that starts above it: a sharp painted line instead of a blend."""
    bm, cols, n = bmesh.new(), [], len(rings[0][0])
    col = lambda r, i: r[2][i % n] if isinstance(r[2], list) else r[2]
    vert = lambda r, i: bm.verts.new(M @ Vector((*r[0][i % n], r[1])))
    for i in range(n):
        prev = None
        for r in rings:
            row = [vert(r, i), vert(r, i + 1)]
            cols += [col(r, i), col(r, i + 1)]
            if prev:
                bm.faces.new((prev[0], prev[1], row[1], row[0]))
            if len(r) > 3:
                row = [vert(r, i), vert(r, i + 1)]
                cols += [r[3], r[3]]
            prev = row
    if floor:
        bm.faces.new([vert(rings[0], i) for i in range(n)][::-1])
        cols += [col(rings[0], i) for i in range(n)]
    if cap:
        top = [vert(rings[-1], i) for i in range(n)]
        cols += [col(rings[-1], i) for i in range(n)]
        if mid:
            v = bm.verts.new(sum((t.co for t in top), Vector()) / n)
            cols.append(mid)
            for i in range(n):
                bm.faces.new((top[i], top[(i + 1) % n], v))
        else:
            bm.faces.new(top)
    kw.setdefault("tex", "metal")
    _place(m, bm, cols, _normals(bm), **kw)


def loop(m, rings, M=Matrix(), **kw):
    """Closed tube of outlines [(points, z, colour)]: edge strips, frames, coils. The last ring joins the first."""
    bm, cols, n = bmesh.new(), [], len(rings[0][0])
    out = 0
    for i in range(n):
        rows = [[bm.verts.new(M @ Vector((*r[0][k % n], r[1]))) for k in (i, i + 1)] for r in rings]
        cols += [r[2] for r in rings for _ in (0, 1)]
        c = sum((v.co for row in rows for v in row), Vector()) / (2 * len(rows))
        for a, b in zip(rows, rows[1:] + rows[:1]):
            f = bm.faces.new((a[0], a[1], b[1], b[0]))
            f.normal_update()
            out += f.normal.dot(f.calc_center_median() - c)
    kw.setdefault("tex", "glow")
    _place(m, bm, cols, _normals(bm, 1 if out > 0 else -1), **kw)


def sheet(m, polys, M=Matrix(), lift=0.05, sink=0.06, **kw):
    """Flat painted shapes facing local +Z. polys = [(points, colour or one colour per point)]. No visible backs."""
    bm, cols = bmesh.new(), []
    for z in (lift, -sink):
        for pts, c in polys:
            bm.faces.new([bm.verts.new(M @ Vector((x, y, z))) for x, y in pts])
            cols += c if isinstance(c, list) else [c] * len(pts)
    kw.setdefault("tex", "glow")
    m._add(bm, (0, 0, 0), (0, 0, 0), "#FFFFFF", smooth=False, **kw)
    tint(m, cols)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    up = M.to_3x3() @ Vector((0, 0, 1))
    bm = bmesh.new()
    bm.from_mesh(me)
    for i, f in enumerate(bm.faces):
        f.normal_update()
        if (f.normal.dot(up) > 0) != (i < len(polys)):
            f.normal_flip()
    bm.to_mesh(me)
    bm.free()


def rect(x, y, w, h, c, turn=0):
    a = math.radians(turn)
    ca, sa = math.cos(a), math.sin(a)
    return ([(x + p * ca - q * sa, y + p * sa + q * ca) for p, q in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))], c)


def band(outer, inner, co, ci=None):
    """Flat ring between two outlines, as polys for sheet()."""
    n, ci = len(outer), ci or co
    return [([outer[i], outer[(i + 1) % n], inner[(i + 1) % n], inner[i]], [co, co, ci, ci]) for i in range(n)]


def chevron(x, y, w, h, t, c, turn=0):
    """Arrow stripe pointing along local +y, as two polys. t = stroke."""
    a = math.radians(turn)
    ca, sa = math.cos(a), math.sin(a)
    return [([(x + p * ca - q * sa, y + p * sa + q * ca) for p, q in pts], c) for pts in
            ([(0, h / 2 - t), (0, h / 2), (-w / 2, -h / 2), (-w / 2, -h / 2 - t)][::-1], [(0, h / 2 - t), (w / 2, -h / 2 - t), (w / 2, -h / 2), (0, h / 2)])]


def box(m, M, loc, size, c, rot=(0, 0, 0), **kw):
    kw.setdefault("tex", "metal")
    kw.setdefault("bevel", 0)
    w = M @ at(loc, rot)
    m.box(tuple(w.translation), size, c, rot=tuple(math.degrees(a) for a in w.to_euler()), **kw)


def pipe(m, pts, r, c, sides=6, **kw):
    """Bent pipe that does not twist (the kit's tube pinches where it turns to straight up)."""
    P = [Vector(p) for p in pts]
    bm, rows, x, last = bmesh.new(), [], None, None
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        x = d.orthogonal().normalized() if x is None else last.rotation_difference(d) @ x
        x = (x - d * x.dot(d)).normalized()
        last, y = d, d.cross(x)
        rows.append([bm.verts.new(p + (x * math.cos(2 * math.pi * j / sides) + y * math.sin(2 * math.pi * j / sides)) * r) for j in range(sides)])
    for a, b in zip(rows, rows[1:]):
        for j in range(sides):
            bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    kw.setdefault("tex", "metal")
    m._add(bm, (0, 0, 0), (0, 0, 0), c, **kw)


def shatter(w, seeds, gap):
    """Cut a w x w square into cells round the seeds, with a gap between them."""
    cells = []
    for i, a in enumerate(seeds):
        poly = [Vector(p) for p in rr(w, w, 0)]
        for j, b in enumerate(seeds):
            if i == j:
                continue
            d = Vector(b) - Vector(a)
            k = (Vector(a) + Vector(b)).dot(d) / 2 - gap / 2 * d.length
            new = []
            for p, q in zip(poly, poly[1:] + poly[:1]):
                fp, fq = p.dot(d) - k, q.dot(d) - k
                if fp <= 0:
                    new.append(p)
                if (fp < 0) != (fq < 0):
                    new.append(p + (q - p) * (fp / (fp - fq)))
            poly = new
        cells.append([p for p, q in zip(poly, poly[1:] + poly[:1]) if (p - q).length > 0.12])
    return cells


def frond(m, base, tip, lift, w, c0, c1, c2):
    """Bent palm leaf with a triangular section: three faces, closed, pointed."""
    b, t = Vector(base), Vector(tip)
    ctrl = (b + t) / 2 + Vector((0, 0, lift * 2))
    bm, rows, cols = bmesh.new(), [], []
    shape = (0.3, 0.95, 1.0, 0.72, 0.0)
    for i, f in enumerate(shape):
        k = i / (len(shape) - 1)
        p = b * (1 - k) ** 2 + ctrl * 2 * k * (1 - k) + t * k * k
        d = ((ctrl - b) * (1 - k) + (t - ctrl) * k).normalized()
        s = d.cross(Vector((0, 0, 1))).normalized()
        n = s.cross(d).normalized()
        c = hexmix(c0, c1, k)
        if f == 0:
            rows.append([bm.verts.new(p)])
            cols.append(c1)
        else:
            rows.append([bm.verts.new(q) for q in (p + n * 0.14, p + s * w / 2 * f - n * 0.3 * f, p - s * w / 2 * f - n * 0.3 * f)])
            cols += [hexmix(c, "#FFFFFF", 0.35), c, c]
    for a, e in zip(rows, rows[1:]):
        for j in range(3):
            q = list(dict.fromkeys([a[j], a[(j + 1) % 3], e[(j + 1) % len(e)], e[j % len(e)]]))
            bm.faces.new(q)
    bm.faces.new(rows[0])
    m._add(bm, (0, 0, 0), (0, 0, 0), "#FFFFFF", tex="leaf", c2=c2, smooth=False)
    tint(m, cols)


def unshade(z, height, c):
    """The kit paints low parts darker and cooler. Undo it, so stacked pieces meet in the same colour."""
    s = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(min(max((x - a) / (b - a), 0), 1))
    lit = 0.4 * s(z / height, -0.05, 1.0) + 0.6 * s(0, -0.7, 0.95)
    k = s(lit, 0.12, 0.62)
    v = [x / (1 - (1 - k) * 0.55 * (1 - y)) for x, y in zip(kit._lin(c), (0.42, 0.36, 0.78))]
    return "#%02X%02X%02X" % tuple(int(round(255 * min(1, 1.055 * x ** (1 / 2.4) - 0.055 if x > 0.0031308 else x * 12.92))) for x in v)


def rad(a):
    return math.radians(a)


def circle(r, n, start=0.0, sx=1.0, sy=1.0):
    return [(r * math.cos(rad(start) + 2 * math.pi * i / n) * sx, r * math.sin(rad(start) + 2 * math.pi * i / n) * sy) for i in range(n)]


def star(r, k=0.45, n=5, start=90.0):
    return [((r if i % 2 == 0 else r * k) * math.cos(rad(start + 180 / n * i)), (r if i % 2 == 0 else r * k) * math.sin(rad(start + 180 / n * i))) for i in range(n * 2)]


def wedge(r0, r1, a0, a1, seg=2, gap=0.0, sx=1.0, sy=1.0):
    """Outline of one slice of a ring; gap = width of the straight groove it leaves to its neighbours."""
    def row(r):
        g = math.degrees(gap / 2 / r)
        return [rad(a0 + g + (a1 - a0 - 2 * g) * i / seg) for i in range(seg + 1)]
    out = [(r1 * math.cos(a) * sx, r1 * math.sin(a) * sy) for a in row(r1)]
    return out + [(r0 * math.cos(a) * sx, r0 * math.sin(a) * sy) for a in reversed(row(r0))]


def move(pts, dx=0.0, dy=0.0, turn=0.0, k=1.0):
    c, s = math.cos(rad(turn)), math.sin(rad(turn))
    return [((x * c - y * s) * k + dx, (x * s + y * c) * k + dy) for x, y in pts]


def shrink(pts, d):
    """Move every edge of a counter-clockwise outline inwards by d."""
    out = []
    for i in range(len(pts)):
        a, b, c = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % len(pts)])
        e, f = (b - a).normalized(), (c - b).normalized()
        n1, n2 = Vector((-e.y, e.x)), Vector((-f.y, f.x))
        k = n1 + n2
        out.append(tuple(b + k * (d / max(0.35, 1 + n1.dot(n2)))))
    return out


def prism(m, pts, z0, z1, color, bevel=0.0, base=0.0, loc=(0, 0, 0), rot=(0, 0, 0), **kw):
    """Slab with the outline pts seen from above. bevel = chamfer of the top edge, base = how much smaller the bottom is."""
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) < 0:
        pts = pts[::-1]
    levels = [(shrink(pts, base) if base else pts, z0), (pts, z1 - bevel)] + ([(shrink(pts, bevel), z1)] if bevel else [])
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, z)) for x, y in p] for p, z in levels]
    n = len(pts)
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bm.normal_update()  # new faces have no normal yet, and hollow outlines triangulate wrongly without one
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    kw.setdefault("smooth", False)
    return m._add(bm, loc, rot, color, **kw)


def top(z, turn=0):
    """Drawing board on a flat top at height z: x = right and y = away for someone looking from the front (+Y)."""
    return at((0, 0, z), (0, 0, 180 + turn))


def slope(x, p, q):
    """Drawing board on a wall that runs from p to q, both (y, z), p the lower one. x right for the viewer, y up the wall, z out."""
    a, b = Vector((0, *p)), Vector((0, *q))
    u = (b - a).normalized()
    r = Vector((-1, 0, 0))
    M = Matrix((r, u, r.cross(u))).transposed().to_4x4()
    M.translation = (a + b) / 2 + Vector((x, 0, 0))
    return M


def along(a, b):
    """Local space that starts at a with +Z towards b."""
    a, b = Vector(a), Vector(b)
    return Matrix.Translation(a) @ (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()


X = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0))).to_4x4()  # outlines drawn in (y, z), pulled along x


def orb(m, p, r, c, n=8, M=Matrix(), **kw):
    """Cheap ball: n sides, 4 bands."""
    r = r if hasattr(r, "__len__") else (r, r)
    k = [(math.sin(rad(a)) * r[0], -math.cos(rad(a)) * r[1]) for a in (0, 45, 90, 135, 180)]
    w = M @ at(p)
    kw.setdefault("tex", "skin")
    m.lathe(tuple(w.translation), k, c, rot=tuple(math.degrees(a) for a in w.to_euler()), sides=n, **kw)


def hull(m, w, d, ch, z, low, c=ORG, c2=ORG2, inner=1.5, M=Matrix(), plate=HULL):
    """Deck slab: painted rim, white flat top at height z."""
    o = lambda k: rr(w - k, d - k, max(ch - k * 0.3, 0.2))
    loft(m, [(o(0.7), low, hexmix(c, DARK, 0.55)), (o(0), low + 0.3, c), (o(0), z - 0.36, c), (o(0.6), z - 0.04, hexmix(c, WHITE, 0.35))], M, c2=c2)
    sheet(m, [(o(inner), plate)], M @ top(z - 0.04), lift=0.04, tex="metal", c2=HULL2, ts=1.2)


def hazard(x0, x1, y, h, n, a=YEL, b=DARK, lean=0.5):
    """Slanted warning stripes in a strip centred on y, as polys."""
    s = (x1 - x0) / n
    out = [([(x0, y - h / 2), (x1, y - h / 2), (x1, y + h / 2), (x0, y + h / 2)], a)]
    return out, [([(x0 + s * i + s * 0.02, y - h / 2), (x0 + s * (i + 0.5), y - h / 2), (min(x0 + s * (i + 0.5) + lean * s, x1), y + h / 2), (x0 + s * i + lean * s, y + h / 2)], b) for i in range(n)]


def stripes(m, M, x0, x1, y, h, n, a=YEL, b=DARK, lift=0.05):
    p, q = hazard(x0, x1, y, h, n, a, b)
    sheet(m, p, M, lift=lift, tex="metal", c2=YEL2)
    sheet(m, q, M, lift=lift + 0.035, tex="plain")


def cells(m, M, w, h, nx, ny, frame=HULL, thick=0.3, back=True):
    """Solar panel in the local x/y plane, facing +z."""
    loft(m, [(rr(w, h, 0), -thick, GREY2), (rr(w, h, 0), 0, frame)], M, c2=HULL2)
    sx, sy = (w - 0.3) / nx, (h - 0.3) / ny
    polys = []
    for i in range(nx):
        for j in range(ny):
            p, _ = rect((i - (nx - 1) / 2) * sx, (j - (ny - 1) / 2) * sy, sx - 0.14, sy - 0.14, None)
            polys.append((p, [CELL2, CELL, "#4C8CFF", CELL]))
    sheet(m, polys, M, lift=0.05, tex="plain")


def porthole(m, M, r, view="space", n=8, ring=ORG):
    """Round window: painted ring and glass, flat, with a small view."""
    sheet(m, [(ngon(r, n), ring)], M, lift=0.05, tex="metal", c2=ORG2)
    sheet(m, [(ngon(r * 0.76, n), ["#2A6BE0", "#2A6BE0", "#2A6BE0", SKY, SKY, SKY, "#2A6BE0", "#2A6BE0"][:n] if view != "space" else "#1B2468")], M, lift=0.09, tex="glow")
    if view == "space":
        sheet(m, [(move(ngon(r * 0.34, 7), -0.12 * r, -0.12 * r), "#FF9A5A"), rect(0.36 * r, 0.34 * r, 0.14 * r, 0.14 * r, WHITE, 45), rect(-0.42 * r, 0.36 * r, 0.1 * r, 0.1 * r, WHITE, 45)], M, lift=0.13, tex="glow")
    else:
        sheet(m, [([(-0.5 * r, 0.1 * r), (-0.32 * r, 0.02 * r), (0.12 * r, 0.52 * r), (-0.08 * r, 0.6 * r)], "#D6F6FF")], M, lift=0.13, tex="glow")


def strut(m, a, b, w0, w1, c, c2, d0=None, d1=None, ch=0.0, tex="metal"):
    """Beam from a to b, tapering from w0 to w1."""
    L = (Vector(b) - Vector(a)).length
    loft(m, [(rr(w0, d0 or w0, ch), 0, c), (rr(w1, d1 or w1, ch), L, c)], along(a, b), c2=c2, tex=tex)


def drum(m, p, axis, r, h, c, c2, n=8, cap=None):
    """Joint: a short cylinder centred on p along an axis."""
    a = Vector(axis).normalized()
    M = along(Vector(p) - a * h / 2, Vector(p) + a * h / 2)
    loft(m, [(ngon(r * 0.86, n), 0, cap or c), (ngon(r, n), h * 0.16, c), (ngon(r, n), h * 0.84, c), (ngon(r * 0.86, n), h, cap or c)], M, c2=c2)


# ------------------------------------------------------------------ ground
@S.model(tris=300, res=1024)
def StationTile(m):
    """Steel deck: four plates, a floor hatch, a grille. Dim seams, one worn orange mark."""
    m.piece("Body")
    look = dict(tex="bone", c2=DECK2, ts=2.4)
    sq = lambda w: rr(w, w, 0)
    loft(m, [(sq(32), 0, DECK), (sq(32), 1.86, DECK), (sq(31.72), 2.0, DECK), (sq(31.0), 2.0, DECK)], mid=DECK, **look)
    T = top(2)
    seam, hi, rust = "#2E3558", "#566090", "#8A5A50"
    # half a seam on every edge, so neighbours share one
    polys = [(p, seam) for p, _ in band(rr(31.5, 31.5, 0), rr(31.05, 31.05, 0), seam)]
    polys += [rect(0, s * 9.3, 0.42, 12.4, seam) for s in (-1, 1)] + [rect(s * 9.3, 0, 12.4, 0.42, seam) for s in (-1, 1)]
    sheet(m, polys, T, lift=0.03, tex="plain")
    sheet(m, [rect(sx * x, sy * y, 0.55, 0.55, hi, 45) for sx in (-1, 1) for sy in (-1, 1) for x, y in ((14.3, 14.3), (1.6, 14.3), (14.3, 1.6))], T, lift=0.05, tex="plain")
    # hatch
    loft(m, [(rr(6.6, 6.6, 1.9), 1.95, seam), (rr(6.6, 6.6, 1.9), 2.08, "#505A88"), (rr(6.2, 6.2, 1.8), 2.16, "#505A88")], tex="metal", c2=DECK2, ts=1.6)
    H = top(2.16)
    sheet(m, band(ngon(2.35, 10), ngon(1.95, 10), seam), H, lift=0.03, tex="plain")
    sheet(m, [rect(0, 0, 2.6, 0.5, "#6A76A8", 45), rect(0, 0, 2.6, 0.5, "#6A76A8", -45)], H, lift=0.05, tex="plain")
    sheet(m, [rect(x * 2.6, y * 2.6, 0.7, 0.3, rust, 45 if x * y < 0 else -45) for x in (-1, 1) for y in (-1, 1)], H, lift=0.03, tex="plain")
    # lighter plate, grille, worn arrow, warning strip
    sheet(m, [(move(rr(9.5, 8.5, 1.2), -8.7, 8.8), "#49527A")], T, lift=0.03, tex="bone", c2=DECK, ts=2.4)
    sheet(m, [(move(rr(6.4, 4.4, 0.5), 9.2, 8.8), seam)], T, lift=0.03, tex="plain")
    sheet(m, [rect(6.9 + 0.92 * i, 8.8, 0.42, 3.6, "#525C8A") for i in range(6)], T, lift=0.06, tex="plain")
    sheet(m, chevron(-8.8, -7.4, 3.4, 1.5, 0.9, rust) + chevron(-8.8, -9.2, 3.4, 1.5, 0.9, "#6A5064"), T, lift=0.04, tex="metal", c2=DECK)
    _, q = hazard(5.4, 12.8, -8.6, 1.0, 6, b=rust, lean=0.6)
    sheet(m, q, T, lift=0.04, tex="metal", c2=DECK)


# ------------------------------------------------------------------ pillars
@S.model(tris=500)
def StationCap(m):
    m.piece("Body")
    loft(m, [(rr(8.8, 8.8, 2.2), 0, DARK), (rr(8.8, 8.8, 2.2), 0.7, DARK), (rr(10.6, 10.6, 2.6), 1.45, GREY2)], c2=DARK2)
    hull(m, 12, 12, 2.8, 3, 1.3)
    for k in range(4):
        F = side(90 * k, 6.0, 2.05)
        sheet(m, [rect(x, 0, 1.0, 0.42, SKY) for x in (-1.6, 0, 1.6)], F, lift=0.05, tex="glow")
        a = rad(45 + 90 * k)
        box(m, at((math.cos(a) * 5.35, math.sin(a) * 5.35, 0.95), (0, 0, 45 + 90 * k)), (0, 0, 0), (1.0, 1.5, 1.5), HULL, taper=(1.3, 1), c2=HULL2)
    T = top(3)
    seam = "#9AA6C8"
    sheet(m, [rect(0, s * 3.95, 0.2, 2.5, seam) for s in (-1, 1)] + [rect(s * 3.95, 0, 2.5, 0.2, seam) for s in (-1, 1)], T, lift=0.03, tex="plain")
    for k in range(4):  # orange corner marks and bolts
        K = T @ at(rot=(0, 0, 45 + 90 * k))
        sheet(m, [([(5.0, -1.45), (5.75, -0.8), (5.75, 0.8), (5.0, 1.45)], ORG), rect(4.3, 0, 0.42, 0.42, GREY2)], K, lift=0.03, tex="metal", c2=ORG2)
    # docking hatch in the middle, flush
    sheet(m, [(ngon(2.75, 12), GREY2)], T, lift=0.03, tex="metal", c2=DARK)
    sheet(m, [(ngon(2.45, 12), HULL)], T, lift=0.05, tex="metal", c2=HULL2)
    sheet(m, band(ngon(2.45, 12), ngon(1.75, 12), ORG), T, lift=0.08, tex="metal", c2=ORG2)
    sheet(m, [rect(0, 0, 2.5, 0.42, GREY2, 45), rect(0, 0, 2.5, 0.42, GREY2, -45), (ngon(0.55, 8), SKY)], T, lift=0.09, tex="plain")


@S.model(tris=250)
def StationColumn(m):
    """Hull module: white, one orange belt, a window on each side. Dark coupling rings top and bottom meet as one."""
    m.piece("Body")
    H = 8
    u = lambda z, c: unshade(z, H, c)
    o = lambda w: rr(w, w, w * 0.27)
    loft(m, [(o(8.4), 0, u(0, DARK)), (o(8.4), 0.5, u(0.5, DARK), u(0.5, HULL)), (o(9), 0.8, u(0.8, HULL)), (o(9), 1.9, u(1.9, HULL), u(1.9, ORG)), (o(9), 2.7, u(2.7, ORG), u(2.7, HULL)),
             (o(9), 7.2, u(7.2, HULL)), (o(8.4), 7.5, u(7.5, HULL), u(7.5, DARK)), (o(8.4), 8, u(8, DARK))], c2="#7C88B2")
    for k in range(4):
        porthole(m, side(90 * k, 4.5, 4.9), 1.35, "space" if k % 2 == 0 else "glass", ring=GREY2)
        F = side(45 + 90 * k, 4.5 * math.sqrt(2) - 9 * 0.27 / math.sqrt(2), 5.0)
        sheet(m, [rect(0, 0, 1.0, 3.2, u(5, GREY))], F, lift=0.05, tex="metal", c2=GREY2)


@S.model(tris=800)
def StationTower(m):
    """Control tower: a belt of lit windows under the landing deck, masts and dishes on the corners."""
    m.piece("Body")
    o = lambda w: rr(w, w, w * 0.23)
    loft(m, [(o(10.2), 0, DARK), (o(10.2), 0.6, DARK, HULL), (o(10.2), 1.7, HULL, DARK), (o(12.3), 3.7, DARK, HULL), (o(12.8), 4.2, HULL)], c2=HULL2)
    for k in range(4):  # leaning glass
        F = slope(0, (5.1, 1.7), (6.15, 3.7))
        R = at(rot=(0, 0, -90 * k)) @ F
        sheet(m, [([(x - 0.72, -0.85), (x + 0.72, -0.85), (x + 0.78, 0.85), (x - 0.78, 0.85)], [SKY2, SKY2, "#9BECFF", "#9BECFF"]) for x in (-2.0, 0, 2.0)], R, lift=0.06, tex="glow")
        C = at(rot=(0, 0, -45 - 90 * k)) @ slope(0, (5.1 * math.sqrt(2) - 10.2 * 0.23 / math.sqrt(2), 1.7), (6.15 * math.sqrt(2) - 12.3 * 0.23 / math.sqrt(2), 3.7))
        sheet(m, [rect(0, 0, 2.2, 1.6, [YEL2, YEL2, "#FFE9A0", "#FFE9A0"])], C, lift=0.06, tex="glow")
        stripes(m, side(90 * k, 5.1, 1.15), -2.6, 2.6, 0, 0.55, 5)
    hull(m, 14, 14, 3.2, 6, 4.1)
    for k in range(4):
        sheet(m, [rect(x, 0, 0.5, 0.5, YEL if x else WHITE) for x in (-2.4, 0, 2.4)], side(90 * k, 7.0, 5.1), lift=0.05, tex="glow")
    T = top(6)
    # landing mark: ring, four arrows inwards, a ringed planet
    sheet(m, [(ngon(4.3, 16), ORG)], T, lift=0.03, tex="metal", c2=ORG2)
    sheet(m, [(ngon(3.7, 16), "#33407E")], T, lift=0.06, tex="skin", c2="#2A3068")
    sheet(m, [(ngon(1.75, 12), SKY)], T, lift=0.09, tex="skin", c2=SKY2)
    P = T @ at(rot=(0, 0, 24))
    e = lambda a, b: circle(1, 14, 0, a, b)
    sheet(m, band(e(3.2, 1.05), e(2.45, 0.6), WHITE), P, lift=0.12, tex="plain")
    sheet(m, [([(1.75 * math.cos(rad(30 * i)), 1.75 * math.sin(rad(30 * i))) for i in range(7)], "#7FE0FF")], P, lift=0.15, tex="skin", c2=SKY)  # upper half again, in front of the ring
    sheet(m, [rect(-1.9, 2.2, 0.32, 0.32, WHITE, 45), rect(2.3, 1.5, 0.24, 0.24, WHITE, 45), rect(0.9, -2.7, 0.28, 0.28, YEL, 45)], T, lift=0.09, tex="plain")
    for k in range(4):
        sheet(m, chevron(0, 5.0, 1.7, 0.6, 0.42, GREY2, 180), T @ at(rot=(0, 0, 90 * k)), lift=0.03, tex="plain")
        a = 45 + 90 * k
        M = at(rot=(0, 0, a)) @ at((7.35, 0, 0))
        loft(m, [(rr(1.0, 1.4, 0.25), 3.6, DARK), (rr(1.7, 2.2, 0.4), 4.7, GREY2), (rr(1.7, 2.2, 0.4), 6.4, HULL), (rr(1.2, 1.6, 0.3), 6.8, HULL)], M, c2=HULL2)
        if k % 2:
            loft(m, [(ngon(0.24, 5), 6.7, GREY2), (ngon(0.18, 5), 8.2, HULL)], M, c2=GREY2)
            loft(m, [(ngon(0.42, 6), 8.0, RED), (ngon(0.42, 6), 8.6, "#FF9AA0")], M, tex="glow")
        else:
            D = M @ at((0, 0, 7.2), (0, 0, 90 - a)) @ at(rot=(-38, 0, 0))
            loft(m, [(ngon(0.4, 9), -0.45, GREY2), (ngon(1.35, 9), 0.45, HULL), (ngon(1.25, 9), 0.55, WHITE), (ngon(0.3, 9), 0.1, GREY)], D, c2=HULL2)
            loft(m, [(ngon(0.2, 5), 0.0, ORG), (ngon(0.2, 5), 0.8, "#FFB27A")], D, tex="glow")


# ------------------------------------------------------------------ gameplay pieces
@S.model(tris=500)
def StationBouncer(m):
    """Gravity pad: a cyan plate that floats in a hazard frame."""
    m.piece("Body")
    o = lambda k: rr(8 - k, 8 - k, 1.7 - k * 0.3)
    loft(m, [(o(0.6), 0, DARK), (o(0), 0.3, GREY2), (o(0), 1.1, GREY), (o(0.5), 1.4, HULL)], c2=GREY2)
    T = top(1.4)
    for k in range(4):
        stripes(m, T @ at(rot=(0, 0, 90 * k)), -2.3, 2.3, 3.33, 0.62, 5, lift=0.04)
        sheet(m, [rect(x, 0, 0.9, 0.32, SKY) for x in (-1.3, 0, 1.3)], side(90 * k, 4.0, 0.7), lift=0.05)
        M = at(rot=(0, 0, 45 + 90 * k)) @ at((4.35, 0, 0))
        loft(m, [(rr(1.0, 1.7, 0.2), 0.2, ORG2), (rr(1.2, 1.9, 0.25), 1.5, ORG), (rr(0.7, 1.2, 0.2), 2.05, "#FFB27A")], M, c2=ORG2)
    sheet(m, [(ngon(2.95, 12), DARK2)], T, lift=0.05, tex="plain")
    m.piece("Extra", joint=(0, 0, 1.3))
    loft(m, [(ngon(1.5, 12), 1.0, SKY2), (ngon(1.5, 12), 1.9, SKY)], tex="glow")
    loft(m, [(ngon(2.3, 12), 1.8, GREY2), (ngon(2.85, 12), 2.1, HULL), (ngon(2.85, 12), 2.5, HULL), (ngon(2.55, 12), 2.75, WHITE)], c2=HULL2)
    U = top(2.75)
    sheet(m, [(ngon(2.3, 12), SKY2)], U, lift=0.04, tex="skin", c2="#2454C8")
    sheet(m, band(ngon(2.3, 12), ngon(1.95, 12), SKY, "#A8F0FF"), U, lift=0.08)
    sheet(m, chevron(0, 0.5, 2.2, 0.95, 0.6, WHITE) + chevron(0, -0.55, 2.2, 0.95, 0.6, "#A8F0FF"), U, lift=0.09)


@S.model(tris=400)
def StationMover(m):
    """Cargo sled: thrusters at both ends, gas tanks below."""
    m.piece("Body")
    hull(m, 12, 8, 1.7, 2, 0.95, inner=1.4)
    for s in (-1, 1):
        L = along((-3.6, s * 2.2, 0.62), (3.6, s * 2.2, 0.62))
        loft(m, [(ngon(0.4, 7), 0, GREY), (ngon(0.62, 7), 0.4, HULL), (ngon(0.62, 7), 6.8, HULL), (ngon(0.4, 7), 7.2, GREY)], L, c2=HULL2)
        for y in (-2.1, 2.1):
            N = along((s * 5.0, y, 1.0), (s * 6.15, y, 0.8))
            loft(m, [(ngon(0.4, 7), 0, DARK), (ngon(0.72, 7), 0.95, GREY2), (ngon(0.72, 7), 1.05, SKY), (ngon(0.35, 7), 1.35, "#D6F8FF")], N, tex="metal", c2=GREY2)
    T = top(2)
    sheet(m, [rect(x, 0, 0.18, 6.4, "#9AA6C8") for x in (-1.55, 1.55)], T, lift=0.03, tex="plain")
    for s in (-1, 1):
        sheet(m, chevron(s * 4.1, 0, 3.4, 1.15, 0.8, ORG, -90 * s) + chevron(s * 2.75, 0, 3.4, 1.15, 0.8, "#FFA868", -90 * s), T, lift=0.04, tex="metal", c2=ORG2)
        stripes(m, T, -1.35, 1.35, s * 2.75, 0.6, 4, lift=0.03)
    sheet(m, band(rr(1.7, 1.7, 0.5), rr(1.05, 1.05, 0.3), GREY2), T, lift=0.04, tex="plain")


def crack(outline, seeds, gap):
    """Cut an outline into cells round the seeds, with a gap between them."""
    cs = []
    for i, a in enumerate(seeds):
        poly = [Vector(p) for p in outline]
        for j, b in enumerate(seeds):
            if i == j:
                continue
            d = Vector(b) - Vector(a)
            k = (Vector(a) + Vector(b)).dot(d) / 2 - gap / 2 * d.length
            new = []
            for p, q in zip(poly, poly[1:] + poly[:1]):
                fp, fq = p.dot(d) - k, q.dot(d) - k
                if fp <= 0:
                    new.append(p)
                if (fp < 0) != (fq < 0):
                    new.append(p + (q - p) * (fp / (fp - fq)))
            poly = new
        cs.append([p for p, q in zip(poly, poly[1:] + poly[:1]) if (p - q).length > 0.12])
    return cs


@S.model(tris=350)
def StationCrumble(m):
    """Torn hull plates over burning wires."""
    m.piece("Body")
    loft(m, [(rr(6.6, 6.6, 1.2), 0, "#6A1626"), (rr(7.2, 7.2, 1.2), 0.5, "#E0381E"), (rr(7.0, 7.0, 1.2), 1.35, "#FF7A1E")], mid="#FFE680", tex="glow")
    seeds = [(-2.6, 2.4), (0.6, 2.8), (3.0, 1.5), (-0.6, 0.3), (-3.1, -0.6), (1.7, -0.9), (-1.6, -2.9), (1.2, -3.2)]
    cs = [HULL, "#F4F6FB", ORG, HULL, ORG, "#F4F6FB", "#F4F6FB", HULL]
    for i, (poly, c) in enumerate(zip(crack(rr(7.9, 7.9, 1.5), seeds, 0.5), cs)):
        q = [tuple(p) for p in poly]
        mid = sum(poly, Vector((0, 0))) / len(poly)
        z = 2.0 - (0.0, 0.08, 0.04)[i % 3]
        sh = lambda k: [tuple(mid + (Vector(p) - mid) * k) for p in q]
        c2 = ORG2 if c == ORG else GREY2
        loft(m, [(sh(0.94), 0.7 - 0.15 * (i % 2), GREY2 if c != ORG else ORG2), (sh(1), z - 0.18, hexmix(c, c2, 0.3)), (sh(0.9), z, c)], tex="metal", c2=c2)
        t = (Vector(q[1]) - mid) * 0.9  # tear running in from a corner
        n = Vector((-t.y, t.x)).normalized()
        zig = [(1.0, 0, 0.2), (0.66, 0.24, 0.16), (0.36, -0.18, 0.12), (-0.1, 0.12, 0.03)]
        pts = [(mid + t * f + n * a, w) for f, a, w in zig]
        sheet(m, [([tuple(a - n * w), tuple(b - n * v), tuple(b + n * v), tuple(a + n * w)], "#3A1A3A") for (a, w), (b, v) in zip(pts, pts[1:])], at((0, 0, z)), lift=0.03, tex="plain")
    for x, y, z, w, c in ((3.5, -3.3, 1.5, 0.6, YEL), (3.0, -3.8, 0.8, 0.5, HULL), (3.95, -2.6, 0.9, 0.5, ORG)):
        m.box((x, y, z), (w, w, w), c, rot=(20, 30, 10), bevel=0, tex="glow")


@S.model(tris=800)
def StationCannon(m):
    """Escape tube: climb in, the ring lights count you out."""
    m.piece("Body")
    o = lambda k: rr(7 - k, 7 - k, 1.7 - k * 0.3)
    loft(m, [(o(0.4), 0, DARK), (o(0), 0.3, GREY2), (o(0), 0.75, GREY), (o(0.5), 1.0, HULL)], c2=GREY2)
    for k in range(4):
        stripes(m, side(90 * k, 3.5, 0.52), -1.6, 1.6, 0, 0.36, 4)
    loft(m, [(ngon(2.5, 10), 0.95, DARK), (ngon(2.0, 10), 1.6, GREY2)], c2=DARK2)
    P = Vector((0, -0.4, 3.6))
    for s in (-1, 1):
        w = [(-1.9, 0.9), (1.7, 0.9), (1.0, 3.2), (0.8, 4.4), (-0.9, 4.4), (-1.1, 3.2)]
        m.plate((s * 2.95, P.y, 0), [(x * s, z) for x, z in w][::s], 0.75, ORG, rot=(0, 0, 90 * s), tex="metal", c2=ORG2, bevel=0.1)
        M = at((s * 3.3, P.y, P.z), (0, 90 * s, 0))
        loft(m, [(ngon(0.8, 8), -0.15, GREY2), (ngon(0.8, 8), 0.2, HULL), (ngon(0.5, 8), 0.34, WHITE)], M, c2=GREY2)
    m.piece("Head", joint=tuple(P))
    B = at(tuple(P), (-46, 0, 0))
    r = lambda v: ngon(v, 10)
    loft(m, [(r(1.0), -2.5, DARK), (r(1.45), -2.1, GREY2), (r(1.5), -1.8, GREY2), (r(2.35), -1.1, HULL), (r(2.0), -0.6, HULL)], B, c2=GREY2)
    loop(m, [(r(2.3), -1.15, HULL), (r(2.35), 3.2, HULL), (r(2.8), 3.6, ORG), (r(2.85), 4.5, ORG), (r(2.6), 4.65, "#FFB27A"), (r(2.05), 4.55, HULL), (r(1.95), 3.6, "#3B4680"), (r(1.9), -0.7, DARK2)], B, tex="metal", c2=HULL2)
    sheet(m, [(r(1.95), SKY)], B @ at((0, 0, -0.62)), lift=0.05)
    for z, c in ((0.0, GREY2), (1.7, ORG)):
        loop(m, [(r(2.25), z - 0.32, hexmix(c, DARK, 0.3)), (r(2.62), z - 0.2, c), (r(2.62), z + 0.2, c), (r(2.25), z + 0.32, hexmix(c, WHITE, 0.3))], B, tex="metal", c2=ORG2 if c == ORG else DARK)
    loop(m, [(r(2.05), 2.2, SKY2), (r(1.8), 2.45, "#BDF4FF"), (r(2.05), 2.7, SKY2)], B)
    for s in (-1, 1):  # boosters on its shoulders
        L = B @ at((s * 1.75, -2.35, -0.6))
        loft(m, [(ngon(0.55, 6), -0.7, SKY), (ngon(0.35, 6), -0.3, GREY2), (ngon(0.6, 6), 0, HULL), (ngon(0.6, 6), 1.9, HULL, ORG), (ngon(0.12, 6), 2.7, ORG)], L, c2=GREY2)


# ------------------------------------------------------------------ border and decoration
@S.model(tris=500)
def StationWall(m):
    """Corridor of the station seen from outside: three modules, windows, pipes, solar roof."""
    m.piece("Body")
    foot = [(-2.4, 0), (2.5, 0), (2.5, 0.9), (1.9, 1.4), (-2.4, 1.4)]
    fc = [DARK, DARK, GREY2, GREY2, DARK]
    loft(m, [(foot, -8, fc), (foot, 8, fc)], X, c2=DARK2)
    body = [(-1.7, 1.2), (1.2, 1.2), (1.75, 2.2), (1.75, 5.2), (0.9, 6.6), (-1.2, 6.6), (-1.7, 5.6)]
    loft(m, [(body, -8, [GREY2, GREY, HULL, HULL, WHITE, WHITE, GREY]), (body, 8, [GREY2, GREY, HULL, HULL, WHITE, WHITE, GREY])], X, c2=HULL2)
    rib = [(-1.9, 1.1), (1.45, 1.1), (2.05, 2.1), (2.05, 5.35), (1.05, 6.95), (-1.35, 6.95), (-1.9, 5.7)]
    rc = [ORG2, ORG2, ORG, ORG, "#FF9A55", "#FF9A55", ORG2]
    for a, b in ((-8, -7.3), (-3.05, -2.25), (2.25, 3.05), (7.3, 8)):
        loft(m, [(rib, a, rc), (rib, b, rc)], X, c2=ORG2)
    for x, v in ((-5.2, "glass"), (0, "space"), (5.2, "glass")):
        porthole(m, side(0, 1.75, 3.75) @ at((-x, 0, 0)), 1.35 if v == "space" else 1.15, v, ring=GREY2, n=10 if v == "space" else 8)
        sheet(m, [rect(-x + d, 5.25, 0.9, 0.3, c) for d, c in ((-1.1, SKY), (0, HULL2), (1.1, LIME if x else YEL))], slope(0, (1.75, 5.2), (0.9, 6.6)) @ at((0, -5.25, 0)), lift=0.05, tex="glow")
        cells(m, at((x, -0.35, 7.9), (-32, 0, 0)), 4.3, 3.0, 4, 2, thick=0.25)
        strut(m, (x, -0.7, 6.4), (x, -0.5, 7.8), 0.9, 0.7, GREY2, DARK)
    for y, z, r, c, c2 in ((2.1, 1.48, 0.3, YEL, YEL2),):
        loft(m, [(move(ngon(r, 6), y, z), -8, c), (move(ngon(r, 6), y, z), 8, c)], X, tex="skin", c2=c2)
    stripes(m, side(0, 2.5, 0.45), -7.9, 7.9, 0, 0.5, 14)


@S.model(tris=500)
def StationPropAntenna(m):
    """Tall: relay mast."""
    m.piece("Body")
    loft(m, [(rr(4.8, 4.8, 1.2), 0, DARK), (rr(5.0, 5.0, 1.2), 0.4, GREY2), (rr(4.4, 4.4, 1.1), 0.9, HULL)], c2=GREY2)
    for k in range(4):
        stripes(m, top(0.9) @ at(rot=(0, 0, 90 * k)), -1.1, 1.1, 1.7, 0.4, 3, lift=0.04)
    loft(m, [(rr(2.0, 2.0, 0.4), 0.8, GREY2), (rr(1.7, 1.7, 0.35), 2.4, HULL, ORG), (rr(1.45, 1.45, 0.3), 3.5, ORG, HULL), (rr(1.05, 1.05, 0.22), 6.4, HULL, ORG), (rr(0.9, 0.9, 0.2), 7.3, ORG, HULL), (rr(0.6, 0.6, 0.12), 9.8, HULL)], c2=GREY2)
    for z, r, c in ((4.7, 1.55, GREY), (8.3, 1.15, GREY)):
        loft(m, [(ngon(r * 0.8, 8), z, GREY2), (ngon(r, 8), z + 0.2, c), (ngon(r, 8), z + 0.45, HULL)], c2=GREY2)
    D = at((0, 0.75, 5.9), (0, 0, 20)) @ at(rot=(-48, 0, 0))
    strut(m, (0, 0, 5.9), tuple(D @ Vector((0, 0, 0.6))), 0.6, 0.6, GREY2, DARK)
    loft(m, [(ngon(0.5, 10), 0.4, GREY2), (ngon(2.1, 10), 1.35, HULL), (ngon(2.0, 10), 1.55, ORG), (ngon(1.75, 10), 1.5, ORG, HULL), (ngon(0.4, 10), 0.8, GREY)], D, c2=HULL2)
    loft(m, [(ngon(0.18, 5), 0.7, GREY2), (ngon(0.18, 5), 1.9, GREY2)], D)
    loft(m, [(ngon(0.36, 6), 1.8, SKY), (ngon(0.3, 6), 2.3, "#C8F6FF")], D, tex="glow")
    for s in (-1, 1):  # flat panels on a yard
        cells(m, at((s * 2.0, 0.1, 9.0), (-52, 0, s * -14)), 1.7, 1.7, 2, 2, thick=0.22)
    m.box((0, 0, 9.0), (3.4, 0.4, 0.4), GREY, bevel=0, tex="metal", c2=GREY2)
    loft(m, [(ngon(0.5, 7), 9.7, RED), (ngon(0.55, 7), 10.3, RED), (ngon(0.25, 7), 10.8, "#FFA0A6")], tex="glow")


@S.model(tris=500)
def StationPropSolar(m):
    """Medium: sun tracker with two big wings."""
    m.piece("Body")
    loft(m, [(rr(4.4, 4.4, 1.1), 0, DARK), (rr(4.6, 4.6, 1.1), 0.4, ORG), (rr(4.0, 4.0, 1.0), 0.9, "#FFA868")], c2=ORG2)
    loft(m, [(rr(2.0, 2.0, 0.4), 0.8, HULL), (rr(1.3, 1.3, 0.3), 3.6, HULL)], c2=HULL2)
    drum(m, (0, 0, 4.2), (1, 0, 0), 1.05, 2.4, ORG, ORG2, n=8, cap="#FFB27A")
    A = at((0, 0, 4.2), (-36, 0, 0))
    box(m, A, (0, 0, 0), (9.6, 0.5, 0.36), GREY, c2=GREY2)
    for s in (-1, 1):
        cells(m, A @ at((s * 3.75, 0, 0.6)), 4.6, 5.6, 3, 4, thick=0.35)
        box(m, A, (s * 3.75, 0, 0.12), (0.5, 4.6, 0.34), GREY2, c2=DARK)
    loft(m, [(ngon(0.55, 6), 0.6, HULL), (ngon(0.7, 6), 1.5, HULL), (ngon(0.35, 6), 1.8, YEL)], A, c2=HULL2)
    box(m, at((1.25, 1.35, 1.4)), (0, 0, 0), (1.1, 0.9, 1.2), HULL, c2=HULL2)
    sheet(m, [rect(-0.2, 0.2, 0.42, 0.36, LIME), rect(0.28, 0.2, 0.3, 0.36, RED)], at((1.25, 0, 0)) @ side(0, 1.8, 1.4), lift=0.05)
    pipe(m, [(1.3, 1.2, 1.5), (1.4, 0.7, 2.6), (0.7, 0.4, 3.4)], 0.17, DARK, sides=5, tex="skin", smooth=True)


@S.model(tris=500)
def StationPropArm(m):
    """Medium: robot arm lifting a crate."""
    m.piece("Body")
    loft(m, [(rr(4.8, 4.8, 1.2), 0, DARK), (rr(4.8, 4.8, 1.2), 0.55, GREY2), (rr(4.2, 4.2, 1.1), 0.9, GREY)], at((-1.6, -0.8, 0)), c2=DARK)
    for k in range(4):
        stripes(m, at((-1.6, -0.8, 0)) @ side(90 * k, 2.4, 0.24), -1.1, 1.1, 0, 0.32, 3)
    A, E, W = Vector((-1.6, -0.8, 2.4)), Vector((-2.4, -1.2, 6.9)), Vector((1.7, 0.9, 7.3))
    loft(m, [(ngon(1.55, 10), 0.85, ORG2), (ngon(1.45, 10), 1.9, ORG), (ngon(1.0, 10), 2.3, "#FFA868")], at((-1.6, -0.8, 0)), c2=ORG2)
    ax = (W - E).cross(Vector((0, 0, 1))).normalized()
    drum(m, A, ax, 1.0, 1.9, GREY, GREY2, cap=HULL)
    strut(m, A, E, 1.25, 0.95, HULL, HULL2, ch=0.2)
    strut(m, A.lerp(E, 0.36), A.lerp(E, 0.6), 1.36, 1.3, ORG, ORG2, ch=0.2)
    drum(m, E, ax, 0.98, 1.8, ORG, ORG2, cap="#FFB27A")
    strut(m, E, W, 1.0, 0.7, HULL, HULL2, ch=0.18)
    strut(m, E.lerp(W, 0.55), E.lerp(W, 0.72), 0.95, 0.9, ORG, ORG2, ch=0.18)
    drum(m, W, ax, 0.72, 1.4, GREY, GREY2, cap=HULL)
    G = W + Vector((0, 0, -1.7))
    strut(m, W, G, 0.55, 0.55, GREY2, DARK)
    C = at(tuple(G), (0, 0, 27))
    box(m, C, (0, 0, 0), (3.1, 0.8, 0.5), ORG, c2=ORG2)
    for s in (-1, 1):
        box(m, C, (s * 1.45, 0, -0.75), (0.32, 0.8, 1.3), ORG, c2=ORG2)
    Q = C @ at((0, 0, -2.85))
    loft(m, [(rr(2.5, 2.5, 0.2), 0, YEL2), (rr(2.6, 2.6, 0.2), 0.2, YEL), (rr(2.6, 2.6, 0.2), 2.1, YEL), (rr(2.3, 2.3, 0.2), 2.35, "#FFE48A")], Q, c2=YEL2)
    for k in range(4):
        sheet(m, [rect(0, 0, 1.5, 0.95, DARK), rect(0, 0.75, 1.9, 0.16, YEL2)], Q @ side(90 * k, 1.3, 1.1), lift=0.05, tex="plain")
    pipe(m, [tuple(A + Vector((-0.9, -0.3, 0.3))), tuple(A + Vector((-1.7, -0.7, 2.2))), tuple(E + Vector((-0.8, -0.5, 0.2)))], 0.18, DARK, sides=5, tex="skin", smooth=True)


@S.model(tris=500)
def StationPropCapsule(m):
    """Low: landed crew capsule, hatch open side up."""
    m.piece("Body")
    M = at((0, 0, 0.75), (-9, 5, 0))
    o = lambda r: ngon(r, 12)
    loft(m, [(o(2.0), -0.75, "#5A3A48"), (o(3.05), 0.0, "#8A4A3A"), (o(3.2), 0.35, ORG, GREY2), (o(3.05), 0.6, GREY2, HULL), (o(2.3), 2.5, HULL, ORG), (o(2.05), 3.1, ORG, HULL), (o(1.45), 4.3, HULL)], M, c2=HULL2)
    loft(m, [(ngon(1.3, 10), 4.1, GREY2), (ngon(1.3, 10), 4.7, GREY), (ngon(1.0, 10), 4.95, HULL)], M, c2=GREY2)
    sheet(m, [(ngon(0.7, 8), ORG)], M @ top(4.95), lift=0.04, tex="metal", c2=ORG2)
    lean = math.degrees(math.atan2(0.75, 1.9))
    for k, a in enumerate((0, 60, -60, 180)):
        F = M @ at(rot=(0, 0, -a)) @ at((0, 2.68 * math.cos(math.pi / 12), 1.55)) @ at(rot=(lean, 0, 0)) @ side(0, 0)
        if k == 0:
            sheet(m, [(rr(1.35, 1.7, 0.35), GREY2)], F, lift=0.05, tex="metal", c2=DARK)
            sheet(m, [(rr(1.0, 1.35, 0.28), "#1B2468")], F, lift=0.1, tex="glow")
            sheet(m, [(move(ngon(0.32, 7), 0.05, -0.1), "#FF9A5A"), rect(-0.25, 0.4, 0.12, 0.12, WHITE, 45)], F, lift=0.14, tex="glow")
        else:
            porthole(m, F, 0.62, "glass")
    for a in (45, 135, 225, 315):  # landing legs
        d = Vector((math.cos(rad(a)), math.sin(rad(a)), 0))
        strut(m, d * 2.7 + Vector((0, 0, 1.1)), d * 3.7 + Vector((0, 0, 0.35)), 0.42, 0.36, GREY, GREY2)
        loft(m, [(ngon(0.7, 6), 0, DARK), (ngon(0.6, 6), 0.35, ORG)], at(tuple(d * 3.75)), c2=ORG2)
    pipe(m, [tuple(M @ Vector((-0.9, 0, 4.6))), tuple(M @ Vector((-1.0, 0, 5.5)))], 0.12, GREY, sides=5)
    loft(m, [(ngon(0.28, 6), 5.4, RED), (ngon(0.24, 6), 5.85, "#FFA0A6")], M @ at((-1.0, 0, 0)), tex="glow")


@S.model(tris=500)
def StationPropCargo(m):
    """Low: strapped containers and gas bottles."""
    m.piece("Body")

    def crate(M, w, d, h, c, c2, mark):
        o = lambda k: rr(w - k, d - k, 0.14)
        loft(m, [(o(0.25), 0, c2), (o(0), 0.25, c), (o(0), h - 0.25, c), (o(0.4), h, hexmix(c, WHITE, 0.3))], M, c2=c2)
        for k in range(4):
            a, b = (w, d) if k % 2 == 0 else (d, w)
            sheet(m, [rect(x, -0.06, 0.3, h - 0.72, DARK) for x in (-a * 0.3, a * 0.3)], M @ side(90 * k, b / 2, h / 2), lift=0.05, tex="plain")
        T = M @ top(h)
        sheet(m, [rect(x, 0, 0.3, d - 0.4, DARK) for x in (-w * 0.3, w * 0.3)], T, lift=0.04, tex="plain")
        sheet(m, mark, T, lift=0.05, tex="plain")

    crate(at((-1.0, -0.6, 0), (0, 0, 6)), 4.4, 3.2, 2.3, HULL, HULL2, [(ngon(0.85, 10), ORG)] + chevron(0, 0.12, 0.9, 0.42, 0.26, WHITE))
    crate(at((-1.5, -0.8, 2.3), (0, 0, -14)), 2.5, 2.3, 1.6, ORG, ORG2, chevron(0, 0.25, 1.0, 0.5, 0.3, WHITE) + chevron(0, -0.3, 1.0, 0.5, 0.3, WHITE))
    crate(at((-1.4, 2.2, 0), (0, 0, -8)), 2.2, 1.6, 1.2, YEL, YEL2, [rect(0, 0, 0.6, 0.6, DARK, 45)])
    for x, y, c, c2, h in ((2.2, 0.3, SKY, SKY2, 3.1), (2.5, -1.3, LIME, "#1FA080", 3.1), (1.45, 1.75, RED, "#A8184A", 2.2)):
        M = at((x, y, 0))
        loft(m, [(ngon(0.7, 8), 0, c2), (ngon(0.76, 8), 0.15, c), (ngon(0.76, 8), h * 0.45, c, WHITE), (ngon(0.76, 8), h * 0.6, WHITE, c), (ngon(0.76, 8), h * 0.8, c), (ngon(0.35, 8), h, hexmix(c, WHITE, 0.3))], M, tex="skin", c2=c2)
        loft(m, [(ngon(0.3, 6), h - 0.05, GREY2), (ngon(0.3, 6), h + 0.35, HULL)], M, c2=GREY2)


if os.environ.get("KIT_TURN"):  # look at another side of a draft: KIT_TURN=180 py -3 run.py station_env.py --only X --draft
    def _turned(fn):
        def go(m):
            fn(m)
            for piece in m.pieces.values():
                for part in piece["parts"]:
                    part["ob"].data.transform(Matrix.Rotation(math.radians(float(os.environ["KIT_TURN"])), 4, "Z"))
        return go
    S.defs = [(n, _turned(f), t, r) for n, f, t, r in S.defs]

S.run()
