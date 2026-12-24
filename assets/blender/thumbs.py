"""Layouts for the store thumbnails, from the game's own guns and monsters.

blender.exe -b --factory-startup --python assets/blender/thumbs.py -- [--only floor,boss] [--small]

Writes assets/marketing/thumbs/*.png. They are layouts: an image tool repaints them with the prompts in
assets/marketing/thumbs/PROMPTS.md, so the figures only show who stands where, in which pose and colours.
"""

import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "marketing" / "thumbs"
ARGS = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
SCALE = 0.5 if "--small" in ARGS else 1.0
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else None
FONT = "C:/Windows/Fonts/ariblk.ttf"
RAINBOW = ["FF2D2D", "FF8A12", "FFE21A", "3FE04A", "19D8E8", "3E7BFF", "B23CFF", "FF35D0"]
SKIN = "F4F4F4"
MATS, MODELS = {}, {}


# ------------------------------------------------------------------ pieces


def srgb(h):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return tuple(lin(int(h[i : i + 2], 16)) for i in (0, 2, 4)) + (1,)


def mat(hex_, rough=0.45, glow=0.0, metal=0.0):
    key = (hex_, rough, glow, metal)
    if key not in MATS:
        m = bpy.data.materials.new("m_" + hex_)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = srgb(hex_)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metal
        if glow:
            b.inputs["Emission Color"].default_value = srgb(hex_)
            b.inputs["Emission Strength"].default_value = glow
        MATS[key] = m
    return MATS[key]


def emit(hex_):
    """A colour that shows exactly as written, whatever the lights do."""
    if ("emit", hex_) not in MATS:
        m = bpy.data.materials.new("e_" + hex_)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        em, out = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
        em.inputs["Color"].default_value = srgb(hex_)
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        MATS[("emit", hex_)] = m
    return MATS[("emit", hex_)]


def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def from_bm(bm, material, at=(0, 0, 0), rot=None, bevel=0.0, smooth=False):
    me = bpy.data.meshes.new("p")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    if smooth or bevel:
        for p in me.polygons:
            p.use_smooth = True
    o = link(bpy.data.objects.new("p", me))
    o.location = at
    if rot is not None:
        o.rotation_euler = tuple(map(math.radians, rot))
    if bevel:
        mod = o.modifiers.new("b", "BEVEL")
        mod.width, mod.segments, mod.harden_normals = bevel, 4, True
    return o


def box(size, at, hex_, rot=None, bevel=0.08, **kw):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return from_bm(bm, mat(hex_, **kw), at, rot, bevel)


def cyl(radius, depth, at, hex_, rot=None, bevel=0.06, sides=32, **kw):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=radius, radius2=radius, depth=depth)
    return from_bm(bm, mat(hex_, **kw), at, rot, bevel)


def ball(size, at, hex_, **kw):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=16, radius=0.5)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    return from_bm(bm, mat(hex_, **kw), at, smooth=True)


