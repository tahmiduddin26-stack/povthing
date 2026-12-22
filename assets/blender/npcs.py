"""Hub people: six shopkeepers and guides, built like chunky Roblox avatars with big heads and full outfits.

Everything is lofted from rounded-square rings, so clothes sit exactly on the limbs under them, and faces are
patches that hug the head. Limbs are built hanging straight down, then posed with `pose`."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
import kit
from kit import INK, shade
from mathutils import Euler, Matrix, Vector

S = kit.Set("npcs")

NAVY, NAVY2 = "#3450B8", "#1B1F78"
CREAM, CREAM2 = "#FFF0D2", "#E8A878"
GOLD, GOLD2 = "#FFC52E", "#D9661E"
STEEL, STEEL2 = "#B9CCF0", "#4F62B0"
MAW, TONGUE, TEETH = "#5A1238", "#FF6F8E", "#FFFBEF"


# ---------------------------------------------------------------- posing
STACK = []


def world(p):
    """Where a point built inside the current poses ends up."""
    p = Vector(p)
    for q in reversed(STACK):
        p = q.M @ p
    return p


class pose:
    """Everything built inside the block turns around pivot (and moves there from pivot to `to`)."""

    def __init__(self, m, pivot, rot=(0, 0, 0), to=None):
        self.m = m
        R = Euler([math.radians(a) for a in rot]).to_matrix().to_4x4()
        self.M = Matrix.Translation(Vector(to if to is not None else pivot)) @ R @ Matrix.Translation(-Vector(pivot))

    def __enter__(self):
        self.n = {k: len(p["parts"]) for k, p in self.m.pieces.items()}
        STACK.append(self)
        return self

    def __exit__(self, *a):
        STACK.pop()
        R = self.M.to_3x3()
        for k, p in self.m.pieces.items():
            for q in p["parts"][self.n.get(k, 0):]:
                q["ob"].data.transform(self.M)
                if q["eye"]:
                    q["eye"]["c"], q["eye"]["d"] = self.M @ q["eye"]["c"], (R @ q["eye"]["d"]).normalized()


def aim(d, roll=0):
    """Euler degrees that point a shape's Z axis along d."""
    q = Vector(d).normalized().to_track_quat("Z", "Y").to_matrix() @ Euler((0, 0, math.radians(roll))).to_matrix()
    return tuple(math.degrees(a) for a in q.to_euler())


def side(s):
    return "L" if s < 0 else "R"


def person(tris=2600, res=1024):
    """Like S.model, plus `keep` so small badges and pockets never punch holes in the clothes under them."""
    def deco(fn):
        def build(m):
            fn(m)
            keep(m)
        build.__name__ = fn.__name__
        return S.model(tris=tris, res=res)(build)
    return deco


def keep(m):
    """The kit drops a face when its corners and centre are buried in other shapes, even if a wide face is only
    pinned under a few badges. Give such faces one extra corner at a spot that is still in the open."""
    cost = {}
    for pn, p in m.pieces.items():
        hard = p["parts"]
        trees = [kit._tree(q["ob"]) for q in hard]
        for i, q in enumerate(hard):
            if q["soft"]:
                continue
            others = [t for j, t in enumerate(trees) if j != i]
            hidden = lambda c: any(kit._inside(t, c) for t in others)
            bm = bmesh.new()
            bm.from_mesh(q["ob"].data)
            dead = {v: hidden(v.co) for v in bm.verts}
            n = 0
            for f in list(bm.faces):
                k = len(f.verts) - 2
                if not (all(dead[v] for v in f.verts) and hidden(f.calc_center_median())):
                    n += k
                    continue
                c = f.calc_center_median()
                free = [o for w in (0.35, 0.7) for v in f.verts for o in [c.lerp(v.co, w)] if not hidden(o)]
                free += [o for e in f.edges for w in (0.5, 0.85) for o in [c.lerp((e.verts[0].co + e.verts[1].co) / 2, w)] if not hidden(o)]
                if free and f.calc_area() > 0.03:
                    r = bmesh.ops.poke(bm, faces=[f])
                    r["verts"][0].co = free[0]
                    n += k + 2
            bm.to_mesh(q["ob"].data)
            bm.free()
            cost[q["src"]] = cost.get(q["src"], 0) + n
    if "--cost" in sys.argv:
        print("KIT hard tris", sum(cost.values()))
        for k, v in sorted(cost.items(), key=lambda e: -e[1])[:26]:
            print("KIT   ", v, k)


# note which line of this file made each part, for the --cost listing
_add = kit.Model._add


def _noted(self, *a, **k):
    r = _add(self, *a, **k)
    f, names = sys._getframe(1), []
    while f:
        if f.f_code.co_filename.endswith("npcs.py"):
            names.append(f"{f.f_code.co_name}:{f.f_lineno}")
            if f.f_code.co_name.startswith("Npc"):
                break
        f = f.f_back
    self.pieces[self.current]["parts"][-1]["src"] = " < ".join(names)
    return r


kit.Model._add = _noted


# ---------------------------------------------------------------- shapes
class Shell:
    """Rings of rounded squares. rows = (z, rx, ry, cx, cy), sq = 2 round .. 5 boxy."""

    def __init__(self, rows, sq=3.0, sides=16):
        self.rows = sorted([tuple(r) + (0,) * (5 - len(r)) for r in rows], key=lambda r: r[0])
        self.sq, self.sides = sq, sides

    def row(self, z):
        rs = self.rows
        if z <= rs[0][0]:
            return rs[0]
        for a, b in zip(rs, rs[1:]):
            if z <= b[0]:
                t = (z - a[0]) / max(b[0] - a[0], 1e-6)
                return tuple(a[i] + (b[i] - a[i]) * t for i in range(5))
        return rs[-1]

    def corners(self, z):
        """The real mesh corners at height z, counter-clockwise from +X."""
        _, rx, ry, cx, cy = self.row(z)
        out = []
        for i in range(self.sides):
            a = 2 * math.pi * i / self.sides
            c, s = math.cos(a), math.sin(a)
            out.append(Vector((cx + math.copysign(abs(c) ** (2 / self.sq), c) * rx, cy + math.copysign(abs(s) ** (2 / self.sq), s) * ry, z)))
        return out

    def at(self, u, z, push=0.0, face="f"):
        """Point on the front / back / right / left of the real mesh, u = across that face (x, or y on the sides)."""
        i, o = (0, 1) if face in "fb" else (1, 0)
        sg = 1 if face in "fr" else -1
        pts = self.corners(z)
        lo, hi = min(p[i] for p in pts), max(p[i] for p in pts)
        v, best = min(max(u, lo + 1e-4), hi - 1e-4), None
        for p, q in zip(pts, pts[1:] + pts[:1]):
            a, b = p[i], q[i]
            if abs(a - b) > 1e-6 and min(a, b) - 1e-6 <= v <= max(a, b) + 1e-6:
                w = p[o] + (q[o] - p[o]) * (v - a) / (b - a)
                best = w if best is None or w * sg > best * sg else best
        r = Vector((0, 0, z))
        r[i], r[o] = u, best + push * sg
        return r


    def ring(self, ang, z, push=0.0):
        """Point on the real mesh at an angle around it: 0 = front, 90 = right, 180 = back."""
        d = Vector((math.sin(math.radians(ang)), math.cos(math.radians(ang)), 0))
        c, pts, best = Vector((self.row(z)[3], self.row(z)[4], z)), self.corners(z), None
        for u, v in zip(pts, pts[1:] + pts[:1]):
            e, w = v - u, u - c
            det = d.x * e.y - d.y * e.x
            if abs(det) > 1e-9:
                t, k = (w.x * e.y - w.y * e.x) / det, (w.x * d.y - w.y * d.x) / det
                if t > 0 and -1e-6 <= k <= 1 + 1e-6:
                    best = c + d * (t + push)
        return best


def loft(m, rows, color, sq=3.0, sides=16, **kw):
    sh = Shell(rows, sq, sides)
    bm, rings = bmesh.new(), []
    for z, rx, ry, cx, cy in sh.rows:
        r = []
        for i in range(sides):
            a = 2 * math.pi * i / sides
            c, s = math.cos(a), math.sin(a)
            r.append(bm.verts.new((cx + math.copysign(abs(c) ** (2 / sq), c) * rx, cy + math.copysign(abs(s) ** (2 / sq), s) * ry, z)))
        rings.append(r)
    for a, b in zip(rings, rings[1:]):
        for i in range(sides):
            bm.faces.new((a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)
    return sh


def band(m, sh, z0, z1, grow, color, dip=0.05, flat=False, **kw):
    """Belt, cuff or hem wrapped around a shell. A soft ridge, or a square belt when flat."""
    def r(z, g):
        q = sh.row(min(max(z, sh.rows[0][0]), sh.rows[-1][0]))
        return (z, q[1] + g, q[2] + g, q[3], q[4])

    if flat:
        rows = [r(z0, -dip), r(z0 + 1e-3, grow), r(z1, grow), r(z1 + 1e-3, -dip)]
    else:
        rows = [r(z0, -0.02), r(z0 + (z1 - z0) * 0.42, grow * 1.25), r(z1, -0.02)]
    kw.setdefault("sides", sh.sides)
    return loft(m, rows, color, sq=sh.sq, **kw)


def panel(m, sh, rows, color, k=1, push=0.04, dep=0.12, face="f", **kw):
    """Bigger cloth panel exactly parallel to the shell. rows = (z, left u, right u) top to bottom.
    k = how many shell corners each side of the middle it spans (shell sides 12 or 16)."""
    zs = [r[0] for r in rows]
    for q in sh.rows:
        if min(zs) + 0.03 < q[0] < max(zs) - 0.03 and all(abs(q[0] - z) > 0.03 for z in zs):
            i = next(i for i, r in enumerate(rows) if r[0] < q[0])
            t = (rows[i - 1][0] - q[0]) / (rows[i - 1][0] - rows[i][0])
            rows = rows[:i] + [tuple(rows[i - 1][j] + (rows[i][j] - rows[i - 1][j]) * t for j in range(3))] + rows[i:]
            rows[i] = (q[0],) + rows[i][1:]
            zs = [r[0] for r in rows]
    mid = sh.sides // 4 * (1 if face == "f" else 3)
    bm, g = bmesh.new(), []
    for z, a, b in rows:
        pts = sorted(sh.corners(z)[mid + j].x for j in range(-k, k + 1))
        us = [a] + [min(max(x, a + (b - a) * 0.12), b - (b - a) * 0.12) for x in pts] + [b]
        g.append([bm.verts.new(sh.at(u, z, push, face)) for u in us])
    cols = len(g[0]) - 1
    rim = g[0] + [r[-1] for r in g[1:-1]] + g[-1][::-1] + [r[0] for r in g[1:-1]][::-1]
    n = Vector((0, 1 if face == "f" else -1, 0))
    back = [bm.verts.new(v.co - n * dep) for v in rim]
    for r, q in zip(g, g[1:]):
        for i in range(cols):
            bm.faces.new((r[i], r[i + 1], q[i + 1], q[i]))
    for i in range(len(rim)):
        j = (i + 1) % len(rim)
        bm.faces.new((rim[i], back[i], back[j], rim[j]))
    bm.faces.new(back)
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def patch(m, sh, outline, color, push=0.03, dep=0.12, face="f", inner=False, **kw):
    """Cut-out that hugs a face of a shell: mouths, badges, pockets, lapels. outline = (u, z) points."""
    n = len(outline)
    cu, cz = sum(p[0] for p in outline) / n, sum(p[1] for p in outline) / n
    bm = bmesh.new()
    f = [bm.verts.new(sh.at(u, z, push, face)) for u, z in outline]
    b = [bm.verts.new(sh.at(u, z, push - dep, face)) for u, z in outline]
    c, cb = bm.verts.new(sh.at(cu, cz, push, face)), bm.verts.new(sh.at(cu, cz, push - dep, face))
    mid = [bm.verts.new(sh.at(cu + (u - cu) * 0.5, cz + (z - cz) * 0.5, push, face)) for u, z in outline] if inner else None
    for i in range(n):
        j = (i + 1) % n
        if inner:
            bm.faces.new((c, mid[i], mid[j]))
            bm.faces.new((mid[i], f[i], f[j], mid[j]))
        else:
            bm.faces.new((c, f[i], f[j]))
        bm.faces.new((f[i], b[i], b[j], f[j]))
        bm.faces.new((cb, b[j], b[i]))
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def strip(m, pts, normals, width, thick, color, taper=None, closed=False, **kw):
    """Flat ribbon with thickness through points: straps, scarves, tongues, lapels."""
    pts, bm, rows = [Vector(p) for p in pts], bmesh.new(), []
    k = len(pts)
    for i, p in enumerate(pts):
        a, b = (pts[(i - 1) % k], pts[(i + 1) % k]) if closed else (pts[max(i - 1, 0)], pts[min(i + 1, k - 1)])
        d = (b - a).normalized()
        n = Vector(normals[i] if hasattr(normals[0], "__len__") else normals)
        x = d.cross(n).normalized() * width / 2 * (taper[i] if taper else 1)
        n = x.cross(d).normalized() * thick / 2
        rows.append([bm.verts.new(p + v) for v in (x - n, x + n, -x + n, -x - n)])
    for a, b in list(zip(rows, rows[1:])) + ([(rows[-1], rows[0])] if closed else []):
        for j in range(4):
            bm.faces.new((a[j], b[j], b[(j + 1) % 4], a[(j + 1) % 4]))
    if not closed:
        bm.faces.new(rows[0])
        bm.faces.new(rows[-1])
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def hull(m, pts, color, **kw):
    """Faceted solid around a cloud of points."""
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    r = bmesh.ops.convex_hull(bm, input=list(bm.verts))
    junk = {v for v in r["geom_interior"] + r["geom_unused"] if isinstance(v, bmesh.types.BMVert)}
    if junk:
        bmesh.ops.delete(bm, geom=list(junk), context="VERTS")
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


def orb(m, loc, r, color, u=10, v=6, rot=(0, 0, 0), **kw):
    """Cheap round ball, r = radius or (rx, ry, rz)."""
    r = r if hasattr(r, "__len__") else (r, r, r)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1)
    bmesh.ops.scale(bm, vec=r, verts=bm.verts)
    m._add(bm, loc, rot, color, **kw)


