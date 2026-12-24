"""The eight flipbooks of the effects kit: 4 x 4 pictures, one short animation each, white and grey so the game can tint them.

    py -3 run.py fxbooks.py [--only boom,arc]     renders the frames into out/fxbooks/
    py -3 ../ui/vfx/make_books.py                 trims the edges and writes ../ui/vfx/fx_<name>.png plus a preview

Every frame is a real 3D scene seen straight from the front: white where the light is, two greys, a dark rim. Things break up by
being eaten from inside (holdout balls), never by fading, so the pictures stay crisp on any background.
"""

import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out", "fxbooks")
TAU = math.tau
BOOKS = {}
# where in its life the first and the last picture are taken: never an empty one
SPAN = {"goosplat": (0.08, 0.9), "boom": (0.02, 0.79), "puff": (0.03, 0.78), "frost": (0.09, 0.9), "impact": (0.0, 0.72), "swirl": (0.04, 0.94)}


def book(fn):
    BOOKS[fn.__name__] = fn
    return fn


def smooth(a, b, v):
    t = min(max((v - a) / (b - a), 0), 1)
    return t * t * (3 - 2 * t)


def out(t, p=3):
    return 1 - (1 - min(max(t, 0), 1)) ** p


MATS = {}


def toon(name, tones, light=(-0.5, 0.75, 0.55)):
    """tones: (threshold, grey) list by how much a face looks at the light"""
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    new = nt.nodes.new
    geo, dot, ramp, em, o = new("ShaderNodeNewGeometry"), new("ShaderNodeVectorMath"), new("ShaderNodeValToRGB"), new("ShaderNodeEmission"), new("ShaderNodeOutputMaterial")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = Vector(light).normalized()
    half = new("ShaderNodeMath")
    half.operation = "MULTIPLY_ADD"
    half.inputs[1].default_value = half.inputs[2].default_value = 0.5
    ramp.color_ramp.interpolation = "CONSTANT"
    el = ramp.color_ramp.elements
    while len(el) > 1:
        el.remove(el[-1])
    for i, (at, grey) in enumerate(tones):
        e = el[0] if i == 0 else el.new(at)
        e.position = at
        lin = grey ** 2.2
        e.color = (lin, lin, lin, 1)
    nt.links.new(geo.outputs["Normal"], dot.inputs[0])
    nt.links.new(dot.outputs["Value"], half.inputs[0])
    nt.links.new(half.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], em.inputs[0])
    nt.links.new(em.outputs[0], o.inputs[0])
    MATS[name] = m
    return m


def puffy():
    return toon("puffy", [(0, 0.5), (0.3, 0.72), (0.55, 0.9), (0.8, 1.0)])


def gooey():
    return toon("gooey", [(0, 0.46), (0.34, 0.74), (0.9, 1.0)], light=(-0.45, 0.62, 0.64))


def plain(grey=1.0):
    return toon(f"plain{grey}", [(0, grey)])


def glassy():
    return toon("glassy", [(0, 0.55), (0.42, 0.78), (0.62, 1.0)])


def eater():
    if "eater" not in MATS:
        m = bpy.data.materials.new("eater")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        nt.links.new(nt.nodes.new("ShaderNodeHoldout").outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs[0])
        MATS["eater"] = m
    return MATS["eater"]


def link(ob, mat):
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob


SPHERE = []


def ball(at, r, mat, squash=(1, 1, 1)):
    if r <= 0.004:
        return
    if not SPHERE:
        import bmesh

        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1)
        for f in bm.faces:
            f.smooth = True
        me = bpy.data.meshes.new("sphere")
        bm.to_mesh(me)
        SPHERE.append(me)
    ob = link(bpy.data.objects.new("b", SPHERE[0].copy()), mat)
    ob.location = at
    ob.scale = [r * k for k in squash]


def flat(points, z, mat):
    """filled outline facing the viewer (x, y)"""
    me = bpy.data.meshes.new("flat")
    me.from_pydata([(x, y, z) for x, y in points], [], [tuple(range(len(points)))])
    link(bpy.data.objects.new("f", me), mat)