def flat(points, at, hex_, depth=0.04, rot=None):
    """A flat shape in the XZ plane, facing -Y."""
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new((x, 0, z)) for x, z in points])
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, vec=(0, depth, 0), verts=[v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return from_bm(bm, emit(hex_), at, rot)


def star(at, outer, inner, points, hex_, turn=0.0):
    pts = []
    for i in range(points * 2):
        r, a = outer if i % 2 == 0 else inner, turn + math.pi * i / points
        pts.append((r * math.sin(a), r * math.cos(a)))
    return flat(pts, at, hex_)


def group(parts, matrix):
    e = link(bpy.data.objects.new("g", None))
    e.matrix_world = matrix
    for p in parts:
        p.parent = e
    return e


def place(at, turn=0.0, scale=1.0, lean=0.0):
    return (
        Matrix.Translation(at)
        @ Matrix.Rotation(math.radians(turn), 4, "Z")
        @ Matrix.Rotation(math.radians(lean), 4, "X")
        @ Matrix.Scale(scale, 4)
    )


# ------------------------------------------------------------------ the game's own models. They look along +Y


def model(set_, name):
    if name not in MODELS:
        with bpy.data.libraries.load(str(HERE / "out" / set_ / f"{name}.blend")) as (src, dst):
            dst.objects = [o for o in src.objects if o.startswith(name)]
        got = []
        for o in dst.objects:
            if o.type == "MESH":
                got.append((o.data, o.matrix_basis.copy()))
        MODELS[name] = got
    return MODELS[name]


def put(set_, name, matrix):
    for data, own in model(set_, name):
        o = link(bpy.data.objects.new(name, data))
        o.matrix_world = matrix @ own


def monster(set_, name, at, turn=0.0, scale=1.0, lean=0.0):
    """turn 0 looks at the camera"""
    put(set_, name, place(at, turn + 180, scale, lean))


def gun(name, at, way, scale=1.0, roll=0.0):
    """Held at `at`, pointing along `way`. Gives back where the right and left hand go."""
    y = Vector(way).normalized()
    x = y.cross(Vector((0, 0, 1))).normalized()
    frame = Matrix((x, y, x.cross(y))).transposed().to_4x4() @ Matrix.Rotation(math.radians(roll), 4, "Y")
    m = Matrix.Translation(at) @ frame @ Matrix.Scale(scale, 4) @ Matrix.Translation((0, 0.3, -0.35))
    put("arsenal", name, m)
    return m @ Vector((0, -0.35, 0.45)), m @ Vector((0, 0.85, 0.95)), m @ Vector((0, 2.5, 1.5))


# ------------------------------------------------------------------ the boy and the girl


def tube(a, b, size, hex_, parts, bevel=0.22, over=0.0):
    """A limb from a to b"""
    d = b - a
    o = box((size[0], size[1], d.length + over), (0, 0, 0), hex_, bevel=bevel)
    o.matrix_world = Matrix.Translation((a + b) / 2) @ Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
    parts.append(o)


def oval(w, h, x, z, hex_, y, parts, depth=0.03):
    n = 28
    parts.append(flat([(w / 2 * math.cos(i / n * math.tau), h / 2 * math.sin(i / n * math.tau)) for i in range(n)], (x, y, z), hex_, depth))


def face(mood, parts):
    y = -0.86
    for x in (-0.25, 0.25):
        oval(0.17, 0.40, x, 5.02, "0A0A0A", y, parts)
    if mood in ("happy", "brave"):
        for grow, hex_, dy in ((0.06, "0A0A0A", 0), (0, "FFFFFF", -0.02)):
            w, d = 0.42 + grow, 0.46 + grow
            pts = [(w * math.cos(a), -d * math.sin(a)) for a in np.linspace(0, math.pi, 24)]
            parts.append(flat([(w, grow)] + pts + [(-w, grow)], (0, y + dy, 4.62), hex_, 0.03))
    elif mood == "shock":
        oval(0.50, 0.62, 0, 4.42, "0A0A0A", y, parts)
        oval(0.36, 0.48, 0, 4.42, "FFFFFF", y - 0.02, parts)
    else:  # sad
        pts = [(0.36 * math.cos(a), 0.26 * math.sin(a)) for a in np.linspace(0, math.pi, 16)]
        pts += [(0.28 * math.cos(a), 0.18 * math.sin(a)) for a in np.linspace(math.pi, 0, 16)]
        parts.append(flat(pts, (0, y, 4.25), "0A0A0A", 0.03))
        oval(0.14, 0.24, 0.45, 4.72, "3FB6FF", y - 0.02, parts)
    if mood in ("brave", "shock", "sad"):
        t = 14 if mood == "brave" else -14
        for x in (-0.25, 0.25):
            s = 1 if x > 0 else -1
            parts.append(box((0.34, 0.05, 0.08), (x, y, 5.36), "0A0A0A", rot=(0, -s * t, 0), bevel=0.02))


def hair(girl, parts):
    tones = ["D4551A", "C04A15", "E26A22", "B34312"] if girl else ["B5561A", "A04A15", "C96A22", "8E3F12"]
    rnd = random.Random(3)

    def lock(at, size, rot, i):
        parts.append(box(size, at, tones[i % 4], rot=rot, bevel=min(size) * 0.45))

    parts.append(ball((1.95, 1.95, 1.1), (0, 0.08, 5.52), tones[1]))
    for i in range(7):  # the fringe, parted at one side
        x = -0.78 + i * 0.26
        lock((x, -0.80, 5.52 - 0.05 * abs(i - 2)), (0.34, 0.34, 0.72 + 0.05 * abs(i - 2)), (12, 26 if i < 2 else -24, 0), i)
    for i in range(18):  # round the sides and back
        a = i / 18 * math.tau
        x, y = 0.95 * math.sin(a), 0.95 * math.cos(a)
        if y < -0.5:
            continue
        long = 1.55 if girl else 1.15
        lock((x, y + 0.05, 5.25 - long * 0.18), (0.42, 0.36, long + rnd.uniform(-0.1, 0.15)), (0, 0, -math.degrees(a)), i)
    for i in range(6):  # on top
        a = i / 6 * math.tau
        lock((0.45 * math.sin(a), 0.45 * math.cos(a), 5.98), (0.5, 0.8, 0.36), (18, 0, -math.degrees(a)), i)
    if girl:  # the bun
        parts.append(ball((1.15, 1.15, 1.0), (0, 0.35, 6.55), tones[0]))
        for i in range(9):
            a = i / 9 * math.tau
            lock((0.48 * math.sin(a), 0.35 + 0.48 * math.cos(a), 6.62), (0.34, 0.3, 0.8), (-14, 0, -math.degrees(a)), i)


def hero(at, turn=0.0, scale=1.0, lean=0.0, girl=False, mood="happy", right=None, left=None, feet=None):
    """turn 0 looks at the camera. right, left: where the hands go in the scene. feet: two (x, y, z) of the figure"""
    root = place(at, turn, scale, lean)
    back, parts = root.inverted(), []
    coat, shirt, legs = ("23527F", "E4E0DA", "7A2A3C") if girl else ("17181C", "1E86E8", "1C4A34")
    feet = feet or ((-0.55, 0, 0.3), (0.55, 0, 0.3))
    for side, f in zip((-1, 1), feet):
        hip, foot = Vector((side * 0.5, 0, 2.3)), Vector(f)
        knee = (hip + foot) / 2 + Vector((0, -0.25 if (hip - foot).length < 2.0 else 0, 0))
        tube(hip, knee, (0.96, 0.98), legs, parts, over=0.4)
        tube(knee, foot, (0.92, 0.94), legs, parts, over=0.1)
        d = (foot - knee).normalized()
        shoe = Matrix.Translation(foot) @ Vector((0, 0, -1)).rotation_difference(d).to_matrix().to_4x4()
        for size, off, c in (((1.0, 1.0, 0.36), (0, 0, 0.05), "17181C"), ((1.04, 1.45, 0.42), (0, -0.2, -0.15), "FFFFFF")):
            o = box(size, (0, 0, 0), c, bevel=0.16)
            o.matrix_world = shoe @ Matrix.Translation(off)
            parts.append(o)
    parts.append(box((2.0, 1.05, 2.05), (0, 0, 3.15), coat, bevel=0.28))
    parts.append(box((0.86, 0.1, 1.8), (0, -0.52, 3.12), shirt, bevel=0.03))
    if girl:
        for z in (2.55, 2.9, 3.25, 3.6):
            parts.append(box((0.86, 0.1, 0.12), (0, -0.54, z), "A9A39C", bevel=0.02))
    else:  # the motorcycle, just a hint
        for x in (-0.2, 0.2):
            parts.append(cyl(0.13, 0.04, (x, -0.58, 3.15), "0A0A0A", rot=(90, 0, 0), bevel=0))
        parts.append(box((0.42, 0.04, 0.14), (0, -0.58, 3.3), "0A0A0A", rot=(0, 12, 0), bevel=0.02))
    parts.append(cyl(0.40, 0.3, (0, 0, 4.2), SKIN))
    parts.append(cyl(0.86, 1.5, (0, 0, 4.92), SKIN, bevel=0.34, sides=40))
    face(mood, parts)
    hair(girl, parts)
    for side, hand in ((-1, right), (1, left)):
        shoulder = Vector((side * 1.22, 0, 3.8))
        end = back @ Vector(hand) if hand is not None else Vector((side * 1.55, -0.1, 2.05))
        reach = end - shoulder
        if reach.length > 2.7:  # nobody has rubber arms
            end = shoulder + reach.normalized() * 2.7
        mid = shoulder.lerp(end, 0.45)
        tube(shoulder, mid, (0.92, 0.94), coat, parts, over=0.45)
        tube(mid, end, (0.78, 0.8), SKIN, parts, over=0.1)
        if girl:
            tube(mid.lerp(end, 0.02), mid.lerp(end, 0.22), (0.98, 1.0), "8DB7DB", parts, bevel=0.1)
        fist = box((0.9, 0.9, 0.8), end, SKIN, bevel=0.26)
        fist.rotation_mode = "QUATERNION"
        fist.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(end - mid)
        parts.append(fist)
    group(parts, root)
    return root


# ------------------------------------------------------------------ the world


def ground(hex_="35C435", stud="46D846", wide=26, deep=34):
    box((260, 170, 1), (0, 60, -0.5), hex_, bevel=0)
    proto = cyl(0.52, 0.24, (0, -100, 0), stud, bevel=0.06, sides=24)
    for ix in range(-wide, wide + 1):
        for iy in range(-10, deep):
            o = link(proto.copy())
            o.location = (ix * 1.9, iy * 1.9, 0.1)
    bpy.data.objects.remove(proto)


def tree(at, s=1.0):
    group(
        [
            box((1.0, 1.0, 2.6), (0, 0, 1.3), "8A5528"),
            box((3.4, 3.4, 1.7), (0, 0, 3.2), "1FA32B", bevel=0.12),
            box((2.2, 2.2, 1.4), (0, 0, 4.7), "2BB838", bevel=0.12),
        ],
        place(at, 20, s),
    )


def cloud(at, s=1.0, hex_="FFFFFF"):
    group(
        [
            box((6, 2.4, 1.1), (0, 0, 0), hex_, bevel=0.3, glow=0.35),
            box((3.6, 2.2, 1.1), (-0.5, 0, 0.95), hex_, bevel=0.3, glow=0.35),
            box((1.8, 2.0, 1.0), (0.3, 0, 1.85), hex_, bevel=0.3, glow=0.35),
        ],
        place(at, 0, s),
    )


def coin(at, s=1.0, rot=(75, 0, 20)):
    m = place(at) @ Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y")
    m = m @ Matrix.Rotation(math.radians(rot[0]), 4, "X") @ Matrix.Scale(s, 4)
    gold = dict(metal=0.3, rough=0.3, glow=0.12)
    group([cyl(0.62, 0.22, (0, 0, 0), "FFC21A", **gold), cyl(0.40, 0.27, (0, 0, 0), "FFE05A", **gold)], m)


def pile(x0, x1, y0, y1, height, n, seed):
    rnd, mid, half = random.Random(seed), (x0 + x1) / 2, (x1 - x0) / 2
    for _ in range(n):
        x = rnd.uniform(x0, x1)
        top = height * max(0.08, 1 - ((x - mid) / half) ** 2)
        coin((x, rnd.uniform(y0, y1), rnd.uniform(0.1, top)), rnd.uniform(0.85, 1.15), (rnd.uniform(-22, 22), rnd.uniform(-22, 22), 0))


def rain(n, seed, xs, zs, y=(0, 3)):
    rnd = random.Random(seed)
    for _ in range(n):
        at = (rnd.uniform(*xs), rnd.uniform(*y), rnd.uniform(*zs))
        coin(at, rnd.uniform(0.7, 1.05), (rnd.uniform(50, 110), rnd.uniform(-40, 40), rnd.uniform(0, 60)))


SMALL = [
    ("gardens", "Gloopling"),
    ("candy", "Donutty"),
    ("gardens", "Shroomer"),
    ("gardens", "Thornback"),
    ("candy", "Cupquake"),
    ("gardens", "Snailrod"),
    ("candy", "GummyGrub"),
    ("gardens", "Sprout"),
    ("candy", "Jawbreaker"),
    ("gardens", "Spitpod"),
    ("candy", "Lollipunk"),
    ("candy", "ChocoChunk"),
]


# ------------------------------------------------------------------ flat on the picture


def screen(u, v, depth):
    """Where (u, v) of the picture is, 0..1 from bottom left"""
    frame = [p * (depth / -p.z) for p in bpy.context.scene.camera.data.view_frame(scene=bpy.context.scene)]
    w, h = frame[0].x - frame[3].x, frame[0].y - frame[1].y
    return Vector((frame[2].x + w * u, frame[2].y + h * v, -depth)), h


def on_screen(o, at, tilt=0.0):
    o.parent = bpy.context.scene.camera
    o.location = at
    o.rotation_euler = (0, 0, math.radians(tilt))
    o.visible_shadow = False


def label(words, u, v, size, colours=None, tilt=0.0, depth=3.0):
    colours = colours or RAINBOW
    at, h = screen(u, v, depth)
    for layer, (offset, back) in enumerate(((0.012, 0.0), (0.075, 0.01))):
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.font = words, bpy.data.fonts.load(FONT, check_existing=True)
        cu.align_x, cu.align_y, cu.size, cu.offset = "CENTER", "CENTER", h * size, h * size * offset
        cu.space_character = 1.09
        if layer == 0:
            for c in colours:
                cu.materials.append(emit(c))
            n = 0
            for i, ch in enumerate(words):
                cu.body_format[i].material_index = n % len(colours)
                n += ch != " "
        else:
            cu.materials.append(emit("0A0A0A"))
        on_screen(link(bpy.data.objects.new("t", cu)), (at.x, at.y, at.z - back), tilt)


def shape(points, u, v, hex_, tilt=0.0, depth=3.2, back=0.0):
    """points in shares of the picture's height"""
    at, h = screen(u, v, depth)
    me = bpy.data.meshes.new("s")
    me.from_pydata([(x * h, y * h, 0) for x, y in points], [], [list(range(len(points)))])
    me.materials.append(emit(hex_))
    on_screen(link(bpy.data.objects.new("s", me)), (at.x, at.y, at.z - back), tilt)


def marks(u, v, tilt=0.0, size=0.075, hex_="FFE21A"):
    """three little yellow strokes: something happened here"""
    for a in (-34, 0, 34):
        r = math.radians(a)
        dx, dy = math.sin(r), math.cos(r)
        pts = [(dx * 0.4 + dy * -0.10, dy * 0.4 + dx * 0.10), (dx * 1.35 - dy * 0.17, dy * 1.35 + dx * 0.17)]
        pts += [(dx * 1.35 + dy * 0.17, dy * 1.35 - dx * 0.17), (dx * 0.4 + dy * 0.10, dy * 0.4 - dx * 0.10)]
        shape([(x * size, y * size) for x, y in pts], u, v, hex_, tilt)


def arrow(u, v, length, tilt, hex_="FF2A2A", bend=0.3):
    def outline(grow):
        top, low = [], []
        for i in range(17):
            t = i / 16 * 0.72
            x, y, w = (t - 0.5) * length, bend * length * 4 * t * (1 - t), length * (0.05 + 0.04 * t) + grow
            top.append((x, y + w))
            low.append((x, y - w))
        d = Vector((1, bend * 4 * (1 - 1.44))).normalized()
        s, tip = Vector((-d.y, d.x)), Vector((top[-1][0], (top[-1][1] + low[-1][1]) / 2))
        a, b = tip + s * (length * 0.2 + grow * 1.6) - d * grow, tip + d * (length * 0.3 + grow * 2)
        return top + [tuple(a), tuple(b), tuple(tip - s * (length * 0.2 + grow * 1.6) - d * grow)] + low[::-1]

    shape(outline(0), u, v, hex_, tilt)
    shape(outline(0.012), u, v, "FFFFFF", tilt, back=0.02)


# ------------------------------------------------------------------ the shot


def sky(cam, top, low):
    ys = np.linspace(0, 1, 256, dtype=np.float32)[:, None, None]
    a, b = (np.array([int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]) for h in (top, low))
    rgb = np.repeat(b + (a - b) * ys, 4, axis=1)
    img = bpy.data.images.new("sky", 4, 256, alpha=True)
    img.pixels.foreach_set(np.dstack([rgb, np.ones((256, 4))]).astype(np.float32).ravel())
    img.pack()
    m = bpy.data.materials.new("sky")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    tex, em, out = (nt.nodes.new("ShaderNode" + n) for n in ("TexImage", "Emission", "OutputMaterial"))
    tex.image, tex.extension = img, "EXTEND"
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    me = bpy.data.meshes.new("sky")
    me.from_pydata([p * (150 / -p.z) for p in cam.data.view_frame(scene=bpy.context.scene)], [], [(0, 1, 2, 3)])
    for loop, c in zip(me.uv_layers.new().data, [(1, 1), (1, 0), (0, 0), (0, 1)]):
        loop.uv = c
    me.materials.append(m)
    o = link(bpy.data.objects.new("sky", me))
    o.parent, o.visible_shadow = cam, False


DAY = dict(top="0A6BF5", low="7CD0FF")


def shot(name, eye, look, lens, build, w=1920, colours=DAY, light=1.0, night=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    MODELS.clear()
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = int(w * SCALE), int(1080 * SCALE)
    sc.view_settings.view_transform = "Standard"
    sc.eevee.taa_render_samples = 32
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    air = sc.world.node_tree.nodes["Background"].inputs
    air["Color"].default_value = (0.25, 0.35, 1.0, 1) if night else (0.75, 0.86, 1.0, 1)
    air["Strength"].default_value = 0.35 if night else 0.75 * light
    cam = link(bpy.data.objects.new("cam", bpy.data.cameras.new("cam")))
    cam.data.lens, cam.data.clip_end, cam.data.clip_start = lens, 500, 0.05
    cam.location = eye
    cam.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    bpy.context.view_layer.update()
    suns = (("key", 2.6, (1, 0.96, 0.9), (42, 0, -28)), ("rim", 1.6, (1, 0.95, 0.85), (-50, 0, 30)))
    if night:
        suns = (("moon", 0.9, (0.45, 0.6, 1), (40, 0, 40)), ("rim", 1.6, (0.4, 0.55, 1), (-55, 0, 20)))
    for n, energy, colour, rot in suns:
        sun = link(bpy.data.objects.new(n, bpy.data.lights.new(n, "SUN")))
        sun.data.energy, sun.data.color, sun.data.angle = energy * light, colour, math.radians(12)
        sun.rotation_euler = tuple(map(math.radians, rot))
    build()
    sky(cam, **colours)
    path = OUT / f"{name}.png"
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print("DONE", path.name)
    return path


def stitch(a, b, name):
    """left and right half side by side, with a slanted white line between them"""

    def load(p):
        img = bpy.data.images.load(str(p))
        w, h = img.size
        px = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(px)
        return px.reshape(h, w, 4)

    left, right = load(a), load(b)
    h, w = left.shape[:2]
    ys, xs = np.mgrid[0:h, 0 : w * 2]
    edge = xs - (w + (ys / h - 0.5) * w * 0.14)
    both = np.hstack([left, right])
    line = 8 * SCALE
    both[np.abs(edge) < line * 1.6] = (0.04, 0.04, 0.04, 1)
    both[np.abs(edge) < line] = 1
    img = bpy.data.images.new("out", w * 2, h, alpha=True)
    img.pixels.foreach_set(both.astype(np.float32).ravel())
    img.filepath_raw, img.file_format = str(OUT / f"{name}.png"), "PNG"
    img.save()
    a.unlink()
    b.unlink()


# ------------------------------------------------------------------ the thumbnails


def floor():
    """the game in one picture: safe on a small platform, monsters as far as you see"""

    def build():
        ground()
        cloud((-26, 80, 27), 2.0)
        cloud((30, 85, 30), 2.2)
        box((6.4, 5, 3.6), (0, 0, 1.8), "FF8A12", bevel=0.25)
        box((6.8, 5.4, 0.7), (0, 0, 3.75), "FFD21A", bevel=0.2)
        for x in (-2.2, 0, 2.2):
            for y in (-1.7, 0, 1.7):
                cyl(0.6, 0.3, (x, y, 4.2), "FFE05A")
        r, l, tip = gun("GunBoomtube", (0.4, -1.5, 5.9), (-0.92, -0.38, -0.10), 0.85)
        hero((0.4, 0.2, 4.2), -14, girl=False, mood="shock", right=r, left=l, feet=((-0.75, 0.1, 0.3), (0.8, -0.2, 0.3)))
        rnd = random.Random(6)
        n = 0
        for row in range(24):
            y = -5.5 + row * 4.0
            for col in range(-13, 14):
                x = col * 4.3 + (row % 2) * 2.1 + rnd.uniform(-0.5, 0.5)
                if abs(x) < 5.4 and -4.0 < y < 4.8 or abs(x) > 12 + (y + 8) * 0.75:
                    continue
                s, m = SMALL[(n * 5 + row) % len(SMALL)]
                n += 1
                monster(s, m, (x, y + rnd.uniform(-0.6, 0.6), 0), max(-45, min(45, -x * 3)), rnd.uniform(1.0, 1.25))
        label("THE FLOOR IS", 0.5, 0.94, 0.085, ["FFFFFF"])
        label("MONSTERS!", 0.5, 0.825, 0.155)

    shot("1_floor_is_monsters", (0, -19, 10.0), (0, 3, 7.7), 31, build)


def boss():
    def build():
        ground()
        tree((-15, 26, 0), 1.5)
        tree((21, 30, 0), 1.6)
        cloud((-24, 80, 26), 2.0)
        monster("gardens", "Chompzilla", (6.8, 11, 0), -26, 0.86)
        r, l, tip = gun("GunStarcannon", (-3.6, -4.9, 1.9), (0.90, 0.06, 0.40), 0.95)
        hero((-4.0, -3.2, 0), 32, girl=False, mood="brave", right=r, left=l, feet=((-0.8, 0.3, 0.3), (0.8, -0.5, 0.3)))
        star(tuple(tip + Vector((0.6, 0.4, 0.3))), 1.5, 0.6, 9, "FFB01A")
        star(tuple(tip + Vector((0.6, 0.3, 0.3))), 1.0, 0.4, 9, "FFF27A", 0.3)
        monster("gardens", "Gloopling", (4.4, -1.6, 0), -45, 0.95)
        monster("gardens", "Shroomer", (8.6, 0.6, 0), -40, 0.95)
        monster("gardens", "Thornback", (-10.6, 5.5, 0), 45, 1.0)
        label("BOSS!", 0.23, 0.87, 0.19, ["FF2D2D"], 4)

    shot("2_boss_fight", (0, -17.5, 3.4), (0.4, 0, 5.0), 28, build)


def run():
    def build():
        ground()
        cloud((-25, 80, 27), 2.0)
        cloud((27, 85, 24), 1.8)
        hero((-1.6, -5.4, 0.3), 14, girl=True, mood="shock", lean=12, right=(-4.6, -6.8, 5.2), left=(1.6, -7.0, 5.0), feet=((-0.6, 1.6, 1.5), (0.6, -1.7, 0.7)))
        monster("candy", "KingCavity", (7.4, 11, 0), -18, 0.85)
        spots = ((2.8, -1.0), (6.4, -2.2), (-6.6, 1.5), (10.0, 2.5), (0.6, 3.6), (4.6, 3.8), (-3.4, 5.5), (-10.5, 5), (-7.5, 8), (-0.5, 9))
        for i, (x, y) in enumerate(spots):
            s, m = SMALL[(i * 5 + 1) % len(SMALL)]
            monster(s, m, (x, y, 0.5 if i % 3 == 0 else 0), -x * 3, 1.15)
        label("RUN!", 0.155, 0.87, 0.2, ["FF2D2D"], 5)

    shot("3_run", (0, -16.5, 2.9), (0.2, 0, 4.5), 28, build)


def noob_pro():
    def noob():
        ground("6E7680", "7D8691")
        cloud((-10, 60, 20), 1.7, "555D6B")
        cloud((11, 66, 24), 1.9, "49515E")
        r, l, _ = gun("GunPopper", (-0.3, -1.8, 2.3), (0.75, -0.65, -0.35), 0.62)
        hero((-1.1, 0, 0), 16, mood="sad", right=r, left=l)
        monster("gardens", "Gloopling", (2.9, 0.2, 0), -30, 0.85)
        label("NOOB", 0.46, 0.88, 0.17, ["FFFFFF"])

    def pro():
        ground("8A35E8", "9E50F5")
        r, l, _ = gun("GunStarcannon", (-1.0, -1.6, 1.9), (0.94, -0.28, 0.16), 0.95)
        hero((0, 0, 0), -8, mood="happy", right=r, left=l, feet=((-0.85, 0, 0.3), (0.85, 0, 0.3)))
        pile(-6.5, -1.4, -2.4, 3.0, 2.8, 110, 4)
        pile(1.4, 6.5, -2.4, 3.0, 2.8, 110, 5)
        rain(10, 3, (-3.8, 3.8), (4.4, 7.2), (2, 4))
        label("PRO", 0.52, 0.88, 0.17, ["FFC81A"])

    a = shot("_a", (0, -17, 3.8), (0, 0, 4.0), 47, noob, 960, dict(top="2C323E", low="7F8896"), 0.7)
    b = shot("_b", (0, -17, 3.8), (0, 0, 4.0), 47, pro, 960, dict(top="3A0CA8", low="D24BFF"))
    stitch(a, b, "4_noob_vs_pro")


def upgrade():
    def build():
        ground()
        tree((-14, 30, 0), 1.5)
        cloud((-27, 80, 24), 1.8)
        hero((-6.7, -0.6, 0), 30, girl=True, mood="happy", left=(-4.9, -2.0, 4.6), right=(-8.2, -2.3, 5.2))
        steps = (("GunPopper", "FF2D2D"), ("GunScatter", "FF8A12"), ("GunBuzz", "FFD21A"), ("GunBoomtube", "2FC83B"), ("GunZapcoil", "2D8CFF"), ("GunStarcannon", "A53CFF"))
        x = -4.6
        for i, (name, c) in enumerate(steps):
            wide, high = 1.75 + i * 0.26, 0.8 + i * 0.52
            x += wide / 2
            box((wide, 2.4, high), (x, 1.2, high / 2), c, bevel=0.12)
            for dx in (-0.25, 0.25):
                cyl(wide * 0.17, 0.25, (x + dx * wide, 0.7, high + 0.1), c)
            s = 0.46 + i * 0.105
            gun(name, (x - 0.2, 0.9, high + 0.55), (0.60, -0.76, 0.22), s)
            x += wide / 2 + 0.05
        star((x - 1.3, 5.5, 5.6), 3.9, 1.9, 14, "FFF3A0")
        label("UPGRADE!", 0.5, 0.89, 0.155)
        arrow(0.47, 0.585, 0.56, 8, bend=0.2)

    shot("5_upgrade", (1.2, -19, 4.4), (1.2, 0, 4.3), 32, build)


def squad():
    def build():
        ground()
        cloud((-28, 80, 25), 1.9)
        cloud((28, 85, 29), 2.0)
        r, l, tip = gun("GunBoomtube", (-1.9, -3.2, 1.9), (-0.93, -0.36, 0.12), 0.82)
        hero((-1.75, -1.6, 0), -20, mood="brave", right=r, left=l, feet=((-0.8, 0, 0.3), (0.8, -0.3, 0.3)))
        r2, l2, tip2 = gun("GunZapcoil", (1.9, -3.2, 1.9), (0.93, -0.36, 0.12), 0.85)
        hero((1.75, -1.6, 0), 20, girl=True, mood="happy", right=r2, left=l2, feet=((-0.8, -0.3, 0.3), (0.8, 0, 0.3)))
        monster("candy", "Gingerbrute", (-9.5, 9.5, 0), 32, 1.0)
        monster("gardens", "MamaGloop", (9.8, 9.5, 0), -32, 1.0)
        spots = ((-8.0, 0.6), (8.0, 0.4), (-11.6, 2.8), (11.8, 2.6), (-6.0, 3.6), (6.0, 3.6), (0, 7), (-3.4, 9), (3.6, 9))
        for i, (x, y) in enumerate(spots):
            s, m = SMALL[(i * 7 + 2) % len(SMALL)]
            monster(s, m, (x, y, 0), max(-50, min(50, -x * 5)), 1.1)
        label("WITH FRIENDS!", 0.5, 0.89, 0.15)

    shot("6_with_friends", (0, -17.5, 3.6), (0, 0, 4.5), 30, build)


def coins():
    def build():
        ground()
        tree((-17, 26, 0), 1.6)
        cloud((-26, 80, 20), 1.8)
        cloud((8, 85, 22), 1.6)
        pile(-10.0, 3.4, -3.0, 3.0, 3.4, 330, 21)
        r, l, _ = gun("GunStarcannon", (-4.4, -2.3, 3.3), (0.94, -0.28, 0.16), 0.92)
        hero((-3.4, -0.6, 1.6), 10, mood="happy", right=r, left=l, feet=((-0.7, -1.7, 1.3), (0.8, -1.7, 1.2)))
        monster("candy", "KingCavity", (8.0, 6.5, 0), -28, 0.62)
        rain(16, 8, (-11, 11), (5.5, 10.5), (2, 6))
        label("+1,000,000", 0.5, 0.895, 0.165)

    shot("7_million_coins", (0, -17.5, 3.6), (0, 0, 4.7), 31, build)


def night():
    """the quiet, scary one"""

    def build():
        ground("2A3F78", "35509A")
        cyl(3.0, 0.1, (-38, 100, 36), "EAF4FF", rot=(90, 0, 0), glow=1.6).scale = (2.2, 2.2, 1)
        for x, y, s in ((-15, 26, 1.8), (17, 22, 1.9), (4, 34, 1.7)):
            tree((x, y, 0), s)
        hero((-3.0, -4.6, 0), 34, girl=True, mood="shock", right=(-2.8, -6.6, 3.3), left=(-1.6, -6.2, 3.2), feet=((-0.55, -1.0, 0.3), (0.55, -1.2, 0.3)))
        cyl(0.42, 0.9, (-2.0, -6.8, 3.3), "FFB53A", glow=1.6)
        cyl(0.5, 0.16, (-2.0, -6.8, 3.85), "3A2A1A")
        cyl(0.5, 0.16, (-2.0, -6.8, 2.8), "3A2A1A")
        lamp = link(bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "POINT")))
        lamp.data.energy, lamp.data.color, lamp.data.shadow_soft_size = 420, (1, 0.6, 0.22), 0.6
        lamp.location = (0.4, -9.0, 4.6)
        monster("docks", "CaptainBrrr", (6.8, 11.0, 0), -24, 0.74)
        spots = ((3.6, -1.4), (8.2, -1.2), (-8.6, 2.0), (-11.8, 5.5), (0.6, 4.8), (12.0, 3.5))
        for i, (x, y) in enumerate(spots):
            s, m = SMALL[(i * 5 + 3) % len(SMALL)]
            monster(s, m, (x, y, 0), max(-50, min(50, -x * 5)), 1.15)

    shot("8_night", (0, -17.5, 3.2), (0.2, 0, 4.6), 30, build, colours=dict(top="050B2E", low="1E3F9A"), night=True)


ALL = dict(floor=floor, boss=boss, run=run, noob=noob_pro, upgrade=upgrade, squad=squad, coins=coins, night=night)
OUT.mkdir(parents=True, exist_ok=True)
for key, make in ALL.items():
    if not ONLY or key in ONLY:
        make()