def lock(m, base, tip, r, color, bend=(0, 0, 0), sides=6, flat=0.7, end=0.0, **kw):
    """Fat pointed lock of hair (or horn, or moustache half) from base to tip."""
    b, t = Vector(base), Vector(tip)
    mid = b.lerp(t, 0.5) + Vector(bend)
    m.tube([b, mid, t], [r, r * 0.86, end], color, sides=sides, **kw)


def oval(cx, cz, rx, rz, n=10, start=0, arc=360):
    k = n if arc == 360 else n - 1
    return [(cx + rx * math.cos(math.radians(start + arc * i / k)), cz + rz * math.sin(math.radians(start + arc * i / k))) for i in range(n)]


def star(cx, cz, r, k=0.45, n=5, turn=90):
    return [(cx + (r if i % 2 == 0 else r * k) * math.cos(math.radians(turn + 180 / n * i)), cz + (r if i % 2 == 0 else r * k) * math.sin(math.radians(turn + 180 / n * i))) for i in range(2 * n)]


# ---------------------------------------------------------------- faces
def peep(m, head, x, z, w, h, iris, look=(0, 1, 0.32), size=0.8, deep=0.17, lid=None, open_=0.6, tilt=0, sink=0.03, u=12, v=6):
    """Tall oval cartoon eye lying flat on the face. lid = colour of an eyelid, open_ 0..1, tilt = degrees
    (positive = outer corner droops, friendly)."""
    s = -1 if x < 0 else 1
    c = head.at(x, z, -sink)
    d = Vector(look).normalized()

    def ball(g):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1)
        bm.transform(Vector((0, 1, 0)).to_track_quat("Z", "Y").to_matrix().to_4x4())
        return bm

    bm = ball(1)
    bmesh.ops.scale(bm, vec=(w, deep, h), verts=bm.verts)
    m._add(bm, c, (0, 0, 0), "#FFFFFF", tex="eye", c2=iris, eye={"c": c.copy(), "d": d, "size": size, "slit": False, "pupil": kit._lin(INK)})
    if lid:
        bm = ball(1)
        cut = -1 + 2 * open_
        t = math.radians(-tilt * s)
        n = Vector((math.sin(t), 0, math.cos(t)))
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=n * cut, plane_no=n, clear_inner=True)
        edge = [e for e in bm.edges if e.is_boundary]
        if edge:
            bmesh.ops.contextual_create(bm, geom=edge)
        bmesh.ops.scale(bm, vec=(w * 1.1, deep * 1.35, h * 1.08), verts=bm.verts)
        m._add(bm, c, (0, 0, 0), lid, tex="plain")


def dot_eye(m, loc, r, look=(0, 1, 0.6), iris="#3A2A6B", size=0.7, slit=False, u=8, v=5):
    """Painted ball eye for tiny faces."""
    d = Vector(look).normalized()
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    bm.transform(d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    m._add(bm, loc, (0, 0, 0), "#FFFFFF", tex="eye", c2=iris, eye={"c": Vector(loc), "d": d, "size": size, "slit": slit, "pupil": kit._lin(INK)})


def brow(m, head, pts, r, color, push=0.06, sides=5, **kw):
    """Eyebrow (or any drawn line) hugging the face: pts = (x, z), r = radius or list."""
    m.tube([head.at(x, z, push) for x, z in pts], r, color, sides=sides, curve=False, **kw)


def smile(m, head, x, z, w, h, sag=0.2, teeth=0.34, tongue=True, push=0.03, color=MAW, lean=0.0, gap=False):
    """Big open D-shaped grin with a clean row of teeth and a tongue. lean lifts the right corner."""
    def hi(u):
        return h * (0.5 - sag * (1 - u * u)) + lean * u

    def lo(u):
        return h * (0.5 - (1 - u * u) ** 0.6) + lean * u

    us = [-1, -0.7, -0.35, 0, 0.35, 0.7, 1]
    line = [(u, hi(u)) for u in us] + [(u, lo(u)) for u in (0.9, 0.62, 0.22, -0.22, -0.62, -0.9)]
    patch(m, head, [(x + u * w / 2, z + v) for u, v in line], color, push=push, tex="glow", inner=True)
    if teeth:
        us = [-0.84, -0.42, 0, 0.42, 0.84]
        top = [(u, hi(u) - h * 0.02) for u in us]
        bot = [(u, max(hi(u) - h * teeth, lo(u) + h * 0.06)) for u in us]
        blocks = [(0, 5)] if not gap else [(0, 3), (2, 5)]
        for a, b in blocks:
            q = top[a:b] + bot[a:b][::-1]
            if gap:
                sgn = -1 if a == 0 else 1
                q = [(u if abs(u) > 0.01 else sgn * 0.07, v) for u, v in q]
            patch(m, head, [(x + u * w / 2, z + v) for u, v in q], TEETH, push=push + 0.035, dep=0.05, tex="plain")
    if tongue:
        patch(m, head, [(x + u * w / 2, z + v) for u, v in oval(0.05, lo(0) + h * 0.21, 0.42, h * 0.17, 8)], TONGUE, push=push + 0.03, dep=0.05, tex="plain")


def blush(m, head, x, z, r, color, n=8):
    for s in (-1, 1):
        patch(m, head, oval(s * x, z, r, r * 0.68, n), color, push=0.036, dep=0.05, tex="plain", smooth=True)


# ---------------------------------------------------------------- limbs
def hand(m, W, s, skin, skin2, r=0.25, fist=False, tex="skin", curl=0.1, spread=0.0, point=False):
    """W = wrist, fingers point down, thumb forward, palm towards the body. Returns the middle of the grip."""
    x, y, z = W
    kw = dict(tex=tex, c2=skin2)
    if fist or point:
        k = r / 0.25
        loft(m, [(z - 0.64 * k, r * 0.7, r * 0.85, x, y), (z - 0.5 * k, r * 1.06, r * 1.16, x, y), (z - 0.14 * k, r * 1.02, r * 1.1, x, y), (z + 0.1, r * 0.7, r * 0.75, x, y)], skin, sq=3.0, sides=8, **kw)
        for i in (-1, 0, 1):  # fingers curled around the grip
            if point and i == 1:
                m.tube([(x, y + 0.62 * r, z - 0.4 * k), (x, y + 0.66 * r, z - 0.8 * k), (x, y + 0.66 * r, z - 1.12 * k)], [r * 0.4, r * 0.4, r * 0.3], skin, sides=6, curve=False, **kw)
            else:
                m.box((x - s * r * 0.8, y + i * r * 0.7, z - 0.43 * k), (r * 0.8, r * 0.6, 0.34 * k), skin, bevel=0, taper=0.9, smooth=True, **kw)
        m.tube([(x - s * r * 0.3, y + r * 0.9, z - 0.1 * k), (x - s * r * 0.75, y + r * 1.2, z - 0.32 * k), (x - s * r * 1.25, y + r * 0.7, z - 0.42 * k)], [r * 0.36, r * 0.4, r * 0.3], skin, sides=5, curve=False, **kw)
        return Vector((x - s * r * 0.35, y, z - 0.36 * k))
    loft(m, [(z - r * 1.75, r * 0.58, r * 0.98, x, y), (z - r * 0.7, r * 0.72, r * 1.05, x, y), (z + 0.1, r * 0.6, r * 0.7, x, y)], skin, sq=3.0, sides=8, **kw)
    for k in (-1, 0, 1):
        q = y + k * r * (0.66 + spread)
        L = r * (1.35 if k == 0 else 1.15)
        m.tube([(x, y + k * r * 0.62, z - r * 1.3), (x - s * curl * 0.4, q, z - r * 1.6 - L * 0.5), (x - s * curl * 1.5, q + k * r * spread, z - r * 1.6 - L)], [r * 0.33, r * 0.36, r * 0.24], skin, sides=5, curve=False, **kw)
    m.tube([(x - s * r * 0.2, y + r * 0.6, z - r * 0.6), (x - s * r * 0.35, y + r * 1.35, z - r * 1.2), (x - s * r * 0.5, y + r * 1.5, z - r * 1.9)], [r * 0.38, r * 0.38, r * 0.26], skin, sides=5, curve=False, **kw)
    return Vector((x - s * r * 0.7, y, z - r * 1.5))


def arm(m, s, P, r, up, fore, color, c2, skin, skin2, tex="cloth", out=10, fwd=0, yaw=0, bend=12, lean=0, sq=2.6, sides=8, hr=0.25, fist=False, curl=0.1, spread=0.0, htex="skin", upper=None, lower=None, flare=1.0, ftex=None, fcol=None, fc2=None, twist=0, point=False, puff=1.0):
    """Whole arm from the shoulder joint P. upper(sh) / lower(sh) add trim while the arm still hangs straight.
    Returns (world grip point, world direction of the thumb, world direction of the fingers)."""
    x, y, z = P
    m.piece("Arm" + side(s), joint=P)
    e = z - up
    with pose(m, P, (fwd, -s * out, s * yaw)):
        sh = loft(m, [(e - r * 0.45, r * 0.6, r * 0.6, x, y), (e, r * 0.95, r * 0.95, x, y), (z - r * 0.3, r * 1.04 * puff, r * 1.04 * puff, x, y), (z + r * 0.45, r * 0.94 * puff, r * 0.94 * puff, x, y), (z + r * 0.88, r * 0.5, r * 0.5, x, y)], color, sq=sq, sides=sides, tex=tex, c2=c2)
        if upper:
            upper(sh, x, y, z)
        with pose(m, (x, y, e), (bend, -s * lean, s * twist)):
            w = e - fore
            fc, f2, ft = fcol or color, fc2 or c2, ftex or tex
            sf = loft(m, [(w, r * 0.96 * flare, r * 0.96 * flare, x, y), (e, r * 0.95, r * 0.95, x, y), (e + r * 0.45, r * 0.5, r * 0.5, x, y)], fc, sq=sq, sides=sides, tex=ft, c2=f2)
            if lower:
                lower(sf, x, y, w)
            g = hand(m, (x, y, w), s, skin, skin2, r=hr, fist=fist, curl=curl, spread=spread, tex=htex, point=point)
            G, T, F = world(g), world(g + Vector((0, 1, 0))), world(g + Vector((0, 0, -1)))
    return G, (T - G).normalized(), (F - G).normalized()


def shoe(m, s, x, color, c2, sole, w=0.4, l=0.62, h=0.42, cy=0.16, tex="skin", ankle=0.92, sides=8):
    """Chunky shoe under a leg at x."""
    loft(m, [(0, w * 1.02, l * 1.02, x, cy), (0.16, w * 1.08, l * 1.06, x, cy)], sole, sq=2.8, sides=sides, tex="plain", smooth=False)
    return loft(m, [(0.12, w, l, x, cy), (h * 0.66, w * 0.98, l * 0.9, x, cy - l * 0.05), (h + 0.16, w * ankle, w * ankle, x, 0)], color, sq=2.8, sides=sides, tex=tex, c2=c2)


def leg(m, s, x, r, top, foot, color, c2, tex="cloth", sq=2.6, sides=8, flare=1.0, joint=None):
    m.piece("Leg" + side(s), joint=(s * x, 0, joint or top - 0.05))
    return loft(m, [(foot, r * 0.98 * flare, r * 1.02 * flare, s * x), (top, r * 1.0, r * 1.06, s * x), (top + 0.16, r * 0.7, r * 0.75, s * x)], color, sq=sq, sides=sides, tex=tex, c2=c2)


def ring(m, c, r, thick, color, d=(0, 1, 0), sides=12, **kw):
    """Cheap metal ring facing d (glasses, goggles, flask rims)."""
    kw.setdefault("tex", "metal")
    m.torus(c, r, thick, color, rot=aim(d), sides=sides, ring=4, **kw)


def button(m, p, r, color, d=(0, 1, 0), sides=7, c2=None, tex="metal", h=0.6):
    m.lathe(p, [(r, -r * 0.4), (r * 0.95, r * h * 0.7), (0, r * h)], color, rot=aim(d), sides=sides, tex=tex, c2=c2)


def brim(m, c, color, c2, th=0.07, n=16, back=1.0, wide=1.36, front=0.92, up=0.62, mid=True):
    """Wide scout-hat brim: flat and drooping at the back, wide at the sides, folded up against the crown in front."""
    bm, rows = bmesh.new(), []
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = math.sin(a), math.cos(a)
        f = max(0.0, y) ** 1.5  # 1 straight ahead
        out = wide * (1 - abs(y)) + (front if y > 0 else back) * abs(y)
        zo = up * f + 0.16 * abs(x) * (1 - f) - 0.1 * max(0.0, -y)
        ri = 0.76
        q = ri + (out - ri) * 0.6
        prof = [(ri - 0.1, 0.0), (q, zo * 0.42), (out, zo), (out, zo - th * 1.4), (q, zo * 0.42 - th), (ri - 0.1, -th)]
        if not mid:
            prof = [prof[0], prof[2], prof[3], prof[5]]
        rows.append([bm.verts.new((c[0] + x * r, c[1] + y * r, c[2] + z)) for r, z in prof])
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for j in range(len(a)):
            k = (j + 1) % len(a)
            bm.faces.new((a[j], a[k], b[k], b[j]))
    m._add(bm, (0, 0, 0), (0, 0, 0), color, tex="cloth", c2=c2)


def stripe(m, sh, ang, half, z0, z1, color, push=0.03, dep=0.08, **kw):
    """Vertical stripe wrapped onto a shell between two angles (0 = front, 90 = right)."""
    zs = [z0] + [r[0] for r in sh.rows if z0 + 0.04 < r[0] < z1 - 0.04] + [z1]
    bm, rows = bmesh.new(), []

    for z in zs:
        rows.append([bm.verts.new(sh.ring(ang + o, z, p)) for o, p in ((-half, push - dep), (-half, push), (half, push), (half, push - dep))])
    for a, b in zip(rows, rows[1:]):
        for j in range(4):
            bm.faces.new((a[j], b[j], b[(j + 1) % 4], a[(j + 1) % 4]))
    bm.faces.new(rows[0])
    bm.faces.new(rows[-1])
    kw.setdefault("smooth", False)
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)


