"""The effects kit: 16 small meshes that every big effect is mixed from (client/Pieces.luau).

    py -3 run.py fxkit.py            builds all, writes out/fx.glb, out/fx.json, out/fx_sheet.png and ../ui/vfx/fx_ramp.png

They carry no colour. All share one 256 px picture, fx_ramp.png: white where the light is, dark where it is not, clear in between.
The game gives the part a colour and that shows through the clear bits, so one mesh can be goo, ice or gold.
A point's tone 0 (dark) .. 0.5 (pure colour) .. 1 (white) is its place up the picture; the column is the kind of stuff.
Same axes as kit.py: Z up, front = +Y, 1 unit = 1 stud. Every mesh is closed, Roblox hides back faces.
"""

import json
import math
import os
import random
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
RAMP = os.path.join(HERE, "..", "ui", "vfx", "fx_ramp.png")
GOO, ROCK, ICE, GLOW = 0, 1, 2, 3
TAU = math.tau
MODELS = {}


def model(tint, mix):
    def deco(fn):
        MODELS[fn.__name__] = (fn, tint, mix)
        return fn

    return deco


def smooth(a, b, v):
    t = min(max((v - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


class Shape:
    """Collects closed parts; every corner of a face knows its tone."""

    def __init__(self, stuff):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.stuff = stuff

    def add(self, points, faces, tone, soft=True, stuff=None, move=None):
        """tone: a number per point, or a function (face number, middle, corner) for faceted things"""
        bm = bmesh.new()
        vs = [bm.verts.new(move @ Vector(p) if move else Vector(p)) for p in points]
        made = []
        for f in faces:
            ids = list(dict.fromkeys(f))
            if len(ids) >= 3:
                try:
                    made.append((bm.faces.new([vs[i] for i in ids]), ids))
                except ValueError:
                    pass
        layer = bm.loops.layers.uv.new("UVMap")
        u = ((self.stuff if stuff is None else stuff) + 0.5) / 4
        for n, (face, ids) in enumerate(made):
            face.smooth = soft
            for loop in face.loops:
                i = vs.index(loop.vert)
                t = tone(n, i) if callable(tone) else tone[i]
                loop[layer].uv = (u, 0.02 + 0.96 * min(max(t, 0), 1))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("part")
        bm.to_mesh(me)
        bm.free()
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)

    def grid(self, n, rows, at, tone, wrap_rows=False, caps=False, **kw):
        """Skin around the Z axis: at(turn 0..1, row) -> point. wrap_rows: the last row joins the first (a ring)."""
        points = [at(i / n, j) for j in range(rows) for i in range(n)]
        tones = [tone(i / n, j) for j in range(rows) for i in range(n)]
        faces = []
        for j in range(rows if wrap_rows else rows - 1):
            k = (j + 1) % rows
            for i in range(n):
                faces.append((j * n + i, j * n + (i + 1) % n, k * n + (i + 1) % n, k * n + i))
        if caps:
            faces += [tuple(range(n))[::-1], tuple(range((rows - 1) * n, rows * n))]
        self.add(points, faces, tones, **kw)

    def band(self, path, section, tone, **kw):
        """Closed strip along a path. section(k) -> points around it, the same number everywhere; tone(k, corner)."""
        rings = [section(k) for k in range(len(path))]
        n = len(rings[0])
        points = [p for r in rings for p in r]
        tones = [tone(k, c) for k in range(len(path)) for c in range(n)]
        faces = [(k * n + c, k * n + (c + 1) % n, (k + 1) * n + (c + 1) % n, (k + 1) * n + c) for k in range(len(path) - 1) for c in range(n)]
        faces += [tuple(range(n))[::-1], tuple(range((len(path) - 1) * n, len(path) * n))]
        self.add(points, faces, tones, **kw)

    def ball(self, at, r, tone=None, detail=1, **kw):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1)
        bm.verts.ensure_lookup_table()
        r = r if hasattr(r, "__len__") else (r, r, r)
        points = [(at[0] + v.co.x * r[0], at[1] + v.co.y * r[1], at[2] + v.co.z * r[2]) for v in bm.verts]
        tones = [tone(v.co) if tone else 0.5 + 0.48 * v.co.z for v in bm.verts]
        faces = [[v.index for v in f.verts] for f in bm.faces]
        bm.free()
        self.add(points, faces, tones, **kw)

    def crystal(self, foot, tip, r, sides=6, waist=0.72, tones=(0.12, 0.4, 0.62, 1.0), seed=0, **kw):
        """Faceted spike from foot to tip; neighbouring sides differ in tone."""
        rnd = random.Random(seed)
        foot, tip = Vector(foot), Vector(tip)
        axis = (tip - foot).normalized()
        x = axis.orthogonal().normalized()
        y = axis.cross(x)
        points, n = [], sides
        for h, w in ((0, 0.86), (waist, 1.0)):
            for i in range(n):
                a = i / n * TAU + 0.3
                k = r * w * (1 + rnd.uniform(-0.12, 0.12))
                points.append(foot.lerp(tip, h) + x * math.cos(a) * k + y * math.sin(a) * k)
        points.append(tip)
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [(n + i, n + (i + 1) % n, 2 * n) for i in range(n)] + [tuple(range(n))[::-1]]

        def tone(f, i):
            side = (f % n) % 3 * 0.17
            low, mid, high, top = tones
            return top if i == 2 * n else (mid if f < n else high) + side if i >= n else low + side * 0.6

        self.add(points, faces, tone, soft=False, **kw)

    def finish(self, name):
        me = bpy.data.meshes.new(f"{name}__Body")
        bmesh.ops.triangulate(self.bm, faces=self.bm.faces)
        self.bm.to_mesh(me)
        self.bm.free()
        ob = bpy.data.objects.new(f"{name}__Body", me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def ring(t, r, z):
    return (r * math.cos(t * TAU), r * math.sin(t * TAU), z)


# ---------------------------------------------------------------------------------------------------------------- goo


@model("#5AE04A", GOO)
def FxCrown(s):
    """goo splash crown: a wall of goo thrown up all round, the tips let go of drops"""
    lobes = 9

    def tall(t):
        k = math.floor(t * lobes) % lobes
        return (0.5 + 0.5 * math.cos(t * lobes * TAU)) ** 0.8 * (1 if k % 2 else 0.68)

    rows = [(1.02, 0.0), (0.84, 0.22), (0.9, 0.6), (1.04, 1.0), (0.94, 0.98), (0.76, 0.55), (0.62, 0.14), (0.0, 0.1)]
    tones = [0.06, 0.34, 0.55, 0.98, 0.72, 0.42, 0.26, 0.2]

    def at(t, j):
        r, h = rows[j]
        up = 0.42 + 0.95 * tall(t)
        z = h * (up if j not in (0, 7) else 1)
        return ring(t, r * (1 + 0.13 * h * h * tall(t)) * 2, z * 1.5)

    s.grid(45, len(rows), at, lambda t, j: tones[j] + 0.12 * math.cos(t * lobes * TAU) * (0 < j < 6))
    for k in range(lobes):
        t = (k + 1) / lobes
        big = 0.27 if k % 2 == 0 else 0.18
        x, y, _ = ring(t, 2.42 if k % 2 == 0 else 2.26, 0)
        s.ball((x, y, 2.35 if k % 2 == 0 else 1.55), (big, big, big * 1.25))


@model("#5AE04A", GOO)
def FxPillar(s):
    """goo pillar: shoots up, fat drops hang from its head"""
    rows = [(1.7, 0), (1.12, 0.35), (0.72, 1.0), (0.6, 2.2), (0.66, 3.4), (0.92, 4.3), (1.25, 4.85), (1.12, 5.4), (0.6, 5.85), (0.02, 6.0)]

    def at(t, j):
        r, z = rows[j]
        wave = 1 + 0.12 * math.sin(t * TAU * 5 + j * 0.9)
        return ring(t, r * wave, z + (0.3 * math.sin(t * TAU * 5) if j == 6 else 0))

    def tone(t, j):
        streak = smooth(0.35, 1, math.cos((t - 0.3) * TAU * 1.0 + j * 0.15)) * 0.35
        return 0.08 + 0.09 * j + streak - (0.35 if j == 6 else 0)

    s.grid(20, len(rows), at, tone, caps=False)
    for i in range(5):
        x, y, _ = ring(i / 5 + 0.05, 1.28, 0)
        s.ball((x, y, 4.35 - 0.45 * (i % 2)), (0.24, 0.24, 0.46))


# ------------------------------------------------------------------------------------------------------------- floor


@model("#FFC83A", GLOW)
def FxShock(s):
    """shockwave ring: a low wall with a thick rolling lip, flat behind"""
    rows = [(0.0, 5.0), (0.32, 5.06), (0.66, 4.98), (0.74, 4.72), (0.52, 4.52), (0.24, 4.34), (0.07, 4.0), (0.0, 3.95)]
    tones = [0.24, 0.5, 0.8, 1.0, 0.62, 0.46, 0.3, 0.2]

    def at(t, j):
        z, r = rows[j]
        bump = 1 + (0.02 * math.sin(t * TAU * 12) + 0.012 * math.sin(t * TAU * 19 + 1)) * (j < 5)
        return ring(t, r * bump, z * (1 + 0.16 * math.sin(t * TAU * 12 + 1)))

    s.grid(48, len(rows), at, lambda t, j: tones[j], wrap_rows=True)


@model("#FF8A2A", GLOW)
def FxCrack(s):
    """ground crack disc: broken lines running out, thick in the middle, each splits once or twice"""
    rnd = random.Random(11)

    def line(x, y, a, long, wide, steps, depth):
        path, widths = [Vector((x, y, 0))], [wide]
        for k in range(1, steps + 1):
            a2 = a + rnd.uniform(-0.55, 0.55)
            path.append(path[-1] + Vector((math.cos(a2), math.sin(a2), 0)) * long / steps * rnd.uniform(0.8, 1.2))
            widths.append(wide * (1 - k / steps) ** 0.8 if k < steps else 0.01)
        if depth:
            for k in (1, 2) if depth == 2 else (2,):
                turn = rnd.choice((-1, 1)) * rnd.uniform(0.6, 0.95)
                line(path[k].x, path[k].y, a + turn, long * 0.42, widths[k] * 0.75, 3, 0)

        def section(k):
            p, q = path[max(k - 1, 0)], path[min(k + 1, len(path) - 1)]
            n = Vector((-(q - p).y, (q - p).x, 0)).normalized() * widths[k]
            c = path[k]
            return [c + n, c + n * 0.35 + Vector((0, 0, 0.1)), c - n * 0.35 + Vector((0, 0, 0.1)), c - n]

        s.band(path, section, lambda k, c: (1 - 0.35 * k / len(path)) if c in (1, 2) else 0.45)

    arms = 9
    for i in range(arms):
        a = (i + rnd.uniform(-0.25, 0.25)) / arms * TAU
        line(math.cos(a) * 0.35, math.sin(a) * 0.35, a, 5.0 if i % 3 == 0 else rnd.uniform(3.2, 4.2), 0.34, 5, 2 if i % 3 == 0 else 1)
    pts = [ring(i / 11, (0.8 if i % 2 else 0.5), 0) for i in range(11)]
    s.add(pts + [(0, 0, 0.12)], [(i, (i + 1) % 11, 11) for i in range(11)] + [tuple(range(11))[::-1]], [0.5] * 11 + [1])


# ------------------------------------------------------------------------------------------------------------- swings


@model("#C07CFF", GLOW)
def FxSlash(s):
    """slash crescent lying flat: a white cutting edge outside, thin at both ends. Opens towards the back"""
    steps = 22

    def section(k):
        t = k / steps
        a = math.radians(-20 + 220 * t)
        w = 1.35 * math.sin(math.pi * min(max(t * 0.98 + 0.01, 0), 1)) ** 0.75
        d = Vector((math.cos(a), math.sin(a), 0))
        up = Vector((0, 0, 1))
        return [d * 3.0, d * (3.0 - w * 0.3) + up * 0.16 * w, d * (3.0 - w) + up * 0.02, d * (3.0 - w * 0.5) - up * 0.06]

    s.band(range(steps + 1), section, lambda k, c: (1.0, 0.82, 0.24, 0.4)[c])


@model("#7CD8FF", GLOW)
def FxRibbon(s):
    """spiral ribbon: winds up around the hero one and three quarter times, wide in the middle"""
    steps = 44

    def section(k):
        t = k / steps
        a = t * TAU * 1.75
        r = 2.0 - 0.9 * t
        d = Vector((math.cos(a), math.sin(a), 0))
        w = 0.05 + 0.55 * math.sin(math.pi * t) ** 0.7
        z = Vector((0, 0, 0.3 + 3.6 * t))
        up = Vector((0, 0, 1)) + d * -0.7
        return [d * r + z + up * w, d * (r + 0.07) + z, d * r + z - up * w, d * (r - 0.07) + z]

    s.band(range(steps + 1), section, lambda k, c: (1.0, 0.68, 0.3, 0.6)[c])


# ------------------------------------------------------------------------------------------------------------ spikes


@model("#8FE3FF", ICE)
def FxIce(s):
    """ice spikes: one big crystal, smaller ones lean away all round"""
    s.crystal((0, 0, -0.2), (0.12, 0.1, 5.2), 0.92, seed=1)
    for i in range(7):
        a = i / 7 * TAU + 0.2
        out, tall = (1.7, 3.0) if i % 2 else (1.35, 2.1)
        d = Vector((math.cos(a), math.sin(a), 0))
        s.crystal(d * 0.62 + Vector((0, 0, -0.15)), d * out + Vector((0, 0, tall)), 0.5 if i % 2 else 0.38, sides=5, seed=i + 2)


@model("#D8906A", ROCK)
def FxRock(s):
    """rock spikes: three broken slabs pushed up out of the floor, leaning the same way"""
    for i, (x, y, tall, r, lean) in enumerate(((0, 0, 3.6, 1.25, 0.9), (-1.35, 0.25, 2.3, 0.9, 0.5), (1.3, -0.1, 2.6, 0.95, 0.75), (0.45, 1.1, 1.5, 0.75, 0.7), (-0.7, -0.95, 1.3, 0.7, 0.2))):
        s.crystal((x, y, -0.2), (x * 1.3, y + lean, tall), r, sides=5, waist=0.6, tones=(0.1, 0.36, 0.66, 0.9), seed=20 + i)


@model("#FF6FD0", ICE)
def FxShard(s):
    """candy shard: one flying splinter, pointed at both ends"""
    n = 5
    pts = [(0, -1.5, 0)] + [(0.5 * math.cos(i / n * TAU), -0.35 + 0.12 * (i % 2), 0.42 * math.sin(i / n * TAU)) for i in range(n)]
    pts += [(0.42 * math.cos((i + 0.3) / n * TAU), 0.35, 0.36 * math.sin((i + 0.3) / n * TAU)) for i in range(n)] + [(0.08, 1.6, 0)]
    faces = [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)]
    faces += [(1 + i, 1 + (i + 1) % n, 6 + (i + 1) % n, 6 + i) for i in range(n)] + [(6 + i, 6 + (i + 1) % n, 11) for i in range(n)]
    s.add(pts, faces, lambda f, i: (0.2, 0.95, 0.5)[f // n] + 0.14 * (f % 3) - 0.1, soft=False)


# ---------------------------------------------------------------------------------------------------------- from above


@model("#FF7A2E", GLOW)
def FxMeteor(s):
    """meteor: a lumpy rock with white hot pits, falling down its own flames"""
    rnd = random.Random(5)
    pits = [Vector([rnd.gauss(0, 1) for _ in range(3)]).normalized() for _ in range(9)]
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
    pts, tones = [], []
    for v in bm.verts:
        d = v.co.normalized()
        near = max(d.dot(p) for p in pits)
        hot = smooth(0.86, 0.98, near)
        pts.append(d * (1.9 + 0.12 * math.sin(d.x * 7 + d.y * 5) - 0.28 * hot))
        tones.append(0.05 + 0.95 * hot + 0.25 * smooth(0.2, 1, -d.z) * (1 - hot))
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    s.add(pts, faces, tones, soft=False)
    for i in range(7):  # tongues of fire above it, the middle one tallest
        a = i / 6 * TAU
        r, tall, wide = (0, 6.4, 0.8) if i == 6 else (1.15, 3.6 if i % 2 else 4.8, 0.5)
        x, y = r * math.cos(a), r * math.sin(a)
        rows = [(0.75, 0.2), (1.0, 1.1), (0.62, 0.62 * tall), (0.02, tall)]
        s.grid(6, 4, lambda t, j: (x * (1 + 0.25 * (j == 1) - 0.5 * (j == 3)) + wide * rows[j][0] * math.cos(t * TAU), y * (1 + 0.25 * (j == 1) - 0.5 * (j == 3)) + wide * rows[j][0] * math.sin(t * TAU), rows[j][1]),
               lambda t, j: (1, 0.86, 0.5, 0.16)[j], caps=True)


@model("#FFE24A", GLOW)
def FxFork(s):
    """lightning fork: a chunky zigzag from the sky, two arms split off"""

    def bolt(points, wide):
        path = [Vector(p) for p in points]

        def section(k):
            t = k / (len(path) - 1)
            w = wide * (1 - 0.72 * t) if k < len(path) - 1 else 0.02
            c = path[k]
            return [c + Vector((w, 0, w * 0.55)), c + Vector((0, w * 0.55, 0)), c - Vector((w, 0, w * 0.55)), c - Vector((0, w * 0.55, 0))]

        s.band(path, section, lambda k, c: 0.42 if c % 2 == 0 else 1.0, soft=False)

    bolt([(0.5, 0, 10), (-0.9, 0.2, 7.6), (0.5, 0, 6.9), (-0.7, -0.2, 4.3), (0.7, 0, 3.7), (0, 0, 0)], 1.15)
    bolt([(0.45, 0, 6.9), (1.9, 0.5, 5.6), (1.5, 0.6, 4.8), (2.9, 1.0, 2.9)], 0.65)
    bolt([(-0.65, -0.2, 4.4), (-2.0, -0.6, 3.4), (-1.6, -0.6, 2.6), (-2.6, -1.0, 1.0)], 0.55)


@model("#B07CFF", GLOW)
def FxFunnel(s):
    """vortex funnel: wide open above, bright bands wind down into its point"""
    rows = 10
    shape = [(0.14 + 2.86 * (j / (rows - 1)) ** 1.7, 3.6 * j / (rows - 1)) for j in range(rows)]
    whole = shape + [(r - 0.24, z + 0.34) for r, z in shape[::-1]]

    # the skin itself is twisted, so the bands stay clean with few faces
    def at(t, j):
        r, z = whole[j]
        return ring(t - z * 0.24, max(r * (1 + 0.06 * math.cos(3 * t * TAU)), 0.03), z)

    def tone(t, j):
        return 0.18 + 0.16 * whole[j][1] / 3.6 + 0.68 * smooth(0.0, 0.9, math.cos(3 * t * TAU))

    s.grid(30, len(whole), at, tone, wrap_rows=True)


# --------------------------------------------------------------------------------------------- one hero's own things


@model("#FFD23F", GOO)
def FxKingCrown(s):
    """SIR SLAMMER's crown: a fat band, eight points with pearls"""
    n = 48

    def tip(t):
        return abs(((t * 8 + 0.5) % 1) * 2 - 1)

    rows = [(2.0, 0), (2.12, 0.1), (2.12, 0.62), (2.0, 0.72), (2.2, -1), (2.0, -1), (1.78, 0.72), (1.78, 0.0)]
    tones = [0.1, 0.4, 0.6, 0.92, 0.95, 0.8, 0.3, 0.12]

    def at(t, j):
        r, z = rows[j]
        if z < 0:
            z = 1.0 + 1.35 * (1 - tip(t)) ** 1.0
            r = r + 0.14 * (1 - tip(t))
        return ring(t, r, z)

    s.grid(n, len(rows), at, lambda t, j: tones[j], wrap_rows=True, soft=False)
    for i in range(8):
        x, y, _ = ring((i + 0.0) / 8, 2.24, 0)
        s.ball((x, y, 2.5), 0.3, detail=1)


@model("#FFC52E", GOO)
def FxBell(s):
    """CHEF CHOMP's dinner bell with its handle; the clapper is a part of its own in game"""
    rows = [(2.35, 0), (2.5, 0.22), (2.1, 0.6), (1.72, 1.2), (1.5, 2.1), (1.34, 2.75), (0.95, 3.3), (0.36, 3.55), (0.3, 3.8), (0.52, 4.1), (0.6, 4.7), (0.5, 5.3), (0.02, 5.5)]
    tones = [0.08, 0.95, 0.3, 0.46, 0.55, 0.62, 0.95, 0.12, 0.2, 0.42, 0.55, 0.8, 0.95]
    inner = [(0.02, 2.6), (1.2, 2.3), (1.5, 1.1), (2.1, 0.1)]
    whole = inner[::1] + rows
    both = [0.02, 0.04, 0.08, 0.12] + tones

    def tone(t, j):
        shine = smooth(0.72, 1, math.cos((t - 0.32) * TAU)) * (0.4 if 6 <= j <= 10 or j >= 12 else 0)
        return both[j] + shine

    s.grid(24, len(whole), lambda t, j: ring(t, *whole[j]), tone)


@model("#8A5CFF", ROCK)
def FxGhost(s):
    """SHADE's copy, leaning into its run: hood, torn cloak, two burning eyes, a blade in front"""
    # radius across, height, how far forward, length front to back
    rows = [(1.9, 0.5, -2.6, 1.7), (1.7, 1.3, -1.5, 1.35), (1.35, 2.3, -0.5, 1.0), (1.15, 3.0, 0.3, 0.8), (0.7, 3.5, 0.75, 0.7), (0.92, 4.0, 1.0, 0.95), (0.95, 4.6, 0.95, 1.0), (0.6, 5.2, 0.6, 0.8), (0.03, 5.7, -0.3, 0.03)]

    def at(t, j):
        r, z, y, deep = rows[j]
        tear = abs((t * 9 % 1) * 2 - 1) if j == 0 else 0
        a = t * TAU
        back = max(-math.sin(a), 0) * tear
        return (r * math.cos(a) * (1 + 0.1 * tear), y + deep * math.sin(a) - 1.5 * back, z - 0.35 * tear)

    s.grid(27, len(rows), at, lambda t, j: (0.74, 0.5, 0.34, 0.26, 0.1, 0.2, 0.36, 0.56, 0.8)[j], caps=True)
    for x in (-0.36, 0.36):
        s.ball((x, 1.86, 4.55), (0.25, 0.2, 0.17), lambda c: 1.0, detail=1, stuff=GLOW)
    for x in (-1, 1):  # two curved blades swept back like wings
        s.crystal((x * 0.9, 0.7, 2.9), (x * 3.2, -0.9, 2.5), 0.34, sides=4, waist=0.35, tones=(0.3, 0.66, 0.9, 1.0), seed=3 + x)


@model("#DDE6FF", ICE)
def FxDisco(s):
    """DJ DISCO's mirror ball: every little mirror catches the light differently"""
    rnd = random.Random(3)
    n, rows = 16, 9
    pts = [ring(i / n, 2 * math.sin(math.pi * j / rows), 2 * math.cos(math.pi * j / rows)) for j in range(1, rows) for i in range(n)]
    top, low = len(pts), len(pts) + 1
    pts += [(0, 0, 2), (0, 0, -2)]
    faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(rows - 2) for i in range(n)]
    faces += [(top, (i + 1) % n, i) for i in range(n)] + [((rows - 2) * n + i, (rows - 2) * n + (i + 1) % n, low) for i in range(n)]
    looks = [rnd.choice((0.18, 0.34, 0.5, 0.66, 0.82, 1.0)) for _ in faces]
    s.add(pts, faces, lambda f, i: looks[f], soft=False)
    s.grid(8, 3, lambda t, j: ring(t, (0.42, 0.42, 0.02)[j], (1.85, 2.35, 2.4)[j]), lambda t, j: (0.1, 0.3, 0.5)[j])


# -------------------------------------------------------------------------------------------------- picture and export


def ramp():
    """Four columns of 64 pixels. Below the middle dark, above it white, both as thin paint over the part's own colour."""
    n = 256
    v = (np.arange(n) + 0.5) / n  # row 0 = bottom = dark, as Blender counts

    def step(a, b, x):
        t = np.clip((x - a) / (b - a), 0, 1)
        return t * t * (3 - 2 * t)

    looks = []
    # hard toon bands for goo
    looks.append((0.40 * (1 - step(0.10, 0.15, v)) + 0.34 * (1 - step(0.30, 0.35, v)), 0.32 * step(0.68, 0.72, v) + 0.6 * step(0.86, 0.90, v)))
    looks.append((0.72 * (1 - step(0.0, 0.46, v)), 0.5 * step(0.62, 1.0, v)))
    looks.append((0.5 * (1 - step(0.0, 0.36, v)), 0.88 * step(0.48, 0.98, v)))
    looks.append((0.42 * (1 - step(0.0, 0.32, v)), 0.84 * step(0.68, 1.0, v)))
    px = np.zeros((n, n, 4), np.float32)
    for c, (dark, white) in enumerate(looks):
        x = slice(c * 64, c * 64 + 64)
        px[:, x, :3] = np.where(v < 0.5, 0.0, 1.0)[:, None, None]
        px[:, x, 0] = np.where(v < 0.5, 0.055, 1.0)[:, None]
        px[:, x, 1] = np.where(v < 0.5, 0.03, 1.0)[:, None]
        px[:, x, 2] = np.where(v < 0.5, 0.14, 1.0)[:, None]
        px[:, x, 3] = np.where(v < 0.5, dark, white)[:, None]
    img = bpy.data.images.new("fx_ramp", n, n, alpha=True)
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = RAMP
    img.file_format = "PNG"
    img.save()
    return img


def look(img, tint):
    from kit import _lin

    mat = bpy.data.materials.new("look")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out, bs, mix, tex = (nt.nodes.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeBsdfDiffuse", "ShaderNodeMix", "ShaderNodeTexImage"))
    glow, add = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeAddShader")
    tex.image = img
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*_lin(tint)[:3], 1)
    nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
    nt.links.new(tex.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bs.inputs[0])
    nt.links.new(mix.outputs[2], glow.inputs[0])
    glow.inputs[1].default_value = 0.45
    nt.links.new(bs.outputs[0], add.inputs[0])
    nt.links.new(glow.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs[0])
    mat.use_backface_culling = True
    return mat


def sheet(obs, img):
    """all of them from the game's camera, 4 x 4"""
    sc = bpy.context.scene
    for i, (ob, tint) in enumerate(obs):
        size = max(ob.dimensions.x, ob.dimensions.y, ob.dimensions.z * 1.1)
        k = 2.6 / size
        o = ob.copy()
        o.data = ob.data.copy()
        sc.collection.objects.link(o)
        o.data.materials.append(look(img, tint))
        o.scale = (k, k, k)
        o.rotation_euler = (0, 0, math.pi - 0.45)
        o.location = (i % 4 * 3.4, -(i // 4) * 4.2, 0)
        ob.hide_render = True
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.2
    sun.rotation_euler = (0.6, 0.35, 0)
    sc.collection.objects.link(sun)
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.12, 0.13, 0.2, 1)
    sc.world = w
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 15.5
    a = math.radians(33)
    mid = Vector((5.1, -6.0, 0.8))
    cam.location = mid + Vector((0, -math.sin(a), math.cos(a))) * 60
    cam.rotation_euler = (a, 0, 0)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x = sc.render.resolution_y = 1400
    sc.render.filepath = os.path.join(OUT, "fx_sheet.png")
    bpy.ops.render.render(write_still=True)


def main():
    sys.path.insert(0, HERE)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    manifest, obs, total = {}, [], 0
    for name, (fn, tint, stuff) in MODELS.items():
        s = Shape(stuff)
        fn(s)
        ob = s.finish(name)
        vs = [v.co for v in ob.data.vertices]
        lo = Vector([min(v[i] for v in vs) for i in range(3)])
        hi = Vector([max(v[i] for v in vs) for i in range(3)])
        c, size = (lo + hi) / 2, hi - lo
        tris = len(ob.data.polygons)
        total += tris
        manifest[name] = {
            "pieces": {"Body": {"size": [round(size.x, 3), round(size.z, 3), round(size.y, 3)], "center": [round(c.x, 3), round(c.z, 3), round(-c.y, 3)], "joint": [0, 0, 0]}},
            "tris": tris,
        }
        obs.append((ob, tint))
        print(f"KIT {name}: {tris} tris, {size.x:.1f} x {size.z:.1f} x {size.y:.1f}")
    img = ramp()
    if "--nosheet" not in sys.argv:
        sheet(obs, img)
    for ob in list(bpy.context.scene.objects):
        if ob not in [o for o, _ in obs]:
            bpy.data.objects.remove(ob)
    for ob, _ in obs:
        ob.hide_render = False
        ob.data.transform(Matrix.Rotation(math.pi, 4, "Z"))  # Roblox's importer turns it back, as in kit.pack
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "fx.glb"), export_format="GLB", export_apply=True, export_yup=True)
    with open(os.path.join(OUT, "fx.json"), "w") as f:
        json.dump(manifest, f)
    print(f"KIT packed {len(manifest)} meshes, {total} tris, {os.path.getsize(os.path.join(OUT, 'fx.glb')) / 1e3:.0f} kB")


main()
