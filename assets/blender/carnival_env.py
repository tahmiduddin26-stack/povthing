"""World kit for Wild Carnival: a fairground on a summer night. Tent canopies with sagging edges, circus tubs with harlequin
diamonds, jester collars, bunting and light bulbs on every rim. Ground is a calm burgundy carpet with rings of stars.
land_carnival.py takes its helpers from here."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landkit import *  # noqa: F403  (outlines, lofts, decals; also keeps open sheets from hiding other faces)

shade = kit.shade
S = kit.Set("carnival_env")

CREAM, RED, GOLD, BLUE = "#FFF0D0", "#E8402F", "#FFC23A", "#3F55E0"
WINE, PLUM, PINK, ORANGE, BULB = "#A83A5C", "#5E2350", "#FF7FB4", "#FF8A2C", "#FFF37E"
SECOND = {CREAM: "#F6CB92", RED: "#B71C40", GOLD: "#E8822A", BLUE: "#2A2FA8", WINE: "#74234A", PLUM: "#3A1640", PINK: "#D8409A", ORANGE: "#DC4A24", BULB: "#FFC23A"}


def look(c, tex="skin", **kw):
    """Paint settings of a colour."""
    return {"tex": tex, "c2": SECOND.get(c, shade(c, 0.66)), "ts": 1.2, **kw}


gold_ = look(GOLD, "metal", ts=1.5)


# ---------------------------------------------------------------------- striped surfaces
def sheet(m, faces, color, **kw):
    """Open surface from faces wound the right way round (the kit guesses the side of open sheets, so it is set again here)."""
    bm = bmesh.new()
    seen = {}
    for f in faces:
        vs = []
        for p in f:
            k = tuple(round(c, 4) for c in p)
            if k not in seen:
                seen[k] = bm.verts.new(p)
            if seen[k] not in vs:
                vs.append(seen[k])
        if len(vs) > 2:
            bm.faces.new(vs)
    bm.normal_update()
    want = [f.normal.copy() for f in bm.faces]
    m._add(bm, (0, 0, 0), (0, 0, 0), color, **{"smooth": False, **look(color), **kw})
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    for p, n in zip(me.polygons, want):
        if p.normal.dot(n) < 0:
            p.flip()
    me.update()
    return m


def ring3(poly, z):
    return [(x, y, z) for x, y in poly]


def shell(m, rings, pick, lid=None, base=None, **kw):
    """Skin over rings of 3D points (counter-clockwise, going up outside). pick(i, k) = colour of panel i on level k."""
    by = {}
    n = len(rings[0])
    for k, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(n):
            c = pick(i, k)
            if c:
                by.setdefault(c, []).append((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    if lid:
        by.setdefault(lid, []).append(rings[-1])
    if base:
        by.setdefault(base, []).append(rings[0][::-1])
    for c, f in by.items():
        sheet(m, f, c, **{**(gold_ if c == GOLD else {}), **kw})
    return m


def gores(m, levels, cols, n, x=0.0, y=0.0, turn=0.0, lid=None, base=None, **kw):
    """Round body with upright stripes: levels = [(radius, z), ...]."""
    return shell(m, [ring3(ngon(n, r, x, y, turn), z) for r, z in levels], lambda i, k: cols[i % len(cols)], lid, base, **kw)


def harlequin(m, levels, n, mid, low, high, x=0.0, y=0.0, turn=0.0):
    """Tub with a row of diamonds: three (radius, z), diamonds of colour mid[i], half diamonds low[i] and high[i] between them."""
    a, b, c = [ring3(ngon(n, r, x, y, turn + (180 / n if k == 1 else 0)), z) for k, (r, z) in enumerate(levels)]
    by = {}
    for i in range(n):
        j = (i + 1) % n
        by.setdefault(low[i % len(low)], []).append((a[i], a[j], b[i]))
        by.setdefault(mid[j % len(mid)], []).append((a[j], b[j], c[j], b[i]))
        by.setdefault(high[i % len(high)], []).append((b[i], c[j], c[i]))
    for col, f in by.items():
        sheet(m, f, col)


def lip(m, r, z0, z1, color=GOLD, n=12, x=0.0, y=0.0, turn=0.0, ch=0.18, **kw):
    """Band round a tub."""
    return loft(m, [(ngon(n, r, x, y, turn), z0), (ngon(n, r, x, y, turn), z1 - ch), (ngon(n, r - ch, x, y, turn), z1)], color, **{**(gold_ if color == GOLD else look(color)), **kw})


def slab(m, poly, z0, z1, color, ch=0.07, **kw):
    """Deck plate without a sole."""
    poly = ccw(poly)
    a, b = ring3(poly, z0), ring3(inset(poly, ch), z1)
    n = len(a)
    return sheet(m, [b] + [(a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]) for i in range(n)], color, **{**(gold_ if color == GOLD else {}), **kw})


def canopy(r, n=8, sag=0.08, x=0.0, y=0.0, turn=0.0):
    """Tent roof from above: n corners, the cloth sags inwards between them (2n points, corners first)."""
    return [polar(r if i % 2 == 0 else r * math.cos(math.pi / n) * (1 - sag), turn + 180 * i / n, x, y) for i in range(2 * n)]


# ---------------------------------------------------------------------- small things
def aimed(d):
    return tuple(math.degrees(q) for q in Vector(d).normalized().to_track_quat("Z", "Y").to_euler())


def bulb(m, p, r=0.36, out=(0, 0, 1), sides=4, color=BULB):
    d = Vector(out).normalized()
    return m.lathe(Vector(p) - d * r * 0.3, [(r * 0.8, 0), (r, r * 0.8), (0, r * 1.75)], color, aimed(d), sides, tex="glow", c2=GOLD)


def bead(m, p, r, color, sides=6, **kw):
    return m.lathe(p, [(0, -r), (0.87 * r, -0.5 * r), (0.87 * r, 0.5 * r), (0, r)], color, sides=sides, **{**(gold_ if color == GOLD else look(color)), **kw})


def prism(m, pts, off, color, **kw):
    """Flat cut-out anywhere in space, pushed out by the vector off."""
    bm = bmesh.new()
    off = Vector(off)
    a, b = [bm.verts.new(p) for p in pts], [bm.verts.new(Vector(p) + off) for p in pts]
    bm.faces.new(a[::-1])
    bm.faces.new(b)
    for i in range(len(a)):
        j = (i + 1) % len(a)
        bm.faces.new((a[i], a[j], b[j], b[i]))
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, **{"smooth": False, **look(color), **kw})


def valance(m, poly, z, h, cols, flare=0.12, th=0.16, wide=0.94, skip=(), top=True):
    """Row of tent flaps hanging from an outline, one per edge."""
    poly = ccw(poly)
    for i, p in enumerate(poly):
        if i in skip:
            continue
        p, q = Vector((*p, 0)), Vector((*poly[(i + 1) % len(poly)], 0))
        t = (q - p).normalized()
        out = Vector((t.y, -t.x, 0))
        mid, w = (p + q) / 2, (q - p).length / 2 * wide
        up = lambda v, k: v + Vector((0, 0, k))
        a, b = up(mid - t * w, z), up(mid + t * w, z)
        c, d, e = up(b + out * flare * 0.6, -h * 0.5), up(mid + out * flare, z - h), up(a + out * flare * 0.6, -h * 0.5)
        a1, b1 = a - out * th, b - out * th
        sheet(m, [(a, e, d, c, b), (b1, c, d, e, a1), (a, a1, e), (b, c, b1)] + ([(a, b, b1, a1)] if top else []), cols[i % len(cols)], tex="cloth")


def pole(m, x, y, z0, z1, r, n, cols=(RED, CREAM), sides=6, taper=1.0, lid=None):
    """Upright pole with painted rings."""
    rings = [ring3(ngon(sides, r * (1 + (taper - 1) * k / n), x, y, 180 / sides), z0 + (z1 - z0) * k / n) for k in range(n + 1)]
    return shell(m, rings, lambda i, k: cols[k % len(cols)], lid)


def pennant(m, p, q, tip, side, color):
    """Triangle flag: thick at the rope, sharp at the tip."""
    p, q, tip, side = Vector(p), Vector(q), Vector(tip), Vector(side) / 2
    bm = bmesh.new()
    a, b, c, d, e = [bm.verts.new(v) for v in (p - side, q - side, q + side, p + side, tip)]
    for f in ((a, b, c, d), (a, b, e), (b, c, e), (c, d, e), (d, a, e)):
        bm.faces.new(f)
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **look(color, "cloth"))


def bunting(m, a, b, sag, n, w, h, cols, seg=4, first=0, th=0.14, rope=0.11):
    """Sagging rope with pennants."""
    a, b = Vector(a), Vector(b)

    def at(t):
        return a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t)))

    m.tube([at(i / seg) for i in range(seg + 1)], [rope] * (seg + 1), GOLD, sides=3, curve=False, tex="plain")
    flat = Vector((b.x - a.x, b.y - a.y, 0))
    side = Vector((-flat.y, flat.x, 0)).normalized() * th
    for i in range(n):
        c, t = (i + 0.5) / n, w / 2 / flat.length
        p, q = at(c - t), at(c + t)
        pennant(m, p, q, (p + q) / 2 - Vector((0, 0, h)), side, cols[(i + first) % len(cols)])


def point(m, p, q, w, th, color, at=0.4, up=(0, 0, 1)):
    """Soft pointed cloth tip from p to q."""
    p, q = Vector(p), Vector(q)
    d = (q - p).normalized()
    side = d.cross(Vector(up)).normalized()
    n = side.cross(d).normalized()
    c = p.lerp(q, at)
    bm = bmesh.new()
    v = [bm.verts.new(o) for o in (p, c + side * w / 2, q, c - side * w / 2, c + n * th / 2, c - n * th / 2)]
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        bm.faces.new((v[a], v[b], v[4]))
        bm.faces.new((v[b], v[a], v[5]))
    return m._add(bm, (0, 0, 0), (0, 0, 0), color, smooth=False, **look(color, "cloth"))


def star(m, x, y, z, r, color, k=0.5, turn=90, **kw):
    return decal(m, starpoly(r, x, y, k=k, turn=turn), z, color, **{**look(color), **kw})


def balloon(m, p, r, color, sides=7):
    x, y, z = p
    m.lathe(p, [(0, -1.25 * r), (0.62 * r, -0.72 * r), (r, 0.12 * r), (0.74 * r, 0.76 * r), (0, 1.05 * r)], color, sides=sides, tex="goo", c2=SECOND.get(color, kit.shade(color, 0.66)), ts=0.8)
    m.lathe((x, y, z - 1.36 * r), [(0.26 * r, 0), (0, 0.3 * r)], color, sides=4, smooth=False)


# ---------------------------------------------------------------------- ground and walls
@S.model(tris=300, res=1024)
def CarnivalTile(m):
    m.piece("Body")
    G, LINE, LINE2, SPARK = "#8C2F4A", "#A2425E", "#9A3A56", "#C4705E"
    loft(m, [(rect(32, 32), 0), (rect(32, 32), 2)], G, tex="cloth", c2="#7A2444", ts=4)
    soft = dict(tex="skin", ts=3)
    ringpaint(m, 0, 0, 2, 9.6, 10.5, LINE, n=24, lift=0.03, c2="#94344E", **soft)
    ringpaint(m, 0, 0, 2, 4.3, 4.8, LINE2, n=16, lift=0.03, c2="#8C3050", **soft)
    star(m, 0, 0, 2.03, 3.3, LINE, c2="#94344E", **soft)
    for i in range(8):
        x, y = polar(7.2, 45 * i + 22.5)
        star(m, x, y, 2.03, 1.15, SPARK if i % 2 else LINE, turn=45 * i + 22.5, tex="skin", ts=3, c2="#A8505A")
    for i in range(4):  # quarter rings: four tiles make a whole one, in any turn
        c, a = polar(16 * math.sqrt(2), 45 + 90 * i), 180 + 90 * i
        for r0, r1, col in ((8.2, 9.0, LINE), (3.2, 4.4, LINE2)):
            arc = [math.radians(a + 90 * k / 6) for k in range(7)]
            sheet(m, [((c[0] + r0 * math.cos(p), c[1] + r0 * math.sin(p), 2.03), (c[0] + r1 * math.cos(p), c[1] + r1 * math.sin(p), 2.03), (c[0] + r1 * math.cos(q), c[1] + r1 * math.sin(q), 2.03), (c[0] + r0 * math.cos(q), c[1] + r0 * math.sin(q), 2.03)) for p, q in zip(arc, arc[1:])], col, c2="#8C3050", **soft)
        star(m, *polar(16 * math.sqrt(2) - 6.3, 45 + 90 * i), 2.03, 1.15, SPARK, turn=45 + 90 * i, tex="skin", ts=3, c2="#A8505A")


@S.model(tris=500)
def CarnivalWall(m):
    """Pleated tent cloth on a stage step, striped posts, bunting in between."""
    m.piece("Body")
    chunk(m, rect(16, 5.0), 0, 1.0, BLUE, ch=0.25, drop=0.25, **look(BLUE))
    chunk(m, rect(16, 3.6), 0.95, 1.6, GOLD, ch=0.2, drop=0.2, **gold_)
    N = 16
    xs = [-8 + 16 * i / N for i in range(N + 1)]
    hi = [5.5 + 0.9 * math.cos(2 * math.pi * (x - 4) / 8) for x in xs]  # cloth hangs from the posts
    for col, odd in ((RED, 0), (CREAM, 1)):
        f = []
        for i in range(N):
            if i % 2 != odd:
                continue
            a, b = xs[i], xs[i + 1]
            p, q = (0.95, 0.5) if odd else (0.5, 0.95)
            f += [((b, q, 1.5), (a, p, 1.5), (a, p * 0.7, hi[i]), (b, q * 0.7, hi[i + 1]))]
            f += [((a, -p, 1.5), (b, -q, 1.5), (b, -q * 0.7, hi[i + 1]), (a, -p * 0.7, hi[i]))]
            f += [((a, p * 0.7, hi[i]), (a, -p * 0.7, hi[i]), (b, -q * 0.7, hi[i + 1]), (b, q * 0.7, hi[i + 1]))]
        sheet(m, f, col, tex="cloth")
    for s in (-1, 1):
        w = [(s * 8, 0.5, 1.5), (s * 8, -0.5, 1.5), (s * 8, -0.35, hi[0]), (s * 8, 0.35, hi[0])]
        sheet(m, [w[::-1] if s > 0 else w], RED, tex="cloth")
        pole(m, 4 * s, 0, 1.5, 8.2, 0.95, 5, (BLUE, CREAM), sides=5, taper=0.8)
        m.lathe((4 * s, 0, 0), [(0.75, 7.9), (1.2, 8.35), (0.5, 8.65), (0.8, 9.0), (0, 9.7)], GOLD, sides=5, smooth=False, **gold_)
        for x in (1.6, 6.4):
            for y in (-1, 1):
                bulb(m, (s * x, y * 2.15, 0.95), 0.42)
    cols = (GOLD, PINK, CREAM, ORANGE)
    bunting(m, (-3.6, 0, 8.3), (3.6, 0, 8.3), 1.0, 4, 1.45, 1.5, cols, seg=4)
    for s in (-1, 1):  # half a rope at both ends, the neighbour brings the other half
        P = [Vector((s * (4.4 + 3.6 * t), 0, 8.3 - 1.0 * (1 - (1 - t) ** 2))) for t in (0, 0.5, 1)]
        m.tube(P, [0.11] * 3, GOLD, sides=3, curve=False, tex="plain")
        for t, c in ((0.27, 0), (0.77, 1)):
            x, z = s * (4.4 + 3.6 * t), 8.3 - 1.0 * (1 - (1 - t) ** 2)
            pennant(m, (x - 0.72, 0, z + 0.05), (x + 0.72, 0, z + 0.05), (x, 0, z - 1.5), (0, 0.14, 0), cols[c + (2 if s < 0 else 0)])


# ---------------------------------------------------------------------- pillars
def deck_ring(m, poly, z, h, ch, w, color=GOLD, **kw):
    """Outer rim of a deck: wall, slope, flat edge."""
    a, b = inset(poly, ch), inset(poly, ch + w)
    n = len(poly)
    return shell(m, [ring3(poly, z - h), ring3(poly, z - ch), ring3(a, z), ring3(b, z)], lambda i, k: color, **kw)


@S.model(tris=500)
def CarnivalCap(m):
    """Carousel roof: striped canopy with sagging edges, flaps all round, a bulb on every corner."""
    m.piece("Body")
    gores(m, [(4.5, 0), (4.9, 2.2)], (BLUE,), 12)
    P = canopy(5.9)
    sheet(m, [ring3(P, 2.05)[::-1]], PLUM)
    deck_ring(m, P, 3.0, 0.95, 0.24, 0.28)
    valance(m, inset(P, 0.12), 2.15, 1.35, (RED, CREAM), flare=0.3, top=False)
    q = inset(P, 0.5)
    c = ngon(8, 2.35)
    for i in range(8):
        j = 2 * i
        cell = [c[i], q[j], q[j + 1], q[(j + 2) % 16], c[(i + 1) % 8]]
        slab(m, cell, 2.99, 3.05, (RED, CREAM)[i % 2], tex="cloth", ts=0.8)
    slab(m, c, 2.99, 3.05, BLUE)
    star(m, 0, 0, 3.08, 1.75, GOLD, tex="metal")
    for i in range(8):
        x, y = polar(5.72, 45 * i)
        bulb(m, (x, y, 2.35), 0.42, (x, y, 3.5))


@S.model(tris=250)
def CarnivalColumn(m):
    """Two circus tubs on top of each other, stripes below and harlequin diamonds above."""
    m.piece("Body")
    gores(m, [(4.05, 0.4), (3.45, 3.6)], (RED, CREAM), 12)
    harlequin(m, [(4.1, 4.3), (3.75, 5.9), (3.5, 7.5)], 12, (CREAM,), (BLUE,), (BLUE,))
    G = uncool(GOLD, 0.5)
    loft(m, [(ngon(12, 4.5), 0), (ngon(12, 4.5), 0.5), (ngon(12, 4.0), 0.7)], G, **gold_)
    gores(m, [(3.4, 3.3), (4.5, 3.75), (4.5, 4.2), (4.05, 4.4)], (GOLD,), 12)
    gores(m, [(3.4, 7.1), (4.5, 7.5), (4.5, 8)], (GOLD,), 12, lid=GOLD)


@S.model(tris=800)
def CarnivalTower(m):
    """The big circus tub: harlequin flank, ring of globe lamps, a red star in the middle."""
    m.piece("Body")
    loft(m, [(ngon(12, 4.5, turn=0), 0), (ngon(12, 4.9), 0.35), (ngon(12, 4.9), 0.8), (ngon(12, 4.6), 1.0)], GOLD, **gold_)
    harlequin(m, [(4.7, 0.8), (5.5, 2.9), (6.15, 5.0)], 16, (CREAM, CREAM), (RED,), (BLUE,))
    P = ngon(16, 6.95, turn=11.25)
    loft(m, [(ngon(16, 6.0, turn=11.25), 4.3), (inset(P, 0.25), 4.9)], PLUM, **look(PLUM))
    deck_ring(m, P, 6.0, 1.1, 0.25, 0.75)
    valance(m, inset(P, 0.1), 5.1, 1.5, (RED, CREAM), flare=0.25, top=False)
    chunk(m, ngon(16, 5.9, turn=11.25), 5.7, 6.0, RED, ch=0.08, **look(RED, "cloth", ts=0.8))
    decal(m, ngon(16, 5.1, turn=11.25), 6.02, CREAM, **look(CREAM, "cloth", ts=0.8))
    ringpaint(m, 0, 0, 6.0, 4.3, 4.6, GOLD, n=16, lift=0.04, turn=11.25, **look(GOLD))
    star(m, 0, 0, 6.04, 3.7, BLUE)
    star(m, 0, 0, 6.06, 2.7, RED)
    for i in range(8):
        x, y = polar(6.45, 45 * i + 22.5)
        gores(m, [(0.55, 5.9), (0.3, 7.3)], (RED if i % 2 else BLUE,), 4, x=x, y=y)
        m.lathe((x, y, 7.9), [(0, -0.8), (0.82, -0.15), (0.64, 0.5), (0, 0.8)], BULB, sides=6, tex="glow", c2=GOLD)


# ---------------------------------------------------------------------- moving platforms
@S.model(tris=500)
def CarnivalBouncer(m):
    """Jester collar with golden bells round a fat striped cushion."""
    m.piece("Body")
    lip(m, 3.1, 0, 0.75, PLUM, n=8)
    for i in range(8):
        a = 45 * i + 22.5
        point(m, (*polar(1.5, a), 0.85), (*polar(3.75, a), 0.62), 2.5, 0.75, (BLUE, GOLD)[i % 2], at=0.42)
        bead(m, (*polar(3.7, a), 0.5), 0.48, (GOLD, RED)[i % 2], sides=5)
    m.piece("Extra", joint=(0, 0, 0.8))
    m.lathe((0, 0, 0), [(1.5, 0.7), (2.0, 0.95), (1.45, 1.2)], GOLD, sides=8, smooth=False, **gold_)
    rows = []
    for r, z, w in ((1.5, 1.05, 0.0), (2.75, 1.45, 0.16), (3.05, 2.05, 0.18), (2.6, 2.65, 0.14), (1.5, 2.93, 0.03)):
        rows.append(ring3([polar(r * (1 + (w if i % 2 else -w) * 0.5), 22.5 * i) for i in range(16)], z))
    shell(m, rows, lambda i, k: (RED, CREAM)[(i // 2) % 2], lid=BLUE, tex="cloth", ts=0.7, smooth=True)
    lip(m, 1.55, 2.75, 2.97, GOLD, n=8, ch=0.1)
    chunk(m, ngon(8, 1.3), 2.8, 3.0, BLUE, ch=0.06, **look(BLUE))
    star(m, 0, 0, 3.03, 1.05, BULB, tex="glow")


def track(w, d, n=5):
    """Oval with straight long sides."""
    r, x = d / 2, (w - d) / 2
    return [polar(r, -90 + 180 * i / n, x, 0) for i in range(n + 1)] + [polar(r, 90 + 180 * i / n, -x, 0) for i in range(n + 1)]


@S.model(tris=400)
def CarnivalMover(m):
    """Bumper car deck: fat rubber ring, lamps at both ends, arrows."""
    m.piece("Body")
    P = track(12, 8)
    loft(m, [(inset(P, 1.6), 0), (inset(P, 1.0), 0.5), (inset(P, 1.0), 1.7)], GOLD, **gold_)
    a = [(inset(P, 0.35), 0.45), (P, 0.85), (P, 1.45), (inset(P, 0.4), 1.92), (inset(P, 0.95), 2.0), (inset(P, 0.95), 1.6)]
    n = len(P)
    shell(m, [ring3(q, z) for q, z in a] , lambda i, k: BLUE, smooth=False)
    chunk(m, inset(P, 1.0), 1.7, 2.0, CREAM, ch=0.08, **look(CREAM, "cloth", ts=0.8))
    for s in (-1, 1):
        for x in (2.35, 3.75):
            decal(m, [(s * (x + 0.75), 0), (s * (x - 0.5), 1.95), (s * (x - 1.3), 1.95), (s * (x - 0.1), 0), (s * (x - 1.3), -1.95), (s * (x - 0.5), -1.95)], 2.03, RED, **look(RED))
        for t in (-40, 0, 40):
            x, y = polar(3.95, t)
            bulb(m, (s * (2 + x), y, 1.2), 0.5, (s * x, y, 1.2), sides=5)
        for x in (-1.6, 1.6):
            m.box((x, s * 3.95, 1.15), (1.5, 0.35, 0.62), RED if x * s > 0 else CREAM, bevel=0.0, **look(RED))
    chunk(m, ngon(8, 1.5, turn=22.5), 1.8, 2.02, BLUE, ch=0.05, **look(BLUE))
    star(m, 0, 0, 2.05, 1.15, GOLD, tex="metal")


@S.model(tris=350)
def CarnivalCrumble(m):
    """Shooting gallery target, shot to pieces."""
    m.piece("Body")
    rnd = random.Random(12)
    n = 8
    R = (1.25, 2.65, 4.0)
    A = [[45 * i + rnd.uniform(-6, 6) + 9 * k for i in range(n)] for k in range(3)]
    loft(m, [(ngon(8, 2.2), 0), (ngon(8, 2.95), 1.3)], PLUM, tex="lava", c2=ORANGE, ts=0.8)
    for i in range(n):
        j = i + 1
        g = lambda k, i: A[k][i % n] + 360 * (i // n)
        far = rnd.choice((3.95, 4.1, 4.2, 3.6))
        o = [polar(R[1], g(1, i)), polar(far, g(2, i)), polar(far * rnd.uniform(0.95, 1.0), (g(2, i) + g(2, j)) / 2), polar(far, g(2, j)), polar(R[1], g(1, j))]
        t = 2.0
        c = inset(ccw(o), 0.13)
        loft(m, [(inset(c, 0.12), 0.9 + rnd.uniform(-0.35, 0.2)), (c, t - 0.22), (inset(c, 0.1), t)], RED, tex="stone", c2="#8E1636", ts=0.9)
        o = [polar(R[0], g(0, i)), polar(R[1], g(1, i)), polar(R[1], g(1, j)), polar(R[0], g(0, j))]
        if i != 5:
            chunk(m, inset(ccw(o), 0.12), 1.0, t - 0.03 * (i % 2), CREAM, ch=0.1, tex="stone", c2="#C98A62", ts=0.9)
    for i in range(3):
        w = [(0.12 * math.cos(rad(120 * i + 60)), 0.12 * math.sin(rad(120 * i + 60)))] + [polar(1.15, 120 * i + 10 + 50 * k) for k in range(3)]
        chunk(m, w, 1.0, 1.98, BLUE, ch=0.08, **look(BLUE, "stone", ts=0.9))


@S.model(tris=800)
def CarnivalCannon(m):
    """Human cannonball: striped barrel, star collar, spoked show wheels."""
    m.piece("Body")
    gores(m, [(3.55, 0.3), (3.1, 1.15)], (CREAM, RED), 10)
    loft(m, [(ngon(10, 3.8), 0), (ngon(10, 3.8), 0.3), (ngon(10, 3.5), 0.45)], GOLD, **gold_)
    lip(m, 3.4, 1.05, 1.5, GOLD, n=10)
    for s in (-1, 1):
        m.plate((s * 2.55, 0, 0), [(-2.3, 1.3), (2.0, 1.3), (1.3, 3.0), (0.9, 4.4), (-0.9, 4.4), (-1.5, 3.0)], 0.6, BLUE, rot=(0, 0, 90), **look(BLUE))
        with moved(m, (s * 3.2, 0, 2.75), (0, 90 * s, 0)):  # wheel
            hoop(m, [(ngon(10, 2.35), -0.3), (ngon(10, 2.75), -0.3), (ngon(10, 2.75), 0.3), (ngon(10, 2.35), 0.3)], GOLD, **gold_)
            for i in range(3):
                m.box((0, 0, 0), (4.9, 0.55, 0.32), CREAM, rot=(0, 0, 60 * i + 18), bevel=0, **look(CREAM))
            gores(m, [(0.95, -0.2), (0.8, 0.5)], (RED,), 8, lid=RED)
            star(m, 0, 0, 0.53, 0.62, BULB, tex="glow")
    m.piece("Head", joint=(0, 0, 3.8))
    with moved(m, (0, 0, 3.8), (-46, 0, 0)):
        rows = [ring3(ngon(10, r), z) for r, z in ((1.5, -2.5), (2.15, -1.5), (2.3, 0.6), (2.15, 3.0), (2.55, 3.4), (2.6, 3.9), (2.05, 4.0), (1.9, 3.2), (1.9, 0.7))]
        shell(m, rows, lambda i, k: GOLD if k in (3, 4, 5) else PLUM if k > 5 else (RED, CREAM)[i % 2], base=GOLD)
        m.lathe((0, 0, 0), [(0, -3.2), (0.7, -2.8), (0.5, -2.5)], GOLD, sides=8, smooth=False, **gold_)
        sheet(m, [ring3(ngon(10, 1.92), 0.72)], BULB, tex="glow")
        star(m, 0, 0, 0.8, 1.3, ORANGE, tex="glow", turn=-90)
        for i in range(6):
            x, y = polar(2.5, 60 * i + 30)
            bulb(m, (x, y, 3.6), 0.36, (x, y, 0.4))
        gores(m, [(2.2, 0.2), (2.5, 0.35), (2.45, 1.45), (2.15, 1.6)], (BLUE,), 10)
        for i in range(5):  # gold studs of the collar
            x, y = polar(2.36, 72 * i + 18)
            m.lathe((x, y, 0.9), [(0.45, 0), (0, 0.34)], GOLD, aimed((x, y, 0)), 4, smooth=False, **gold_)


# ---------------------------------------------------------------------- props
@S.model(tris=500)
def CarnivalPropBalloons(m):
    """The tall one: a bunch of balloons tied to a star weight."""
    m.piece("Body")
    harlequin(m, [(1.9, 0.2), (1.65, 0.85), (1.4, 1.5)], 8, (CREAM,), (RED,), (RED,))
    lip(m, 2.1, 0, 0.35, GOLD, n=8, ch=0.1)
    lip(m, 1.7, 1.4, 1.8, GOLD, n=8, ch=0.12)
    for (x, y, z, r), c in zip(((0, 0, 10.6, 1.65), (2.1, 0.5, 8.9, 1.5), (-2.0, 0.9, 9.1, 1.5), (0.4, 2.0, 7.9, 1.5), (-0.6, -1.9, 8.5, 1.5), (-2.3, 0.2, 6.3, 1.25), (2.3, -0.6, 6.2, 1.25)), (RED, GOLD, BLUE, PINK, CREAM, ORANGE, "#9A5AF0")):
        balloon(m, (x, y, z), r, c)
        m.tube([(0, 0, 1.6), (x, y, z - 1.3 * r)], [0.12] * 2, CREAM, sides=3, curve=False)


@S.model(tris=500)
def CarnivalPropPopcorn(m):
    """Overflowing popcorn box."""
    m.piece("Body")

    def side(w, k=5):
        h = w / 2
        e = [(-h + w * i / k, -h) for i in range(k)]
        return [q for t in range(4) for q in turned(e, 90 * t)]

    shell(m, [ring3(side(3.6), 0), ring3(side(4.7), 4.6)], lambda i, k: (RED, CREAM)[(i % 5) % 2], lid=CREAM)
    rim(m, rect(5.0, 5.0), rect(4.3, 4.3), 4.2, 4.85, GOLD, ch=0.15, **gold_)
    for s in (0, 180):
        with moved(m, (0, 0, 2.4), (0, 0, s)):
            with moved(m, (0, 2.14, 0), (90 - 6.8, 0, 180)):
                m.cyl((0, 0, 0), 1.35, 0.3, BLUE, sides=10, bevel=0.0, smooth=False, **look(BLUE))
                star(m, 0, 0, 0.2, 1.0, GOLD, tex="metal")
    r = random.Random(3)
    corn = dict(tex="skin", c2="#FFC45A", ts=1.6, soft="corn")
    spots = [(0, 0, 5.9, 1.45)] + [(*polar(1.55, 60 * i + 10), 5.25 + 0.25 * (i % 2), 0.95) for i in range(6)] + [(*polar(0.8, 120 * i + 40), 6.75, 0.85) for i in range(3)]
    for i, (x, y, z, q) in enumerate(spots):
        m.ball((x, y, z), q, "#FFECD2", **corn)
        for _ in range(2):
            d = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(0, 1))).normalized() * q * 0.8
            m.ball((x + d.x, y + d.y, z + d.z), q * 0.5, "#FFDCA0", **corn)
    for x, y, q in ((3.0, 1.4, 0.55), (2.4, 2.6, 0.42), (-2.9, 1.9, 0.5)):
        m.lathe((x, y, q * 0.8), [(0, -q), (q, -0.35 * q), (0.75 * q, 0.55 * q), (0, 0.9 * q)], "#FFECD2", (20, 30, 0), 6, tex="skin", c2="#FFC45A")


@S.model(tris=500)
def CarnivalPropWheel(m):
    """Prize wheel."""
    m.piece("Body")
    gores(m, [(2.5, 0.2), (2.1, 1.0)], (BLUE, CREAM), 12, y=-0.2)
    lip(m, 2.7, 0, 0.35, GOLD, n=12, y=-0.2, ch=0.1)
    lip(m, 2.3, 0.9, 1.3, GOLD, n=12, y=-0.2, ch=0.12)
    for s in (-1, 1):
        bar(m, (s * 1.5, -0.6, 1.1), (s * 0.35, -0.75, 4.7), 0.75, RED, tex="skin", c2=SECOND[RED])
    with moved(m, (0, 0, 4.9), (-72, 0, 0)):  # Z of the wheel looks to the front and a little up
        R = 2.85
        for z, f in ((0.36, 1), (-0.36, -1)):
            by = {}
            for i in range(12):
                p, q = polar(R - 0.1, 30 * i), polar(R - 0.1, 30 * i + 30)
                t = [(0, 0, z), (*p, z), (*q, z)]
                by.setdefault((RED, CREAM, BLUE, GOLD)[i % 4], []).append(t if f > 0 else t[::-1])
            for c, fs in by.items():
                sheet(m, fs, c, ts=0.8)
        hoop(m, [(ngon(12, R - 0.3), -0.5), (ngon(12, R + 0.2), -0.5), (ngon(12, R + 0.2), 0.5), (ngon(12, R - 0.3), 0.5)], GOLD, **gold_)
        for i in range(12):
            bulb(m, (*polar(R - 0.03, 30 * i), 0.48), 0.3)
        m.lathe((0, 0, 0), [(0.85, 0.3), (0.7, 0.75), (0, 0.95)], RED, sides=8, smooth=False, **look(RED))
    # pointer on top
    prism(m, [(-0.7, 0.35, 8.55), (0, 0.55, 6.9), (0.7, 0.35, 8.55)], (0, 0.45, 0.1), CREAM)
    bead(m, (0, 0.6, 8.6), 0.62, RED)
    bar(m, (0, -0.8, 4.4), (0, -0.35, 8.5), 0.5, RED, tex="skin", c2=SECOND[RED])


@S.model(tris=500)
def CarnivalPropBooth(m):
    """Ticket booth with a pagoda tent roof."""
    m.piece("Body")
    P = octo(4.6, 0.9)
    chunk(m, octo(5.4, 1.1), 0, 0.5, GOLD, ch=0.15, drop=0.15, **gold_)
    seg = [q for i in range(8) for q in ([P[i]] + ([tuple(Vector(P[i]).lerp(Vector(P[(i + 1) % 8]), t)) for t in (1 / 3, 2 / 3)] if i % 2 == 0 else []))]
    kinds = [c for i in range(8) for c in ((RED, CREAM, RED) if i % 2 == 0 else (CREAM,))]
    shell(m, [ring3(seg, 0.4), ring3(seg, 4.9)], lambda i, k: kinds[i])
    for t in (0, 180):  # ticket windows front and back
        with moved(m, (0, 0, 0), (0, 0, t)):
            m.box((0, 2.4, 3.4), (2.7, 0.35, 2.2), GOLD, bevel=0, **gold_)
            front(m, rect(2.1, 1.65), 2.6, PLUM, z=3.4, **look(PLUM))
            m.box((0, 2.75, 2.15), (3.2, 1.0, 0.4), BLUE, bevel=0, **look(BLUE))
    roof = [ring3(canopy(r, 8, 0.05, turn=0), z) for r, z in ((3.75, 4.7), (2.2, 5.6), (1.15, 6.9), (0.42, 8.3))]
    shell(m, roof, lambda i, k: (RED, CREAM)[(i // 2) % 2], lid=GOLD, base=PLUM, tex="cloth")
    valance(m, ngon(8, 3.7), 4.85, 1.0, (CREAM, RED), flare=0.2)
    bead(m, (0, 0, 8.6), 0.55, GOLD)
    prism(m, [(0, -0.08, 10.2), (0, -0.08, 9.0), (1.7, -0.08, 9.6)], (0, 0.16, 0), BLUE)
    bar(m, (0, 0, 8.6), (0, 0, 10.3), 0.26, GOLD, **gold_)
    for i in range(4):
        x, y = polar(3.62, 90 * i)
        bulb(m, (x, y, 4.95), 0.34, (x, y, 3))


def circus_ball(m, p, r, cols, band=BLUE, n=12):
    with moved(m, p, (14, -12, 0)):
        rows = [ring3(ngon(n, r * math.cos(rad(a))), r * math.sin(rad(a))) for a in (-70, -40, -14, 14, 40, 70)]
        shell(m, rows, lambda i, k: band if k == 2 else cols[(i // 2) % len(cols)], lid=GOLD, base=GOLD, smooth=True)


def pin(m, x, y, z, col, tilt=(0, 0, 0), s=1.0):
    """Juggling pin."""
    with moved(m, (x, y, z), tilt, s):
        m.lathe((0, 0, 0), [(0.4, 0), (0.75, 0.95), (0.6, 1.6)], CREAM, sides=6, **look(CREAM))
        m.lathe((0, 0, 0), [(0.62, 1.55), (0.3, 2.3)], col, sides=6, **look(col))
        m.lathe((0, 0, 0), [(0.26, 2.2), (0.42, 2.95), (0, 3.3)], CREAM, sides=6, **look(CREAM))


@S.model(tris=500)
def CarnivalPropBall(m):
    """Circus ball on a tub, juggling pins beside it."""
    m.piece("Body")
    with moved(m, (-0.4, -0.3, 0)):
        harlequin(m, [(2.0, 0.2), (1.75, 0.75), (1.5, 1.3)], 8, (CREAM,), (BLUE,), (BLUE,))
        lip(m, 2.15, 0, 0.35, GOLD, n=8, ch=0.1)
        lip(m, 1.8, 1.2, 1.55, GOLD, n=8, ch=0.12)
        circus_ball(m, (0, 0, 3.2), 1.85, (RED, CREAM))
    pin(m, 2.6, 0.5, 0, RED, (0, 0, 0), 0.95)
    pin(m, 1.8, 2.3, 0, BLUE, (0, 0, 0), 0.8)
    pin(m, -3.4, 2.3, 0.55, GOLD, (0, 90, -25), 0.8)


if __name__ == "__main__":
    S.run()