# ---------------------------------------------------------------- the six
@person()
def NpcSarge(m):
    """Weapons master: orange flight jacket, eyepatch goggles, walrus moustache, giant wrench on the shoulder."""
    o, o2 = "#FF8420", "#D8321E"
    sk, sk2 = "#F2A877", "#D8604A"
    hair, hair2 = "#FFF7EA", "#A79BD6"
    fur, fur2 = "#FFDFA6", "#D9803E"
    br, br2 = "#9A5630", "#561E3A"

    for s in (-1, 1):
        t = leg(m, s, 0.48, 0.42, 1.62, 0.5, NAVY, NAVY2)
        patch(m, t, [(-0.24, 0.86), (0.24, 0.86), (0.24, 1.26), (0, 1.32), (-0.24, 1.26)], shade(NAVY, 1.2), push=0.07, face="r" if s > 0 else "l", tex="cloth", c2=NAVY2)
        shoe(m, s, s * 0.48, br, br2, "#FFD9A0", w=0.42, l=0.64, h=0.46)
        band(m, t, 0.5, 0.74, 0.08, shade(br, 1.15), tex="skin", c2=br2)

    m.piece("Body", joint=(0, 0, 1.6))
    loft(m, [(1.36, 0.7, 0.42), (1.5, 0.9, 0.52), (1.7, 0.9, 0.52)], NAVY, sides=12, tex="cloth", c2=NAVY2)
    b = loft(m, [(1.62, 0.9, 0.58), (1.78, 1.0, 0.68), (2.3, 1.1, 0.78), (2.8, 1.12, 0.76), (3.1, 0.92, 0.62), (3.3, 0.55, 0.42)], o, sides=12, tex="cloth", c2=o2)
    band(m, b, 1.62, 1.86, 0.07, br, flat=True, tex="wood", c2=br2, ts=1.6)
    # zip, pockets, badges
    panel(m, b, [(2.86, -0.075, 0.075), (1.88, -0.075, 0.075)], NAVY2, k=0, push=0.035, tex="plain")
    m.box(b.at(0, 2.5, 0.08), (0.14, 0.08, 0.26), GOLD, bevel=0, tex="metal", c2=GOLD2)
    for s in (-1, 1):
        patch(m, b, [(s * x, z) for x, z in ((0.26, 1.98), (0.78, 1.98), (0.8, 2.3), (0.26, 2.3))], shade(o, 1.15), push=0.05, smooth=True, tex="cloth", c2=o2)
        patch(m, b, [(s * x, z) for x, z in ((0.22, 2.42), (0.22, 2.27), (0.52, 2.17), (0.84, 2.27), (0.84, 2.42))], br, push=0.1, smooth=True, tex="skin", c2=br2)
    patch(m, b, oval(-0.78, 2.6, 0.19, 0.19, 8), NAVY, push=0.05, tex="plain")
    patch(m, b, star(-0.78, 2.6, 0.16), GOLD, push=0.085, dep=0.05, tex="plain")
    for k, c in enumerate((GOLD, "#2BD0C0", "#FF5A6A")):
        patch(m, b, [(0.52 + 0.16 * k, 2.52), (0.65 + 0.16 * k, 2.52), (0.65 + 0.16 * k, 2.67), (0.52 + 0.16 * k, 2.67)], c, push=0.05, tex="plain")
    # big star on the back
    patch(m, b, oval(0, 2.42, 0.56, 0.52, 10), CREAM, push=0.05, face="b", tex="cloth", c2=CREAM2)
    patch(m, b, star(0, 2.4, 0.44), NAVY, push=0.09, dep=0.06, face="b", tex="cloth", c2=NAVY2)
    # fleece collar, open in front over a teal roll-neck
    loft(m, [(2.8, 0.42, 0.7), (3.12, 0.5, 0.66), (3.32, 0.46, 0.5)], "#22BFB4", sq=2.6, sides=10, tex="cloth", c2="#126A98")
    pts = [Vector(p) for p in ((0.3, 0.82, 2.72), (0.5, 0.74, 2.98), (0.84, 0.36, 3.2), (0.87, -0.26, 3.25), (0.44, -0.74, 3.24))]
    pts += [Vector((-p.x, p.y, p.z)) for p in reversed(pts)]
    m.tube(pts, [0.1, 0.27, 0.27, 0.27, 0.28, 0.28, 0.27, 0.27, 0.27, 0.1], fur, sides=7, curve=False, tex="fur", c2=fur2)

    m.piece("Head", joint=(0, 0, 3.25))
    with pose(m, (0, 0, 3.2), (14, 0, 0)):
        h = loft(m, [(3.14, 0.62, 0.6), (3.24, 0.84, 0.78), (3.6, 0.94, 0.86), (4.3, 0.92, 0.85), (4.72, 0.84, 0.78)], sk, sq=3.2, tex="skin", c2=sk2)
        loft(m, [(3.62, 0.84, 0.5, 0, -0.42), (3.8, 0.97, 0.66, 0, -0.29), (4.62, 0.98, 0.72, 0, -0.2)], hair, sq=3.2, sides=10, tex="fur", c2=hair2)
        for s in (-1, 1):
            orb(m, (s * 0.98, 0.12, 3.96), (0.17, 0.2, 0.26), sk, u=7, v=4, tex="skin", c2=sk2)
        # beret, pulled over one side
        with pose(m, (0, -0.05, 4.62), (3, 9, 0), to=(0, -0.12, 4.62)):
            loft(m, [(4.44, 0.9, 0.86, 0, -0.05), (4.46, 1.0, 0.98, 0, -0.05), (4.72, 1.02, 1.0, 0, -0.05)], "#FFB02E", sq=3.0, sides=12, tex="skin", c2=GOLD2)
            loft(m, [(4.62, 0.9, 0.84, 0, 0), (4.8, 1.2, 1.14, 0.1, -0.06), (5.0, 1.18, 1.1, 0.16, -0.1), (5.2, 0.86, 0.8, 0.14, -0.08), (5.27, 0.3, 0.3, 0.1, -0.05)], NAVY, sq=2.4, sides=12, tex="cloth", c2=NAVY2, ts=0.8)
            m.tube([(0.1, -0.05, 5.2), (0.14, -0.12, 5.42)], [0.07, 0.05], NAVY2, sides=5)
            button(m, (-0.42, 0.93, 4.86), 0.23, GOLD, d=(-0.22, 1, 0.12), sides=10, c2=GOLD2, h=0.4)
            with pose(m, (0, 0, 0), (0, 0, 12), to=(-0.44, 1.02, 4.87)):
                m.plate((0, 0, 0), star(0, 0, 0.16), 0.06, "#FFF6DC", tex="plain")
        # goggles: left lens is an eyepatch, right one is open around his eye
        loft(m, [(4.04, 0.97, 0.9, 0, -0.07), (4.05, 1.04, 0.98, 0, -0.07), (4.24, 1.04, 0.98, 0, -0.07), (4.25, 0.97, 0.9, 0, -0.07)], br, sq=3.2, sides=12, tex="skin", c2=br2)
        for s in (-1, 1):
            ring(m, h.at(s * 0.43, 4.12, 0.06), 0.4, 0.11, GOLD if s > 0 else STEEL, d=(s * 0.1, 1, 0), sides=10, c2=GOLD2 if s > 0 else STEEL2)
        m.lathe(h.at(-0.43, 4.12, 0.0), [(0.4, -0.1), (0.38, 0.1), (0.24, 0.2), (0, 0.24)], NAVY, rot=(-90, 0, 6), sides=12, tex="cloth", c2=NAVY2)
        for a in (45, -45):
            m.box(h.at(-0.43, 4.12, 0.235), (0.4, 0.05, 0.1), GOLD, rot=(0, a, 0), bevel=0, tex="plain")
        peep(m, h, 0.43, 4.12, 0.37, 0.37, "#1470E8", look=(-0.05, 1, 0.28), size=0.8, deep=0.2, sink=-0.02, lid=sk2, open_=0.86, tilt=4)
        # nose, moustache, smile
        smile(m, h, 0, 3.4, 0.78, 0.32, sag=0.1, teeth=0.42)
        orb(m, h.at(0, 3.88, 0.12), (0.24, 0.22, 0.2), "#FF9A78", u=9, v=6, tex="skin", c2=sk2)
        for s in (-1, 1):
            m.tube([h.at(s * 0.02, 3.72, 0.1), h.at(s * 0.36, 3.68, 0.2), h.at(s * 0.78, 3.64, 0.2), h.at(s * 0.9, 3.9, 0.55) + Vector((s * 0.28, -0.3, 0))], [0.17, 0.23, 0.16, 0.0], hair, sides=6, tex="fur", c2=hair2)
        blush(m, h, 0.72, 3.78, 0.15, "#FF8468", n=7)

    def cuffs(sh, x, y, w):
        band(m, sh, w - 0.04, w + 0.18, 0.05, br, tex="wood", c2=br2, ts=1.6)

    def chevrons(s):
        def f(sh, x, y, z):
            for k in range(3):
                q = z - 0.16 - 0.17 * k
                patch(m, sh, [(y - 0.24, q - 0.13), (y - 0.24, q - 0.03), (y, q + 0.11), (y + 0.24, q - 0.03), (y + 0.24, q - 0.13), (y, q + 0.01)], GOLD, push=0.035, dep=0.1, face="r" if s > 0 else "l", tex="plain")
        return f

    arm(m, -1, (-1.16, 0, 2.82), 0.37, 0.72, 0.62, o, o2, sk, sk2, out=16, fwd=-4, bend=18, lean=-8, hr=0.27, upper=chevrons(-1), lower=cuffs)
    G, T, F = arm(m, 1, (1.16, 0, 2.82), 0.37, 0.72, 0.62, o, o2, sk, sk2, out=16, fwd=6, bend=112, lean=-10, hr=0.27, fist=True, upper=chevrons(1), lower=cuffs)

    # wrench resting on the shoulder
    m.piece("Extra", joint=G)
    d = Vector((0.5, -0.6, 0.95)).normalized()
    with pose(m, (0, 0, 0), aim(d, 0), to=G):
        m.tube([(0, 0, -0.75), (0, 0, 1.75)], 0.13, STEEL, sides=6, curve=False, tex="metal", c2=STEEL2)
        m.tube([(0, 0, -0.34), (0, 0, 0.6)], 0.17, "#2BC4B8", sides=6, curve=False, tex="cloth", c2="#13698F")
        ring(m, (0, 0, -0.95), 0.24, 0.11, STEEL, sides=8, c2=STEEL2)
        jaw = [(-0.2, 0), (0.2, 0), (0.52, 0.3), (0.6, 0.72), (0.42, 1.12), (0.2, 1.0), (0.26, 0.66), (0.16, 0.5), (-0.16, 0.5), (-0.26, 0.66), (-0.2, 1.0), (-0.42, 1.12), (-0.6, 0.72), (-0.52, 0.3)]
        m.plate((0, 0, 1.6), jaw, 0.3, STEEL, tex="metal", c2=STEEL2)


