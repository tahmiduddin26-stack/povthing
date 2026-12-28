"""Layers for twenty store thumbnails that look nothing like each other. thumbs20_post.py puts background, words and layers together.

blender.exe -b --factory-startup --python assets/blender/thumbs20.py -- <folder for the layers> [--only leap,eyes] [--small]
"""

import math
import random
import sys
import types
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
# the kit of thumbs.py without its pictures: running the file would render them all
source = (HERE / "thumbs.py").read_text(encoding="utf8").split("\nALL = dict(")[0]
T = types.ModuleType("thumbs_kit")
T.__file__ = str(HERE / "thumbs.py")
exec(compile(source, "thumbs.py", "exec"), T.__dict__)
box, cyl, ball, place, hero, gun, brick, ground, group, link, mat, put, tree, coin = (
    getattr(T, n) for n in "box cyl ball place hero gun brick ground group link mat put tree coin".split()
)
ARGS = sys.argv[sys.argv.index("--") + 1 :]
OUT = Path(ARGS[0])
SCALE = 0.4 if "--small" in ARGS else 1.0
ONLY = ARGS[ARGS.index("--only") + 1].split(",") if "--only" in ARGS else None
# only monsters that look dangerous: food, toys and pets make the game look like a joke
SMALL = [("reef", "Anglerfright"), ("candy", "Licorash"), ("molten", "Ashling"), ("hollow", "Pumpkrawl"), ("hollow", "Grimgrave"), ("cosmos", "Meteormite"), ("cosmos", "Crystalisk")]
LAVA = [("molten", "Ashling"), ("cosmos", "Meteormite"), ("molten", "ObsidianKnight"), ("molten", "MagmaGolem"), ("hollow", "Pumpkrawl")]
SIZE = {"Grimgrave": 0.62, "MagmaGolem": 0.6, "Anglerfright": 1.12}  # in a crowd
GHOSTS = [("hollow", n) for n in ("Pumpkrawl", "Grimgrave", "Boltbrute", "Crowbones")]


def monster(set_, name, at, turn=0.0, scale=1.0, lean=0.0):
    T.monster(set_, name, at, turn, scale * SIZE.get(name, 1), lean)


DAYSUN = ((2.6, (1, 0.96, 0.9), (42, 0, -28)), (1.4, (1, 0.95, 0.85), (-50, 0, 30)))


