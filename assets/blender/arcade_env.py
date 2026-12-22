"""Arcade world kit: inside a giant game hall. Carpet floor, pixel-stepped outlines, tokens, buttons, joysticks, cabinets.

COLOUR LANGUAGE  ground navy carpet      safe tops cream with a blue pixel rim      bouncer = big red push button
                 mover = gamepad         crumble = brick-breaker bricks             cannon = pinball plunger
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from mathutils import Euler, Matrix, Vector

S = kit.Set("arcade_env")

NAVY, NAVY2 = "#2C2C68", "#25235C"
DARK, DARK2 = "#232152", "#181640"
BLUE, BLUE2 = "#2F74FF", "#1B3FC4"
RED, RED2 = "#F2364A", "#B0155A"
YEL, YEL2 = "#FFC92B", "#F2852A"
CREAM, CREAM2 = "#F1E4C6", "#D8AE84"
STEEL, STEEL2 = "#B4BEDD", "#6A73B4"
GREEN, GREEN2 = "#2FCB78", "#138A7C"
SKY, WHITE = "#52D8FF", "#FFFFFF"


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


def pix(w, d, s, n=2):
    """Rectangle with stair-stepped pixel corners, counter-clockwise: n steps of size s."""
    a, b = w / 2, d / 2
    q = [(a, b - n * s)]
    for i in range(1, n + 1):
        q += [(a - i * s, b - (n - i + 1) * s), (a - i * s, b - (n - i) * s)]
    return q + [(-x, y) for x, y in q[::-1]] + [(-x, -y) for x, y in q] + [(x, -y) for x, y in q[::-1]]


def pixels(m, rows, s, pal, M=Matrix(), lift=0.05, **kw):
    """Pixel picture, centred: one string per line, one letter per pixel, pal = letter -> colour. Runs and equal lines merge."""
    h, w = len(rows), max(map(len, rows))
    runs = {}
    out = []
    for j, line in enumerate(rows):
        i, new = 0, {}
        while i < len(line):
            k = i
            while k < len(line) and line[k] == line[i]:
                k += 1
            if line[i] in pal:
                new[(i, k, line[i])] = runs.get((i, k, line[i]), j)
            i = k
        for key, start in runs.items():
            if key not in new:
                out.append((key, start, j))
        runs = new
    out += [(key, start, h) for key, start in runs.items()]
    polys = [([((i - w / 2) * s, (h / 2 - e) * s), ((k - w / 2) * s, (h / 2 - e) * s), ((k - w / 2) * s, (h / 2 - b) * s), ((i - w / 2) * s, (h / 2 - b) * s)], pal[c]) for (i, k, c), b, e in out]
    kw.setdefault("tex", "plain")
    sheet(m, polys, M, lift=lift, **kw)


HEART = ["_RR_RR_", "RWRRRRR", "RWRRRRR", "RRRRRRR", "_RRRRR_", "__RRR__", "___R___"]
CROWN = ["Y___Y___Y", "YY_YYY_YY", "YYYYYYYYY", "YYYYYYYYY", "YRRYBYRRY", "YYYYYYYYY"]
CHERRY = ["_____GGG", "____GG__", "___G_G__", "__G__G__", "RRR__RRR", "RWR__RWR", "RRR__RRR"]
SHIP = ["___W___", "___W___", "__WWW__", "__WBW__", "R_WBW_R", "RWWWWWR", "RW_Y_WR"]
BLOCKS = ["__YY____", "__YY____", "________", "B_____GG", "BBB_RGG_", "PPPPRRRO", "OOPPBROO"]
COIN = ["_YYY_", "YOWYY", "YOWYY", "YOWYY", "_YYY_"]
PAL = dict(R=RED, W=WHITE, Y=YEL, B=BLUE, G=GREEN, O="#FF8A2E", P="#B45CFF", C=SKY, D=DARK)


def lamps(m, w, z, n, c, size=0.6, step=1.5, tall=0.6):
    """Row of painted light bulbs on the four straight sides."""
    for k in range(4):
        sheet(m, [rect((i - (n - 1) / 2) * step, 0, size, tall, c) for i in range(n)], side(90 * k, w / 2, z), lift=0.06)


# ------------------------------------------------------------------ ground
@S.model(tris=300, res=1024)
def ArcadeTile(m):
    """Game hall carpet: a maze line with pellets round the block, confetti shapes inside. Dim, so monsters pop."""
    m.piece("Body")
    look = dict(tex="cloth", c2=NAVY2, ts=3)
    sq = lambda w: rr(w, w, 0)
    loft(m, [(sq(32), 0, NAVY), (sq(32), 1.86, NAVY), (sq(31.72), 2.0, NAVY), (sq(31.0), 2.0, NAVY)], mid=NAVY, **look)
    line, dot = "#3D55B8", "#6B6CB8"
    sheet(m, band(pix(28.6, 28.6, 2.4, 1), pix(27.9, 27.9, 2.4, 1), line), top(2), lift=0.05, tex="plain")
    polys = []
    for k in range(4):
        a = rad(90 * k)
        T = lambda x, y: (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))
        for x in (-9, -3, 3, 9):
            polys.append(([T(x - 0.4, -15.4), T(x + 0.4, -15.4), T(x + 0.4, -14.95), T(x - 0.4, -14.95)], dot))
    sheet(m, polys, top(2), lift=0.05, tex="plain")
    P = top(2)
    pink, teal, gold, vio = "#8A3F86", "#2B7F9C", "#94784A", "#5A48AE"
    sheet(m, band(ngon(2.5, 10), ngon(1.7, 10), teal), P @ at((-7.4, 6.6, 0)), lift=0.05, tex="plain")
    sheet(m, [([(-1.9, -1.4), (1.9, -1.4), (0, 1.9)], pink)], P @ at((6.4, 7.6, 0), (0, 0, 18)), lift=0.05, tex="plain")
    sheet(m, [(star(2.2), gold)], P @ at((7.6, -6.8, 0), (0, 0, 12)), lift=0.05, tex="plain")
    zig = [(-3.6, 0), (-2.2, 1.5), (-0.8, 0), (0.6, 1.5), (2.0, 0), (3.4, 1.5)]
    for x, y, t, c in ((-6.8, -7.2, -20, pink), (0.4, 0.6, 32, vio)):
        sheet(m, [([(p[0], p[1] - 0.45), (q[0], q[1] - 0.45), (q[0], q[1] + 0.45), (p[0], p[1] + 0.45)], c) for p, q in zip(zig, zig[1:])], P @ at((x, y - 0.7, 0), (0, 0, t)), lift=0.05, tex="plain")
    sheet(m, [rect(-0.6, 10.2, 1.5, 1.5, gold, 20), rect(-11, -1.2, 1.3, 1.3, vio, 40), rect(1.4, -10.4, 1.4, 1.4, teal, 10), rect(11, 0.8, 1.3, 1.3, pink, 35), rect(-1.6, -4.6, 1.0, 1.0, teal, 30), rect(3.8, 3.8, 0.9, 0.9, teal, 0), rect(-3.6, 3, 0.9, 0.9, pink, 15)], P, lift=0.05, tex="plain")


# ------------------------------------------------------------------ pillars
def deck(m, w, s, z, low, d=None, c=BLUE, c2=BLUE2, inner=1.4, **kw):
    """Pixel-stepped slab: saturated rim with a light line, cream top."""
    d = d or w
    o = lambda k: pix(w - k, d - k, s)
    loft(m, [(o(0.5), low, hexmix(c, c2, 0.8)), (o(0), low + 0.25, c), (o(0), z - 0.3, c), (o(0.6), z, hexmix(c, WHITE, 0.45))], c2=c2, tex="skin")
    sheet(m, [(o(inner), CREAM)], top(z), lift=0.04, tex="metal", c2=CREAM2, ts=1.2)


@S.model(tris=500)
def ArcadeCap(m):
    m.piece("Body")
    s = 1.35
    loft(m, [(pix(9.2, 9.2, s), 0, DARK), (pix(9.2, 9.2, s), 0.7, NAVY), (pix(11, 11, s), 1.35, "#4A4AA8")], c2=DARK2)
    deck(m, 12, s, 2.96, 1.25)
    lamps(m, 12, 2.05, 4, YEL, 0.75, 1.5, 0.75)
    T = top(3.0)
    sheet(m, band(pix(8.9, 8.9, 1.0), pix(8.2, 8.2, 1.0), "#7FA6F2"), T, lift=0.03, tex="plain")
    pixels(m, HEART, 0.78, PAL, T, lift=0.04)
    sheet(m, [rect(x * 3.35, y * 3.35, 0.62, 0.62, YEL2) for x in (-1, 1) for y in (-1, 1)], T, lift=0.03, tex="plain")


@S.model(tris=250)
def ArcadeColumn(m):
    """A stack of game tokens. Every joint sits in a groove, so copies stack without a seam."""
    m.piece("Body")
    H, h, n = 8, 8 / 3, 10
    u = lambda z, c: unshade(z, H, c)
    coins = ((YEL, "#F0A424", "#D9771F"), (RED, "#CE2547", "#8E1048"), (YEL, "#F0A424", "#D9771F"))
    rings = []  # one closed shape: open rings confuse the kit's hidden-face test
    for i, (a, b, _) in enumerate(coins):
        z = i * h
        rib = lambda zz, k: [u(zz, hexmix(a, WHITE, k)) if j % 2 else u(zz, b) for j in range(n)]
        rings += [(ngon(4.6, n), z + 0.4, rib(z, 0.0)), (ngon(4.6, n), z + h - 0.4, rib(z + h, 0.1))]
        rings += [(ngon(4.2, n), z + h, u(z + h, a), u(z + h, coins[i + 1][1]))] if i < 2 else [(ngon(4.2, n), z + h, u(z + h, a))]
    loft(m, [(ngon(4.2, n), 0, u(0, coins[0][1]))] + rings, tex="metal", c2="#D2581E", ts=1.2)
    for i, (_, _, c) in enumerate(coins):
        for j in range(n):  # one notch per facet: the reeded edge of a coin
            F = side(360 * j / n + 90, 4.6 * math.cos(math.pi / n), (i + 0.5) * h)
            sheet(m, [rect(0, 0, 0.8, 1.15, u((i + 0.5) * h, c))], F, lift=0.05, tex="plain")


@S.model(tris=800)
def ArcadeTower(m):
    """Top of the biggest machine: marquee screens below, four joysticks on the corners."""
    m.piece("Body")
    s = 1.7
    loft(m, [(pix(10.6, 10.6, 1.2), 0, DARK), (pix(10.6, 10.6, 1.2), 3.0, "#4A4AA8"), (pix(12.6, 12.6, 1.5), 4.1, "#5C5CC4")], c2=DARK2)
    deck(m, 14, s, 5.96, 4.0, c=RED, c2=RED2)
    lamps(m, 14, 5.0, 5, YEL, 0.85, 1.5, 0.85)
    for k, art in enumerate((CHERRY, COIN, SHIP, BLOCKS)):
        F = side(90 * k, 5.3, 1.6)
        sheet(m, [(rr(6.4, 2.7, 0), STEEL)], F, lift=0.05, tex="metal", c2=STEEL2)
        sheet(m, [(rr(5.9, 2.2, 0), "#17205E")], F, lift=0.09)
        pixels(m, art, 0.29, PAL, F, lift=0.13, tex="glow")
        for x in (-2.1, 2.1):
            sheet(m, [rect(x, 0, 0.5, 0.5, YEL, 45), rect(x * 0.72, 0.6, 0.24, 0.24, WHITE)], F, lift=0.12)
    T = top(6.0)
    sheet(m, band(ngon(4.4, 16), ngon(3.8, 16), "#7FA6F2"), T, lift=0.03, tex="plain")
    sheet(m, [(ngon(3.8, 16), "#3E62D8")], T, lift=0.03, tex="skin", c2=BLUE2)
    pixels(m, CROWN, 0.62, dict(Y=YEL, R=RED, B=SKY), T, lift=0.07)
    for k, (c, c2) in enumerate(((RED, RED2), (YEL, YEL2), (GREEN, GREEN2), (BLUE, BLUE2))):
        a = rad(45 + 90 * k)
        M = at((math.cos(a) * 7.1, math.sin(a) * 7.1, 0), (0, 0, 45 + 90 * k))
        loft(m, [(ngon(1.05, 6), 4.2, DARK), (ngon(1.3, 6), 6.1, NAVY), (ngon(0.85, 6), 6.5, "#5C5CC4")], M, c2=DARK2)
        loft(m, [(ngon(0.3, 5), 6.4, STEEL2), (ngon(0.3, 5), 7.6, STEEL)], M)
        orb(m, (0, 0, 7.95), 0.95, c, n=7, M=M, c2=c2, smooth=True)


# ------------------------------------------------------------------ gameplay pieces
@S.model(tris=500)
def ArcadeBouncer(m):
    """The big red button. Of course you want to jump on it."""
    m.piece("Body")
    o = lambda k: pix(8 - k, 8 - k, 0.9, 1)
    loft(m, [(o(0.5), 0, DARK), (o(0), 0.3, "#4A4AA8"), (o(0), 1.15, "#5C5CC4"), (o(0.5), 1.45, "#8C8CE8")], c2=DARK2)
    sheet(m, [(o(1.0), YEL)], top(1.45), lift=0.02, tex="metal", c2=YEL2)
    lamps(m, 8, 0.72, 4, SKY, 0.7, 1.35, 0.4)
    loop(m, [(ngon(3.5, 14), 1.3, STEEL2), (ngon(3.4, 14), 1.95, STEEL), (ngon(2.85, 14), 1.95, WHITE), (ngon(2.8, 14), 1.2, DARK)], tex="metal", c2=STEEL2)
    sheet(m, [rect(x * 3.0, y * 3.0, 0.7, 0.7, RED) for x in (-1, 1) for y in (-1, 1)], top(1.47), lift=0.03, tex="plain")
    m.piece("Extra", joint=(0, 0, 1.3))
    loft(m, [(ngon(2.7, 14), 1.0, RED2), (ngon(2.7, 14), 2.35, RED), (ngon(2.4, 14), 2.75, "#FF6A70"), (ngon(1.95, 14), 2.95, RED)], mid=RED, tex="skin", c2="#D81E50", smooth=True)
    T = top(2.95)
    sheet(m, chevron(0, 0.55, 2.3, 1.0, 0.62, WHITE) + chevron(0, -0.55, 2.3, 1.0, 0.62, "#FFD9D2"), T, lift=0.04, tex="plain")


@S.model(tris=400)
def ArcadeMover(m):
    """A flying gamepad."""
    m.piece("Body")
    q = [(6.0, 0), (6.0, 2.6), (5.0, 4.0), (3.2, 4.0), (2.4, 3.4)]
    o = q + [(-x, y) for x, y in q[::-1]] + [(-x, -y) for x, y in q[1:]] + [(x, -y) for x, y in q[:0:-1]]
    o = o[:10] + [p for p in o[10:] if p != (-6.0, 0) and p != (6.0, 0)]
    o = [p for i, p in enumerate(o) if p not in o[:i]]
    k = lambda d: shrink(o, d)
    vio, vio2 = "#7A4DE8", "#4A22A8"
    loft(m, [(k(0.9), 0.35, DARK), (k(0.1), 0.8, vio2), (k(0), 1.6, vio), (k(0.35), 1.96, "#B79CFF")], c2=vio2, tex="skin")
    sheet(m, [(k(0.7), CREAM)], top(1.96), lift=0.04, tex="metal", c2=CREAM2, ts=1.2)
    T = top(2.0)
    d = T @ at((-3.5, 0, 0))
    sheet(m, [rect(0, 0, 1.1, 3.1, "#3A3A8C"), rect(-1.05, 0, 1.0, 1.1, "#3A3A8C"), rect(1.05, 0, 1.0, 1.1, "#3A3A8C")], d, lift=0.03, tex="plain")
    sheet(m, [([(0.95, -0.36), (1.45, 0), (0.95, 0.36)], YEL), ([(-0.95, 0.36), (-1.45, 0), (-0.95, -0.36)], YEL)], d, lift=0.06, tex="plain")
    for x, y, c, c2 in ((2.7, -0.75, RED, RED2), (4.3, 0.75, YEL, YEL2)):
        sheet(m, [(ngon(0.98, 10), c2)], T @ at((x, y, 0)), lift=0.03, tex="plain")
        sheet(m, [(ngon(0.78, 10), c)], T @ at((x, y, 0)), lift=0.06, tex="plain")
    sheet(m, [rect(-0.65, -0.9, 0.95, 0.4, STEEL2, 25), rect(0.65, -0.9, 0.95, 0.4, STEEL2, 25)] + [rect(x, 1.1, 0.3, 1.0, STEEL2) for x in (-0.6, 0, 0.6)], T, lift=0.03, tex="plain")
    for x in (-1, 1):
        for y in (-1, 1):
            loft(m, [(ngon(0.7, 6), 0, "#CFF6FF"), (ngon(1.0, 6), 0.55, SKY)], at((x * 4.2, y * 2.4, 0)), tex="glow")


@S.model(tris=350)
def ArcadeCrumble(m):
    """Brick-breaker bricks, already hit: jagged black gaps, pixels falling off."""
    m.piece("Body")
    loft(m, [(rr(6.9, 6.9, 0.3), 0, "#7A1A20"), (rr(7.2, 7.2, 0.3), 1.35, "#FF6A1E")], mid="#FFE27A", tex="glow")
    rows = [(3.0, RED, RED2, ((-4, -0.7), (-0.4, 2.6), (2.95, 4.0))), (1.0, "#FF8A2E", "#D84A2A", ((-4, -2.4), (-2.1, 1.0), (1.35, 4.0))), (-1.0, YEL, YEL2, ((-4, -0.3), (0.05, 2.3), (2.6, 4.0))), (-3.0, GREEN, GREEN2, ((-3.7, -2.0), (-1.65, 1.6), (1.95, 3.2)))]
    for r, (y, c, c2, cells) in enumerate(rows):
        for i, (a, b) in enumerate(cells):
            w = b - a
            dz = 0.0 if (r + i) % 3 else 0.16
            M = at(((a + b) / 2, y, 0), (0, 0, (0, 2.5, -3)[(r * 2 + i) % 3]))
            loft(m, [(rr(w - 0.1, 1.72, 0), 0.4 + dz, c2), (rr(w - 0.1, 1.72, 0), 1.84 - dz, c), (rr(w - 0.42, 1.4, 0), 2.0 - dz, hexmix(c, WHITE, 0.3))], M, tex="skin", c2=c2)
            if w > 2.4:  # stair-shaped crack right through the brick
                D = M @ at((0, 0, 2.0 - dz))
                f, x = (1, -1)[(r + i) % 2], (0.25, -0.3, 0.05)[r % 3]
                steps = ((-0.56, 0.52, 0.2, 0.36), (-0.3, 0.3, 0.72, 0.2), (-0.04, 0.05, 0.2, 0.36), (0.22, -0.16, 0.72, 0.2), (0.48, -0.46, 0.2, 0.44))
                sheet(m, [rect(x + a_ * f, b_, w_, h_, "#4A1230") for a_, b_, w_, h_ in steps], D, lift=0.04, tex="plain")
    for x, y, z, w, c in ((3.75, -3.2, 1.2, 0.7, GREEN), (3.6, -2.3, 0.5, 0.5, YEL), (-3.95, -3.4, 0.75, 0.55, GREEN), (3.9, 3.9, 0.8, 0.55, RED), (-4.05, 2.0, 0.9, 0.5, "#FF8A2E")):
        m.box((x, y, z), (w, w, w), c, bevel=0, tex="glow")


@S.model(tris=800)
def ArcadeCannon(m):
    """Pinball plunger: red and white barrel, spring coils, two flippers as brackets."""
    m.piece("Body")
    o = lambda k: pix(7 - k, 7 - k, 0.8, 1)
    loft(m, [(o(0.4), 0, DARK), (o(0), 0.3, BLUE2), (o(0), 0.8, BLUE), (o(0.5), 1.05, "#8FB4FF")], c2=BLUE2, tex="skin")
    sheet(m, [(o(1.1), CREAM)], top(1.05), lift=0.04, tex="metal", c2=CREAM2)
    lamps(m, 7, 0.55, 4, YEL, 0.55, 1.3, 0.36)
    loft(m, [(ngon(2.2, 10), 1.0, NAVY), (ngon(1.8, 10), 1.7, "#5C5CC4")], c2=DARK2)
    P = Vector((0, -0.4, 3.6))
    flip = [(-1.5, 1.0), (1.5, 1.0), (1.25, 3.7), (0.85, 4.5), (0, 4.85), (-0.85, 4.5), (-1.25, 3.7)]
    for s in (-1, 1):
        m.plate((s * 2.95, P.y, 0), [(x * s, z) for x, z in flip][::s], 0.75, YEL, rot=(0, 0, 90 * s), tex="skin", c2=YEL2, bevel=0.1)
        M = at((s * 3.3, P.y, P.z), (0, 90 * s, 0))
        loft(m, [(ngon(0.8, 8), -0.1, RED2), (ngon(0.8, 8), 0.2, RED), (ngon(0.55, 8), 0.34, "#FF8A8A")], M, c2=RED2, tex="skin")
    m.piece("Head", joint=tuple(P))
    B = at(tuple(P), (-46, 0, 0))
    r = lambda v: ngon(v, 10)
    # barrel wall: outside, flared lip, inside. Closed at the bottom by the breech
    loop(m, [(r(2.3), -1.2, RED), (r(2.35), 3.3, RED), (r(2.95), 4.1, RED), (r(2.95), 4.6, "#FF6A70"), (r(2.2), 4.6, CREAM), (r(1.95), 3.6, "#5C2A8C"), (r(1.9), -0.6, DARK)], B, tex="skin", c2=RED2)
    loft(m, [(r(0.9), -2.3, STEEL2), (r(1.9), -1.9, STEEL), (r(2.4), -1.1, STEEL), (r(2.0), -0.6, STEEL)], B, c2=STEEL2)
    loft(m, [(ngon(0.45, 8), -3.0, YEL2), (ngon(0.7, 8), -2.75, YEL), (ngon(0.7, 8), -2.4, YEL), (ngon(0.4, 8), -2.2, YEL)], B, tex="skin", c2=YEL2)
    sheet(m, [(r(1.9), SKY)], B @ at((0, 0, -0.6)), lift=0.05)
    for z in (0.0, 1.35, 2.7):  # the spring
        loop(m, [(r(2.3), z - 0.26, STEEL2), (r(2.72), z, WHITE), (r(2.3), z + 0.26, STEEL)], B @ at(rot=(5, 0, 0)), tex="metal", c2=STEEL2)
    a = [(2.52 * math.cos(rad(36 * i)), 2.52 * math.sin(rad(36 * i))) for i in range(10)]
    sheet(m, [rect(x, y, 0.46, 0.46, YEL if i % 2 else WHITE, 36 * i) for i, (x, y) in enumerate(a)], B @ at((0, 0, 4.6)), lift=0.05)


# ------------------------------------------------------------------ border and decoration
def picture(m, M, w, h, art, s, back=("#14205E", "#2A3FA0")):
    """Screen: grey frame, dark glass that glows towards the bottom, a pixel picture."""
    sheet(m, [(rr(w, h, 0), DARK2)], M, lift=0.04, tex="plain")
    sheet(m, [([(-w / 2 + 0.25, -h / 2 + 0.25), (w / 2 - 0.25, -h / 2 + 0.25), (w / 2 - 0.25, h / 2 - 0.25), (-w / 2 + 0.25, h / 2 - 0.25)], [back[1], back[1], back[0], back[0]])], M, lift=0.08)
    pixels(m, art, s, PAL, M, lift=0.12, tex="glow")


@S.model(tris=500)
def ArcadeWall(m):
    """Three arcade machines side by side."""
    m.piece("Body")
    sill = [(-2.45, 0), (2.5, 0), (2.5, 0.55), (2.3, 0.8), (-2.45, 0.8)]
    loft(m, [(sill, -8, [DARK, NAVY, "#5C5CC4", "#5C5CC4", NAVY]), (sill, 8, [DARK, NAVY, "#5C5CC4", "#5C5CC4", NAVY])], X, c2=DARK2)
    prof = [(-2.3, 0.6), (1.7, 0.6), (1.7, 3.0), (2.4, 3.3), (2.4, 3.75), (0.95, 4.2), (0.0, 7.0), (0.35, 7.25), (-0.05, 8.75), (-0.4, 9.0), (-2.3, 9.0)]
    for x, c, c2, art, s, (e, e2) in ((-5.33, RED, RED2, SHIP, 0.33, (YEL, YEL2)), (0, YEL, YEL2, BLOCKS, 0.36, (BLUE, BLUE2)), (5.33, "#1FB6C4", "#1669A8", CHERRY, 0.33, (RED, RED2))):
        side_c = [hexmix(c, c2, 0.6), hexmix(c, c2, 0.6), c, c, hexmix(c, WHITE, 0.3), hexmix(c, WHITE, 0.1), c, c, c, hexmix(c, WHITE, 0.25), c]
        loft(m, [(prof, x - 2.5, side_c), (prof, x + 2.5, side_c)], X, tex="skin", c2=c2)
        picture(m, slope(x, (0.95, 4.2), (0.0, 7.0)), 4.3, 2.7, art, s)
        M = slope(x, (0.35, 7.25), (-0.05, 8.75))
        sheet(m, [(rr(4.5, 1.15, 0), e)], M, lift=0.05)
        sheet(m, [rect(-1.5, 0, 0.55, 0.55, WHITE, 45), rect(1.5, 0, 0.55, 0.55, WHITE, 45), rect(0, 0, 1.7, 0.5, hexmix(e2, DARK, 0.3))], M, lift=0.09)
        C = slope(x, (2.4, 3.75), (0.95, 4.2))
        sheet(m, [(rr(4.5, 1.25, 0), DARK)], C, lift=0.04, tex="metal", c2=DARK2)
        sheet(m, [(move(ngon(0.27, 6), a, b), k) for a, b, k in ((0.5, -0.1, YEL), (1.15, 0.15, RED), (1.8, -0.1, SKY))], C, lift=0.09)
        S_ = C @ at((-1.2, 0, 0))
        loft(m, [(ngon(0.13, 4), 0, STEEL), (ngon(0.13, 4), 0.75, STEEL)], S_)
        orb(m, (0, 0, 0.95), 0.36, e, n=6, M=S_, c2=e2, smooth=True)
        F = side(0, 1.7, 1.75)
        sheet(m, [rect(x_ - x, 0, 1.1, 1.35, "#2A2A62") for x_ in (-0.9, 0.9)], F, lift=0.05, tex="metal", c2=DARK2)
        sheet(m, [rect(x_ - x, 0.2, 0.22, 0.5, "#FF8A2E") for x_ in (-0.9, 0.9)], F, lift=0.09)
        sheet(m, [rect(x, 0.75 + 0.5 * i, 2.6, 0.22, hexmix(c, DARK, 0.45)) for i in range(3)], at((0, 0, 9.0)) @ at((0, -2.65, 0)), lift=0.05, tex="plain")


@S.model(tris=500)
def ArcadePropJoystick(m):
    """Tall: one giant joystick on its box."""
    m.piece("Body")
    o = lambda k: pix(7.4 - k, 6.4 - k, 0.8, 1)
    loft(m, [(o(0.4), 0, DARK), (o(0), 0.35, BLUE2), (o(0), 1.9, BLUE), (o(0.6), 2.3, "#8FB4FF")], tex="skin", c2=BLUE2)
    sheet(m, [(o(1.3), YEL)], top(2.3), lift=0.04, tex="metal", c2=YEL2)
    F = side(0, 3.2, 1.1)
    sheet(m, [rect(-2.0 + i, 0, 0.55, 0.55, RED if i % 2 else WHITE) for i in range(5)], F, lift=0.06)
    A, Bp = (0.55, -0.55, 2.2), (0.0, 0.0, 9.0)
    M = along(A, Bp)
    loft(m, [(ngon(2.05, 12), 0.05, DARK), (ngon(1.7, 12), 0.6, "#4A4AA8"), (ngon(1.45, 12), 0.65, DARK), (ngon(1.2, 12), 1.2, "#4A4AA8"), (ngon(1.0, 12), 1.25, DARK), (ngon(0.75, 12), 1.8, "#4A4AA8")], M, tex="skin", c2=DARK2)
    loft(m, [(ngon(0.5, 8), 1.6, STEEL2), (ngon(0.5, 8), 6.0, WHITE)], M, c2=STEEL2)
    loft(m, [(ngon(0.6, 8), 4.7, YEL2), (ngon(0.95, 8), 5.0, YEL), (ngon(0.95, 8), 5.3, YEL)], M, tex="skin", c2=YEL2)
    orb(m, (0, 0, 7.0), 2.0, RED, n=11, M=M, c2="#C8184A", smooth=True)
    for x, y, c, c2 in ((-2.35, 1.5, GREEN, GREEN2), (-0.4, 2.0, RED, RED2)):
        loft(m, [(ngon(0.85, 9), 2.2, WHITE), (ngon(0.85, 9), 2.45, WHITE)], at((x, y, 0)), tex="metal", c2=STEEL2)
        loft(m, [(ngon(0.62, 9), 2.4, c2), (ngon(0.62, 9), 2.75, c), (ngon(0.4, 9), 2.9, hexmix(c, WHITE, 0.35))], at((x, y, 0)), tex="skin", c2=c2)


@S.model(tris=500)
def ArcadePropPinball(m):
    """Medium: a pinball table you can read from above."""
    m.piece("Body")
    M = at((0, 0.4, 3.1), (-9, 0, 0))
    for x in (-1.9, 1.9):
        for y, h in ((3.6, 2.5), (-2.9, 3.4)):
            m.box((x, y, h / 2), (0.55, 0.55, h), STEEL, bevel=0, taper=1.25, tex="metal", c2=STEEL2)
    loft(m, [(rr(4.6, 8.2, 0), -0.9, RED2), (rr(5.0, 8.6, 0), 0.55, RED)], M, tex="skin", c2=RED2)
    f = lambda w, d: rr(w, d, 0)
    loop(m, [(f(5.0, 8.6), 0.5, STEEL), (f(5.0, 8.6), 1.0, STEEL), (f(4.4, 8.0), 1.0, WHITE), (f(4.4, 8.0), 0.5, STEEL2)], M, tex="metal", c2=STEEL2)
    T = M @ top(0.55)
    sheet(m, [([(-2.2, -4), (2.2, -4), (2.2, 4), (-2.2, 4)], ["#5A3AD0", "#5A3AD0", "#1FA8C8", "#1FA8C8"])], T, lift=0.03, tex="skin", c2="#3A2AA0")
    sheet(m, [rect(1.65, -0.3, 0.12, 6.0, WHITE), (star(1.0), YEL), ([(-2.2, -2.2), (-2.2, -3.4), (-0.95, -3.4)], YEL), ([(1.55, -2.2), (0.4, -3.4), (1.55, -3.4)], YEL)], T @ at((0, -0.4, 0)), lift=0.06, tex="plain")
    for x, y, c, c2 in ((-0.95, 1.2, RED, RED2), (0.75, 1.5, GREEN, GREEN2), (-0.1, 2.7, YEL, YEL2)):
        B = T @ at((x, y, 0))
        loft(m, [(ngon(0.5, 8), 0, WHITE), (ngon(0.5, 8), 0.35, WHITE), (ngon(0.72, 8), 0.36, c), (ngon(0.5, 8), 0.62, hexmix(c, WHITE, 0.4))], B, tex="skin", c2=c2)
    for s in (-1, 1):
        box(m, T, (s * 0.75 - 0.15, -2.75, 0.2), (1.2, 0.34, 0.36), "#FF8A2E", rot=(0, 0, s * 26), tex="skin", c2=RED)
    orb(m, (-0.2, -1.7, 0.38), 0.36, "#E6ECFF", n=6, M=T, tex="metal", c2=STEEL2, smooth=True)
    # head box with the score picture
    loft(m, [(rr(4.6, 1.3, 0), 3.4, RED2), (rr(5.4, 1.5, 0), 4.6, RED), (rr(5.4, 1.5, 0), 8.2, RED), (rr(5.0, 1.1, 0), 8.5, "#FF7A7A")], at((0, -3.9, 0)), tex="skin", c2=RED2)
    picture(m, side(0, -3.15, 6.45), 4.8, 3.1, CROWN, 0.4)
    m.box((0, -3.9, 8.75), (1.2, 0.8, 0.7), YEL, bevel=0, taper=0.7, tex="glow")


@S.model(tris=500)
def ArcadePropClaw(m):
    """Medium: claw machine full of bouncy prizes."""
    m.piece("Body")
    q = lambda w: rr(w, w, 0.5)
    vio, vio2 = "#8A5CFF", "#4E24B8"
    loft(m, [(q(5.0), 0, vio2), (q(5.2), 0.3, vio), (q(5.2), 2.5, vio), (q(4.8), 2.7, "#C4AEFF")], tex="skin", c2=vio2)
    sheet(m, [rect(-1.1, 0, 1.9, 1.3, DARK2), rect(1.25, 0.1, 1.4, 1.1, CREAM)], side(0, 2.6, 1.4), lift=0.05, tex="plain")
    sheet(m, [rect(-1.1, -0.45, 1.9, 0.3, YEL), rect(1.0, 0.1, 0.42, 0.42, RED), rect(1.6, 0.1, 0.42, 0.42, GREEN)], side(0, 2.6, 1.4), lift=0.09)
    m.box((0, -2.2, 4.6), (4.6, 0.3, 4.2), "#4AA8F0", bevel=0, tex="skin", c2="#3A5CD8")
    sheet(m, [rect(x, y, 0.45, 0.45, "#BDEBFF", 45) for x, y in ((-1.5, 1.2), (0, 0.6), (1.5, 1.2))], side(0, -2.05, 4.6), lift=0.04, tex="plain")
    for x in (-2.25, 2.25):
        for y in (-2.15, 2.15):
            m.box((x, y, 4.6), (0.38, 0.38, 4.2), WHITE, bevel=0, tex="metal", c2=STEEL2)
    loft(m, [(q(5.0), 6.5, YEL2), (q(5.5), 6.8, YEL), (q(5.5), 7.7, YEL), (q(4.9), 8.0, "#FFE58A")], tex="skin", c2=YEL2)
    pixels(m, COIN, 0.62, dict(Y="#FF8A2E", O=RED, W=WHITE), top(8.0), lift=0.04)
    for k in range(4):
        sheet(m, [rect(-1.8 + 0.9 * i, 0, 0.5, 0.5, RED if i % 2 else WHITE) for i in range(5)], side(90 * k, 2.75, 7.25), lift=0.05)
    for x, y, z, r, c, c2 in ((-1.3, 1.2, 3.2, 0.95, "#FF5C9E", RED2), (0.4, 1.35, 3.1, 0.85, YEL, YEL2), (1.55, 0.5, 3.2, 0.85, GREEN, GREEN2), (0.1, -0.2, 3.5, 1.05, SKY, BLUE), (-1.5, -0.7, 3.3, 0.9, "#FF8A2E", RED)):
        orb(m, (x, y, z), r, c, n=7, tex="stripes" if x < -1.4 else "skin", c2=c2, smooth=True)
    C = at((0.5, 0.6, 5.2))
    loft(m, [(ngon(0.14, 5), 0.2, STEEL2), (ngon(0.14, 5), 1.6, STEEL)], C)
    loft(m, [(ngon(0.35, 6), -0.05, STEEL), (ngon(0.55, 6), 0.3, WHITE)], C, c2=STEEL2)
    for i in range(3):
        m.box(tuple(C @ Vector((0.6 * math.cos(rad(120 * i + 30)), 0.6 * math.sin(rad(120 * i + 30)), -0.2))), (0.2, 0.24, 0.95), STEEL, rot=(0, -28, 120 * i + 30), bevel=0, tex="metal")


@S.model(tris=500)
def ArcadePropTokens(m):
    """Low: spilled game tokens."""
    m.piece("Body")

    def token(M, r, c, c2, art, s, h=0.55, n=10):
        loft(m, [(ngon(r * 0.94, n), 0, c2), (ngon(r, n), 0.12, c), (ngon(r, n), h - 0.12, c), (ngon(r * 0.92, n), h, hexmix(c, WHITE, 0.4))], M, tex="metal", c2=c2)
        if art:
            sheet(m, [(ngon(r * 0.74, n), c2)], M @ top(h), lift=0.02, tex="skin", c2=hexmix(c2, c, 0.5))
            pixels(m, art, s, PAL, M @ top(h), lift=0.05)

    token(at((0.9, 0.5, 0)), 2.0, YEL, YEL2, None, 0)
    token(at((1.05, 0.35, 0.53), (0, 0, 10)), 2.0, "#FF6A4A", RED2, None, 0)
    token(at((0.85, 0.5, 1.06)), 2.0, YEL, YEL2, HEART, 0.27)
    token(at((-1.8, 1.5, 0.0), (0, 0, 20)), 1.6, "#FF6A4A", RED2, ["_YY_", "YYYY", "YYYY", "_YY_"], 0.36)
    token(at((-1.5, -1.0, 2.0), (-68, 0, 10)) @ at((0, 0, -0.3)), 2.1, YEL, YEL2, CROWN, 0.26)
    token(at((2.5, 2.3, 0.0), (0, 0, 5)), 1.2, "#5CC8F0", BLUE, None, 0, h=0.4, n=10)


@S.model(tris=500)
def ArcadePropConsole(m):
    """Low: home console with a game plugged in and its gamepad."""
    m.piece("Body")
    G, G2 = "#D8DCEE", "#8A8CC4"
    C = at((0, -1.2, 0))
    loft(m, [(rr(6.6, 4.4, 0.4), 0, G2), (rr(6.8, 4.6, 0.4), 0.3, G), (rr(6.8, 4.6, 0.4), 1.2, G), (rr(6.2, 4.0, 0.4), 1.6, WHITE)], C, c2=G2)
    sheet(m, [rect(-2.2, 0, 1.5, 0.5, DARK), rect(0.9, 0, 0.6, 0.5, RED), rect(1.8, 0, 0.6, 0.5, YEL)], C @ side(0, 2.3, 0.75), lift=0.05, tex="plain")
    T = C @ top(1.6)
    sheet(m, [rect(0, 1.0, 4.4, 1.3, DARK2), rect(-1.9, -1.1, 1.2, 0.8, RED), rect(-0.4, -1.1, 1.2, 0.8, "#8A8CC4"), rect(1.7, -1.1, 0.5, 0.5, GREEN)] + [rect(2.6, 0.3 + 0.35 * i, 0.6, 0.16, G2) for i in range(5)], T, lift=0.03, tex="plain")
    K = C @ at((0, -1.0, 1.5), (6, 0, 0))
    loft(m, [(rr(3.6, 0.8, 0), 0, RED2), (rr(3.6, 0.8, 0), 2.7, RED), (rr(3.0, 0.8, 0), 2.7, RED), (rr(3.0, 0.8, 0), 3.2, "#FF7A7A")], K, tex="skin", c2=RED2)
    picture(m, K @ side(0, 0.4, 1.55), 2.9, 2.0, SHIP, 0.23)
    P = at((0.9, 3.0, 0), (0, 0, -14))
    loft(m, [(rr(4.2, 1.9, 0.6), 0, BLUE2), (rr(4.4, 2.1, 0.6), 0.2, BLUE), (rr(4.4, 2.1, 0.6), 0.55, BLUE), (rr(4.0, 1.7, 0.5), 0.75, "#8FB4FF")], P, tex="skin", c2=BLUE2)
    T = P @ top(0.75)
    sheet(m, [rect(-1.2, 0, 0.36, 1.05, WHITE), rect(-1.56, 0, 0.36, 0.36, WHITE), rect(-0.84, 0, 0.36, 0.36, WHITE), (move(ngon(0.3, 8), 0.8, -0.15), RED), (move(ngon(0.3, 8), 1.45, 0.15), YEL)], T, lift=0.04, tex="plain")
    pipe(m, [(1.4, 2.2, 0.35), (1.6, 1.7, 0.2), (2.9, 1.7, 0.2), (3.7, 0.9, 0.2), (3.2, -0.2, 0.45)], 0.17, DARK, sides=5, tex="skin", smooth=True)


S.run()