@person()
def NpcFizz(m):
    """Perks: round doctor with a bubbling flask on the back and a foaming drink to hand out."""
    co, co2 = "#FFF8EC", "#A9B8F0"
    sk, sk2 = "#D08A58", "#9A3F48"
    hair, hair2 = "#FF7A2E", "#C62A4A"
    teal, teal2 = "#22BFB4", "#126A98"
    lime, lime2, glass = "#A8F02E", "#22B45A", "#BDEBFF"
    br, br2 = "#8E5232", "#4E1E3A"

    for s in (-1, 1):
        t = leg(m, s, 0.44, 0.34, 1.2, 0.36, NAVY, NAVY2, joint=1.15)
        shoe(m, s, s * 0.44, hair, hair2, "#FFF8EC", w=0.4, l=0.6, h=0.34, tex="skin")
        band(m, t, 0.44, 0.6, 0.07, shade(NAVY, 1.25), tex="cloth", c2=NAVY2)

    m.piece("Body", joint=(0, 0, 1.15))
    b = loft(m, [(0.72, 1.08, 1.0), (1.45, 1.28, 1.2), (2.1, 1.2, 1.12), (2.6, 0.95, 0.88), (2.95, 0.55, 0.5)], co, sq=2.3, tex="cloth", c2=co2)
    panel(m, b, [(2.9, -0.24, 0.24), (2.6, -0.48, 0.48), (2.1, -0.7, 0.7), (1.45, -0.78, 0.78), (1.12, -0.74, 0.74)], teal, push=0.03, tex="cloth", c2=teal2)
    panel(m, b, [(1.14, -0.74, 0.74), (0.73, -0.62, 0.62)], NAVY, push=0.026, tex="cloth", c2=NAVY2)
    panel(m, b, [(1.26, -0.78, 0.78), (1.04, -0.74, 0.74)], br, push=0.075, tex="skin", c2=br2)
    m.box(b.at(0, 1.14, 0.09), (0.36, 0.1, 0.28), GOLD, bevel=0, tex="metal", c2=GOLD2)
    m.box(b.at(0, 1.14, 0.12), (0.18, 0.1, 0.12), br, bevel=0, tex="plain")
    for z in (2.15, 1.8, 1.46):
        button(m, b.at(0, z, 0.02), 0.085, GOLD, c2=GOLD2, sides=6)
    for s in (-1, 1):  # lapels run down the opening
        zs = [2.93, 2.6, 2.1, 1.45, 0.73]
        us = [0.26, 0.54, 0.76, 0.84, 0.68]
        ws = [0.8, 1.8, 1.2, 0.9, 0.8]
        pts = [b.at(s * u, z, 0.05) for u, z in zip(us, zs)]
        ns = [(b.at(s * u, z, 0.05) - Vector((0, 0, 1.7))) for u, z in zip(us, zs)]
        strip(m, pts, ns, 0.2, 0.1, "#FFFDF6", taper=ws, tex="cloth", c2=co2)
    # coat pocket with pens, lime splashes
    patch(m, b, [(-1.0, 1.75), (-0.72, 1.78), (-0.7, 2.12), (-0.96, 2.08)], "#E4ECFF", push=0.06, tex="cloth", c2=co2)
    for u, c in ((-0.92, "#FF5A6A"), (-0.8, GOLD)):
        m.tube([b.at(u, 1.95, 0.06), b.at(u, 2.3, 0.1)], 0.045, c, sides=5, curve=False)
    for u, z, r in ((0.95, 1.3, 0.18),):
        patch(m, b, oval(u, z, r * 0.8, r, 7), lime, push=0.035, tex="goo", c2=lime2)
    # bow tie
    for s in (-1, 1):
        hull(m, [(0, 0.56, 2.82), (0, 0.76, 2.82), (s * 0.42, 0.6, 3.0), (s * 0.42, 0.78, 2.96), (s * 0.42, 0.62, 2.6), (s * 0.42, 0.8, 2.64)], hair, tex="spots", c2="#FFD84A", ts=1.6)
    m.box((0, 0.74, 2.81), (0.17, 0.16, 0.2), hair2, bevel=0, tex="cloth")
    # flask on the back
    fy, fz = -1.92, 2.15
    m.box((0, -1.15, 2.05), (1.0, 0.36, 1.15), br, bevel=0, tex="wood", c2=br2)
    R = 0.98
    prof = lambda lo, hi, n: [(R * math.cos(math.radians(lo + (hi - lo) * i / n)), R * math.sin(math.radians(lo + (hi - lo) * i / n))) for i in range(n + 1)]
    m.lathe((0, fy, fz), prof(-80, 18, 3) + [(0, R * math.sin(math.radians(18)) + 0.001)], lime, sides=10, tex="goo", c2=lime2)
    m.lathe((0, fy, fz), prof(18, 66, 2) + [(0.34, 1.05), (0.31, 1.85), (0, 1.86)], glass, sides=10, tex="crystal", c2="#6FB4F0", smooth=True)
    ring(m, (0, fy, fz + 1.88), 0.34, 0.11, "#E9FAFF", d=(0, 0, 1), sides=8, tex="plain")
    ring(m, (0, fy, fz + 0.3), 0.95, 0.09, GOLD, d=(0, 0, 1), sides=10, c2=GOLD2)
    for x, y, z, r, c in ((0.02, 0, 2.0, 0.34, lime), (0.2, 0.05, 2.32, 0.22, "#D6FF7A"), (-0.12, 0.0, 2.44, 0.2, "#E9FFB0")):
        orb(m, (x, fy + y, fz + z), r, c, u=7, v=4, tex="goo", c2=lime2)
    for s in (-1, 1):  # straps over the shoulders
        P = [b.at(s * 0.82, 1.75, 0.07), b.at(s * 0.78, 2.2, 0.08), Vector((s * 0.72, 0.5, 2.82)), Vector((s * 0.68, 0.0, 2.98)), Vector((s * 0.62, -0.55, 2.8)), Vector((s * 0.5, -1.05, 2.45))]
        strip(m, P, [(0, 1, 0.1), (0, 1, 0.4), (0, 0.6, 1), (0, 0, 1), (0, -0.6, 1), (0, -1, 1)], 0.2, 0.1, br, tex="skin", c2=br2)

    m.piece("Head", joint=(0, 0, 2.95))
    with pose(m, (0, 0, 2.95), (12, 0, 0)):
        h = loft(m, [(2.86, 0.5, 0.5), (3.0, 0.82, 0.78), (3.45, 0.97, 0.91), (4.25, 0.84, 0.8), (4.62, 0.48, 0.46)], sk, sq=2.6, tex="skin", c2=sk2)
        for s in (-1, 1):
            orb(m, (s * 0.99, 0.12, 3.6), (0.18, 0.2, 0.27), sk, u=7, v=4, tex="skin", c2=sk2)
            for a, t, r in (((0.8, -0.1, 3.95), (1.62, 0.05, 4.5), 0.26), ((0.85, -0.3, 3.75), (1.75, -0.35, 3.95), 0.27), ((0.8, -0.4, 3.45), (1.5, -0.55, 3.3), 0.24)):
                lock(m, (s * a[0], a[1], a[2]), (s * t[0], t[1], t[2]), r, hair, bend=(0, 0, -0.08), tex="fur", c2=hair2, soft="h" + side(s))
            m.ball((s * 0.72, -0.38, 3.7), (0.3, 0.42, 0.42), hair, tex="fur", c2=hair2, soft="h" + side(s))
        lock(m, (0.02, 0.1, 4.6), (0.3, 0.3, 5.1), 0.13, hair, bend=(-0.2, 0, 0.12), sides=4, tex="fur", c2=hair2)
        # goggles pushed up on the forehead
        band(m, h, 4.24, 4.4, 0.06, "#3A4FC0", tex="skin", c2=NAVY2)
        for s in (-1, 1):
            c, d = h.at(s * 0.3, 4.37, 0.02), Vector((s * 0.12, 1, 0.6))
            m.lathe(c, [(0.29, -0.12), (0.31, 0.16), (0.2, 0.17)], STEEL, rot=aim(d), sides=8, tex="metal", c2=STEEL2)
            m.lathe(c, [(0.22, 0.1), (0.2, 0.18), (0, 0.25)], lime, rot=aim(d), sides=8, tex="glow")
        peep(m, h, -0.36, 3.72, 0.26, 0.31, "#0A7FD0", size=0.78, lid=sk2, open_=0.92)
        peep(m, h, 0.36, 3.74, 0.29, 0.35, "#0A7FD0", size=0.78, lid=sk2, open_=0.94)
        brow(m, h, [(-0.68, 3.96), (-0.42, 4.1), (-0.17, 4.1)], [0.05, 0.09, 0.07], hair, push=0.08, tex="fur", c2=hair2)
        brow(m, h, [(0.68, 4.02), (0.42, 4.18), (0.17, 4.16)], [0.05, 0.09, 0.07], hair, push=0.08, tex="fur", c2=hair2)
        orb(m, h.at(0, 3.48, 0.13), (0.23, 0.22, 0.21), "#E8705A", u=8, v=5, tex="skin", c2=sk2)
        smile(m, h, 0, 3.17, 0.98, 0.42, sag=0.2, teeth=0.36, gap=True)
        blush(m, h, 0.68, 3.42, 0.16, "#E8664E", n=7)

    def cuffs(sh, x, y, w):
        band(m, sh, w - 0.05, w + 0.14, 0.05, teal, tex="cloth", c2=teal2)

    arm(m, -1, (-1.02, 0, 2.5), 0.3, 0.56, 0.52, co, co2, sk, sk2, out=38, fwd=10, bend=50, lean=16, twist=-60, hr=0.24, spread=0.25, curl=0.02, lower=cuffs)
    G, T, F = arm(m, 1, (1.02, 0, 2.5), 0.3, 0.56, 0.52, co, co2, sk, sk2, out=24, fwd=14, bend=78, lean=-6, hr=0.24, fist=True, lower=cuffs)
    # foaming mug
    m.piece("Extra", joint=G)
    pk, pk2 = "#FF5FA8", "#B02AC0"
    with pose(m, (0, 0, 0), (0, 5, 0), to=G + Vector((-0.44, 0.06, -0.02))):
        m.lathe((0, 0, -0.34), [(0.28, 0), (0.33, 0.06), (0.36, 0.56), (0, 0.57)], pk, sides=8, tex="goo", c2=pk2)
        m.lathe((0, 0, -0.34), [(0.36, 0.5), (0.4, 0.74), (0.3, 0.75)], glass, sides=8, tex="plain")
        for x, y, z, r in ((-0.13, 0.08, 0.46, 0.22), (0.15, 0.02, 0.48, 0.22), (0.0, -0.02, 0.64, 0.2)):
            orb(m, (x, y, z), r, "#FFE6F4", u=6, v=4, tex="goo", c2=pk)