def strip(path, widths, z, mat):
    """flat band along a path"""
    pts, faces = [], []
    n = len(path)
    for k in range(n):
        p, q = Vector(path[max(k - 1, 0)]), Vector(path[min(k + 1, n - 1)])
        d = (q - p).normalized() if (q - p).length > 1e-6 else Vector((1, 0))
        side = Vector((-d.y, d.x)) * widths[k]
        c = Vector(path[k])
        pts += [(*(c + side), z), (*(c - side), z)]
        if k:
            faces.append((2 * k - 2, 2 * k - 1, 2 * k + 1, 2 * k))
    me = bpy.data.meshes.new("strip")
    me.from_pydata(pts, [], faces)
    link(bpy.data.objects.new("s", me), mat)


def goo(blobs, mat, res=0.022, squash=1.0):
    """metaballs melted together; blobs = (x, y, z, radius)"""
    mb = bpy.data.metaballs.new("goo")
    mb.resolution = mb.render_resolution = res
    mb.threshold = 0.6
    for x, y, z, r in blobs:
        if r > 0.012:
            e = mb.elements.new()
            e.co = (x, y, z)
            e.radius = r * 1.55
    ob = bpy.data.objects.new("goo", mb)
    link(ob, mat)
    ob.scale = (1, 1, squash)


def polar(a, r):
    return r * math.cos(a), r * math.sin(a)


# --------------------------------------------------------------------------------------------------------- the books


@book
def goosplat(t, rnd):
    """goo hits, throws long arms with fat ends, the ends tear off, then holes eat it"""
    grow = out(t / 0.34)
    gone = smooth(0.42, 1.0, t)
    blobs = [(0, 0, 0, 0.36 * grow * (1 - 0.75 * gone))]
    for i in range(11):
        a = i / 11 * TAU + rnd.uniform(-0.18, 0.18)
        far = rnd.uniform(0.5, 0.92) * (0.35 + 0.65 * grow)
        thick = rnd.uniform(0.09, 0.15)
        for k in range(1, 6):
            f = k / 5
            neck = thick * (1 - 0.6 * f) * (1 - smooth(0.15 + 0.35 * f, 0.5 + 0.35 * f, t)) if k < 5 else thick * 1.05 * (1 - smooth(0.55, 1.0, t + rnd.uniform(-0.05, 0.08)))
            blobs.append((*polar(a, far * f * 0.94), 0, neck * min(1, grow * 1.6)))
    goo(blobs, gooey(), squash=0.55)
    for i in range(7):
        a = rnd.uniform(0, TAU)
        ball((*polar(a, rnd.uniform(0.02, 0.24)), 1.2), 0.3 * smooth(0.5, 1.05, t) * rnd.uniform(0.5, 1), eater())


@book
def boom(t, rnd):
    """toon explosion: a white ball, then fat clouds push out and are eaten from behind"""
    flash = 1 - smooth(0.0, 0.22, t)
    if flash > 0.02 and t < 0.2:
        pts = [polar(i / 28 * TAU + 0.1, (0.94 if i % 4 == 0 else 0.76 if i % 2 == 0 else 0.4) * (0.55 + 2.2 * t)) for i in range(28)]
        flat(pts, -1.5, plain())
    grow = out((t + 0.03) / 0.42)
    for i in range(20):
        ringed = i % 3
        a = i / 20 * TAU * 3 + rnd.uniform(-0.2, 0.2)
        home = (0.12, 0.4, 0.62)[ringed]
        r = rnd.uniform(0.2, 0.29) * (1.15, 1.0, 0.82)[ringed]
        x, y = polar(a, home * (0.3 + 0.7 * grow) + 0.08 * t)
        size = r * (0.45 + 0.55 * out((t + 0.05) / 0.3)) * (1 - 0.35 * smooth(0.5, 1, t))
        z = 0.5 - 0.35 * ringed + rnd.uniform(-0.08, 0.08)
        ball((x, y, z), size, puffy())
        eat = smooth(0.3 + 0.12 * rnd.random(), 0.96, t)
        if eat > 0:
            hx, hy = polar(a + 0.7, size * 0.75 * (1 - eat))
            ball((x + hx, y + hy, z + 0.2), size * 1.12 * eat, eater())


@book
def puff(t, rnd):
    """a soft smoke puff: few round clouds that roll outwards and thin out to crescents"""
    grow = out((t + 0.06) / 0.6, 2.4)
    for i in range(9):
        a = i / 8 * TAU + rnd.uniform(-0.15, 0.15)
        home = 0 if i == 8 else 0.5
        x, y = polar(a, home * (0.25 + 0.75 * grow) + 0.1 * t * (i != 8))
        size = (0.4 if i == 8 else rnd.uniform(0.26, 0.34)) * (0.4 + 0.6 * grow)
        ball((x, y, 0.3 if i == 8 else rnd.uniform(-0.1, 0.1)), size, puffy())
        eat = smooth(0.25, 0.98 - 0.1 * rnd.random(), t)
        if eat > 0:
            hx, hy = polar(a + 2.6, size * 0.8 * (1 - eat))
            ball((x + hx, y + hy, 0.9), size * 1.15 * eat, eater())