def shot(name, eye, look, lens, build, size=(1920, 1080), suns=DAYSUN, air=((0.75, 0.86, 1.0), 0.75), ortho=None):
    """one layer with a clear background"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    T.MATS.clear()
    T.MODELS.clear()
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = (int(v * SCALE) for v in size)
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.eevee.taa_render_samples = 32
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    back = sc.world.node_tree.nodes["Background"].inputs
    back["Color"].default_value, back["Strength"].default_value = (*air[0], 1), air[1]
    cam = link(bpy.data.objects.new("cam", bpy.data.cameras.new("cam")))
    cam.data.lens, cam.data.clip_end, cam.data.clip_start = lens, 600, 0.05
    if ortho:
        cam.data.type, cam.data.ortho_scale = "ORTHO", ortho
    cam.location = eye
    cam.rotation_euler = (Vector(look) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    bpy.context.view_layer.update()
    for energy, colour, rot in suns:
        sun = link(bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")))
        sun.data.energy, sun.data.color, sun.data.angle = energy, colour, math.radians(12)
        sun.rotation_euler = tuple(map(math.radians, rot))
    build()
    sc.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print("DONE", name)


def lamp(at, power, colour, soft=0.6):
    o = link(bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "POINT")))
    o.data.energy, o.data.color, o.data.shadow_soft_size, o.location = power, colour, soft, at


def floor(hex_, size=400):
    box((size, size, 1), (0, 0, -0.5), hex_, bevel=0, rough=0.8)


def snake(points, radii, hex_, knobs=None):
    """a tentacle through the points"""
    cu = bpy.data.curves.new("snake", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = "3D", 1.0, 6, 10
    s = cu.splines.new("NURBS")
    s.points.add(len(points) - 1)
    for p, at, r in zip(s.points, points, radii):
        p.co, p.radius = (*at, 1), r
    s.use_endpoint_u, s.order_u = True, 4
    cu.materials.append(mat(hex_, rough=0.35))
    link(bpy.data.objects.new("snake", cu))
    for at, r in knobs or ():
        ball((r, r, r), at, "FF8AD0")


def pick(who, i):
    return who[(i * 5 + i // 7) % len(who)]


# ------------------------------------------------------------------ the monsters look dangerous here: darker, glowing eyes, angry lids

plain_model = T.model
SKINS = {"arsenal", "loot", "globes"}


def eyeballs(me):
    """the round white parts of a mesh: [(faces, centre, radius)]"""
    import numpy as np

    img = me.materials[0].node_tree.nodes
    img = next((n.image for n in img if n.type == "TEX_IMAGE"), None)
    if not img:
        return []
    w, h = img.size
    px = np.empty(w * h * 4, "f")
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    root = list(range(len(me.vertices)))

    def top(i):
        while root[i] != i:
            root[i] = root[root[i]]
            i = root[i]
        return i

    # the corners are split for flat shading: the same place is the same corner
    at = {}
    for v in me.vertices:
        k = tuple(round(c, 3) for c in v.co)
        root[v.index] = at.setdefault(k, v.index)
    for f in me.polygons:
        a = top(f.vertices[0])
        for b in f.vertices[1:]:
            root[top(b)] = a
    isles = {}
    for f in me.polygons:
        isles.setdefault(top(f.vertices[0]), []).append(f.index)
    uv = me.uv_layers[0].data
    got = []
    for faces in isles.values():
        if len(faces) < 24:
            continue
        pts = np.array([me.vertices[i].co for i in {i for f in faces for i in me.polygons[f].vertices}])
        mid = (pts.max(0) + pts.min(0)) / 2
        far = np.linalg.norm(pts - mid, axis=1)
        if far.mean() < 0.14 or far.std() / far.mean() > 0.09:
            continue
        white, all_ = 0.0, 0.0
        for f in faces:
            poly = me.polygons[f]
            u = np.mean([uv[i].uv for i in poly.loop_indices], axis=0)
            c = px[int(u[1] % 1 * (h - 1)), int(u[0] % 1 * (w - 1)), :3]
            all_ += poly.area
            if c.min() > 0.62 and c.max() - c.min() < 0.22:
                white += poly.area
        if white / all_ > 0.3:
            got.append((faces, Vector(mid), float(far.mean())))
    return got


def mean_model(set_, name):
    if set_ in SKINS or name in T.MODELS:
        return plain_model(set_, name)
    import bmesh

    out = []
    for data, own in plain_model(set_, name):
        me = data.copy()
        skin = me.materials[0] = me.materials[0].copy()
        balls = eyeballs(data)
        glow = skin.copy()
        for m, eye in ((skin, False), (glow, True)):
            nt = m.node_tree
            b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            into = b.inputs["Base Color"]
            if not into.is_linked:
                continue
            src = into.links[0].from_socket
            if eye:
                mix = nt.nodes.new("ShaderNodeVectorMath")
                mix.operation, mix.inputs[1].default_value = "MULTIPLY", (1.0, 0.62, 0.02)
                nt.links.new(src, mix.inputs[0])
                nt.links.new(mix.outputs[0], into)
                nt.links.new(mix.outputs[0], b.inputs["Emission Color"])
                b.inputs["Emission Strength"].default_value = 0.9
            else:
                hsv = nt.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Saturation"].default_value, hsv.inputs["Value"].default_value = 1.08, 0.62
                nt.links.new(src, hsv.inputs["Color"])
                nt.links.new(hsv.outputs["Color"], into)
        me.materials.append(glow)
        out.append((me, own))
        for faces, mid, r in balls:
            for f in faces:
                me.polygons[f].material_index = 1
            # an angry lid: the top of a slightly bigger ball, cut off lower on the inner side
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=14, radius=r * 1.1)
            world = own @ mid
            side = 0 if abs(world.x) < r * 0.4 else (1 if world.x > 0 else -1)
            no = Vector((-0.55 * side, 0.18, 1)).normalized()
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=no * r * (0.30 if side else 0.24), plane_no=no, clear_inner=True)
            edge = [e for e in bm.edges if e.is_boundary]
            if edge:
                bmesh.ops.contextual_create(bm, geom=edge)
            lid = bpy.data.meshes.new("lid")
            bm.to_mesh(lid)
            bm.free()
            lid.materials.append(mat("17101C", rough=0.6))
            out.append((lid, Matrix.Translation(world) @ Matrix.Scale(own.to_scale().x, 4)))
    T.MODELS[name] = out
    return out


T.model = mean_model


# ------------------------------------------------------------------ the pictures


JAW = Vector((0.0, 1.35, -0.0))


def leap():
    """one huge open mouth right behind him, the crowd is only a dark carpet"""
    look_ = dict(eye=(0, -24, 9.5), look=(0, 0, 6.2), lens=33)

    def crowd():
        rnd = random.Random(2)
        for row in range(0, 9):
            for col in range(-9, 10):
                s, m = pick(SMALL, row * 17 + col + 200)
                x = (col + row % 2 * 0.5) * 5.6 + rnd.uniform(-0.5, 0.5)
                monster(s, m, (x, 13 + row * 5.0, -5 + row * 1.7), max(-40, min(40, -x * 1.5)), 1.7, 8)

    def beast():
        have = set(bpy.data.objects)
        monster("reef", "Anglerfright", (-0.4, 4.0, -1.9), -4, 4.0, -9)
        bpy.context.view_layer.update()
        for o in set(bpy.data.objects) - have:
            if "Jaw" in o.data.name:
                hinge = Matrix.Translation(JAW)
                o.matrix_world = o.matrix_world @ hinge @ Matrix.Rotation(math.radians(-20), 4, "X") @ hinge.inverted()
        lamp((1.2, 1.5, 4.5), 900, (1, 0.25, 0.2), 1.5)

    def boy():
        root = hero((0.6, -5.0, -0.2), 8, 1.02, 8, mood="shock", right=(-4.2, -8.0, 5.6), left=(5.2, -8.0, 5.4), feet=((-1.7, -1.2, 1.1), (1.5, -0.2, 0.7)), roll=12)
        bigface(root, -1)

    shot("leap_crowd", build=crowd, suns=((0.9, (0.6, 0.5, 1), (30, 0, 20)),), air=((0.35, 0.2, 0.9), 0.35), **look_)
    shot("leap_beast", build=beast, suns=((3.6, (1, 0.94, 0.9), (48, 0, -34)), (2.6, (1, 0.3, 0.25), (-55, 0, 40))), air=((0.5, 0.4, 1), 0.5), **look_)
    shot("leap_boy", build=boy, suns=((3.0, (1, 0.95, 0.88), (38, 0, -28)), (2.2, (1, 0.35, 0.2), (-60, 0, 30))), **look_)


def thousand():
    def build():
        floor("141B4A")
        rnd, n = random.Random(4), 0
        for ring in range(11):
            r = 15.5 + ring * 5.8
            count = int(math.tau * r / 6.0)
            for i in range(count):
                a = (i + ring % 2 * 0.5) / count * math.tau
                x, y = r * math.sin(a), r * math.cos(a)
                if abs(x) > 62 or y < -34:
                    continue
                s, m = pick(SMALL, n)
                n += 1
                monster(s, m, (x, y, 0), math.degrees(math.atan2(x, -y)) * -1 + 180 if False else math.degrees(-a) + 0, rnd.uniform(1.6, 1.8))
        cyl(7.6, 5.0, (0, 0, 2.5), "FF9A1A", bevel=0.4, sides=48)
        cyl(8.0, 0.9, (0, 0, 5.0), "FFE04A", bevel=0.3, sides=48, glow=0.5)
        r, l, _ = gun("GunBoomtube", (-0.6, -2.6, 8.4), (0.85, -0.5, 0.0), 1.45)
        hero((0, 0, 5.4), 14, 1.75, mood="brave", right=r, left=l)
        lamp((0, -6, 20), 9000, (1, 0.8, 0.45), 2)

    shot("thousand", (0, -58, 50), (0, 3.5, 2), 42, build, suns=((1.5, (0.75, 0.8, 1), (42, 0, -28)), (1.2, (0.6, 0.6, 1), (-50, 0, 30))), air=((0.5, 0.55, 1.0), 0.55))


def cards():
    for name, set_, model, eye in (("cards_a", "arsenal", "ArmBoomerang", (0, -7.6, 6.5)), ("cards_b", "arsenal", "ArmTurret", (3.6, -7.5, 4.6)), ("cards_c", "arsenal", "ArmBlackHole", (0, -8.2, 5.0))):
        z = {"ArmBoomerang": 0.3, "ArmTurret": 1.3, "ArmBlackHole": 1.0}[model]
        shot(name, eye, (0, 0, z), 62, lambda: put(set_, model, place((0, 0, 0), 180 + (25 if model == "ArmBoomerang" else 0))), (560, 560))

    def build():
        hero((0, 0, 0), -10, mood="happy", right=(-3.4, -1.4, 5.2), left=(3.2, -1.2, 5.6))

    shot("cards_hero", (0, -17, 5.6), (0, 0, 4.9), 62, build, (1000, 760))


def levels():
    def one(i, gun_, s, at, way, mood, big):
        def build():
            r, l, _ = gun(gun_, at, way, s)
            hero((0, 0, 0), (-8, 6, -6)[i], big, mood=mood, right=r, left=l, feet=((-0.75, 0, 0.3), (0.75, 0, 0.3)))
            if i == 2:
                for x, y, z, k in ((-2.5, -1, 0.9, 1.1), (2.6, -1, 6.3, 1.0), (-2.6, 0, 6.5, 0.9), (2.5, -1.4, 0.8, 1.2)):
                    coin((x, y, z), k)

        shot(f"levels_{i}", (0, -17, 4.2), (0, 0, 3.9), 58, build, (700, 1080))

    one(0, "GunPopper", 0.55, (-0.1, -1.7, 2.6), (0.7, -0.6, -0.4), "sad", 0.82)
    one(1, "GunBuzz", 0.95, (-0.9, -1.8, 2.2), (0.9, -0.35, 0.05), "brave", 1.0)
    one(2, "GunStarcannon", 1.3, (-1.2, -2.2, 1.3), (0.9, -0.40, 0.12), "happy", 1.12)


def shadows():
    def far():
        rnd = random.Random(8)
        for i in range(90):
            y = rnd.uniform(14, 46)
            s, m = pick(SMALL + GHOSTS, i)
            monster(s, m, (rnd.uniform(-2, 30) + y * 0.25, y, y * 0.05), 60, rnd.uniform(1.0, 1.5))
        monster("cosmos", "Nebulord", (17, 34, 0), 40, 0.85)

    def near():
        for i, (x, y, k) in enumerate(((3.6, 2, 1.1), (5.6, -1, 1.2), (7.2, 3, 1.25), (9.6, 1, 0.95), (2.4, 5, 1.0), (10.6, 4, 1.3))):
            s, m = [("hollow", "Pumpkrawl"), ("candy", "Licorash"), ("molten", "ObsidianKnight"), ("hollow", "Crowbones"), ("gardens", "Sprout"), ("gardens", "Snagroot")][i]
            monster(s, m, (x, y, 0), 70, k)

    def me():
        r, l, _ = gun("GunBoomtube", (-4.7, -1.2, 3.2), (1, -0.1, 0.04), 1.15)
        hero((-6.6, 0, 0), 62, 1.15, right=r, left=l, feet=((-0.9, 0.9, 0.3), (0.8, -1.2, 0.3)), lean=0)

    for n, b in (("shadows_far", far), ("shadows_near", near), ("shadows_hero", me)):
        shot(n, (0, -20, 3.0), (0, 0, 4.4), 34, b)


def biggun():
    def build():
        put("arsenal", "GunStarcannon", place((0.9, 0, 2.9), 66, 2.15, 0, 0) @ Matrix.Rotation(math.radians(-20), 4, "X"))
        monster("cosmos", "Crystalisk", (-5.6, -1.2, 0.7), -20, 0.72)

    shot("biggun", (-1.6, -17, 5.4), (-0.9, 0, 4.5), 42, build, suns=((3.4, (1, 0.97, 0.92), (38, 0, -40)), (2.4, (1, 0.6, 0.6), (-60, 0, 40))))


def mouth():
    def build():
        ground("35C435", "46D846", 30, 40)
        for x, y, s in ((-20, 40, 2.2), (17, 46, 2.4), (30, 38, 2.0)):
            tree((x, y, 0), s)
        r, l, _ = gun("GunFrostray", (1.2, -2.6, 3.0), (-0.05, -1, 0.20), 1.0)
        hero((0.3, 0, 0), 0, 1.0, mood="shock", right=r, left=l, feet=((-0.9, 0, 0.3), (0.9, 0.3, 0.3)))

        # the mouth, close to the camera: gums, teeth, tongue
        def at(a, k=1.0):
            return Vector((2.75 * k * math.sin(a), -10.6, 4.1 + 1.62 * k * math.cos(a)))

        n = 40
        for i in range(n):
            a = i / n * math.tau
            o = ball((1.5, 1.6, 1.5), at(a, 1.34), "A3123F", rough=0.25)
            o.scale = (1, 1, 1)
            ball((2.4, 2.0, 2.4), at(a, 1.85), "4B0A22", rough=0.4)
        teeth = 11
        for up in (1, -1):
            for i in range(teeth):
                a = (i / (teeth - 1) - 0.5) * 2.5
                a = a if up == 1 else math.pi - a
                root = at(a, 1.12)
                long = (1.15 if i % 2 == 0 else 0.8) * (1 if up == 1 else 0.72)
                import bmesh

                bm = bmesh.new()
                bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.30, radius2=0.03, depth=long)
                o = T.from_bm(bm, mat("FFF6DC", rough=0.25), (0, 0, 0), smooth=True)
                d = Vector((-0.25 * math.sin(a), -0.05, -up)).normalized()
                o.matrix_world = Matrix.Translation(root + d * long * 0.42) @ Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
        ball((2.5, 5.0, 0.7), (0.5, -10.4, 2.0), "9A4BE8", rough=0.2).rotation_euler = (0.22, 0, 0)

    shot("mouth", (0, -14.6, 4.2), (0, 0, 4.0), 25, build)


def grabbed():
    def back():
        monster("reef", "Krakhan", (6.0, 16, -2.5), -16, 1.25)

    def front():
        hero((-5.2, -2.0, 4.6), 10, 1.15, roll=-24, mood="shock", right=(-10.5, -3.6, 11.6), left=(-3.0, -3.6, 12.4), feet=((-0.7, -0.6, 0.6), (0.9, 0.5, 0.7)))
        c = Vector((-6.3, -2.0, 7.1))
        pts, rad = [(9.5, 8, -4), (7, 4, -1), (2.5, 1.5, 0.6), (-1.8, 1.5, 2.6), (-3.6, 1.7, 5.0)], [2.0, 1.75, 1.45, 1.2, 1.0]
        for i in range(15):
            a = i / 14 * math.tau * 1.55 + 0.6
            up = i / 14 * 1.5 - 0.9
            pts.append((c.x + 1.95 * math.sin(a) + up * -0.45, c.y + 1.75 * math.cos(a), c.z + up))
            rad.append(0.72 - i * 0.03)
        snake(pts, rad, "7A2BE0", [((3.4 - i * 1.35, 0.3 - i * 0.02, 0.35 + i * 0.7), 0.95 - i * 0.07) for i in range(4)])

    night = dict(suns=((1.9, (0.55, 0.75, 1), (40, 0, 40)), (2.6, (0.3, 1, 0.9), (-60, 0, -30))), air=((0.2, 0.4, 0.8), 0.45))
    shot("grabbed_back", (0, -20, 6.0), (0, 0, 7.6), 30, back, **night)
    shot("grabbed_front", (0, -20, 6.0), (0, 0, 7.6), 30, front, suns=((2.8, (1, 0.95, 0.9), (40, 0, -30)), (2.6, (0.3, 1, 0.9), (-60, 0, -30))), air=((0.5, 0.6, 1), 0.6))


def growth():
    def build():
        floor("E4E8F0")
        monster("molten", "Ashling", (-9.2, -1.5, 0), 22, 0.95)
        monster("molten", "Magmaw", (6.6, 4.5, 0), -14, 0.68)
        hero((-0.6, -2.2, 0), -150, 0.62, right=(-1.8, -1.9, 3.6), left=(0.8, -2.0, 3.6))

    shot("growth", (0, -26, 9.0), (-0.4, 0, 5.6), 34, build, air=((0.95, 0.97, 1), 0.6))


def eyes():
    def build():
        box((60, 60, 1), (0, 10, -0.5), "1A1420", bevel=0, rough=0.7)
        box((7.6, 2.2, 5.0), (3.4, -4.2, 2.5), "8A5528", bevel=0.12)
        for z in (0.7, 2.5, 4.3):
            box((7.9, 0.2, 0.7), (3.4, -5.35, z), "6B3F1C", bevel=0.05)
        for x in (0.1, 6.7):
            box((0.7, 0.3, 5.0), (x, -5.4, 2.5), "5A3416", bevel=0.05)
        hero((-3.3, -5.2, -1.6), 18, 1.0, girl=True, mood="shock", right=(-3.9, -6.9, 2.3), left=(-2.5, -6.9, 2.3))
        lamp((-2.2, -9.0, 5.2), 420, (1, 0.62, 0.28), 0.5)

    shot("eyes", (0, -16, 3.6), (0, 0, 4.3), 30, build, suns=((0.35, (0.4, 0.5, 1), (-55, 0, 20)),), air=((0.1, 0.1, 0.3), 0.12))


def rescue():
    def build():
        floor("7A2418")
        rnd = random.Random(5)
        for row in range(-5, 9):
            for col in range(-9, 10):
                x, y = (col + row % 2 * 0.5) * 6.8 + rnd.uniform(-0.7, 0.7), row * 6.3 + rnd.uniform(-0.7, 0.7)
                s, m = pick(LAVA, row * 13 + col + 300)
                monster(s, m, (x, y, 0), max(-50, min(50, -x * 3)), 1.6, 40)
        brick(4.2, 13.0, 17, 17, 14, "2E3A4C", "5C6E86", "7C90AA", base=6.0)
        hero((3.8, 10.4, 17.2), 4, 1.05, 38, girl=True, mood="shock", right=(2.0, 5.2, 18.4), left=(2.9, 5.0, 18.4))
        hero((0.4, 0.2, 13.2), -8, 1.05, -48, mood="shock", right=(-3.0, 2.4, 16.4), left=(2.4, 4.9, 18.2), feet=((-0.9, 0.5, 0.3), (0.8, -1.0, 0.6)))

    shot("rescue", (-1.0, -11.5, 36), (1.3, 6.8, 12), 30, build, suns=((2.8, (1, 0.85, 0.65), (42, 0, -28)), (1.8, (1, 0.5, 0.25), (-50, 0, 30))), air=((1, 0.75, 0.65), 0.65))


def dummies():
    look = dict(eye=(0, -19, 4.6), look=(0, 0, 4.4), lens=34)

    def red():
        for i, (x, y, z, turn, lean, k) in enumerate(((1.6, 0.6, 2.8, -40, -30, 1.35), (6.2, 1.5, 5.4, -50, 30, 1.2), (6.6, -1.5, 0.2, -40, 0, 1.15), (4.4, 7, 0, -30, 0, 1.2), (10.8, 6, 0, -40, 0, 1.4), (-10.4, 6, 0, 40, 0, 1.2), (1.2, 9, 0, -10, 0, 1.2), (-5.4, 11, 0, 20, 0, 1.2))):
            s, m = [("molten", "Ashling"), ("reef", "Anglerfright"), ("molten", "ObsidianKnight"), ("candy", "Licorash"), ("molten", "ObsidianKnight"), ("hollow", "Grimgrave"), ("hollow", "Pumpkrawl"), ("cosmos", "Meteormite")][i]
            monster(s, m, (x, y, z), turn, k, lean)

    def blue():
        hero((-5.0, 0, 1.5), 68, 1.15, 26, mood="happy", right=(-8.2, -1.6, 7.4), left=(-4.4, -2.8, 7.6), feet=((-0.5, 1.5, 1.2), (0.55, -2.5, 2.1)))

    def white():
        floor("F4F6FA")
        for i in range(-20, 21):
            box((0.10, 90, 0.04), (i * 2.4, 25, 0.02), "C9D3E4", bevel=0)
            box((96, 0.10, 0.04), (0, i * 2.4 + 25, 0.02), "C9D3E4", bevel=0)
        for x, h in ((-17, 9), (18, 13), (9, 5)):
            box((6, 6, h), (x, 24, h / 2), "E3E9F3", bevel=0.1)

    for n, b in (("dummies_white", white), ("dummies_red", red), ("dummies_blue", blue)):
        shot(n, look["eye"], look["look"], look["lens"], b, air=((0.95, 0.97, 1), 0.5 if n == "dummies_white" else 0.9), suns=((2.0, (1, 1, 1), (42, 0, -28)),) if n == "dummies_white" else DAYSUN)


def planet():
    def build():
        r = 10.0
        centre = Vector((0, 0, -6.6))
        put("globes", "GlobeGardens", Matrix.Translation(centre - Vector((0, 0, 39.8 * r / 31.5))) @ Matrix.Scale(r / 31.5, 4))
        who = [w for w in SMALL if w[1] != "Spitpod"]
        k = 0
        for tilt, step, first in ((0, 21, 42), (24, 24, 20), (46, 27, 0)):
            for i in range(int(360 / step)):
                a = first + i * step
                if tilt == 0 and (a % 360 < 36 or a % 360 > 336):
                    continue
                m = Matrix.Translation(centre) @ Matrix.Rotation(math.radians(a), 4, "Y") @ Matrix.Rotation(math.radians(tilt), 4, "X") @ Matrix.Translation((0, 0, r - 0.1))
                s, n = pick(who, k)
                k += 1
                put(s, n, m @ place((0, 0, 0), 180 + (70 if a % 360 < 180 else -70) * (0.6 if tilt else 1), 0.85 * SIZE.get(n, 1)))
        r1, l1, _ = gun("GunBoomtube", (0.2, -1.8, 5.7), (0.9, -0.35, 0.05), 0.9)
        hero((-0.3, 0, 3.5), 24, 1.0, 6, mood="shock", right=r1, left=l1, feet=((-0.7, 1.1, 0.8), (0.7, -1.0, 0.4)))

    shot("planet", (0, -40, 4), (0, 0, 1.9), 40, build, suns=((3.0, (1, 0.95, 0.85), (40, 0, -40)), (2.4, (0.7, 0.4, 1), (-60, 0, 40))), air=((0.55, 0.5, 1), 0.6))


def heap():
    def build():
        box((5.0, 5, 30), (0, 0, -1.0), "FF7A3D", bevel=0.2)
        box((6.2, 6, 1.0), (0, 0, 14.4), "FFFFFF", bevel=0.2)
        n = 0
        for row in range(4):
            reach = 5 - row * 1.25
            for side in (-1, 1):
                for i in range(int(reach) + 1):
                    x = side * (4.6 + i * 4.5 + row % 2 * 0.4)
                    if abs(x) > 5.2 + (4 - row) * 5:
                        continue
                    s, m = pick(SMALL, n)
                    n += 1
                    monster(s, m, (x, -0.5 - row * 0.1, row * 3.7), -side * 48, 1.35, 14)
        for side, z, m in ((-1, 8.6, ("molten", "ObsidianKnight")), (1, 10.2, ("reef", "Anglerfright")), (1, 6.4, ("cosmos", "Crystalisk"))):
            monster(*m, (side * 3.4, -1.6, z), -side * 60, 1.3, 24)
        hero((0, -0.5, 14.9), 0, 0.92, mood="shock", right=(-3.0, -1.6, 20.0), left=(3.0, -1.6, 20.0), feet=((-0.35, 0, 0.3), (0.35, 0, 0.3)))

    shot("heap", (0, -60, 11), (0, 0, 10.6), 50, build, ortho=42, air=((1, 1, 1), 1.05), suns=((1.8, (1, 1, 1), (50, 0, -20)),))


def grid():
    # (set, name, scale, height of the face)
    faces = (("reef", "Krakhan", 1.0, 8.6), ("hollow", "Grimgrave", 3.6, 12.6), ("molten", "Magmaw", 1.0, 13.6), ("hollow", "CountGourdula", 1.0, 11.6), ("gardens", "Snagroot", 4.4, 10.5), ("gardens", "Chompzilla", 1.0, 11.6), ("molten", "MagmaGolem", 3.6, 11.5), ("cosmos", "Nebulord", 1.0, 14.0), ("molten", "Ashling", 4.4, 12.0), ("reef", "Anglerfright", 4.0, 7.0), ("sands", "PharaohPinch", 1.0, 11.6))
    for i, (s, m, k, high) in enumerate(faces):
        shot(f"grid_{i}", (0, -46, high + 1), (0, 0, high), 92, lambda: monster(s, m, (0, 0, 0), 14 if i % 2 else -14, k), (520, 390))


def fog():
    def giant():
        monster("cosmos", "Nebulord", (0, 30, -5), 0, 1.75)

    def me():
        hero((0, -2, 0), 180, 1.0, feet=((-0.6, 0, 0.3), (0.6, 0, 0.3)), right=(1.7, -2.2, 2.0), left=(-1.7, -2.2, 2.0))
        gun("GunRanger", (1.9, -2.6, 2.1), (0.15, 0.9, -0.5), 0.8)

    shot("fog_giant", (0, -24, 3.2), (0, 0, 8.2), 30, giant)
    shot("fog_hero", (0, -20, 3.2), (0, 0, 7.4), 30, me, suns=((0.9, (0.8, 0.9, 1), (40, 0, 0)), (2.2, (0.8, 0.95, 1), (-60, 0, 0))), air=((0.6, 0.75, 0.9), 0.4))


def climb():
    def build():
        for row in range(-3, 12):
            for col in range(-3, 4):
                x = col * 3.3 + row % 2 * 1.65
                if abs(x) > 8.5:
                    continue
                box((3.2, 3, 1.9), (x + 1.5, 4.5 + (row * 7 + col * 3) % 3 * 0.10, row * 2.0), ("B8703A", "C98246", "A8622F")[(row * 3 + col) % 3], bevel=0.22)
        box((13, 3, 1.4), (1.5, 4.4, 24.6), "FFD21A", bevel=0.3)
        put("loot", "LootChestGold", place((1.6, 2.6, 25.2), 180, 2.5, -45))
        hero((0.6, 2.1, 7.6), 172, 1.25, -6, mood="brave", right=(2.7, 2.6, 17.2), left=(-1.4, 2.6, 14.8), feet=((-0.8, -0.3, 1.5), (0.8, 0, 0.2)))
        for i, (x, y, z, turn, k) in enumerate(((-4.6, 1.8, 5.6, 30, 1.3), (5.6, 1.8, 7.0, -30, 1.35), (0.2, 1.0, 2.9, 0, 1.6), (-6.6, 1.8, 2.0, 30, 1.6), (7.6, 1.6, 2.6, -30, 1.6))):
            s, m = [("molten", "ObsidianKnight"), ("reef", "Anglerfright"), ("molten", "Ashling"), ("candy", "Licorash"), ("cosmos", "Crystalisk")][i]
            monster(s, m, (x, y, z), turn, k, -28)
        lamp((1.6, -1.0, 34), 9000, (1, 0.8, 0.3), 2)

    shot("climb", (-1.0, -15.5, 0.6), (0.9, 1.0, 13.6), 19.5, build, suns=((3.0, (1, 0.82, 0.55), (58, 0, -40)),), air=((1, 0.8, 0.65), 0.75))


def bigface(root, side=1):
    """wide open eyes and mouth instead of the simple face"""
    def oval(w, h, x, z, hex_, y):
        n = 36
        o = T.flat([(w / 2 * math.cos(i / n * math.tau), h / 2 * math.sin(i / n * math.tau)) for i in range(n)], (0, 0, 0), hex_, 0.03)
        o.matrix_world = root @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(-x * 0.55, 4, "Z")

    for x in (-0.33, 0.33):
        oval(0.66, 0.74, x, 5.06, "0A0A0A", -0.93)
        oval(0.56, 0.64, x, 5.06, "FFFFFF", -0.96)
        oval(0.17, 0.20, x + 0.12 * side, 5.04, "0A0A0A", -0.99)
        b = box((0.52, 0.06, 0.11), (0, 0, 0), "5A2408", bevel=0.03)
        b.matrix_world = root @ Matrix.Translation((x * 1.05, -0.95, 5.58)) @ Matrix.Rotation(math.radians(20 if x > 0 else -20), 4, "Y")
    oval(0.74, 0.80, 0, 4.42, "0A0A0A", -0.92)
    oval(0.56, 0.32, 0, 4.23, "E0304A", -0.95)
    oval(0.50, 0.14, 0, 4.71, "FFFFFF", -0.95)


def face():
    """one face, one eye, nothing else"""

    def build():
        root = hero((-3.0, 0, -2.2), 26, 1.55, mood="shock", right=(-4.6, -2.6, 2.6), left=(0.1, -2.6, 2.6))
        bigface(root)
        monster("reef", "Anglerfright", (5.9, 4.0, -3.6), -30, 3.0)

    shot("face", (0, -14, 5.0), (0.2, 0, 4.9), 34, build, suns=((2.8, (1, 0.95, 0.9), (42, 0, -28)), (3.0, (0.3, 0.9, 1), (-50, 0, 40))))


def reveal():
    """the last boss under a sheet"""
    import numpy as np
    from mathutils.bvhtree import BVHTree

    def build():
        floor("3A3550")
        for x in range(-4, 5):
            box((0.12, 60, 0.04), (x * 5, 20, 0.02), "2C2840", bevel=0)
        box((80, 1, 40), (0, 18, 14), "4A4468", bevel=0)
        for i in range(-10, 11):
            box((0.5, 0.6, 40), (i * 3.4, 17.4, 14), "3E3859", bevel=0.05)
        at, big = Vector((4.6, 7.5, 0)), 0.60
        m = place(at, 180 - 18, big)
        put("reef", "Krakhan", m)
        trees = []
        for d, own in T.model("reef", "Krakhan"):
            mm = m @ own
            trees.append(BVHTree.FromPolygons([mm @ v.co for v in d.vertices], [p.vertices[:] for p in d.polygons]))
        n, w = 120, 22.0
        xs = np.linspace(at.x - w / 2, at.x + w / 2, n)
        ys = np.linspace(at.y - w / 2, at.y + w / 2, n)
        h = np.zeros((n, n))
        for i, x in enumerate(xs):
            for j, y in enumerate(ys):
                for t in trees:
                    hit = t.ray_cast(Vector((x, y, 40)), Vector((0, 0, -1)))[0]
                    if hit:
                        h[i, j] = max(h[i, j], hit.z)
        step = w / (n - 1)
        X, Y = np.meshgrid(xs, ys, indexing="ij")
        for _ in range(70):  # stretched like a tent: it falls only so steeply, in folds
            a = np.arctan2(Y - at.y, X - at.x)
            fall = step * (1.9 + 0.7 * np.sin(a * 13) + 0.4 * np.sin(a * 29 + 1))
            for ax in (0, 1):
                for k in (1, -1):
                    h = np.maximum(h, np.roll(h, k, ax) - fall)
        for _ in range(3):
            h = (h + np.roll(h, 1, 0) + np.roll(h, -1, 0) + np.roll(h, 1, 1) + np.roll(h, -1, 1)) / 5
        h = np.maximum(h + 0.25, 0.08)
        verts = [(X[i, j], Y[i, j], h[i, j]) for i in range(n) for j in range(n)]
        faces = []
        for i in range(n - 1):
            for j in range(n - 1):
                x, y, z = X[i, j], Y[i, j], h[i, j]
                if h[i, j] < 0.1 and h[i + 1, j + 1] < 0.1:
                    continue
                if y < at.y - 0.4 and x < at.x + 1.6 and z < 6.9 - max(0, x - at.x) * 1.4:  # pulled aside here
                    continue
                faces.append((i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1))
        me = bpy.data.meshes.new("sheet")
        me.from_pydata(verts, [], faces)
        me.materials.append(mat("D9DDE8", rough=0.3, metal=0.35))
        for p in me.polygons:
            p.use_smooth = True
        link(bpy.data.objects.new("sheet", me))
        root = hero((-6.6, -1.6, 0), 52, 1.15, mood="shock", right=(-8.6, -3.0, 6.9), left=(-4.6, -3.2, 5.0))
        bigface(root)
        lamp((3, -3, 13), 3200, (1, 0.93, 0.8), 1.5)
        lamp((1.5, 0.5, 2.2), 500, (0.7, 0.3, 1), 0.5)

    shot("reveal", (0, -20, 5.2), (0, 0, 4.9), 31, build, suns=((1.0, (0.7, 0.75, 1), (42, 0, -28)),), air=((0.5, 0.5, 0.9), 0.5))


def safe():
    """left: somebody says it is safe. Right: it is not"""

    def left():
        r, l, _ = gun("GunBoomtube", (0.2, -2.0, 2.3), (-0.75, -0.6, 0.35), 0.8)
        hero((0, 0, 0), 12, 1.0, mood="happy", right=r, left=l)

    def right():
        ground("35C435", "46D846", 30, 44)
        for x, y, z, w, h in ((-13, 62, 0, 9, 9), (14, 70, 0, 11, 12)):
            box((w, 6, h * 2), (x, y, h), "F2B632", bevel=0.3)
        root = hero((0.2, -1.0, 4.6), 10, 1.0, 18, girl=True, mood="shock", right=(-3.4, -2.6, 11.0), left=(3.8, -2.6, 11.0), feet=((-0.9, 0.9, 1.0), (0.9, -1.6, 0.9)))
        bigface(root)
        rnd = random.Random(9)
        for i in range(45):
            y = -5 + (i // 5) * 5.4
            x = (i % 5 - 2) * (4.8 + y * 0.14) + rnd.uniform(-0.8, 0.8)
            s, m = pick(SMALL, i)
            monster(s, m, (x, y, 0), max(-45, min(45, -x * 4)), rnd.uniform(1.35, 1.55), 12)

    shot("safe_a", (0, -17, 4.6), (0, 0, 4.4), 74, left, (900, 1080))
    shot("safe_b", (0, -19, 7.4), (0, 0, 6.0), 31, right, (1100, 1080))



def hide():
    """the monsters look for you and you are right here"""

    def build():
        ground("35C435", "46D846", 30, 44)
        for x, y, k in ((2, 40, 2.2), (17, 44, 2.6), (27, 38, 2.0), (-22, 46, 2.4)):
            tree((x, y, 0), k)
        box((8.4, 5, 9.6), (-6.4, 3.0, 4.8), "C9782F", bevel=0.12)
        for z in (0.7, 8.9):
            box((8.8, 5.4, 1.3), (-6.4, 3.0, z), "9A5420", bevel=0.08)
        for x in (-10.1, -2.7):
            box((1.3, 5.4, 9.6), (x, 3.0, 4.8), "A85E26", bevel=0.08)
        hero((-4.9, -2.6, -0.9), 22, 1.12, mood="happy", right=(-7.2, -4.4, 2.0), left=(-3.3, -4.6, 2.6))
        for x, y, turn, k, m in ((7.6, 7, -62, 1.35, ("molten", "ObsidianKnight")), (2.2, 13, 58, 1.3, ("reef", "Anglerfright")), (14.6, 14, 66, 1.5, ("molten", "Ashling")), (8.2, 21, 30, 1.4, ("candy", "Licorash"))):
            monster(*m, (x, y, 0), turn, k)

    shot("hide", (0, -17, 5.4), (0.4, 0, 4.6), 30, build)


def ring():
    """every monster of the game at arm's length"""

    def build():
        root = hero((0, 0, -0.4), 0, 1.1, mood="shock", right=(-1.4, -2.0, 3.4), left=(1.4, -2.0, 3.4))
        bigface(root)
        who = SMALL
        n = 13
        for row, (rx, rz, k) in enumerate(((7.4, 5.3, 1.05), (11.6, 8.6, 1.4))):
            for i in range(n):
                a = (i + 0.5 * row) / n * math.tau
                x, z = rx * math.sin(a), 4.2 + rz * math.cos(a)
                s_, m = pick(who, i + row * 6)
                monster(s_, m, (x, -0.8 - row, z - 1.7 * k), -58 * math.sin(a), k * 1.12, -14 * max(0, math.cos(a)))
        lamp((0, -5, 5), 1500, (1, 0.72, 0.35), 1)

    shot("ring", (0, -21, 4.6), (0, 0, 4.3), 34, build, suns=((1.5, (1, 0.9, 0.85), (42, 0, -28)), (2.0, (1, 0.6, 0.25), (-60, 0, 30))), air=((0.6, 0.55, 0.8), 0.45))


ALL = (hide, ring, leap, thousand, cards, levels, shadows, biggun, mouth, grabbed, growth, eyes, rescue, dummies, planet, heap, safe, grid, fog, reveal, climb, face)
OUT.mkdir(parents=True, exist_ok=True)
for make in ALL:
    if not ONLY or make.__name__ in ONLY:
        make()