@person()
def NpcMadame(m):
    """Heroes: tall mutation scientist, monster-fur collar that looks back, wild two-tone hair, live specimen in a tube."""
    v, v2 = "#8A4BF0", "#4A1CA8"
    sk, sk2 = "#E6BEF5", "#B06ADB"
    teal, teal2 = "#22DCC0", "#0C72A8"
    cr, cr2 = "#FFF6E4", "#C9A6F5"
    pk, pk2 = "#FF5FA8", "#C41C8C"
    gl, gl2 = "#FFC93A", "#E8721E"

    for s in (-1, 1):
        t = leg(m, s, 0.36, 0.27, 1.9, 0.5, "#4A2A8A", "#241058", tex="cloth", joint=2.0)
        shoe(m, s, s * 0.36, "#5A2FA8", "#2A1260", gl, w=0.33, l=0.58, h=0.44, cy=0.14)
        band(m, t, 0.44, 0.82, 0.06, "#5A2FA8", tex="skin", c2="#2A1260")
        band(m, t, 0.82, 0.92, 0.1, teal, tex="fur", c2=teal2)

    m.piece("Body", joint=(0, 0, 2.0))
    b = loft(m, [(1.1, 1.04, 0.84), (1.7, 0.84, 0.66), (2.35, 0.6, 0.45), (2.85, 0.78, 0.56), (3.3, 0.82, 0.52), (3.62, 0.5, 0.36)], v, sq=2.5, sides=16, tex="cloth", c2=v2)
    # open front: inner dress, gold piping, buttons
    panel(m, b, [(2.36, -0.05, 0.05), (1.7, -0.24, 0.24), (1.11, -0.5, 0.5)], "#D02E92", k=0, push=0.03, tex="cloth", c2="#6A1470")
    for s in (-1, 1):
        m.tube([b.at(s * u, z, 0.04) for u, z in ((0.03, 2.4), (0.26, 1.7), (0.54, 1.1))], [0.05, 0.06, 0.07], gl, sides=4, curve=False, tex="metal", c2=gl2)
        for u, z in ((0.27, 2.98), (0.23, 2.7)):
            button(m, b.at(s * u, z, 0.02), 0.085, gl, c2=gl2, sides=6)
    band(m, b, 1.08, 1.22, 0.04, teal, tex="fur", c2=teal2)
    band(m, b, 2.27, 2.47, 0.06, teal, flat=True, tex="skin", c2=teal2)
    m.box(b.at(0, 2.37, 0.09), (0.3, 0.1, 0.28), gl, bevel=0, tex="metal", c2=gl2)
    # monster paw on the back
    for u, z, a, c in ((0, 2.86, 0.2, 0.17), (-0.25, 3.12, 0.09, 0.11), (0, 3.2, 0.09, 0.12), (0.25, 3.12, 0.09, 0.11)):
        patch(m, b, oval(u, z, a, c, 7), teal, push=0.04, face="b", tex="goo", c2=teal2)
    # the collar is alive
    m.torus((0, -0.05, 3.56), 0.62, 0.27, pk, rot=(9, 0, 0), sides=14, ring=6, tex="fur", c2=pk2, soft="c")
    m.ball((-0.62, 0.36, 3.42), (0.36, 0.34, 0.31), pk, tex="fur", c2=pk2, soft="c")
    m.ball((0.5, 0.5, 3.34), (0.24, 0.2, 0.22), pk, tex="fur", c2=pk2, soft="c")
    dot_eye(m, (-0.7, 0.56, 3.55), 0.19, look=(-0.3, 1, 0.7), iris="#FFB01E", slit=True)
    for x, y in ((-0.62, 0.72), (-0.44, 0.74), (-0.8, 0.64)):
        m.cone((x, y, 3.28), 0.07, 0.2, TEETH, rot=(172, 0, 0), sides=4, tex="plain")

    m.piece("Head", joint=(0, 0, 3.7))
    with pose(m, (0, 0, 3.7), (13, 0, 0)):
        h = loft(m, [(3.66, 0.4, 0.42), (3.78, 0.6, 0.62), (4.15, 0.79, 0.76), (4.7, 0.82, 0.77), (5.15, 0.7, 0.66)], sk, sq=2.7, tex="skin", c2=sk2)
        for s, c, c2 in ((-1, teal, teal2), (1, cr, cr2)):
            n = "h" + side(s)
            m.ball((s * 0.4, -0.2, 4.95), (0.5, 0.72, 0.5), c, tex="fur", c2=c2, soft=n)
            m.ball((s * 0.26, -0.5, 4.6), (0.36, 0.4, 0.62), c, tex="fur", c2=c2, soft=n)
            m.ball((s * 0.36, 0.38, 5.12), (0.44, 0.34, 0.24), c, tex="fur", c2=c2, soft=n)
            m.ball((s * 0.56, -0.38, 4.4), (0.36, 0.46, 0.6), c, tex="fur", c2=c2, soft=n)
            for a, t, r, bend in (
                ((0.22, 0.42, 5.15), (0.75, 0.75, 5.85), 0.27, (-0.1, 0.05, 0.12)),
                ((0.45, 0.1, 5.2), (1.35, 0.3, 6.05), 0.32, (0.12, 0, -0.1)),
                ((0.6, -0.1, 5.0), (1.75, 0.05, 5.35), 0.32, (0.05, 0, -0.16)),
                ((0.62, -0.25, 4.65), (1.7, -0.15, 4.62), 0.3, (0, 0, -0.16)),
                ((0.6, -0.35, 4.3), (1.4, -0.4, 3.95), 0.26, (0.05, 0, -0.12)),
                ((0.3, -0.5, 5.2), (0.7, -1.25, 5.95), 0.32, (0, 0, -0.1)),
                ((0.4, -0.6, 4.6), (0.85, -1.4, 4.7), 0.34, (0, 0, -0.12)),
            ):
                m.tube([(s * a[0], a[1], a[2]), (s * ((a[0] + t[0]) / 2 + bend[0]), (a[1] + t[1]) / 2, (a[2] + t[2]) / 2 + bend[2]), (s * t[0], t[1], t[2])], [r, r * 0.8, 0.03], c, sides=8, tex="fur", c2=c2, soft=n)
            # face
            peep(m, h, s * 0.33, 4.5, 0.23, 0.3, "#12A86A", size=0.74, lid="#A03CD0", open_=0.83, tilt=-8)
            for a, t in (((0.5, 4.66), (0.76, 4.86)), ((0.46, 4.72), (0.62, 4.98))):
                p, q = h.at(s * a[0], a[1], 0.05), h.at(s * a[0], a[1], 0.12)
                hull(m, [p + Vector((0, 0, -0.06)), p + Vector((-s * 0.05, 0, 0.05)), q, Vector((s * t[0], q.y - 0.02, t[1]))], "#4A1C8A", tex="plain")
            brow(m, h, [(s * 0.12, 4.9 + 0.03 * s), (s * 0.34, 5.02 + 0.05 * s), (s * 0.6, 4.95 + 0.04 * s)], [0.05, 0.075, 0.03], teal2 if s < 0 else "#F0B8D0", push=0.06, tex="fur", c2=c2)
            orb(m, (s * 0.84, 0.12, 4.02), 0.11, gl, u=6, v=4, tex="metal", c2=gl2)
        orb(m, h.at(0, 4.28, 0.05), (0.09, 0.12, 0.1), "#D79CF0", u=6, v=4, tex="plain")
        smile(m, h, 0.03, 4.0, 0.52, 0.24, sag=0.12, teeth=0.4, tongue=False, lean=0.03, color="#8A1250")
        brow(m, h, [(-0.26, 4.05), (-0.16, 3.9), (0.03, 3.85), (0.22, 3.92), (0.32, 4.11)], [0.02, 0.045, 0.055, 0.045, 0.02], pk, push=0.04, sides=4, tex="plain")
        patch(m, h, oval(0.47, 4.12, 0.04, 0.04, 5), "#6A2AA0", push=0.03, dep=0.05, tex="plain")
        blush(m, h, 0.54, 4.18, 0.13, "#F58BD8", n=7)

    def cuffs(sh, x, y, w):
        band(m, sh, w + 0.42, w + 0.56, 0.05, gl2, tex="plain")

    def puffs(sh, x, y, z):
        band(m, sh, z - 0.52, z - 0.42, 0.04, teal, tex="skin", c2=teal2)

    kw = dict(up=0.72, fore=0.64, hr=0.21, ftex="skin", fcol=gl, fc2=gl2, htex="skin", lower=cuffs, upper=puffs, puff=1.22)
    arm(m, -1, (-0.8, -0.02, 3.3), 0.23, color=v, c2=v2, skin=gl, skin2=gl2, out=52, fwd=-10, bend=6, lean=-94, fist=True, **kw)
    G, T, F = arm(m, 1, (0.8, 0, 3.3), 0.23, color=v, c2=v2, skin=gl, skin2=gl2, out=26, fwd=8, bend=104, lean=6, fist=True, **kw)
    # specimen tube with something wriggling out of it
    m.piece("Extra", joint=G)
    with pose(m, (0, 0, 0), (6, 10, 0), to=G + Vector((0, 0.02, 0))):
        m.lathe((0, 0, -0.5), [(0, -0.02), (0.17, 0.05), (0.22, 0.2), (0.22, 0.95), (0, 0.96)], "#A8F02E", sides=8, tex="goo", c2="#22B45A")
        ring(m, (0, 0, 0.5), 0.22, 0.09, "#D8F6FF", d=(0, 0, 1), sides=8, tex="plain")
        m.tube([(0, 0, 0.38), (0.03, 0.02, 0.72), (-0.16, 0.05, 0.98), (-0.42, 0.06, 0.9), (-0.4, 0.06, 0.7)], [0.15, 0.13, 0.11, 0.08, 0.03], pk, sides=6, tex="spots", c2="#FFD84A", ts=1.6)
        dot_eye(m, (0.02, 0.15, 0.78), 0.14, look=(0.2, 1, 0.7), iris="#3A4FE0")