@book
def arc(t, rnd):
    """electric arcs: crooked bolts out of the middle, a new set every second picture, thinner each time"""
    k = int(round(t * 15)) // 2
    r2 = random.Random(100 + k)
    fade = 1 - 0.8 * smooth(0.25, 1, t)
    turn = r2.uniform(0, TAU)
    arms = 6 if k < 5 else 4
    for i in range(arms):
        a = turn + (i + r2.uniform(-0.25, 0.25)) / arms * TAU
        long = r2.uniform(0.7, 0.96) * (0.65 + 0.35 * out(t / 0.2))
        path, steps = [(0.0, 0.0)] if k < 4 else [polar(a, 0.25 + 0.05 * k)], 6
        start = 0 if k < 4 else 0.25 + 0.05 * k
        for s in range(1, steps + 1):
            f = s / steps
            x, y = polar(a, start + (long - start) * f)
            off = (1 if s % 2 else -1) * r2.uniform(0.05, 0.13) * (s < steps)
            path.append((x - math.sin(a) * off, y + math.cos(a) * off))
        wide = 0.055 * fade * (1 if (int(round(t * 15)) % 2 == 0) else 0.7)
        w = [wide * (1.15 - 0.95 * s / steps) for s in range(steps + 1)]
        strip(path, [v * 2.1 for v in w], -0.2, plain(0.62))
        strip(path, w, 0.2, plain())
        x, y = path[3]
        b = a + r2.choice((-1, 1)) * 0.8
        fork = [(x, y), (x + 0.12 * math.cos(b + 0.3), y + 0.12 * math.sin(b + 0.3)), (x + 0.26 * math.cos(b), y + 0.26 * math.sin(b))]
        strip(fork, [wide * 1.3, wide * 0.9, 0.003], -0.2, plain(0.62))
        strip(fork, [wide * 0.6, wide * 0.4, 0.002], 0.2, plain())
    if k < 4:
        ball((0, 0, 0.5), 0.2 * (1 - k / 5), plain())


@book
def frost(t, rnd):
    """frost burst: six feathered needles shoot out, then snap into splinters that drift away"""
    grow = out(t / 0.3, 4)
    crack = smooth(0.45, 1, t)

    def needle(x, y, a, long, wide, drift):
        if long < 0.01:
            return
        ux, uy = math.cos(a), math.sin(a)
        x, y = x + ux * drift, y + uy * drift
        for s, g in ((1, 1.0), (-1, 0.68)):  # two facets
            flat([(x, y), (x + ux * long * 0.35 - s * uy * wide, y + uy * long * 0.35 + s * ux * wide), (x + ux * long, y + uy * long)], 0.01 * s, plain(g))

    keep = 1 - crack
    for i in range(12):
        a = i / 12 * TAU
        big = i % 2 == 0
        long = (0.96 if big else 0.5) * grow
        parts = 3
        for k in range(parts):
            f = k / parts
            needle(*polar(a, long * f), a, long / parts * (1.25 if crack == 0 else 1.0) * (0.35 + 0.65 * keep), (0.075 if big else 0.06) * (1.15 - 0.8 * f) * keep ** 0.7, 0.05 * crack * (k + 1))
        if big:
            for f in (0.42, 0.66):
                for s in (-1, 1):
                    needle(*polar(a, long * f), a + s * 0.95, 0.3 * (1.15 - f) * grow * smooth(0.12, 0.3, t) * keep ** 0.5, 0.045 * keep ** 0.7, 0.07 * crack)
    if crack < 0.8:
        pts = [polar(i / 6 * TAU + 0.26, 0.17 * grow * keep) for i in range(6)]
        flat(pts, 0.1, plain())


