"""Jungle world kit: a planet of alien plants. Teal undergrowth, violet vines that curl into spirals, glowing pods, flowers with an eye.

COLOUR LANGUAGE  ground deep teal      safe tops pale lime with a violet or pink rim     bouncer = yellow jelly blossom
                 mover = floating leaf crumble = dry seed shell with glowing sap         cannon = pitcher plant
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from mathutils import Euler, Matrix, Vector

S = kit.Set("jungle_env")

GROUND, GROUND2 = "#1E6A58", "#17564F"
TEAL, TEAL2 = "#22BFA0", "#0F7290"
LEAF, LEAF2 = "#5FE0A8", "#1390A0"
VIO, VIO2 = "#9058E6", "#4B24A0"
PINK, PINK2 = "#FF5CA8", "#B0209A"
LIME, LIME2 = "#DDF29A", "#8FCB6A"
SUN, SUN2 = "#FFE14A", "#FF8A2E"
GLOW = "#C8FF5A"
BARK, BARK2 = "#5B3C9A", "#33206A"
WHITE = "#FFFFFF"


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


def vine(m, pts, radii, cols, sides=6, **kw):
    """Tapered bent stem, one radius and one colour per point."""
    P = [Vector(p) for p in pts]
    n = len(P)
    pick = lambda v, i: v[min(int(i * len(v) / n), len(v) - 1)] if isinstance(v, (list, tuple)) else v
    if isinstance(radii, tuple):  # (start, end)
        radii = [radii[0] + (radii[1] - radii[0]) * i / (n - 1) for i in range(n)]
    if isinstance(cols, tuple):
        cols = [hexmix(cols[0], cols[1], i / (n - 1)) for i in range(n)]
    bm, rows, x, last, vc = bmesh.new(), [], None, None, []
    for i, p in enumerate(P):
        d = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        x = d.orthogonal().normalized() if x is None else last.rotation_difference(d) @ x
        x = (x - d * x.dot(d)).normalized()
        last, y = d, d.cross(x)
        rows.append([bm.verts.new(p + (x * math.cos(2 * math.pi * j / sides) + y * math.sin(2 * math.pi * j / sides)) * pick(radii, i)) for j in range(sides)])
        vc += [pick(cols, i)] * sides
    for a, b in zip(rows, rows[1:]):
        for j in range(sides):
            bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    kw.setdefault("tex", "skin")
    kw.setdefault("smooth", True)
    m._add(bm, (0, 0, 0), (0, 0, 0), "#FFFFFF", **kw)
    tint(m, vc)


def curl_path(h, R, turns=1.4, step=45, end=0.3, foot=2):
    """Fiddlehead in the local x/z plane: straight up along x = 0, then rolling up towards -x. Returns the points and the eye of the curl."""
    cz = h - R
    pts = [(0, 0, cz * i / foot) for i in range(foot)]
    n = int(turns * 360 / step)
    for i in range(n + 1):
        r = R * (1 + (end - 1) * i / n)
        a = rad(step * i)
        pts.append((-R * 0.75 + r * math.cos(a) - (R - r) * 0.0 - R * 0.25, 0, cz + r * math.sin(a)))
    return pts, (-R, 0, cz)


def blade(m, M, length, w, rise, c0, c1, c2, drop=0.0, shape=(0.45, 1.0, 0.8, 0.0), thick=0.16, cup=0.2, **kw):
    """Leaf or petal along local +x with a real thickness. It leaves climbing (rise) and ends drop lower or higher than it starts."""
    bm, rows, cols = bmesh.new(), [], []
    n = len(shape) - 1
    for i, f in enumerate(shape):
        k = i / n
        z = rise * 4 * k * (1 - k) + drop * k
        dz = rise * 4 * (1 - 2 * k) + drop
        d = Vector((length, 0, dz)).normalized()
        up = Vector((-d.z, 0, d.x))
        p = Vector((length * k, 0, z))
        c = hexmix(c0, c1, k)
        if f == 0:
            rows.append([bm.verts.new(M @ p)])
            cols.append(c1)
        else:
            y = Vector((0, w / 2 * f, 0))
            rows.append([bm.verts.new(M @ q) for q in (p - up * thick, p - y + up * cup * f, p + y + up * cup * f)] + [bm.verts.new(M @ (p + up * 0.02))])
            cols += [c, c, c, hexmix(c, WHITE, 0.3)]
    order = (1, 3, 2, 0)  # left rim, mid rib, right rim, keel
    for a, b in zip(rows, rows[1:]):
        for j in range(4):
            q = [a[order[j]], a[order[(j + 1) % 4]]] + ([b[0]] if len(b) == 1 else [b[order[(j + 1) % 4]], b[order[j]]])
            bm.faces.new(q)
    bm.faces.new([rows[0][j] for j in order])
    kw.setdefault("tex", "skin")
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), "#FFFFFF", c2=c2, **kw)
    tint(m, cols)


def spiral(R, r, turns, w, c, seg=10, start=0, hand=1, cx=0, cy=0):
    """Flat painted spiral from radius R in to r, as polys for sheet(). The stroke thins towards the middle."""
    n = int(turns * seg)
    out = []
    P = lambda i, s: (lambda a, q: (cx + q * math.cos(a), cy + q * math.sin(a)))(hand * rad(start + 360 * i / seg), R + (r - R) * i / n + s * w / 2 * (1 - 0.55 * i / n))
    for i in range(n):
        out.append(([P(i, 1), P(i + 1, 1), P(i + 1, -1), P(i, -1)][::hand], c))
    return out


def eyeball(m, M, r, iris=SUN, iris2=SUN2, n=9):
    """The eye in the middle of a flower: white, iris and pupil painted as sharp rings on a low dome. Looks along local +z."""
    o = lambda k: ngon(r * k, n)
    loft(m, [(o(0.85), -0.35 * r, "#CFE8F0"), (o(1.0), 0.12 * r, WHITE), (o(0.74), 0.62 * r, WHITE, iris2), (o(0.4), 0.84 * r, iris, "#1C1440"), (o(0.3), 0.88 * r, "#1C1440")], M, tex="plain")
    sheet(m, [(move(ngon(r * 0.13, 5), -0.3 * r, 0.3 * r), WHITE)], M @ at((0, 0, 0.8 * r)), lift=0.03, tex="glow")


def face(c, n):
    """Local space at c with +z along n and +y as far up as it goes (the viewer's right is +x when n points at +Y)."""
    n = Vector(n).normalized()
    x = Vector((0, 0, 1)).cross(n).normalized() if abs(n.z) < 0.99 else Vector((-1, 0, 0))
    M = Matrix((x, n.cross(x), n)).transposed().to_4x4()
    M.translation = Vector(c)
    return M


def eyeflower(m, c, n, r, petals=8, sides=9, col=(PINK, "#FF9CC8"), c2=PINK2, eye=0.42, w=0.85, iris=SUN, iris2=SUN2):
    M = face(c, n)
    for i in range(petals):
        blade(m, M @ at(rot=(0, 0, 360 * (i + 0.5) / petals)) @ at((r * 0.25, 0, 0)), r * 0.75, r * w, 0.1 * r, col[0], col[1], c2, drop=0.12 * r, shape=(0.6, 1.0, 0.0) if petals > 7 else (0.55, 1.0, 0.75, 0.0), thick=0.14)
    eyeball(m, M @ at((0, 0, 0.12)), r * eye, iris, iris2, n=sides)


def pod(m, p, r, c=GLOW, c1="#6BE86A", n=6, long=1.25):
    """Glowing seed lantern, brighter at the bottom."""
    k = [(0.0, -long), (0.72, -0.72 * long), (1.0, 0.0), (0.6, 0.7 * long), (0.0, long)]
    m.lathe(p, [(a * r, b * r) for a, b in k], c, sides=n, tex="glow", smooth=True)
    tint(m, lambda v: hexmix(c1, c, min(1, max(0, 0.5 + (p[2] - v.z) / (2 * long * r) + 0.15))))


def mound(m, r, h, n=9, x=0, y=0, c=BARK, c2=BARK2):
    loft(m, [(ngon(r, n), 0, hexmix(c, c2, 0.5)), (ngon(r * 0.85, n), h * 0.65, c), (ngon(r * 0.45, n), h, hexmix(c, WHITE, 0.1))], at((x, y, 0)), tex="stone", c2=c2)


# ------------------------------------------------------------------ ground
@S.model(tris=300, res=1024)
def JungleTile(m):
    """Mossy floor with flat curling tendrils and fallen leaves, all in close tones."""
    m.piece("Body")
    look = dict(tex="skin", c2=GROUND2, ts=3.2)
    sq = lambda w: rr(w, w, 0)
    loft(m, [(sq(32), 0, GROUND), (sq(32), 1.86, GROUND), (sq(31.72), 2.0, GROUND), (sq(31.0), 2.0, GROUND)], mid=GROUND, **look)
    P = top(2)
    a, b, v, g = "#2C8A70", "#175248", "#4A4C8C", "#5FA860"
    sheet(m, spiral(4.6, 0.7, 1.9, 1.0, b, seg=9, start=60, cx=-5.6, cy=5.2), P, lift=0.04, tex="plain")
    sheet(m, spiral(3.2, 0.5, 1.6, 0.8, v, seg=9, start=200, hand=-1, cx=7.4, cy=-6.8), P, lift=0.04, tex="plain")
    sheet(m, spiral(1.9, 0.4, 1.3, 0.55, b, seg=8, start=20, cx=8.6, cy=7.8), P, lift=0.04, tex="plain")

    def leafy(x, y, s, t, c):
        for k in (-52, 0, 52):
            q = [(0, 0.25), (0.5, 1.2), (0, 2.6), (-0.5, 1.2)]
            sheet(m, [(move(q, x, y, t + k, s), c)], P, lift=0.04, tex="plain")

    for x, y, s, t, c in ((-8.4, -7.6, 1.5, 25, a), (3.0, 1.2, 1.2, -70, a), (1.2, 9.6, 1.0, 150, a), (-1.6, -11.2, 0.9, 80, a), (11.2, 1.8, 0.9, 200, a)):
        leafy(x, y, s, t, c)
    dots = [(-11.4, 0.4, 0.45), (-2.2, -4.2, 0.5), (-1.2, -3.0, 0.3), (5.4, 4.6, 0.4), (-11, 11, 0.4), (2.6, -9.4, 0.4), (12, -12, 0.35), (-12, -12.4, 0.35), (12.2, 12, 0.35)]
    sheet(m, [(move(ngon(r, 6), x, y), g) for x, y, r in dots], P, lift=0.04, tex="plain")


# ------------------------------------------------------------------ pillars
def pad(m, R, z, low, rim, rim2, n=16, wave=0.94, ring=None, cream=LIME):
    """Round growth with a scalloped rim and a pale flat top."""
    o = lambda k: [(x * (1 if i % 2 else wave), y * (1 if i % 2 else wave)) for i, (x, y) in enumerate(ngon(R * k, n))]
    loft(m, [(o(0.8), low, hexmix(rim, rim2, 0.9)), (o(1.0), low + (z - low) * 0.42, rim), (o(1.0), low + (z - low) * 0.68, rim), (o(0.94), z - 0.04, hexmix(rim, WHITE, 0.35))], tex="skin", c2=rim2)
    sheet(m, [(o(0.86), cream)], top(z - 0.04), lift=0.04, tex="skin", c2=LIME2, ts=1.1)


@S.model(tris=500)
def JungleCap(m):
    m.piece("Body")
    loft(m, [(ngon(4.4, 10), 0, BARK2), (ngon(4.0, 10), 0.7, BARK), (ngon(5.0, 10), 1.7, VIO)], tex="wood", c2=BARK2)
    pad(m, 6.1, 3, 1.15, VIO, VIO2)
    T = top(3)
    sheet(m, spiral(4.3, 0.5, 2.1, 0.95, "#A06BEE", seg=12, start=30), T, lift=0.04, tex="skin", c2=VIO)
    sheet(m, [(move(ngon(0.36, 6), 4.75 * math.cos(rad(a)), 4.75 * math.sin(rad(a))), PINK) for a in (15, 87, 159, 231, 303)], T, lift=0.04, tex="plain")
    for i in range(6):
        a = rad(60 * i + 22)
        pod(m, (5.15 * math.cos(a), 5.15 * math.sin(a), 0.95), 0.5, n=5, long=1.3)


@S.model(tris=250)
def JungleColumn(m):
    """Four vines, two of each colour, that make exactly half a turn from bottom to top: copies join without a seam."""
    m.piece("Body")
    H, N = 8, 8
    u = lambda z, c: unshade(z, H, c)
    base = []
    for k in range(4):
        base += [(90 * k - 27, 4.2, k % 2), (90 * k, 4.62, 2 + k % 2), (90 * k + 27, 4.2, k % 2), (90 * k + 45, 3.0, 4)]
    pal = [VIO, "#1FAE94", "#A87AF2", "#4FE0BC", "#2A2460"]
    rings = []
    for i in range(N + 1):
        z, t = H * i / N, 180 * i / N
        rings.append(([(r * math.cos(rad(a + t)), r * math.sin(rad(a + t))) for a, r, _ in base], z, [u(z, pal[c]) for _, _, c in base]))
    loft(m, rings, tex="skin", c2=BARK2, smooth=True)


@S.model(tris=800)
def JungleTower(m):
    """A giant blossom: pink petals droop below the rim, four curled feelers hold lanterns."""
    m.piece("Body")
    loft(m, [(ngon(4.6, 10), 0, BARK2), (ngon(3.9, 10), 1.6, BARK), (ngon(4.2, 10), 3.2, VIO), (ngon(5.8, 10), 4.8, "#A87AF2")], tex="wood", c2=BARK2)
    pad(m, 7.0, 6, 4.1, PINK, PINK2)
    for i in range(8):
        M = at(rot=(0, 0, 45 * i)) @ at((5.2, 0, 4.7), (0, 62, 0))
        blade(m, M, 3.9, 4.3, 0.3, "#FF6FB4" if i % 2 else "#C06BEE", "#FFB0D4" if i % 2 else "#DDB4FF", PINK2 if i % 2 else VIO2, shape=(0.75, 1.0, 0.7, 0.0))
    T = top(6)
    sheet(m, [(move([(1.7, -0.62), (3.6, -0.95), (4.9, 0), (3.6, 0.95), (1.7, 0.62)], turn=45 * i), "#FF9CC8" if i % 2 else "#C79BFF") for i in range(8)], T, lift=0.04, tex="skin", c2=PINK)
    sheet(m, [(ngon(2.1, 12), SUN)], T, lift=0.05, tex="skin", c2=SUN2)
    sheet(m, spiral(1.75, 0.25, 1.6, 0.42, SUN2, seg=9), T, lift=0.09, tex="plain")
    for i in range(4):
        a = 45 + 90 * i
        pts, eye = curl_path(4.2, 0.95, turns=1.0, step=60, end=0.55, foot=2)
        F = at(rot=(0, 0, a)) @ at((6.9, 0, 4.4))
        vine(m, [F @ Vector(p) for p in pts], (0.62, 0.24), (VIO, "#C79BFF"), sides=5, c2=VIO2)
        q = F @ Vector((-0.95, 0, 3.0))
        pod(m, tuple(q), 0.62, SUN, SUN2, n=6, long=1.2)


# ------------------------------------------------------------------ gameplay pieces
@S.model(tris=500)
def JungleBouncer(m):
    """Jelly blossom: teal cup, pink petals, a wobbly yellow heart."""
    m.piece("Body")
    loft(m, [(ngon(2.9, 10), 0, TEAL2), (ngon(3.3, 10), 0.6, TEAL), (ngon(3.1, 10), 1.35, LEAF)], tex="skin", c2=TEAL2)
    for i in range(8):
        M = at(rot=(0, 0, 45 * i + 22.5)) @ at((2.2, 0, 0.75 if i % 2 else 1.0))
        blade(m, M, 2.2, 2.3, 0.3, PINK if i % 2 else "#FF86BE", "#FFC2DC", PINK2, drop=0.55 if i % 2 else 0.95, shape=(0.7, 1.0, 0.75, 0.0))
    m.piece("Extra", joint=(0, 0, 1.2))
    loft(m, [(ngon(2.3, 12), 1.0, SUN2), (ngon(2.75, 12), 1.6, "#FFB53A"), (ngon(2.7, 12), 2.25, SUN), (ngon(2.1, 12), 2.8, "#FFF0A0"), (ngon(1.6, 12), 2.9, SUN)], tex="goo", c2=SUN2, smooth=True)
    sheet(m, spiral(1.3, 0.2, 1.7, 0.42, "#F0702E", seg=9), top(2.9), lift=0.05, tex="plain")


@S.model(tris=400)
def JungleMover(m):
    """A floating leaf on four seed balloons."""
    m.piece("Body")
    half = [(6.0, 0.0), (5.5, 1.7), (4.3, 3.1), (2.2, 3.95), (-0.6, 4.0), (-3.2, 3.5), (-5.0, 2.3), (-5.8, 0.9)]
    o = half + [(x, -y) for x, y in half[:0:-1]]
    k = lambda d: shrink(o, d)
    loft(m, [(k(0.9), 0.7, TEAL2), (k(0), 1.35, TEAL), (k(0.05), 1.65, TEAL), (k(0.4), 1.96, "#9CF2CE")], tex="skin", c2=TEAL2)
    sheet(m, [(k(0.75), LIME)], top(1.96, 180), lift=0.04, tex="skin", c2=LIME2)
    T = top(2, 180)
    vein = "#5CC48A"
    sheet(m, [([(-5.0, -0.16), (5.0, -0.06), (5.0, 0.06), (-5.0, 0.16)], vein)], T, lift=0.03, tex="plain")
    sheet(m, [([(x, 0), (x + 0.35, 0), (x + 1.75, s * 2.5), (x + 1.55, s * 2.5)][::s], vein) for x in (-3.9, -1.5, 0.9) for s in (-1, 1)], T, lift=0.03, tex="plain")
    for s in (-1, 1):
        sheet(m, chevron(s * 3.7, 0, 2.6, 0.9, 0.62, PINK, -90 * s) + chevron(s * 2.5, 0, 2.6, 0.9, 0.62, "#FF9CC8", -90 * s), T, lift=0.07, tex="skin", c2=PINK2)
    for x, y in ((3.6, 1.7), (3.6, -1.7), (-3.6, 1.9), (-3.6, -1.9)):
        pod(m, (x, y, 0.75), 0.88, n=6, long=0.85)
    vine(m, [(-5.2, 0, 1.2), (-5.9, 0, 1.25), (-6.35, 0, 1.6)], (0.34, 0.22), (VIO, "#C79BFF"), sides=5, c2=VIO2)


def crack(outline, seeds, gap):
    """Cut an outline into cells round the seeds, with a gap between them."""
    cells = []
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
        cells.append([p for p, q in zip(poly, poly[1:] + poly[:1]) if (p - q).length > 0.12])
    return cells


@S.model(tris=350)
def JungleCrumble(m):
    """Dry seed shell in pieces, sap glowing in the cracks."""
    m.piece("Body")
    loft(m, [(ngon(3.0, 10), 0, "#2E8A4A"), (ngon(3.6, 10), 0.9, "#8FE04A"), (ngon(3.5, 10), 1.5, GLOW)], mid="#F2FFB0", tex="glow")
    seeds = [(0.1, 0.2), (2.6, 1.0), (1.2, 2.7), (-1.5, 2.6), (-2.9, 0.4), (-2.0, -2.2), (0.5, -2.8), (2.6, -1.7)]
    cs = ["#F6B25E", "#E8954A", "#F2A552", "#DE8642", "#F0A04E", "#E8954A", "#F6B25E", "#DE8642"]
    for i, (poly, c) in enumerate(zip(crack(ngon(4.1, 12), seeds, 0.46), cs)):
        q = [tuple(p) for p in poly]
        mid = sum(poly, Vector((0, 0))) / len(poly)
        z = 2.0 - (0.0, 0.07, 0.03)[i % 3]
        sh = lambda k: [tuple(mid + (Vector(p) - mid) * k) for p in q]
        loft(m, [(sh(0.86), 0.45 + 0.12 * (i % 2), "#7A3220"), (sh(1), z - 0.35, hexmix(c, "#A0482A", 0.35)), (sh(0.9), z, c)], tex="stone", c2="#A8502E", ts=0.8)
    for x, y, z, t in ((0.9, 1.45, 1.4, 20), (-1.55, -0.95, 1.4, 200)):  # a sprout pushing through
        blade(m, at((x, y, z), (0, -18, t)), 1.2, 0.8, 0.08, TEAL, LEAF, TEAL2, shape=(0.4, 1.0, 0.0), thick=0.1)


@S.model(tris=800)
def JungleCannon(m):
    """Pitcher plant that spits players."""
    m.piece("Body")
    loft(m, [(ngon(3.3, 11), 0, BARK2), (ngon(3.2, 11), 0.6, BARK), (ngon(2.0, 11), 1.35, VIO)], tex="wood", c2=BARK2)
    for i in range(8):
        blade(m, at(rot=(0, 0, 45 * i + 22.5)) @ at((1.7, 0, 0.75)), 2.35, 1.9, 0.35, TEAL, LEAF, TEAL2, drop=-0.55, shape=(0.6, 1.0, 0.0))
    P = Vector((0, -0.4, 3.6))
    for s in (-1, 1):
        vine(m, [(s * 1.9, P.y, 0.7), (s * 3.0, P.y - 0.2, 1.5), (s * 3.3, P.y, 2.7), (s * 2.95, P.y, 3.6), (s * 2.3, P.y, 3.6)], [0.75, 0.65, 0.55, 0.6, 0.5], (BARK, VIO), sides=6, c2=VIO2)
        pod(m, (s * 3.45, P.y, 3.65), 0.55, n=6, long=1.0)
    m.piece("Head", joint=tuple(P))
    B = at(tuple(P), (-46, 0, 0))
    r = lambda v: ngon(v, 10)
    loft(m, [(r(0.45), -2.6, TEAL2), (r(1.5), -2.1, TEAL), (r(2.25), -1.0, LEAF), (r(1.9), -0.6, LEAF)], B, tex="skin", c2=TEAL2, smooth=True)
    loop(m, [(r(2.2), -1.1, LEAF), (r(2.45), 0.6, "#3FC8D8"), (r(2.3), 2.2, "#A884F6"), (r(2.5), 3.4, PINK), (r(3.05), 4.1, "#FF86BE"), (r(2.95), 4.55, SUN), (r(2.35), 4.6, "#FFF0A0"), (r(1.98), 3.6, PINK2), (r(1.9), -0.7, "#3A1660")], B, tex="spots", c2="#FF8AC4", ts=1.2, smooth=True)
    sheet(m, [(r(1.95), GLOW)], B @ at((0, 0, -0.62)), lift=0.05, tex="goo", c2="#58C84A")
    lid = B @ at((0, -2.2, 4.3), (0, 0, -90)) @ at(rot=(0, 24, 0))
    blade(m, lid, 2.9, 3.8, 0.35, "#FF86BE", "#FFC2DC", PINK2, shape=(0.45, 1.0, 0.85, 0.0), thick=0.24, cup=-0.35)


# ------------------------------------------------------------------ border and decoration
@S.model(tris=500)
def JungleWall(m):
    """Hedge of giant leaves on a root bank, two flowers keeping an eye on you."""
    m.piece("Body")
    bank = [(-2.4, 0), (2.5, 0), (2.4, 0.9), (1.6, 1.6), (-2.4, 1.6)]
    bc = [BARK2, BARK, VIO, VIO, BARK]
    loft(m, [(bank, -8, bc), (bank, 8, bc)], X, tex="wood", c2=BARK2, ts=1.5)
    hedge = [(-1.9, 1.4), (1.3, 1.4), (1.1, 4.6), (0.3, 6.0), (-1.3, 6.0), (-1.9, 4.6)]
    hc = [TEAL2, "#127C84", "#1A9A8C", "#25B498", "#25B498", TEAL2]
    loft(m, [(hedge, -8, hc), (hedge, 8, hc)], X, tex="scales", c2="#0C5670", ts=1.1)
    for i, x in enumerate((-6.4, -3.2, 0, 3.2, 6.4)):  # tall leaves at the back
        h, c = (4.6, 3.7, 5.0, 3.7, 4.6)[i], (LEAF, TEAL)[i % 2]
        blade(m, at((x, 0.0, 4.9), (0, 0, -90)) @ at(rot=(0, -66, 0)), h, 3.5, 0.3, TEAL, c if i % 2 else "#A6F07A", TEAL2, shape=(0.8, 1.0, 0.0), thick=0.45, cup=0.1)
    for i, x in enumerate((-6.6, -4.4, 0.0, 4.5, 6.6)):  # skirts in front
        blade(m, at((x, 0.9, 3.6 if i % 2 else 3.0), (0, 0, 90)) @ at(rot=(0, 38, 0)), 2.6, 2.7, 0.35, TEAL, LEAF if i % 2 else "#A6F07A", TEAL2, shape=(0.55, 1.0, 0.0), thick=0.2)
    eyeflower(m, (-3.3, 1.55, 5.1), (0.1, 1, 0.8), 1.9, petals=5, sides=7, w=1.2)
    eyeflower(m, (3.5, 1.5, 4.7), (-0.1, 1, 0.8), 1.8, petals=5, sides=7, col=("#FFB53A", "#FFE58A"), c2="#F0602E", w=1.2, iris="#52E0FF", iris2="#2A6BE8")
    for x, z in ((1.9, 2.5), (-2.2, 2.5)):
        pod(m, (x, 1.75, z), 0.55, n=5, long=1.2)


@S.model(tris=500)
def JunglePropEyeFlower(m):
    """Tall: the flower that watches."""
    m.piece("Body")
    mound(m, 2.0, 0.9)
    c, n = Vector((0, 0.9, 8.7)), Vector((0, 0.8, 1.0)).normalized()
    vine(m, [(0.1, -0.2, 0.4), (-0.7, -0.5, 2.2), (-0.5, -0.8, 4.2), (0.45, -0.9, 6.2), (0.3, -0.3, 7.7), tuple(c - n * 0.2)], (0.62, 0.42), (BARK, "#B48CF6"), sides=6, c2=VIO2)
    eyeflower(m, c, n, 3.5, petals=9, eye=0.4, w=0.72)
    M = face(c - n * 0.25, n)
    for i in range(5):
        blade(m, M @ at(rot=(0, 0, 72 * i + 10)) @ at((0.7, 0, 0)), 3.0, 1.5, 0.05, TEAL, LEAF, TEAL2, shape=(0.6, 1.0, 0.0))
    for z, a, l in ((2.0, 20, 3.0), (3.9, 165, 2.8), (5.5, -30, 2.2)):
        blade(m, at((-0.45 if z < 5 else 0.2, -0.65, z), (0, 0, a)), l, 1.7, 0.45, TEAL, LEAF, TEAL2, drop=0.4)
    pod(m, (1.35, 0.6, 1.0), 0.6, n=6)
    pod(m, (-1.3, 0.9, 0.8), 0.45, n=5)


@S.model(tris=500)
def JunglePropCurl(m):
    """Medium: fiddlehead tree with lanterns."""
    m.piece("Body")
    mound(m, 2.2, 0.9, x=1.0)
    pts, eye = curl_path(8.4, 2.35, turns=1.6, step=36, end=0.22, foot=3)
    F = at((1.9, 0, 0.2), (0, 0, 12))
    n = len(pts)
    vine(m, [F @ Vector(p) for p in pts], (0.95, 0.3), [hexmix(BARK, "#C79BFF", i / n) if i % 2 else hexmix(VIO, "#E3C8FF", i / n) for i in range(n)], sides=7, c2=VIO2)
    for i, r in ((6, 0.62), (8, 0.7), (10, 0.6)):
        q = F @ Vector(pts[i])
        out = 0.1
        L = (1.35, 1.75, 1.0)[(i - 6) // 2]
        vine(m, [tuple(q + Vector((-out, 0.35, 0.0))), tuple(q + Vector((-out, 0.5, -L)))], (0.13, 0.1), (VIO, TEAL), sides=4, c2=VIO2)
        pod(m, tuple(q + Vector((-out, 0.5, -L - r * 0.9))), r, *((SUN, SUN2) if i == 8 else (GLOW, "#6BE86A")), n=6)
    for i, a in enumerate((60, 130, 200, 290)):
        blade(m, at((1.0, 0, 0.7), (0, 0, a)) @ at((0.8, 0, 0)), 2.5, 1.6, 0.5, TEAL, LEAF, TEAL2, drop=-0.2, shape=(0.6, 1.0, 0.0))


@S.model(tris=500)
def JunglePropFern(m):
    """Medium: a fan of striped leaves."""
    m.piece("Body")
    mound(m, 1.9, 0.8)
    for i in range(9):
        a = 40 * i + 8
        long = i % 3 != 1
        blade(m, at((0, 0, 0.5), (0, 0, a)) @ at((0.45, 0, 0), (0, -62 if long else -34, 0)), 5.4 if long else 3.8, 2.3 if long else 2.0, 0.55, (VIO2, TEAL2, "#2B7FA8")[i % 3], ("#C79BFF", LEAF, "#7AF0E0")[i % 3], (VIO2, TEAL2, "#1A5C9A")[i % 3], drop=-1.0 if long else -0.4, shape=(0.35, 0.95, 1.0, 0.7, 0.0), thick=0.2, cup=0.22, tex="stripes", ts=2.2)
    for x, y, z, r in ((0.2, 0.5, 1.6, 0.6), (-0.6, 0.1, 1.5, 0.5), (0.5, -0.4, 1.9, 0.55)):
        pod(m, (x, y, z), r, PINK, "#FFB0D4", n=6, long=1.0)


@S.model(tris=500)
def JunglePropPitchers(m):
    """Low: three cups of glowing nectar."""
    m.piece("Body")
    mound(m, 2.6, 0.7, n=10)
    for x, y, h, r, tx, ty, c, lip, g in ((-0.9, -0.5, 4.3, 1.15, 0, -6, (TEAL, PINK), SUN, GLOW), (1.4, 0.2, 3.1, 0.95, -12, 14, ("#3FB8E8", VIO), "#FFB0D4", SUN), (-0.2, 1.6, 2.2, 0.8, -16, -4, (LEAF, "#FF8A4A"), "#FFF0A0", "#6BF0FF")):
        M = at((x, y, 0.3), (tx, ty, 0))
        o = lambda k: ngon(r * k, 8)
        loft(m, [(o(0.45), 0, hexmix(c[0], VIO2, 0.4)), (o(0.95), h * 0.28, c[0]), (o(0.85), h * 0.62, "#7A6CF0" if x < 1 and y < 0 else "#6A8CF0" if x > 1 else "#F2D05A"), (o(0.95), h * 0.86, c[1]), (o(1.4), h * 0.97, lip), (o(1.3), h, lip), (o(0.95), h * 0.95, c[1])], M, tex="skin", c2=VIO2, smooth=True)
        sheet(m, [(o(0.98), g)], M @ at((0, 0, h * 0.95)), lift=0.05)
        blade(m, M @ at((0, -r * 1.0, h * 0.95), (0, 0, -90)) @ at(rot=(0, -38, 0)), r * 2.0, r * 2.3, 0.25, c[1], hexmix(c[1], WHITE, 0.4), VIO2, shape=(0.75, 1.0, 0.0), cup=-0.2)
    for a in (20, 95, 150, 215, 265, 325):
        blade(m, at((0, 0, 0.45), (0, 0, a)) @ at((1.5, 0, 0)), 2.0, 1.4, 0.4, TEAL, LEAF, TEAL2, drop=-0.2, shape=(0.6, 1.0, 0.0))


@S.model(tris=500)
def JunglePropPods(m):
    """Low: a nest of glowing seeds."""
    m.piece("Body")
    loft(m, [(ngon(2.4, 10), 0, BARK2), (ngon(2.2, 10), 0.6, BARK), (ngon(1.5, 10), 0.95, VIO)], tex="wood", c2=BARK2)
    for i in range(8):
        b = i % 2
        blade(m, at((0, 0, 0.45), (0, 0, 45 * i)) @ at((1.2, 0, 0)), 2.4 if b else 2.9, 2.0, 0.75 if b else 0.45, TEAL if b else VIO, LEAF if b else "#D0B0FF", TEAL2 if b else VIO2, drop=1.1 if b else 0.1, shape=(0.6, 1.0, 0.75, 0.0))
    for x, y, z, r, c, c1 in ((-0.55, -0.5, 2.15, 1.15, GLOW, "#5CD86A"), (0.85, -0.3, 1.75, 0.9, SUN, SUN2), (-0.2, 0.95, 1.6, 0.85, "#FF9CC8", PINK), (1.0, 0.9, 1.3, 0.55, GLOW, "#5CD86A"), (-1.35, 0.6, 1.35, 0.6, SUN, SUN2)):
        pod(m, (x, y, z), r, c, c1, n=8 if r > 0.8 else 6, long=1.25)


S.run()