@person()
def NpcPip(m):
    """Guide: small scout, hat brim pinned up with a monster badge, a pack bigger than she is, always pointing the way."""
    sk, sk2 = "#A9663E", "#6A2A48"
    hair, hair2 = "#5A2E6E", "#2A1248"
    teal, teal2 = "#25C4B2", "#10709C"
    hat, hat2 = "#FFC83A", "#E8781E"
    o, o2 = "#FF7A28", "#D0321E"
    br, br2 = "#9A5630", "#521C3A"
    pack, pack2 = "#E8503A", "#961A4A"
    paper, paper2 = "#FFF0C8", "#E0A060"

    for s in (-1, 1):
        m.piece("Leg" + side(s), joint=(s * 0.34, 0, 1.2))
        x = s * 0.34
        loft(m, [(0.4, 0.2, 0.21, x), (0.86, 0.21, 0.22, x)], sk, sides=8, tex="skin", c2=sk2)
        loft(m, [(0.74, 0.33, 0.35, x), (1.14, 0.31, 0.36, x), (1.32, 0.22, 0.26, x)], NAVY, sq=2.8, sides=8, tex="cloth", c2=NAVY2)
        loft(m, [(0.4, 0.27, 0.28, x), (0.6, 0.27, 0.28, x)], CREAM, sides=8, tex="cloth", c2=CREAM2)
        shoe(m, s, x, br, br2, "#FFD9A0", w=0.32, l=0.5, h=0.3, cy=0.12, ankle=0.96)

    m.piece("Body", joint=(0, 0, 1.2))
    loft(m, [(1.02, 0.46, 0.34), (1.14, 0.62, 0.44), (1.4, 0.62, 0.44)], NAVY, sides=8, tex="cloth", c2=NAVY2)
    b = loft(m, [(1.26, 0.64, 0.46), (1.7, 0.7, 0.5), (2.12, 0.68, 0.48), (2.36, 0.4, 0.32)], teal, sides=12, tex="cloth", c2=teal2)
    band(m, b, 1.22, 1.42, 0.05, br, flat=True, tex="skin", c2=br2)
    m.box(b.at(0, 1.32, 0.07), (0.24, 0.1, 0.22), GOLD, bevel=0, tex="metal", c2=GOLD2)
    patch(m, b, [(-0.52, 1.58), (-0.22, 1.58), (-0.22, 1.84), (-0.52, 1.84)], shade(teal, 1.25), push=0.045, smooth=True, tex="cloth", c2=teal2)
    for u, z, c in ((0.24, 1.82, GOLD), (0.27, 1.6, "#FF5A6A")):
        button(m, b.at(u, z, 0.02), 0.085, c, sides=6, tex="plain")
    # neckerchief
    m.torus((0, 0.02, 2.24), 0.42, 0.17, o, rot=(-10, 0, 0), sides=10, ring=5, tex="cloth", c2=o2)
    for s in (-1, 1):
        hull(m, [(0, 0.5, 2.2), (0, 0.66, 2.16), (s * 0.1, 0.56, 1.72), (s * 0.3, 0.55, 1.82), (s * 0.2, 0.64, 1.8), (s * 0.12, 0.52, 2.16)], o, tex="cloth", c2=o2)
    orb(m, (0, 0.6, 2.14), 0.12, GOLD, u=6, v=4, tex="metal", c2=GOLD2)
    # the pack
    py = -1.06
    k = loft(m, [(0.95, 0.7, 0.42, 0, py), (1.1, 0.86, 0.56, 0, py), (2.5, 0.9, 0.6, 0, py), (2.85, 0.76, 0.48, 0, py)], pack, sq=3.4, sides=12, tex="cloth", c2=pack2)
    loft(m, [(2.34, 0.99, 0.69, 0, py), (2.62, 0.96, 0.66, 0, py), (2.95, 0.66, 0.42, 0, py)], shade(pack, 1.18), sq=3.4, sides=12, tex="cloth", c2=pack2)
    for s in (-1, 1):
        m.box((s * 0.98, py, 1.5), (0.36, 0.72, 0.72), pack2, bevel=0, taper=0.85, tex="cloth", c2="#5A1040")
        strip(m, [b.at(s * 0.44, 1.42, 0.05), b.at(s * 0.46, 1.9, 0.06), Vector((s * 0.46, 0.34, 2.24)), Vector((s * 0.46, -0.05, 2.36)), Vector((s * 0.5, -0.66, 2.2))], [(0, 1, 0), (0, 1, 0.2), (0, 0.7, 1), (0, 0, 1), (0, -0.4, 1)], 0.17, 0.09, br, tex="skin", c2=br2)
    m.cyl((0, py - 0.05, 0.92), 0.3, 1.9, "#3E7BE8", rot=(0, 90, 0), sides=8, bevel=0, tex="stripes", c2=CREAM, ts=1.5)
    m.box((0, py - 0.64, 2.2), (0.3, 0.12, 0.72), br, bevel=0, tex="skin", c2=br2)
    m.box((0, py - 0.7, 2.02), (0.4, 0.12, 0.28), GOLD, bevel=0, tex="metal", c2=GOLD2)
    # rolled maps and a folded one sticking out of the top
    for x, y, tx, ty, top, r, c in ((-0.6, py, -1.02, py - 0.2, 4.4, 0.18, "#3E7BE8"), (-0.1, py - 0.15, -0.14, py - 0.42, 4.8, 0.2, "#FF4F6A"), (0.58, py, 1.02, py - 0.2, 4.5, 0.2, teal)):
        a, e = Vector((x, y, 2.6)), Vector((tx, ty, top))
        d = (e - a).normalized()
        m.tube([a, e], r, paper, sides=6, curve=False, tex="cloth", c2=paper2)
        m.lathe(e, [(r * 0.6, 0.012), (0, 0.013)], "#B86A3A", rot=aim(d), sides=6, tex="plain")
        p = a.lerp(e, 0.72)
        m.tube([p - d * 0.06, p + d * 0.06], r * 1.18, c, sides=6, curve=False, tex="plain")

    m.piece("Head", joint=(0, 0, 2.36))
    with pose(m, (0, 0, 2.36), (12, 0, 0)):
        h = loft(m, [(2.3, 0.44, 0.44), (2.42, 0.68, 0.66), (2.78, 0.84, 0.78), (3.3, 0.84, 0.78), (3.56, 0.74, 0.7)], sk, sq=2.8, tex="skin", c2=sk2)
        for s in (-1, 1):
            orb(m, (s * 0.86, 0.14, 2.92), (0.13, 0.15, 0.2), sk, u=6, v=4, tex="skin", c2=sk2)
            m.ball((s * 0.92, -0.42, 2.72), (0.42, 0.42, 0.42), hair, tex="fur", c2=hair2, soft="p" + side(s))
            m.ball((s * 0.6, -0.3, 3.1), (0.34, 0.5, 0.42), hair, tex="fur", c2=hair2, soft="p" + side(s))
            peep(m, h, s * 0.33, 2.92, 0.24, 0.29, "#0FA088", size=0.78, lid=sk2, open_=0.93)
            brow(m, h, [(s * 0.16, 3.33), (s * 0.36, 3.34), (s * 0.56, 3.21)], [0.04, 0.055, 0.03], hair, push=0.06, tex="fur", c2=hair2)
            for u, z in ((0.56, 2.7),):
                patch(m, h, oval(s * u, z, 0.035, 0.035, 5), "#8A4632", push=0.03, dep=0.04, tex="plain")
        orb(m, h.at(0, 2.8, 0.05), (0.13, 0.13, 0.1), "#C87A4E", u=7, v=4, tex="skin", c2=sk2)
        smile(m, h, 0, 2.54, 0.62, 0.32, sag=0.16, teeth=0.36, gap=True)
        band(m, h, 3.42, 3.62, 0.05, hair, flat=True, sides=12, tex="fur", c2=hair2)
        # hat: crown, band, wide brim pinned up at the front
        with pose(m, (0, 0, 3.5), (5, 0, 0)):
            crown = loft(m, [(3.56, 0.81, 0.77, 0, -0.06), (4.05, 0.7, 0.64, 0, -0.1), (4.24, 0.42, 0.36, 0, -0.12)], hat, sq=2.4, sides=12, tex="cloth", c2=hat2)
            band(m, crown, 3.6, 3.82, 0.05, o, tex="cloth", c2=o2)
            brim(m, (0, -0.06, 3.52), hat, hat2, n=14)
            c = Vector((0, 0.86, 3.94))
            button(m, c, 0.2, GOLD, d=(0, 1, 0.12), sides=9, c2=GOLD2, h=0.35)
            dot_eye(m, c + Vector((0, 0.05, 0.01)), 0.13, look=(0, 1, 0.4), iris="#E8302E", slit=True)
            m.plate((-0.78, -0.12, 3.62), [(0, 0), (0.16, 0.2), (0.2, 0.55), (0.02, 0.98), (-0.12, 0.6), (-0.12, 0.2)], 0.08, "#2FD8C4", rot=(8, -24, 80), tex="feather", c2="#1464B8", ts=1.4)

    def short(sh, x, y, z):
        band(m, sh, z - 0.36, z - 0.27, 0.05, shade(teal, 1.25), tex="cloth", c2=teal2)

    def bare(sh, x, y, w):
        band(m, sh, w - 0.02, w + 0.1, 0.03, o, tex="plain")

    kw = dict(up=0.44, fore=0.42, hr=0.2, ftex="skin", fcol=sk, fc2=sk2, upper=short, lower=bare)
    arm(m, 1, (0.7, 0, 2.08), 0.2, color=teal, c2=teal2, skin=sk, skin2=sk2, out=104, yaw=48, bend=4, point=True, **kw)
    G, T, F = arm(m, -1, (-0.7, 0, 2.08), 0.2, color=teal, c2=teal2, skin=sk, skin2=sk2, out=16, fwd=22, bend=66, lean=-14, fist=True, **kw)
    # folded-out map, tilted so everybody can read it
    m.piece("Extra", joint=G)
    with pose(m, (0, 0, 0), (48, 0, -10), to=G + Vector((0.2, 0.2, 0.16))):
        for i, (x, a) in enumerate(((-0.36, 16), (0.0, -16), (0.36, 16))):
            with pose(m, (0, 0, 0), (0, 0, a), to=(x, 0, 0)):
                m.box((0, 0, 0), (0.39, 0.05, 0.78), paper, bevel=0, tex="cloth", c2=paper2)
                f = 0.032
                if i == 0:
                    for r in (45, -45):
                        m.box((-0.02, f, 0.2), (0.24, 0.03, 0.07), "#E8302E", rot=(0, r, 0), bevel=0, tex="plain")
                elif i == 1:
                    m.box((-0.08, f, -0.16), (0.12, 0.03, 0.05), br, rot=(0, 20, 0), bevel=0, tex="plain")
                    m.box((0.1, f, -0.18), (0.12, 0.03, 0.05), br, rot=(0, -20, 0), bevel=0, tex="plain")
                    m.box((0.02, f, 0.2), (0.24, 0.03, 0.2), "#7ED957", rot=(0, 10, 0), bevel=0, tex="plain")
                else:
                    m.box((-0.06, f, -0.02), (0.12, 0.03, 0.05), br, rot=(0, -60, 0), bevel=0, tex="plain")
                    m.box((0.0, f, -0.26), (0.34, 0.03, 0.12), "#4FC3FF", rot=(0, -8, 0), bevel=0, tex="plain")