@book
def fire(t, rnd):
    """fire lick: a tongue of flame shoots up, bends, tears into three drops that shrink"""
    up = out((t + 0.05) / 0.4)
    tear = smooth(0.4, 0.95, t)
    blobs = []
    for i in range(12):
        f = i / 11
        y = -0.72 + f * 1.5 * up + 0.12 * t
        x = 0.16 * math.sin(f * 4.2 - t * 7) * f * 1.3
        w = 0.33 * (1 - f) ** 0.75 * (0.6 + 0.4 * math.sin(math.pi * min(f + 0.35, 1)))
        gap = 0.5 + 0.5 * math.cos((f * 3 - t * 1.5) * TAU)
        blobs.append((x, y, 0, max(w * (1 - tear * (0.55 + 0.75 * (1 - gap))), 0) * min(1, 0.5 + up)))
    for s in (-1, 1):
        for i in range(5):
            f = i / 4
            blobs.append((s * (0.24 + 0.1 * math.sin(f * 3 + t * 5)), -0.68 + f * 0.75 * up * (1 if s > 0 else 0.75) + 0.2 * t, -0.08, 0.17 * (1 - f) ** 0.8 * (1 - smooth(0.3, 0.8, t))))
    goo(blobs, toon("flame", [(0, 0.7), (0.68, 0.86), (0.88, 1.0)], light=(0.05, -0.5, 0.85)), squash=0.8)


@book
def impact(t, rnd):
    """impact star: one frame of full white, then the star is hollowed out and its points fly on"""
    n = 14
    size = 0.62 + 0.38 * out((t + 0.08) / 0.25)
    hole = smooth(0.12, 0.9, t)
    lens = [(1.0 if i % 4 == 0 else rnd.uniform(0.6, 0.8)) * size for i in range(n)]
    for i in range(n):
        a = i / n * TAU + 0.2
        tip = lens[i]
        foot = min(tip * 1.0, 0.98 * tip * hole)
        w = 0.17 * (1 - hole) ** 0.7 + 0.004
        mid = foot + (tip - foot) * 0.3
        for g, z, k in ((0.6, -0.2, 1.0), (1.0, 0.2, 0.58)):
            flat([polar(a, foot * (1.0 if g < 1 else 1.02)), (mid * math.cos(a) - w * k * math.sin(a), mid * math.sin(a) + w * k * math.cos(a)), polar(a, tip * (1 if g < 1 else 0.93)),
                  (mid * math.cos(a) + w * k * math.sin(a), mid * math.sin(a) - w * k * math.cos(a))], z, plain(g))
    if t < 0.3:
        ball((0, 0, 0.6), 0.34 * (1 - t / 0.3) ** 0.5, plain())


@book
def swirl(t, rnd):
    """speed swirl: comma shaped streaks race round, chase each other outwards and run dry"""
    turn = -t * TAU * 0.9
    for i in range(6):
        r = (0.86, 0.6, 0.36)[i % 3] * (0.72 + 0.28 * out(t / 0.5))
        a = turn * (1, 1.25, 1.6)[i % 3] + i / 6 * TAU + (i % 3) * 0.7
        span = (1.75, 1.5, 1.3)[i % 3] * smooth(-0.12, 0.25, t) * (1 - 0.85 * smooth(0.5, 1, t))
        wide = (0.085, 0.07, 0.055)[i % 3] * (1 - smooth(0.45, 1.02, t)) + 0.002
        steps = 26
        path = [polar(a + span * k / steps, r * (1 - 0.16 * k / steps)) for k in range(steps + 1)]
        w = [wide * math.sin(math.pi * min(0.03 + 0.97 * (1 - k / steps) ** 1.0, 1) ** 1.9) for k in range(steps + 1)]
        strip(path, [v * 1.0 for v in w], -0.2, plain(0.62))
        strip([(x * 1.015, y * 1.015) for x, y in path], [v * 0.6 for v in w], 0.2, plain())


# --------------------------------------------------------------------------------------------------------- rendering


def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    SPHERE.clear()
    sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.12  # a little air, so no frame bleeds into the next one
    cam.location = (0, 0, 10)
    sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = False
    sc.cycles.max_bounces = 0
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = 256
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    return sc


def main():
    os.makedirs(OUT, exist_ok=True)
    args = sys.argv[sys.argv.index("--") + 1 :]
    only = args[args.index("--only") + 1].split(",") if "--only" in args else list(BOOKS)
    for name in only:
        for f in range(16):
            sc = scene()
            first, last = SPAN.get(name, (0, 1))
            BOOKS[name](first + (last - first) * f / 15, random.Random(name))
            sc.render.filepath = os.path.join(OUT, f"{name}_{f:02d}.png")
            bpy.ops.render.render(write_still=True)
        print("KIT book", name)


main()
