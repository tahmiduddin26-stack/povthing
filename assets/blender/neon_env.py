"""Neon Undercity world kit: night rooftops. Quiet violet metal everywhere, thin glowing edges tell you what a thing does.

COLOUR LANGUAGE (the monsters here are hot pink, cyan, taxi yellow, orange, white, lime: big areas stay violet)
  ground  dark violet asphalt, dim teal lane line        safe platforms  lilac tops, cyan glowing edge
  bouncer magenta edge      mover  yellow chevrons       crumble  hot pink cracks      cannon  yellow + cyan coils
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from mathutils import Euler, Matrix, Vector

S = kit.Set("neon_env")

ASPH, ASPH2 = "#4D3E98", "#3E3182"
WALL, WALL2 = "#54459E", "#7A2F9A"  # building sides
TOP, TOP2 = "#8878D6", "#7440CC"  # what players stand on
DARK, DARK2 = "#332868", "#4B1F70"
STEEL, STEEL2 = "#A9A6DE", "#6A5FC0"
CYAN, PINK, YEL = "#25E4FF", "#FF35B0", "#FFCF33"
TEAL = "#1E9DBE"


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


def rim(m, w, d, ch, z, c=CYAN, high=0.42, cut=0.42, M=Matrix()):
    """The signature edge: the cut top edge of a slab glows. Seen from above and from the side."""
    hot = hexmix(c, "#FFFFFF", 0.35)
    loop(m, [(rr(w - 0.3, d - 0.3, ch), z - high - 0.12, c), (rr(w, d, ch), z - high, c), (rr(w, d, ch), z - cut * 0.75, c),
             (rr(w - cut * 1.6, d - cut * 1.6, ch - cut * 0.35), z + 0.02, hot), (rr(w - cut * 2.3, d - cut * 2.3, ch - cut * 0.5), z + 0.02, c), (rr(w - 1.4, d - 1.4, ch), z - high, c)], M)


def puddle(m, x, y, rx, ry, seed, z, c, cols, lift=0.05):
    """Rain on the roof: a flat wobbly pool that mirrors the signs. cols run round the rim, c is the middle."""
    rnd = random.Random(seed)
    n = 10
    k = [rnd.uniform(0.72, 1.12) for _ in range(n)]
    p = [(x + math.cos(2 * math.pi * i / n) * rx * k[i], y + math.sin(2 * math.pi * i / n) * ry * k[i]) for i in range(n)]
    v = [cols[i * len(cols) // n] for i in range(n)]
    sheet(m, [([p[i], p[(i + 1) % n], (x, y)], [v[i], v[(i + 1) % n], c]) for i in range(n)], at((0, 0, z)), lift=lift)


LIT = [("#FFD98A", "#F29A3C"), ("#7FE6FF", "#2489D8"), ("#F08AE0", "#9C2BB4")]
OFF = [("#2B2162", "#3C2F85"), ("#30256E", "#463693")]


def windows(rnd, xs, ys, w, h, lit=0.45, warm=0.6):
    """Night windows, lit ones brighter at the top. Returns polys for sheet()."""
    out = []
    for y in ys:
        for x in xs:
            a, b = (LIT[0] if rnd.random() < warm else rnd.choice(LIT[1:])) if rnd.random() < lit else rnd.choice(OFF)
            p, _ = rect(x, y, w, h, None)
            out.append((p, [b, b, a, a]))
    return out


# ------------------------------------------------------------------ ground
@S.model(tris=300, res=1024)
def NeonTile(m):
    m.piece("Body")
    look = dict(tex="bone", c2=ASPH2, ts=2.6)
    sq = lambda w: rr(w, w, 0)
    loft(m, [(sq(32), 0, ASPH), (sq(32), 1.86, ASPH), (sq(31.72), 2.0, ASPH), (sq(31.0), 2.0, ASPH)], mid=ASPH, **look)
    o = lambda w, ch: rr(w, w, ch)
    # lane line round the block with its light spilling on the asphalt
    glow = hexmix(ASPH, "#2A6FB0", 0.5)
    sheet(m, band(o(31.4, 7.9), o(29.0, 7.0), ASPH, glow) + band(o(29.0, 7.0), o(25.4, 5.6), glow, ASPH), at((0, 0, 2)), lift=0.03, **look)
    sheet(m, band(o(29.3, 7.12), o(28.7, 6.88), TEAL), at((0, 0, 2)), lift=0.06)
    polys = []
    for k in range(4):
        a = math.radians(90 * k)
        T = lambda x, y: (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))
        for x in (-5.2, 0, 5.2):  # half a dash each side of the seam
            polys.append(([T(*p) for p in ((x - 1.3, -15.72), (x + 1.3, -15.72), (x + 1.3, -15.42), (x - 1.3, -15.42))], "#6A5DB4"))
    sheet(m, polys, at((0, 0, 2)), lift=0.05, tex="metal", c2=ASPH)
    # service hatch in the middle
    c, d = "#6455B0", "#2A2058"
    loft(m, [(rr(5.4, 5.4, 1.5), 1.95, d), (rr(5.4, 5.4, 1.5), 2.1, c), (rr(5.0, 5.0, 1.4), 2.18, c)], c2="#5B2C84", tex="metal", ts=1.6)
    sheet(m, band(rr(4.3, 4.3, 1.2), rr(3.9, 3.9, 1.1), d) + [rect(0, y, 2.6, 0.34, d) for y in (-1.1, -0.37, 0.37, 1.1)], at((0, 0, 2.18)), lift=0.03, tex="plain")
    # mended road (clean plates, a touch bluer and lighter than the asphalt), wet patch, drain
    for x, y, w, d_, turn, col in ((7.9, -7.6, 5.6, 4.6, -8, "#5054B0"), (-8.9, -8.8, 3.6, 2.6, -14, "#6252B0")):
        P = at((x, y, 2), (0, 0, turn))
        sheet(m, [(rr(w, d_, 0.7), hexmix(col, "#8C86E0", 0.3))], P, lift=0.04, tex="plain")
        sheet(m, [(rr(w - 0.4, d_ - 0.4, 0.6), col)], P, lift=0.07, tex="metal", c2=ASPH, ts=2)
    puddle(m, -7.6, 7.0, 3.4, 3.0, 5, 2, "#33489C", ["#2A2C78", "#2D3A8E", "#2F63A6", "#2B4C98", "#5A3494", "#8A3A9C", "#5C2F8C", "#33287C"])
    puddle(m, 4.6, 11.6, 1.7, 1.0, 8, 2, "#4A3490", ["#33287C", "#6A3490", "#2F5AA0", "#2A2C78"])
    pave = hexmix(ASPH, "#7A6CC8", 0.45)
    sheet(m, [([(sx * 15.8, sy * 15.8), (sx * 15.8, sy * 8.3), (sx * 8.3, sy * 15.8)], [hexmix(pave, "#6A5DB4", 0.12), pave, pave]) for sx in (-1, 1) for sy in (-1, 1)], at((0, 0, 2)), lift=0.03, tex="scales", c2=ASPH, ts=2.4)
    sheet(m, [rect(8.2, 7.6, 3.0, 1.8, d)] , at((0, 0, 2)), lift=0.04, tex="plain")
    sheet(m, [rect(7.2 + i * 0.66, 7.6, 0.3, 1.5, "#5B4DA4") for i in range(4)], at((0, 0, 2)), lift=0.08, tex="plain")


# ------------------------------------------------------------------ pillars
def deck(m, w, ch, z, d=None, c=TOP, c2=TOP2, edge=CYAN, low=None, skirt=WALL, spill=0.42):
    """Slab with a lilac top that catches the light of its glowing edge. low = z of its underside."""
    d = d or w
    r = lambda k, z_, col: (rr(w - k, d - k, max(ch - k * 0.3, 0.4)), z_, col)
    loft(m, [r(0.6, low, skirt), r(0.2, low + 0.3, skirt), r(0.2, z - 0.42, hexmix(skirt, edge, 0.3)), r(0.6, z - 0.3, skirt)], c2=WALL2)
    loft(m, [r(0.95, z - 0.32, c), r(0.95, z, hexmix(c, edge, spill)), r(2.6, z, c)], mid=hexmix(c, "#FFFFFF", 0.1), c2=c2)


@S.model(tris=500)
def NeonCap(m):
    m.piece("Body")
    deck(m, 12, 2.2, 3, low=1.45, skirt=WALL)
    rim(m, 12, 12, 2.2, 3)
    # plant room under the roof: dark, ribbed, lit from inside
    loft(m, [(rr(9.4, 9.4, 1.6), 0, DARK), (rr(9.4, 9.4, 1.6), 0.5, DARK), (rr(11.0, 11.0, 2.0), 1.6, WALL)], c2=DARK2)
    for k in range(4):
        F = side(90 * k, 5.15, 0.98) @ at(rot=(-36, 0, 0))
        sheet(m, [rect(x, 0, 1.5, 0.42, [PINK, PINK, "#FFA0DC", "#FFA0DC"]) for x in (-1.9, 0, 1.9)], F, lift=0.08)
        a = math.radians(45 + 90 * k)
        box(m, at((math.cos(a) * 5.95, math.sin(a) * 5.95, 1.35), (0, 0, 45 + 90 * k)), (0, 0, 0), (1.1, 1.5, 1.5), STEEL, taper=(1.0, 0.8), c2=STEEL2)
    # roof paint: plates in two tones, a tread plate to land on. All flush so nobody trips
    T = at((0, 0, 3))
    pale = "#CFC6FF"
    quad = [(0.2, 3.05), (1.05, 3.05), (3.05, 1.05), (3.05, 0.2), (4.7, 0.2), (4.7, 3.55), (3.55, 4.7), (0.2, 4.7)]
    for k in range(4):
        sheet(m, [(quad, "#7C8CE4" if k % 2 else "#9C78DC")], T @ at(rot=(0, 0, 90 * k)), lift=0.02, tex="metal", c2=TOP2, ts=1.3)
    sheet(m, [(rr(4.8, 4.8, 1.62), "#7062C6")], T, lift=0.03, tex="scales", c2="#4A2F9C", ts=1.5)
    sheet(m, band(rr(5.6, 5.6, 1.9), rr(4.75, 4.75, 1.6), pale), T, lift=0.05, tex="metal", c2=TOP2)
    for k in range(4):
        sheet(m, chevron(0, 1.25, 1.7, 0.7, 0.42, pale), T @ at(rot=(0, 0, 90 * k)), lift=0.05, tex="metal", c2=TOP2)
    sheet(m, [rect(3.55 + i * 0.5, 2.9, 0.24, 1.5, DARK) for i in range(3)], T, lift=0.05, tex="plain")
    puddle(m, -3.5, -3.3, 1.35, 1.0, 3, 3, "#6FA0F0", ["#6E78DC", "#5FB4F0", "#7A86E4", "#B07CE8", "#D070DC", "#8E74DC"])


def unshade(z, height, c):
    """The kit paints low parts darker and cooler. Undo it, so stacked pieces meet in the same colour."""
    s = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(min(max((x - a) / (b - a), 0), 1))
    lit = 0.4 * s(z / height, -0.05, 1.0) + 0.6 * s(0, -0.7, 0.95)
    k = s(lit, 0.12, 0.62)
    v = [x / (1 - (1 - k) * 0.55 * (1 - y)) for x, y in zip(kit._lin(c), (0.42, 0.36, 0.78))]
    return "#%02X%02X%02X" % tuple(int(round(255 * min(1, 1.055 * x ** (1 / 2.4) - 0.055 if x > 0.0031308 else x * 12.92))) for x in v)


@S.model(tris=250)
def NeonColumn(m):
    m.piece("Body")
    H, rnd = 8, random.Random(21)
    u = lambda z, c: unshade(z, H, c)
    o = lambda w: rr(w, w, 1.5)
    loft(m, [(o(8.3), z, u(z, WALL)) for z in (0.0, 2.7, 5.3, 8.0)], c2=WALL2)
    # half a ledge at each end: two of them meet as one
    L = "#7B6CCB"
    loft(m, [(o(9), 0, u(0, L)), (o(9), 0.42, u(0.42, L)), (o(8.3), 0.62, u(0.6, L))], tex="stone", c2=DARK, ts=1.4)
    loft(m, [(o(8.3), 7.38, u(7.4, WALL)), (o(9), 7.58, u(7.6, L)), (o(9), 8, u(8, L))], tex="stone", c2=DARK, ts=1.4)
    for k in range(4):
        F = side(90 * k, 4.15)
        sheet(m, windows(rnd, (-1.75, 0, 1.75), (1.72, 4.0, 6.28), 1.2, 1.45, lit=0.4, warm=0.45), F, lift=0.05)
        a = math.radians(45 + 90 * k)
        r = 4.5 * math.sqrt(2) - 1.5 / math.sqrt(2)
        box(m, at((math.cos(a) * r, math.sin(a) * r, H / 2), (0, 0, 45 + 90 * k)), (-0.2, 0, 0), (0.62, 0.5, H), PINK if k % 2 else CYAN, tex="glow")


@S.model(tris=800)
def NeonTower(m):
    m.piece("Body")
    rnd = random.Random(11)
    deck(m, 14, 2.6, 6, low=4.3, skirt=WALL)
    rim(m, 14, 14, 2.6, 6)
    loft(m, [(rr(10.4, 10.4, 1.8), 0, DARK), (rr(10.4, 10.4, 1.8), 2.9, WALL), (rr(12.8, 12.8, 2.3), 4.5, "#6A5ABF")], c2=WALL2)
    # a belt of pink light where the crown opens
    loop(m, [(rr(10.3, 10.3, 1.8), 2.55, PINK), (rr(10.9, 10.9, 1.95), 2.65, PINK), (rr(10.9, 10.9, 1.95), 2.95, "#FF8AD6"), (rr(10.3, 10.3, 1.8), 3.05, PINK)])
    for k in range(4):
        F = side(90 * k, 5.2)
        sheet(m, windows(rnd, (-2.55, -0.85, 0.85, 2.55), (0.72, 1.85), 1.15, 0.8, lit=0.5), F, lift=0.05)
        # corner beacons: stepped steel pylons with neon in their joints and a glowing peak, seen from far away
        d = 7 * math.sqrt(2) - 2.6 / math.sqrt(2) - 0.35
        M = at(rot=(0, 0, 45 + 90 * k)) @ at((d, 0, 0))
        col, hot = (CYAN, "#A8F6FF") if k % 2 else (PINK, "#FFA6E2")
        sq = lambda w, ch: rr(w, w * 1.25, ch)
        loft(m, [(sq(1.5, 0.3), 3.6, DARK), (sq(2.1, 0.45), 4.7, "#6A5ABF"), (sq(2.1, 0.45), 6.5, STEEL), (sq(1.7, 0.35), 6.85, STEEL)], M, c2=STEEL2)
        loft(m, [(sq(1.35, 0.3), 6.8, col), (sq(1.35, 0.3), 7.2, col)], M, tex="glow")
        loft(m, [(sq(1.7, 0.35), 7.15, STEEL), (sq(1.5, 0.3), 7.6, STEEL)], M, c2=STEEL2)
        loft(m, [(rr(1.05, 1.3, 0), 7.55, col), (rr(0.3, 0.4, 0), 9.0, hot)], M, tex="glow")
    T = at((0, 0, 6))
    pale = "#CFC6FF"
    quad = [(0.2, 4.55), (1.85, 4.2), (3.25, 3.25), (4.2, 1.85), (4.55, 0.2), (5.65, 0.2), (5.65, 3.9), (3.9, 5.65), (0.2, 5.65)]
    for k in range(4):
        sheet(m, [(quad, "#7C8CE4" if k % 2 else "#9C78DC")], T @ at(rot=(0, 0, 90 * k)), lift=0.02, tex="metal", c2=TOP2, ts=1.3)
    sheet(m, [(ngon(3.6, 16), "#7062C6")], T, lift=0.03, tex="scales", c2="#4A2F9C", ts=1.5)
    sheet(m, band(ngon(4.3, 16), ngon(3.55, 16), pale), T, lift=0.05, tex="metal", c2=TOP2)
    star = [p for i in range(5) for p in ((2.5 * math.sin(math.radians(72 * i)), 2.5 * math.cos(math.radians(72 * i))), (1.15 * math.sin(math.radians(72 * i + 36)), 1.15 * math.cos(math.radians(72 * i + 36))))]
    sheet(m, [(star[::-1], "#F4D25E")], T, lift=0.06, tex="metal", c2="#E8963A")
    for k in range(4):
        sheet(m, chevron(0, 5.15, 1.6, 0.55, 0.36, pale, 180), T @ at(rot=(0, 0, 90 * k)), lift=0.04, tex="metal", c2=TOP2)


# ------------------------------------------------------------------ gameplay pieces
@S.model(tris=500)
def NeonBouncer(m):
    """A loudspeaker on its back: the bass throws you."""
    m.piece("Body")
    loft(m, [(rr(7.0, 7.0, 1.2), 0, DARK), (rr(7.6, 7.6, 1.4), 0.35, WALL), (rr(7.6, 7.6, 1.4), 1.5, "#6A4FB8"), (rr(7.0, 7.0, 1.2), 1.7, WALL)], c2=WALL2)
    loft(m, [(rr(7.0, 7.0, 1.2), 1.6, TOP), (rr(7.0, 7.0, 1.2), 1.9, hexmix(TOP, PINK, 0.45)), (ngon(3.45, 8), 1.9, TOP)], c2=TOP2)
    rim(m, 8, 8, 1.5, 1.9, PINK)
    for k in range(4):
        F = side(90 * k, 3.8, 0.42)
        hs = [(0.45, 0.8, 0.95, 0.55, 0.75), (0.7, 0.45, 0.9, 1.0, 0.5)][k % 2]
        sheet(m, [([(x - 0.34, 0), (x + 0.34, 0), (x + 0.34, h), (x - 0.34, h)], ["#3A8BFF", "#3A8BFF", hexmix("#3A8BFF", PINK, h), hexmix("#3A8BFF", PINK, h)]) for x, h in zip([-1.8 + 0.9 * i for i in range(5)], hs)], F, lift=0.06)
        a = math.radians(45 + 90 * k)
        M = at((math.cos(a) * 3.78, math.sin(a) * 3.78, 1.85), (0, 0, 45 + 90 * k))  # clamps: the flat deck here runs from 3.5 (ring) to 4.06 (glowing rim)
        loft(m, [(rr(0.54, 0.86, 0), 0, STEEL), (rr(0.34, 0.62, 0), 0.26, "#E9E6FF")], M, c2=STEEL2)
    loop(m, [(ngon(3.5, 14), 1.85, STEEL), (ngon(3.42, 14), 2.12, STEEL), (ngon(2.95, 14), 2.12, STEEL2), (ngon(2.95, 14), 1.8, DARK)], tex="metal", c2=STEEL2)

    m.piece("Extra", joint=(0, 0, 1.9))
    loop(m, [(ngon(3.05, 14), 1.95, "#C41F8E"), (ngon(2.9, 14), 2.4, PINK), (ngon(2.55, 14), 2.48, "#FF86CF"), (ngon(2.2, 14), 2.0, "#A0187C")], tex="skin", c2="#C41FB0", smooth=True)
    # speaker cone, listed from the outside in so that it faces up. Its edge is sunk into the pink ring
    loft(m, [(ngon(2.42, 14), 2.28, "#8A70E8"), (ngon(1.85, 14), 2.1, "#5E48BE"), (ngon(1.3, 14), 1.95, DARK)], cap=False, floor=False, tex="cloth", c2="#4A2BA0")
    m.lathe((0, 0, 0), [(1.42, 1.95), (1.32, 2.45), (0.75, 2.85), (0, 2.95)], YEL, sides=11, tex="metal", c2="#F0852E")


@S.model(tris=400)
def NeonMover(m):
    """Hover tray: slides along X on four thrusters."""
    m.piece("Body")
    deck(m, 12, 2.4, 2, d=8, low=0.75, edge=YEL, spill=0.35)
    rim(m, 12, 8, 2.4, 2, "#FFB52E")
    loft(m, [(rr(8.4, 3.4, 0.9), 0.3, DARK), (rr(9.6, 5.4, 1.4), 0.85, DARK)], c2=DARK2)
    for x in (-1, 1):
        for y in (-1, 1):
            M = at((x * 5.0, y * 3.0, 0))
            loft(m, [(ngon(0.75, 6), 0, "#A8F6FF"), (ngon(1.0, 6), 0.5, CYAN)], M, tex="glow")
            loft(m, [(ngon(1.3, 6), 0.42, STEEL2), (ngon(1.42, 6), 1.45, STEEL), (ngon(1.05, 6), 1.8, STEEL)], M, c2=STEEL2)
            sheet(m, band(ngon(0.85, 6), ngon(0.35, 6), CYAN, "#A8F6FF"), M @ at((0, 0, 1.8)), lift=0.04)
    T = at((0, 0, 2))
    polys = []
    for s in (-1, 1):
        for i, f in enumerate((0.0, 0.35, 0.7)):
            polys += chevron(s * (1.7 + i * 1.25), 0, 3.4 - i * 0.2, 1.1, 0.62, hexmix("#FFC23A", TOP, f * 0.6), -90 * s)
    sheet(m, polys, T, lift=0.04, tex="metal", c2="#F0852E")
    sheet(m, band(rr(1.5, 5.0, 0.6), rr(1.0, 4.5, 0.4), "#C9C0FF"), T, lift=0.03, tex="metal", c2=TOP2)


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


@S.model(tris=350)
def NeonCrumble(m):
    """A glitching hologram slab: hot pink light in the cracks, pixels already falling off."""
    m.piece("Body")
    hot = "#FF4FC0"
    loft(m, [(rr(6.9, 6.9, 0.5), 0.05, "#8A1C8E"), (rr(7.0, 7.0, 0.5), 1.62, "#FF5CC6")], mid="#FFD0F0", tex="glow")
    seeds = [(-2.7, 2.6), (0.2, 2.9), (2.7, 2.2), (-3.0, -0.3), (-0.7, 0.5), (1.3, 0.2), (3.1, -0.8), (-2.2, -2.9), (0.4, -2.2), (2.7, -3.1)]
    tops = ["#8E9BF0", "#A58CF2", "#7FB6F2", "#9A86E6", "#86D2F4", "#9C93F2", "#8FA4F0", "#7FC0F2", "#A58CF2", None]
    for i, (poly, c) in enumerate(zip(shatter(7.8, seeds, 0.42), tops)):
        if not c:
            continue
        z = 2.0 - (0.0, 0.04, 0.08)[i % 3]
        o = Vector(seeds[i]).normalized() * (0.0, 0.08, 0.16)[i % 3]
        pts = [(p.x + o.x, p.y + o.y) for p in poly]
        mid = Vector((sum(p[0] for p in pts), sum(p[1] for p in pts))) / len(pts)
        ins = [tuple(mid + (Vector(p) - mid) * 0.9) for p in pts]
        loft(m, [(pts, 0.35, "#6A2BB0"), (pts, z - 0.14, hexmix(c, hot, 0.35)), (ins, z, c)], tex="crystal", c2="#6A6BE0")
        if i % 2 == 0:  # hairline cracks running in from the rim
            q = Vector(ins[1])
            t = (mid - q).normalized()
            n = Vector((-t.y, t.x))
            zig = [(q, 0.11), (q + t * 0.5 + n * 0.2, 0.09), (q + t * 0.85 - n * 0.12, 0.07), (q + t * 1.5 + n * 0.14, 0.02)]
            sheet(m, [([tuple(u - n * a), tuple(v - n * b), tuple(v + n * b), tuple(u + n * a)], ["#FF5CC6", "#C4279E", "#C4279E", "#FF5CC6"]) for (u, a), (v, b) in zip(zig, zig[1:])], at((0, 0, z)), lift=0.02)
    for x, y, z, w, c in ((2.3, -2.5, 1.5, 0.95, CYAN), (3.3, -2.3, 1.75, 0.6, "#FFFFFF"), (2.6, -3.5, 1.65, 0.7, "#A58CF2"), (3.6, -3.4, 1.1, 0.75, hot), (3.4, -3.0, 0.4, 0.55, CYAN), (-3.8, 3.7, 1.55, 0.7, CYAN), (-3.9, 1.2, 0.95, 0.6, hot), (0.9, 3.9, 0.85, 0.6, CYAN)):
        m.box((x, y, z), (w, w, w), c, bevel=0, tex="glow")


@S.model(tris=800)
def NeonCannon(m):
    """Rail launcher: stand in the barrel, the coils do the rest."""
    m.piece("Body")
    loft(m, [(ngon(3.5, 12), 0, DARK), (ngon(3.5, 12), 0.5, WALL), (ngon(3.1, 12), 0.9, "#7D6BD0")], c2=WALL2)
    loop(m, [(ngon(3.45, 12), 0.42, "#FFB52E"), (ngon(3.68, 12), 0.5, YEL), (ngon(3.68, 12), 0.68, YEL), (ngon(3.3, 12), 0.76, "#FFB52E")])
    loft(m, [(ngon(2.3, 12), 0.85, DARK), (ngon(2.0, 12), 1.5, WALL)], c2=DARK2)
    P = Vector((0, -0.5, 3.5))
    for s in (-1, 1):
        w = [(-1.9, 0.8), (1.6, 0.8), (1.1, 3.3), (0.6, 4.3), (-0.8, 4.3), (-1.3, 3.3)]
        m.plate((s * 2.95, P.y, 0), [(x * s, z) for x, z in w][::s], 0.75, "#8577D2", rot=(0, 0, 90 * s), tex="metal", c2=WALL2, bevel=0.1)
        M = at((s * 3.3, P.y, P.z), (0, 90 * s, 0))
        loft(m, [(ngon(0.85, 8), -0.2, STEEL), (ngon(0.85, 8), 0.2, STEEL), (ngon(0.6, 8), 0.34, STEEL)], M, c2=STEEL2)
        loft(m, [(ngon(0.42, 6), 0.2, YEL), (ngon(0.42, 6), 0.42, "#FFE99A")], M, tex="glow")

    m.piece("Head", joint=tuple(P))
    B = at(tuple(P), (-48, 0, 0))
    r8 = lambda r: ngon(r, 8)
    # open barrel, breech at the bottom
    loop(m, [(r8(2.35), -1.2, WALL), (r8(2.45), 4.3, "#7D6BD0"), (r8(2.0), 4.45, "#A598EE"), (r8(1.95), 3.9, DARK), (r8(1.9), -0.6, hexmix(DARK, CYAN, 0.45))], B, tex="metal", c2=WALL2)
    loft(m, [(r8(1.3), -2.3, STEEL2), (r8(1.95), -1.9, STEEL), (r8(2.3), -1.0, STEEL), (r8(1.95), -0.7, STEEL)], B, c2=STEEL2)
    sheet(m, [(r8(1.9), CYAN)], B @ at((0, 0, -0.62)), lift=0.05)
    for z in (0.5, 2.0, 3.5):
        loop(m, [(r8(2.35), z - 0.42, STEEL2), (r8(2.85), z - 0.3, STEEL), (r8(2.85), z + 0.3, STEEL), (r8(2.35), z + 0.42, STEEL2)], B, tex="metal", c2=STEEL2)
        loop(m, [(r8(2.8), z - 0.2, CYAN), (r8(3.02), z, "#8FF4FF"), (r8(2.8), z + 0.2, CYAN)], B)
    for s in (-1, 1):  # the two rails
        box(m, B, (s * 2.55, 0, 2.6), (0.6, 1.3, 6.2), STEEL, taper=(1, 0.6), c2=STEEL2)
        box(m, B, (s * 2.55, 0, 5.5), (0.74, 0.95, 0.8), YEL, taper=(0.9, 0.85), tex="glow")


# ------------------------------------------------------------------ border and decoration
@S.model(tris=500)
def NeonWall(m):
    """A strip of the city: three rooftops behind a road barrier. The barrier and its light run through every copy."""
    m.piece("Body")
    rnd = random.Random(9)
    X = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0))).to_4x4()  # outlines drawn in (y, z), pulled along x
    prof = [(-2.4, 0), (2.5, 0), (2.5, 0.7), (1.75, 1.3), (1.55, 2.5), (-2.4, 2.5)]
    pc = [DARK, WALL, "#6656B4", "#6656B4", "#8577D2", WALL]
    loft(m, [(prof, -8, pc), (prof, 8, pc)], X, tex="stone", c2=DARK2, ts=1.6)
    pipe = [(1.35, 2.42), (1.85, 2.42), (1.85, 2.72), (1.35, 2.72)]
    loft(m, [(pipe, -8, CYAN), (pipe, 8, CYAN)], X, tex="glow")
    front = side(0, 1.65, 0)
    polys = []
    for i in range(4):
        polys += chevron(-6 + 4 * i, 0, 0.62, 0.5, 0.36, "#D8489E", 90) + chevron(-5.3 + 4 * i, 0, 0.62, 0.5, 0.36, "#94409C", 90)
    sheet(m, polys, front @ at((0, 1.9, 0), (-9.5, 0, 0)), lift=0.07)
    # x centre, width, depth, height, wall, roof light, window columns, rows
    for x, w, d, h, c, neon, xs, ys, ww in ((-5.4, 5.0, 3.2, 7.3, "#5A3A9C", PINK, (-1.5, 0, 1.5), (3.6, 4.85, 6.1), 0.95), (0.15, 5.6, 3.6, 9.2, "#4B4AA8", "#6C7BFF", (0.32, 1.28, 2.24), (3.6, 4.8, 6.0, 7.2, 8.4), 0.72), (5.5, 4.7, 3.0, 5.9, "#6A3C98", "#FFB52E", (-1.4, 0, 1.4), (3.55, 4.75), 0.95)):
        y = -2.35 + d / 2
        P = at((x, y, 0))
        loft(m, [(rr(w, d, 0), 2.4, hexmix(c, DARK, 0.5)), (rr(w, d, 0), 4.2, c), (rr(w, d, 0), h - 0.1, hexmix(c, neon, 0.22))], P, c2=DARK2)  # the middle ring stops the kit from deleting a wall whose corners and centre are all covered
        loop(m, [(rr(w, d, 0), h - 0.45, neon), (rr(w + 0.3, d + 0.3, 0), h - 0.35, neon), (rr(w + 0.3, d + 0.3, 0), h - 0.05, hexmix(neon, "#FFFFFF", 0.3)), (rr(w - 0.5, d - 0.5, 0), h, neon)], P)
        sheet(m, [(rr(w - 0.3, d - 0.3, 0), hexmix(TOP, c, 0.35))], P @ at((0, 0, h - 0.08)), lift=0.05, tex="metal", c2=TOP2)
        sheet(m, windows(rnd, xs, ys, ww, 0.82, lit=0.55), P @ side(0, d / 2), lift=0.05)
        sheet(m, windows(rnd, (-w * 0.33, -w * 0.11, w * 0.11, w * 0.33), ys[::2], 0.8, 0.9, lit=0.4, warm=0.3), P @ side(180, d / 2), lift=0.05)
    # the tallest roof is what the camera sees most: plant box, skylight, glowing chimney (cyan edges mean "land here", so none up here)
    R = at((0.15, -0.55, 9.17))
    box(m, R, (1.55, 0, 0.45), (1.6, 1.3, 0.9), STEEL, c2=STEEL2, taper=0.9)
    sheet(m, [rect(1.55, y, 1.0, 0.17, DARK) for y in (-0.33, 0, 0.33)], R @ at((0, 0, 0.9)), lift=0.04, tex="plain")
    loft(m, [(rr(1.35, 2.5, 0), 0, DARK), (rr(1.35, 2.5, 0), 0.2, STEEL)], R, c2=STEEL2)
    sheet(m, [rect(0, y, 1.05, 0.62, c) for y, c in ((-0.77, "#FFC24A"), (0, "#FFE28A"), (0.77, "#F5A83C"))], R @ at((0, 0, 0.2)), lift=0.04)
    loft(m, [(ngon(0.8, 8), 0, STEEL2), (ngon(0.7, 8), 0.6, STEEL)], R @ at((-1.65, 0, 0)), c2=STEEL2)
    sheet(m, [(ngon(0.48, 8), PINK)], R @ at((-1.65, 0, 0.6)), lift=0.05)
    # rooftop clutter and one tall sign made of plain shapes
    F = side(0, 1.25)
    box(m, at((1.35, 1.38, 6.1)), (0, 0, 0), (2.0, 0.5, 4.8), STEEL, c2=STEEL2)
    G = side(0, 1.64)
    sheet(m, [rect(-1.35, 6.1, 1.6, 4.4, ["#4A1470", "#4A1470", "#2A1C78", "#2A1C78"])], G, lift=0.03)
    sheet(m, [([(x * 0.95 - 1.35, y * 0.95 + 7.45) for x, y in ngon(0.62, 8)], PINK), ([(-2.0, 5.55), (-0.7, 5.55), (-1.35, 6.65)], CYAN), rect(-1.35, 4.65, 0.95, 0.95, YEL, 45)], G, lift=0.07)
    box(m, at((-6.4, -1.1, 7.75)), (0, 0, 0), (1.5, 1.4, 1.0), STEEL, c2=STEEL2, taper=0.9)
    loft(m, [(ngon(0.95, 8), 5.8, STEEL2), (ngon(0.95, 8), 7.0, STEEL), (ngon(0.12, 8), 7.7, PINK)], at((6.4, -1.0, 0)), tex="wood", c2=STEEL2)
    m.tube([(-4.0, -1.0, 7.2), (-4.0, -1.0, 9.6)], [0.16, 0.1], STEEL, sides=4, curve=False, tex="metal")
    box(m, at((-4.0, -1.0, 9.6)), (0, 0, 0), (0.4, 0.4, 0.4), PINK, tex="glow")


@S.model(tris=500)
def NeonPropBillboard(m):
    """Tall: a glowing sunset poster on stilts."""
    m.piece("Body")
    loft(m, [(rr(7.4, 3.4, 0.6), 0, DARK), (rr(7.4, 3.4, 0.6), 0.7, WALL), (rr(6.8, 2.8, 0.5), 1.0, TOP)], tex="stone", c2=DARK2, ts=1.5)
    for s in (-1, 1):
        m.box((s * 2.4, -0.4, 3.6), (0.75, 0.75, 5.6), STEEL, bevel=0, tex="metal", c2=STEEL2)
    for s in (-1, 1):
        m.box((0, -0.4 + s * 0.12, 3.1), (0.32, 0.22, 5.6), "#7D6BD0", rot=(0, s * 52, 0), bevel=0, tex="metal", c2=WALL2)
    W, H = 9.0, 5.6
    F = at((0, 0.1, 5.3), (10, 0, 0)) @ side(0, 0)  # x right, y up, z out; leans back a little
    loft(m, [(rr(W, H, 0.7), -0.95, DARK), (rr(W, H, 0.7), -0.1, "#6A4FB8"), (rr(W - 0.5, H - 0.5, 0.6), 0.1, WALL)], F @ at((0, H / 2 + 0.2, 0)), c2=WALL2)
    P = F @ at((0, H / 2 + 0.2, 0.1))
    loop(m, [(rr(W - 0.1, H - 0.1, 0.68), 0.0, PINK), (rr(W - 0.35, H - 0.35, 0.62), 0.3, "#FF9ADC"), (rr(W - 0.75, H - 0.75, 0.5), 0.3, PINK), (rr(W - 0.8, H - 0.8, 0.5), 0.0, PINK)], P)
    w, h = W / 2 - 0.4, H / 2 - 0.4
    hz = -0.75  # horizon
    sheet(m, [([(-w, hz), (w, hz), (w, h), (-w, h)], ["#E0409C", "#E0409C", "#2C1B78", "#2C1B78"]), ([(-w, -h), (w, -h), (w, hz), (-w, hz)], ["#1C1458", "#1C1458", "#5A2496", "#5A2496"])], P, lift=0.02)
    R, sun = 1.75, []
    cuts = [(-0.62, -0.42), (-0.3, -0.12), (0.0, 0.2), (0.32, 0.56), (0.66, 1.0)]
    for a, b in cuts:  # slices of a setting sun
        f = lambda t: math.sqrt(max(0, 1 - t * t)) * R
        c = lambda t: hexmix("#FF4F9A", "#FFE45C", (t + 0.62) / 1.62)
        y0 = hz + 0.62 * R
        pts = [(-f(a), y0 + a * R), (f(a), y0 + a * R), (f(b), y0 + b * R), (-f(b), y0 + b * R)] if b < 1 else [(-f(a), y0 + a * R), (f(a), y0 + a * R), (f(0.88), y0 + 0.88 * R), (0, y0 + R), (-f(0.88), y0 + 0.88 * R)]
        sheet(m, [(pts, [c(a), c(a), c(b), c(b)] if b < 1 else [c(a), c(a), c(b), c(b), c(b)])], P, lift=0.07)
    hill = lambda pts: [((x, y), "#3FC8F0" if y > hz + 0.05 else "#3A1F86") for x, y in pts]
    for pts in ([(-w, hz), (-1.5, hz), (-2.6, 0.55)], [(-w, hz), (-3.1, hz), (-w, 0.7)], [(1.5, hz), (w, hz), (2.9, 0.8)], [(2.9, hz), (w, hz), (w, 0.3)]):
        q = hill(pts)
        sheet(m, [([a for a, _ in q], [b for _, b in q])], P, lift=0.1)
    grid = [([(x * 0.45 - 0.05, hz), (x * 0.45 + 0.05, hz), (x * 1.05 + 0.08, -h), (x * 1.05 - 0.08, -h)][::-1], "#38C8F0") for x in range(-3, 4)]
    grid += [([(-w, y - 0.05), (w, y - 0.05), (w, y + 0.05), (-w, y + 0.05)], "#38C8F0") for y in (hz, -1.3)]
    sheet(m, grid, P, lift=0.06)
    # the back: posts run up, two beams, a power box
    for x in (-2.4, 2.4):
        box(m, F, (x, H / 2, -1.15), (0.7, H * 0.8, 0.5), STEEL, c2=STEEL2)
    for y in (1.35, 4.35):
        box(m, F, (0, y, -1.05), (W - 1.2, 0.4, 0.36), "#7D6BD0", c2=WALL2)
    box(m, F, (0, H / 2 + 0.1, -1.1), (1.7, 1.5, 0.6), "#8A3FA8", c2=DARK2)
    B = F @ at((0, H / 2 + 0.1, -1.4), (0, 180, 0))
    sheet(m, [rect(-0.35, 0.3, 0.55, 0.4, CYAN), rect(0.35, 0.3, 0.55, 0.4, YEL), rect(0, -0.3, 1.25, 0.3, PINK)], B, lift=0.04)
    # walkway and lamps
    box(m, F, (0, -0.15, 0.55), (W - 0.6, 0.3, 1.5), STEEL, c2=STEEL2)
    for x in (-2.9, 0, 2.9):
        box(m, F, (x, H + 0.35, 0.35), (0.2, 0.2, 1.7), STEEL2)
        box(m, F, (x, H + 0.3, 1.15), (1.0, 0.45, 0.45), "#FFE99A", tex="glow")


@S.model(tris=500)
def NeonPropWaterTank(m):
    """Medium: the wooden rooftop tank every skyline has, with a neon hat."""
    m.piece("Body")
    loft(m, [(rr(5.4, 5.4, 1.0), 0, DARK), (rr(5.4, 5.4, 1.0), 0.35, WALL), (rr(5.0, 5.0, 0.9), 0.55, "#7D6BD0")], tex="stone", c2=DARK2, ts=1.5)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.tube([(sx * 1.95, sy * 1.95, 0.4), (sx * 1.5, sy * 1.5, 3.3)], [0.3, 0.26], STEEL, sides=4, curve=False, tex="metal", c2=STEEL2, smooth=False)
    m.box((0, 1.72, 1.9), (3.3, 0.2, 0.24), STEEL2, bevel=0, tex="metal")
    m.box((1.72, 0, 1.9), (0.2, 3.3, 0.24), STEEL2, bevel=0, tex="metal")
    loft(m, [(ngon(2.65, 10), 3.0, DARK), (ngon(2.65, 10), 3.35, STEEL)], c2=STEEL2)  # wide enough to hide the leg tops
    m.lathe((0, 0, 0), [(2.1, 3.3), (2.3, 4.2), (2.3, 5.4), (2.15, 6.3)], "#C46BB4", sides=10, tex="wood", c2="#6B2F9A", ts=1.3)
    for z in (3.9, 5.55):
        loop(m, [(ngon(2.0, 10), z + 0.26, STEEL2), (ngon(2.46, 10), z, STEEL), (ngon(2.46, 10), z + 0.3, STEEL)], tex="metal", c2=STEEL2)
    loop(m, [(ngon(2.1, 10), 6.1, CYAN), (ngon(2.62, 10), 6.15, CYAN), (ngon(2.62, 10), 6.4, "#A8F6FF")])
    # shingles with one painted band. The tip ends inside the light, so it needs no lid
    loft(m, [(ngon(2.55, 10), 6.36, "#4C6FE0"), (ngon(1.72, 10), 7.02, "#5F82F0", YEL), (ngon(1.28, 10), 7.37, "#FFDF6E", "#6A8CF4"), (ngon(0.2, 10), 8.02, "#A9BCFF")], tex="scales", c2="#5A35C0", ts=1.5)
    box(m, at((0, 0, 8.2)), (0, 0, 0), (0.45, 0.45, 0.7), PINK, tex="glow", taper=0.5)
    # outlet pipe and a dial (blank)
    pipe(m, [(0, 1.1, 3.2), (0, 1.1, 1.75), (0, 1.55, 1.2), (0, 2.4, 1.2)], 0.36, "#2FC4E8", c2="#1C6FD0")
    E = side(0, 2.32, 1.2)
    loft(m, [(ngon(0.55, 8), 0, STEEL), (ngon(0.55, 8), 0.25, "#D8D4FF")], E, c2=STEEL2)
    sheet(m, [(ngon(0.36, 8), "#1B1440")], E @ at((0, 0, 0.25)), lift=0.03, tex="plain")
    D = side(0, 2.3 * math.cos(math.pi / 10), 4.85)  # flat on a stave: the barrel's sides are nearer than its corners
    sheet(m, [(ngon(0.62, 8), STEEL)], D, lift=0.08, tex="metal", c2=STEEL2)
    sheet(m, [(ngon(0.45, 8), "#FFE99A")], D, lift=0.12)
    sheet(m, [rect(0.1, 0.12, 0.13, 0.52, "#D02070", -40)], D, lift=0.16)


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


@S.model(tris=500)
def NeonPropPalm(m):
    """Medium: a potted palm with a neon trunk."""
    m.piece("Body")
    loft(m, [(ngon(1.5, 8), 0, DARK), (ngon(1.95, 8), 1.25, "#7D6BD0"), (ngon(2.15, 8), 1.3, TOP), (ngon(2.15, 8), 1.65, "#A598EE"), (ngon(1.75, 8), 1.65, TOP), (ngon(1.7, 8), 1.45, "#3A2358")], tex="stone", c2=DARK2, ts=1.5)
    loop(m, [(ngon(1.72, 8), 0.62, PINK), (ngon(1.9, 8), 0.68, PINK), (ngon(1.95, 8), 0.86, "#FF9ADC")])
    path = [Vector((0, 0, 1.3)), Vector((0.25, 0, 2.5)), Vector((0.35, 0, 3.7)), Vector((0.2, 0, 4.9)), Vector((-0.2, 0, 6.1))]
    for i, (a, b) in enumerate(zip(path, path[1:])):
        d = (b - a).normalized()
        M = Matrix.Translation(a) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        l = (b - a).length
        r0 = 0.62 - i * 0.07
        loft(m, [(ngon(r0 * 0.72, 7), -0.05, "#8A2A9C"), (ngon(r0, 7), l * 0.86, "#E85AB0"), (ngon(r0 * 0.8, 7), l + 0.02, "#FF9AD2")], M, tex="wood", c2="#7A2AA8")
        loop(m, [(ngon(r0 * 0.7, 7), l * 0.9, YEL), (ngon(r0 * 0.98, 7), l * 0.98, YEL), (ngon(r0 * 0.7, 7), l * 1.06, "#FFF0A8")], M) if i in (1, 2) else None
    top = path[-1]
    for i in range(8):
        a = math.radians(45 * i + 10)
        far = i % 2 == 0
        R, dz = (3.5, -1.5) if far else (2.6, -0.1)
        frond(m, top + Vector((0, 0, 0.0 if far else 0.12)), top + Vector((math.cos(a) * R, math.sin(a) * R, dz)), 1.15, 1.25, "#2A7FC0", "#3FE8E0" if far else "#7CF6D8", "#3A46C0")
    for i in range(3):
        a = math.radians(120 * i + 40)
        m.lathe((top.x + math.cos(a) * 0.5, top.y + math.sin(a) * 0.5, top.z - 0.3), [(0, -0.36), (0.36, 0), (0, 0.36)], YEL, sides=6, tex="glow")


@S.model(tris=500)
def NeonPropVent(m):
    """Low: rooftop cooler, big slow fan on top, light leaking out."""
    m.piece("Body")
    for s in (-1, 1):
        m.box((s * 1.9, 0, 0.2), (0.6, 4.6, 0.4), DARK, bevel=0, tex="metal", c2=DARK2)
    loft(m, [(rr(5.2, 5.0, 0.6), 0.35, "#2E2F7C"), (rr(5.2, 5.0, 0.6), 2.5, "#6478DC"), (rr(4.8, 4.6, 0.55), 2.75, "#8C9AF0")], c2="#7A38C0")
    T = at((0, 0, 2.75))
    loop(m, [(ngon(2.2, 12), -0.1, STEEL), (ngon(2.2, 12), 0.5, STEEL), (ngon(1.85, 12), 0.5, STEEL2), (ngon(1.8, 12), -0.1, DARK)], T, tex="metal", c2=STEEL2)
    sheet(m, [([(1.9 * math.cos(a), 1.9 * math.sin(a)), (1.9 * math.cos(b), 1.9 * math.sin(b)), (0, 0)], ["#8A22A8", "#8A22A8", "#FF8AD8"]) for a, b in ((math.radians(30 * i), math.radians(30 * i + 30)) for i in range(12))], T, lift=0.04)
    for i in range(5):
        a = math.radians(72 * i)
        w = T @ at((math.cos(a) * 0.95, math.sin(a) * 0.95, 0.24), (24, 0, 72 * i))
        m.box(tuple(w.translation), (1.65, 0.86, 0.1), "#5B49C8", rot=tuple(math.degrees(x) for x in w.to_euler()), bevel=0, taper=1, tex="metal", c2=WALL2)
    loft(m, [(ngon(0.5, 6), 0.1, STEEL), (ngon(0.42, 6), 0.55, "#E9E6FF")], T, c2=STEEL2)
    for t in (45, -45):
        box(m, T, (0, 0, 0.52), (4.1, 0.16, 0.12), STEEL, rot=(0, 0, t), c2=STEEL2)
    for sx in (-1, 1):  # warning paint in the corners
        for sy in (-1, 1):
            q = lambda u, v: (sx * (2.3 - u), sy * (2.2 - v))
            sheet(m, [([q(0.02, 1.0), q(0.02, 0.62), q(0.62, 0.02), q(1.0, 0.02)], YEL), ([q(0.02, 1.62), q(0.02, 1.24), q(1.24, 0.02), q(1.62, 0.02)], YEL)], T, lift=0.03, tex="metal", c2="#F0852E")
    for k in range(4):  # louvres
        F = side(90 * k, 2.5 if k % 2 == 0 else 2.6, 1.35)
        sheet(m, [rect(0, 0, 3.4, 1.35, ["#7A1E9A", "#7A1E9A", "#2A1C60", "#2A1C60"])], F, lift=0.03)
        for y in (-0.42, 0.0, 0.42):
            box(m, F, (0, y, 0.08), (3.5, 0.1, 0.3), STEEL if k == 0 else "#8C7FE0", rot=(35, 0, 0), c2=STEEL2)
    pipe(m, [(2.0, -1.6, 2.6), (2.0, -1.6, 3.2), (2.3, -1.6, 3.55), (2.85, -1.6, 3.55), (3.15, -1.6, 3.2), (3.15, -1.6, 0.0)], 0.36, "#2FC4E8", c2="#1C6FD0")
    box(m, at((3.15, -1.6, 1.2)), (0, 0, 0), (0.95, 0.95, 0.3), STEEL, c2=STEEL2)


@S.model(tris=500)
def NeonPropCrates(m):
    """Low: cargo waiting for a drone, one glowing canister beside it."""
    m.piece("Body")

    def crate(x, y, z, w, h, turn, c, neon, lid):
        M = at((x, y, z), (0, 0, turn))
        q = lambda k, ch=0.16: rr(w * k, w * k, ch)
        loft(m, [(q(0.92), 0, DARK), (q(0.92), h - 0.2, c)], M, c2=WALL2)
        loft(m, [(q(1), h - 0.5, lid), (q(1), h - 0.14, lid), (q(0.92), h, hexmix(lid, "#FFFFFF", 0.12))], M, c2=STEEL2)
        loft(m, [(q(1), 0, WALL), (q(1), 0.36, lid), (q(0.92), 0.46, lid)], M, c2=WALL2)
        for k in range(4):
            F = M @ side(90 * k, w * 0.46)
            # nothing over the middle of the wall: the kit deletes a face whose corners and centre are all covered
            sheet(m, [rect(0, h * 0.67, w * 0.56, h * 0.15, [neon, neon, hexmix(neon, "#FFFFFF", 0.45), hexmix(neon, "#FFFFFF", 0.45)])], F, lift=0.06)
            sheet(m, [rect(0, h * f, w * 0.6, h * 0.055, DARK) for f in (0.26, 0.38)], F, lift=0.04, tex="plain")
            C = M @ at(rot=(0, 0, 45 + 90 * k))
            # corner guard: always 0.11 proud of the lid's cut corner, and deep enough to bite into the wall
            face, deep = (w - 0.16) / math.sqrt(2) + 0.11, 0.3 + w * 0.04
            box(m, C, (face - deep / 2, 0, h / 2), (deep, 0.5, h - 0.7), lid, c2=STEEL2)
        return M @ at((0, 0, h))

    M = crate(-0.95, -0.2, 0, 3.3, 2.4, 8, "#6A5ABF", CYAN, "#9A8DE4")
    sheet(m, band(rr(2.7, 2.7, 0.3), rr(2.35, 2.35, 0.24), CYAN), M, lift=0.04)
    M = crate(-1.35, -0.5, 2.4, 2.0, 1.6, -20, "#8A3FA8", PINK, "#C08BE8")
    sheet(m, chevron(0, 0.18, 1.1, 0.5, 0.3, PINK) + chevron(0, -0.3, 1.1, 0.5, 0.3, PINK), M, lift=0.04)
    # energy canister, cage and cable to the crate
    M = at((2.1, 0.55, 0))
    loft(m, [(ngon(1.1, 8), 0, DARK), (ngon(1.1, 8), 0.55, STEEL), (ngon(0.85, 8), 0.7, STEEL)], M, c2=STEEL2)
    loft(m, [(ngon(0.82, 8), 0.6, "#FF7F2E"), (ngon(0.82, 8), 2.3, "#FFE45C")], M, tex="goo", c2="#FF7A2E", ts=1.5)
    loft(m, [(ngon(0.85, 8), 2.15, STEEL), (ngon(1.1, 8), 2.3, STEEL), (ngon(1.1, 8), 2.65, STEEL), (ngon(0.7, 8), 2.95, "#D8D4FF")], M, c2=STEEL2)
    for k in range(4):
        a = math.radians(90 * k + 22)
        box(m, M, (math.cos(a) * 0.95, math.sin(a) * 0.95, 1.45), (0.2, 0.26, 1.7), "#7D6BD0", rot=(0, 0, 90 * k + 22), c2=WALL2)
    loft(m, [(ngon(0.4, 6), 2.9, YEL), (ngon(0.3, 6), 3.2, "#FFF0A8")], M, tex="glow")
    pipe(m, [(2.1, -0.3, 0.25), (1.95, -1.45, 0.17), (0.95, -2.12, 0.17), (0.1, -1.45, 0.25)], 0.17, PINK, sides=5, tex="skin", smooth=True)


if os.environ.get("NEON_TURN"):  # look at the far side of a draft: NEON_TURN=180 py -3 run.py neon_env.py --only X --draft
    def _turned(fn):
        def go(m):
            fn(m)
            for piece in m.pieces.values():
                for part in piece["parts"]:
                    part["ob"].data.transform(Matrix.Rotation(math.radians(float(os.environ["NEON_TURN"])), 4, "Z"))
        return go
    S.defs = [(n, _turned(f), t, r) for n, f, t, r in S.defs]

S.run()