@person()
def NpcVex(m):
    """Store: showman with a tower of a hat, price tags dangling off it, and a tray of treasures on a neck strap."""
    red, red2 = "#F0344E", "#9A1458"
    cr, cr2 = "#FFF4DC", "#F0A890"
    sk, sk2 = "#FFC79A", "#E06A5A"
    hair, hair2 = "#4A2C86", "#22124E"
    gold, gold2 = "#FFC52E", "#E0701E"
    teal, teal2 = "#22C8B8", "#0E6A9A"

    for s in (-1, 1):
        t = leg(m, s, 0.36, 0.28, 1.62, 0.4, NAVY, NAVY2, flare=1.26, joint=1.75)
        patch(m, t, [(-0.06, 0.45), (0.06, 0.45), (0.06, 1.6), (-0.06, 1.6)], gold, push=0.03, face="r" if s > 0 else "l", tex="plain")
        shoe(m, s, s * 0.36, red, red2, cr, w=0.32, l=0.66, h=0.34, cy=0.2)

    m.piece("Body", joint=(0, 0, 1.9))
    b = loft(m, [(1.66, 0.66, 0.44), (1.95, 0.7, 0.5), (2.35, 0.66, 0.48), (2.95, 0.84, 0.58), (3.3, 0.78, 0.5), (3.55, 0.46, 0.34)], cr, sq=2.8, sides=12, tex="cloth", c2=cr2)
    loft(m, [(1.6, 0.5, 0.34), (1.72, 0.56, 0.36), (1.9, 0.56, 0.36)], NAVY, sides=8, tex="cloth", c2=NAVY2)
    for a in (18, 54, 126, 162):  # waistcoat stripes run straight down the shell
        for s in (-1, 1):
            stripe(m, b, s * a, 11, 1.68, 3.2, red, push=0.045, tex="cloth", c2=red2)
    band(m, b, 1.64, 1.76, 0.06, gold, tex="metal", c2=gold2)
    for z in (2.75, 2.4, 2.05):
        button(m, b.at(0, z, 0.02), 0.085, gold, c2=gold2, sides=6)
    band(m, b, 3.36, 3.52, 0.07, "#FFFFFF", tex="plain", sides=8)
    for s in (-1, 1):  # giant bow tie
        hull(m, [(0, 0.44, 3.24), (0, 0.66, 3.24), (s * 0.5, 0.5, 3.46), (s * 0.5, 0.74, 3.42), (s * 0.5, 0.52, 3.0), (s * 0.5, 0.76, 3.04)], teal, tex="spots", c2="#FFE27A", ts=1.7)
    m.box((0, 0.64, 3.23), (0.19, 0.2, 0.22), teal2, bevel=0, tex="cloth")

    m.piece("Head", joint=(0, 0, 3.55))
    with pose(m, (0, 0, 3.55), (14, 0, 0)):
        h = loft(m, [(3.5, 0.42, 0.44), (3.62, 0.62, 0.62), (4.0, 0.78, 0.74), (4.55, 0.8, 0.76), (5.0, 0.74, 0.7)], sk, sq=2.7, tex="skin", c2=sk2)
        loft(m, [(4.0, 0.62, 0.34, 0, -0.44), (4.2, 0.84, 0.6, 0, -0.24), (4.95, 0.84, 0.62, 0, -0.2)], hair, sq=2.8, sides=10, tex="fur", c2=hair2)
        for s in (-1, 1):
            orb(m, (s * 0.84, 0.16, 4.28), (0.14, 0.17, 0.23), sk, u=6, v=4, tex="skin", c2=sk2)
            peep(m, h, s * 0.31, 4.44, 0.22, 0.28, "#8A3CE8", size=0.76, lid="#F0A07A", open_=0.8 if s > 0 else 0.92, tilt=6)
            m.tube([h.at(s * 0.03, 4.02, 0.06), h.at(s * 0.28, 3.95, 0.14), h.at(s * 0.58, 4.0, 0.17), h.at(s * 0.72, 4.16, 0.24) + Vector((s * 0.08, 0, 0)), h.at(s * 0.7, 4.38, 0.26) + Vector((s * 0.07, 0, 0))], [0.075, 0.115, 0.095, 0.06, 0.0], hair, sides=5, curve=False, tex="fur", c2=hair2)
        brow(m, h, [(-0.12, 4.88), (-0.36, 4.92), (-0.6, 4.76)], [0.045, 0.075, 0.03], hair, push=0.07, tex="fur", c2=hair2)
        brow(m, h, [(0.12, 4.8), (0.36, 4.8), (0.6, 4.66)], [0.045, 0.075, 0.03], hair, push=0.07, tex="fur", c2=hair2)
        orb(m, h.at(0, 4.18, 0.09), (0.13, 0.2, 0.13), "#FFA98A", u=7, v=4, tex="skin", c2=sk2)
        smile(m, h, 0, 3.79, 0.66, 0.26, sag=0.2, teeth=0.5, tongue=False)
        patch(m, h, [(0.11, 3.86), (0.21, 3.87), (0.2, 3.75), (0.11, 3.74)], gold, push=0.085, dep=0.05, tex="metal", c2=gold2)
        hull(m, [h.at(-0.1, 3.62, 0.02), h.at(0.1, 3.62, 0.02), h.at(0, 3.56, 0.14), Vector((0, h.at(0, 3.62, 0).y + 0.2, 3.36)), h.at(0, 3.56, -0.1)], hair, tex="fur", c2=hair2)
        blush(m, h, 0.56, 4.1, 0.13, "#FF8A78", n=7)
        # the hat leans, and everything on it is for sale
        with pose(m, (0, 0, 4.9), (8, 7, 0), to=(0, -0.13, 4.95)):
            brim(m, (0, 0, 4.92), red, red2, n=16, wide=1.18, front=0.82, back=1.08, up=0.32, mid=False)
            t = loft(m, [(4.91, 0.78, 0.74), (5.55, 0.74, 0.7), (6.3, 0.92, 0.88)], red, sq=2.2, sides=12, tex="cloth", c2=red2)
            band(m, t, 5.09, 5.32, 0.05, gold, flat=True, tex="metal", c2=gold2)
            band(m, t, 5.5, 5.8, 0.03, cr, flat=True, tex="cloth", c2=cr2)
            band(m, t, 6.08, 6.28, 0.04, cr, tex="cloth", c2=cr2)
            button(m, (0, 0, 6.31), 0.5, gold, d=(0, 0, 1), sides=12, c2=gold2, h=0.22)
            m.plate((0, 0, 6.43), star(0, 0, 0.32), 0.1, "#FFF6DC", rot=(90, 0, 0), tex="plain")
            for a, z, tilt, c, mark in ((43, 5.85, 10, "#FFE27A", red), (-40, 5.95, -12, teal, cr), (105, 5.85, -8, cr, red)):
                p = t.ring(a, z, 0.03)
                with pose(m, (0, 0, 0), (-8, tilt, -a), to=p):
                    m.plate((0, 0.02, 0), [(-0.2, -0.62), (0.2, -0.62), (0.2, -0.18), (0.08, 0.02), (-0.08, 0.02), (-0.2, -0.18)], 0.07, c, tex="cloth", c2=shade(c, 0.75))
                    m.plate((0, 0.07, -0.38), oval(0, 0, 0.12, 0.12, 6), 0.05, mark, tex="plain")
                    m.box((0, 0.07, -0.07), (0.07, 0.04, 0.07), hair, bevel=0, tex="plain")

    def garter(sh, x, y, z):
        band(m, sh, z - 0.5, z - 0.38, 0.03, gold, tex="metal", c2=gold2)

    def cuffs(sh, x, y, w):
        band(m, sh, w - 0.03, w + 0.12, 0.05, red, tex="cloth", c2=red2)

    kw = dict(up=0.66, fore=0.58, hr=0.21, color="#FFFFFF", c2="#B8C4F4", skin=sk, skin2=sk2, upper=garter, lower=cuffs, puff=1.14)
    arm(m, 1, (0.82, 0, 3.22), 0.25, out=62, fwd=0, yaw=28, bend=0, lean=62, twist=0, spread=0.28, curl=-0.03, **kw)
    G, T, F = arm(m, -1, (-0.82, 0, 3.22), 0.25, out=12, fwd=14, bend=72, lean=-2, fist=True, **kw)
    # tray on a neck strap
    m.piece("Extra", joint=(0, 0.45, 3.2))
    c = Vector((-0.1, 1.06, 2.42))
    with pose(m, (0, 0, 0), (-4, 0, 0), to=c):
        m.box((0, 0, 0), (1.5, 0.96, 0.12), red2, bevel=0, tex="wood", c2="#5A0E3A")
        for x, y, sx, sy in ((0, 0.46, 1.6, 0.1), (0, -0.46, 1.6, 0.1), (0.76, 0, 0.1, 0.84), (-0.76, 0, 0.1, 0.84)):
            m.box((x, y, 0.07), (sx, sy, 0.26), gold, bevel=0, tex="metal", c2=gold2)
        # potion, gem, coins, gift
        m.lathe((-0.46, 0.05, 0.05), [(0.17, 0), (0.24, 0.16), (0.08, 0.36), (0.08, 0.46), (0, 0.461)], "#FF5FB8", sides=8, tex="goo", c2="#9A2AD8")
        m.cyl((-0.46, 0.05, 0.53), 0.09, 0.1, "#A8663A", sides=6, bevel=0, tex="wood")
        m.crystal((0.02, 0.18, 0.04), 0.19, 0.5, "#4FE3FF", c2="#1C6FE0", rot=(-8, 6, 0), sides=5)
        m.cyl((0.0, -0.2, 0.1), 0.19, 0.12, gold, sides=8, bevel=0, tex="metal", c2=gold2)
        m.cyl((0.05, -0.18, 0.2), 0.19, 0.1, "#FFDB5A", sides=8, bevel=0, tex="metal", c2=gold2)
        m.box((0.46, 0.02, 0.24), (0.38, 0.38, 0.36), teal, rot=(0, 0, 18), bevel=0, tex="cloth", c2=teal2)
        m.box((0.46, 0.02, 0.25), (0.1, 0.4, 0.38), "#FFE27A", rot=(0, 0, 18), bevel=0, tex="plain")
        for s in (-1, 1):
            m.box((0.46 + s * 0.09, 0.02 + s * 0.03, 0.48), (0.18, 0.1, 0.12), "#FFE27A", rot=(0, -s * 24, 18), bevel=0, tex="plain")
    for s in (-1, 1):
        strip(m, [c + Vector((s * 0.68, -0.42, 0.1)), Vector((s * 0.62, 0.66, 2.95)), Vector((s * 0.5, 0.34, 3.46)), Vector((s * 0.42, -0.1, 3.58))], [(0, 1, 0.6), (0, 1, 0.5), (0, 0.8, 1), (0, 0, 1)], 0.13, 0.07, "#8A4A2C", tex="skin", c2="#4A1E34")


@person()
def NpcTally(m):
    """Index: librarian with huge round glasses, pencils in her bun, a book that bites and a tiny slime in a jar."""
    gr, gr2 = "#1FB878", "#0C6478"
    sk, sk2 = "#D48E5E", "#A0445A"
    hair, hair2 = "#A0305E", "#4A1448"
    cr, cr2 = "#FFF4DC", "#F0B090"
    mu, mu2 = "#FFB92E", "#E0661E"
    gold, gold2 = "#FFD048", "#E0701E"
    bk, bk2 = "#8A46E8", "#46189A"

    for s in (-1, 1):
        leg(m, s, 0.34, 0.24, 1.3, 0.34, cr, cr2, tex="cloth", joint=1.5)
        shoe(m, s, s * 0.34, hair, hair2, "#FFD9A0", w=0.32, l=0.54, h=0.32, cy=0.14)

    m.piece("Body", joint=(0, 0, 1.55))
    k = loft(m, [(0.86, 0.92, 0.74), (1.3, 0.82, 0.64), (1.75, 0.66, 0.48), (1.9, 0.6, 0.42)], mu, sq=2.5, sides=16, tex="cloth", c2=mu2)
    band(m, k, 0.84, 0.96, 0.04, NAVY, tex="cloth", c2=NAVY2)
    band(m, k, 1.06, 1.14, 0.025, cr, tex="cloth", c2=cr2)
    b = loft(m, [(1.6, 0.76, 0.56), (1.78, 0.78, 0.58), (2.3, 0.8, 0.56), (2.8, 0.82, 0.54), (3.08, 0.5, 0.36)], gr, sq=2.7, sides=12, tex="cloth", c2=gr2)
    band(m, b, 1.58, 1.72, 0.05, gr2, tex="cloth", c2="#083A58")
    panel(m, b, [(3.04, -0.2, 0.2), (2.72, -0.3, 0.3), (2.3, -0.08, 0.08)], cr, k=0, push=0.03, tex="cloth", c2=cr2)
    for s in (-1, 1):
        strip(m, [b.at(s * u, z, 0.05) for u, z in ((0.32, 2.74), (0.1, 2.3), (0.06, 1.74))], (0, 1, 0), 0.12, 0.07, gr2, tex="cloth", c2="#083A58")
        # big round blouse collar
        hull(m, [(s * 0.02, 0.4, 3.12), (s * 0.02, 0.58, 2.98), (s * 0.16, 0.66, 2.78), (s * 0.42, 0.58, 2.82), (s * 0.5, 0.42, 3.0), (s * 0.4, 0.3, 3.14)], "#FFFFFF", tex="cloth", c2=cr2)
        patch(m, b, [(s * x, z) for x, z in ((0.3, 1.82), (0.62, 1.82), (0.62, 2.1), (0.3, 2.1))], shade(gr, 1.2), push=0.05, smooth=True, tex="cloth", c2=gr2)
    for z in (2.12, 1.86):
        button(m, b.at(0, z, 0.07), 0.075, gold, c2=gold2, sides=6)
    m.crystal(Vector((0, 0.6, 2.8)), 0.12, 0.2, "#FF5A8A", c2="#B01A7A", rot=(-90, 0, 0), sides=6)

    m.piece("Head", joint=(0, 0, 3.1))
    with pose(m, (0, 0, 3.1), (14, 0, 0)):
        h = loft(m, [(3.04, 0.46, 0.46), (3.17, 0.71, 0.69), (3.6, 0.86, 0.81), (4.35, 0.82, 0.77)], sk, sq=2.8, tex="skin", c2=sk2)
        loft(m, [(3.3, 0.8, 0.5, 0, -0.4), (3.6, 0.93, 0.66, 0, -0.28), (4.2, 0.98, 0.76, 0, -0.22), (4.55, 0.94, 0.84, 0, -0.06), (4.75, 0.7, 0.66, 0, -0.08)], hair, sq=2.6, tex="fur", c2=hair2, soft="h", ts=0.8)
        for s, w in ((-1, 0.62), (1, 0.62)):  # curtain fringe
            m.tube([(s * 0.04, 0.68, 4.7), (s * 0.45, 0.72, 4.62), (s * 0.9, 0.46, 4.3), (s * 0.95, 0.2, 3.55)], [0.18, 0.19, 0.19, 0.06], hair, tex="fur", c2=hair2, soft="h", ts=0.8)
        # bun with pencils
        m.ball((0, -0.42, 4.92), (0.52, 0.5, 0.46), hair, tex="shell", c2=hair2, soft="b", ts=1.3)
        m.torus((0, -0.38, 4.66), 0.4, 0.1, "#22C8B8", rot=(8, 0, 0), sides=10, ring=4, tex="cloth", c2="#0E6A9A")
        for a, z in ((38, 5.02), (-38, 4.94)):
            d = Vector((math.cos(math.radians(a)), 0.25, math.sin(math.radians(a)) * 0.8)).normalized()
            p = Vector((0, -0.42, z))
            m.tube([p - d * 0.78, p + d * 0.66], 0.075, "#FFC52E", sides=6, curve=False, smooth=False, tex="plain")
            m.tube([p + d * 0.66, p + d * 0.88], [0.075, 0.0], "#FFE8C0", sides=6, curve=False, tex="plain")
            m.tube([p - d * 0.94, p - d * 0.76], 0.085, "#FF6F8E", sides=6, curve=False, tex="plain")
        # glasses first: they are the face
        for s in (-1, 1):
            peep(m, h, s * 0.37, 3.84, 0.3, 0.315, "#18C8B4", look=(0, 1, 0.5), size=0.52, deep=0.3, sink=0.0)
            m.pieces["Head"]["parts"][-1]["c"] = [1.6, 1.6, 1.55]  # over-white, so the rim and fringe shadows bake to clean white
            ring(m, h.at(s * 0.37, 3.84, 0.16), 0.36, 0.065, gold, d=(s * 0.12, 1, 0), sides=10, c2=gold2)
            m.tube([h.at(s * 0.7, 3.9, 0.14), Vector((s * 0.9, 0.3, 3.9))], 0.045, gold, sides=4, curve=False, tex="metal", c2=gold2)
            brow(m, h, [(s * 0.16, 4.35), (s * 0.4, 4.36), (s * 0.64, 4.2)], [0.045, 0.065, 0.03], hair2, push=0.05, tex="plain")
            orb(m, (s * 0.88, 0.14, 3.42), 0.095, "#FF5A8A", u=5, v=3, tex="plain")
        m.box(h.at(0, 3.9, 0.17), (0.13, 0.07, 0.08), gold, bevel=0, tex="metal", c2=gold2)
        orb(m, h.at(0, 3.62, 0.05), (0.12, 0.13, 0.1), "#E08A66", u=7, v=4, tex="skin", c2=sk2)
        smile(m, h, 0, 3.33, 0.56, 0.25, sag=0.2, teeth=0.42, tongue=True)
        blush(m, h, 0.6, 3.45, 0.13, "#EA6A62", n=7)

    def cuffs(sh, x, y, w):
        band(m, sh, w - 0.03, w + 0.12, 0.05, cr, tex="cloth", c2=cr2)

    kw = dict(up=0.58, fore=0.52, hr=0.2, color=gr, c2=gr2, skin=sk, skin2=sk2, lower=cuffs, fist=True)
    J, T, F = arm(m, 1, (0.8, 0, 2.76), 0.24, out=22, fwd=12, bend=96, lean=4, **kw)
    G, T, F = arm(m, -1, (-0.8, 0, 2.76), 0.24, out=14, fwd=20, bend=66, lean=-10, **kw)

    # jar with a tiny slime
    m.piece("Tail", joint=J)
    with pose(m, (0, 0, 0), (4, 6, 0), to=J + Vector((0, 0.06, 0.16))):
        m.lathe((0, 0, -0.3), [(0.24, 0), (0.3, 0.07), (0.3, 0.44), (0, 0.45)], "#A8F02E", sides=10, tex="goo", c2="#22B45A")
        m.lathe((0, 0, -0.3), [(0.3, 0.44), (0.3, 0.6), (0.23, 0.68), (0, 0.69)], "#CDF2FF", sides=10, tex="crystal", c2="#7CC4F0", smooth=True)
        m.cyl((0, 0, 0.44), 0.27, 0.16, gold, sides=10, bevel=0, tex="metal", c2=gold2)
        for s in (-1, 1):
            dot_eye(m, (s * 0.12, 0.25, 0.04), 0.1, look=(0, 1, 0.5), iris="#7A2BD6")
        m.tube([(-0.08, 0.31, -0.1), (0, 0.325, -0.14), (0.08, 0.31, -0.1)], 0.025, MAW, sides=4, curve=False, tex="glow")

    # the book that bites
    m.piece("Extra", joint=G)
    with pose(m, (0, 0, 0), (24, 0, 12), to=G + Vector((-0.02, 0.24, 0.34))):
        for y, t in ((0.17, -7), (-0.17, 7)):
            with pose(m, (0.52, y, 0), (0, 0, t)):
                m.box((0, y, 0), (1.12, 0.12, 1.36), bk, bevel=0, tex="scales", c2=bk2, ts=1.2)
        m.box((0.04, 0, 0), (0.92, 0.32, 1.2), "#FFF0C8", bevel=0, taper=1, tex="wood", c2="#E0A060", ts=2)
        m.cyl((0.56, 0, 0), 0.24, 1.36, bk2, sides=8, bevel=0, tex="skin")
        for z in (0.42, -0.42):
            m.cyl((0.56, 0, z), 0.265, 0.12, gold, sides=8, bevel=0, tex="metal", c2=gold2)
        m.eye((0.02, 0.27, 0.16), 0.27, look=(0, 1, 0.45), iris="#FFB01E", slit=True, lid=bk2, lid_open=0.75)
        for x, z in ((-0.42, 0.55), (-0.42, -0.55)):
            m.box((x, 0.34, z), (0.24, 0.09, 0.24), gold, rot=(0, 0, -7), bevel=0, tex="metal", c2=gold2)
        for k in range(3):  # teeth along the open edge
            z = 0.4 - 0.36 * k
            m.cone((-0.55, 0.16, z), 0.08, 0.26, TEETH, rot=(90, 0, -7), sides=4, tex="plain")
            m.cone((-0.55, -0.14, z - 0.15), 0.08, 0.24, TEETH, rot=(-90, 0, 7), sides=4, tex="plain")
        strip(m, [(-0.1, 0.0, -0.4), (-0.6, 0.02, -0.42), (-0.82, 0.06, -0.56), (-0.88, 0.1, -0.82)], [(0, 0.2, 1), (-0.2, 0.2, 1), (-1, 0.2, 0.6), (-1, 0, 0)], 0.24, 0.08, TONGUE, smooth=True, tex="skin")


S.run()
