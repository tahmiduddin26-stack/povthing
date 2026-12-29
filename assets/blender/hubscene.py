"""Pictures of the whole hub as it stands in src/shared/HubLayout.luau, to judge colour and overlaps before anything is uploaded.

    py -3 run.py hubscene.py            writes out/hub_spawn.png, hub_top.png and a grey copy of each
    py -3 run.py hubscene.py --floor    the same with the floor painted straight from hubfloor.py, before its tiles are baked
Uses the baked models of out/hubbase, out/hubshops, out/npcs and out/globes. Camera like the game: pitch 38, distance 52, FOV 40.
"""

import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
TEXT = open(os.path.join(HERE, "..", "..", "src", "shared", "HubLayout.luau"), encoding="utf-8").read()
SETS = ("hubland", "hubplants", "hubbase", "hubshops", "npcs", "globes")
NUM = r"(-?[\d.]+)"
cache = {}


def rx(x, y, z):
    """Roblox (x, up, z) -> Blender."""
    return Vector((x, -z, y))


def frame(x, z, yaw, y=0.0):
    return Matrix.Translation(rx(x, y, z)) @ Matrix.Rotation(math.radians(180 + yaw), 4, "Z")


def block(name):
    i = TEXT.index(f"HubLayout.{name} = ")
    return TEXT[i : TEXT.index("\n\n", i)]


def meshes(name):
    if name not in cache:
        path = next(p for p in (os.path.join(OUT, s, name + ".blend") for s in SETS) if os.path.exists(p))
        with bpy.data.libraries.load(path) as (src, dst):
            dst.objects = [o for o in src.objects if o.startswith(name + "__")]
        cache[name] = [o.data for o in dst.objects]
    return cache[name]


def put(name, m, scale=1.0):
    for me in meshes(name):
        ob = bpy.data.objects.new(name, me)
        ob.matrix_world = m @ Matrix.Scale(scale, 4)
        bpy.context.scene.collection.objects.link(ob)


def flat(name, color, glow=1.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    e, o = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value = (*color, 1)
    e.inputs[1].default_value = glow
    nt.links.new(e.outputs[0], o.inputs[0])
    return mat


def words(text, m, size, color, dy=0.0):
    """Text on a panel whose front looks along the owner's front (+Y in Blender)."""
    for k, (col, off, z) in enumerate(((color, 0.0, 0.12), ((0.01, 0.012, 0.045), 0.05 * size, 0.06))):
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.size, cu.align_x, cu.align_y, cu.offset = text, size, "CENTER", "CENTER", off
        cu.materials.append(flat("ink" if k else "text", col))
        ob = bpy.data.objects.new("t", cu)
        ob.matrix_world = m @ Matrix.Translation((0, z, dy)) @ Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
        bpy.context.scene.collection.objects.link(ob)


def panel(owner, at, tilt):
    x, y, z = at
    return owner @ Matrix.Translation((x, -z, y)) @ Matrix.Rotation(math.radians(tilt), 4, "X")


def items(name):
    pat = r'model = "(\w+)", x = %s, z = %s, yaw = %s' % (NUM, NUM, NUM)
    return [(a, float(x), float(z), float(w)) for a, x, z, w in re.findall(pat, block(name))]


def vec(text):
    return tuple(float(v) for v in re.findall(NUM, text))


WHITE, YELLOW, CREAM = (1, 1, 1), (1, 0.62, 0.03), (1, 0.88, 0.68)


def tiles():
    for i in range(5):
        for j in range(4):
            put(f"HubLand{i + 1}{j + 1}", frame(-64 + 32 * i, -48 + 32 * j, 180, -2))
    garden = open(os.path.join(HERE, "..", "..", "src", "shared", "HubGround.luau"), encoding="utf-8").read()
    for model, *v in re.findall(r'model = "(\w+)", x = %s, z = %s, y = %s, yaw = %s, scale = %s' % ((NUM,) * 5), garden):
        x, z, y, yaw, scale = map(float, v)
        put(model, frame(x, z, yaw, y), scale)


def painted():
    """One quad with the whole picture."""
    import hubfloor

    px = hubfloor.paint(10)[::-1]
    h, w = px.shape[:2]
    img = bpy.data.images.new("floor", w, h)
    img.pixels.foreach_set(np.dstack([px, np.ones((h, w), dtype=np.float32)]).ravel())
    img.update()
    img.pack()
    bpy.ops.mesh.primitive_plane_add(size=1)
    ob = bpy.context.object
    ob.scale = (160, 128, 1)
    mat = bpy.data.materials.new("floor")
    mat.use_nodes = True
    t = mat.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = img
    mat.node_tree.nodes.active = t
    ob.data.materials.append(mat)


def build(draft):
    if draft:
        painted()
    else:
        tiles()
    for i in range(10):
        put("HubEdge", frame(-72 + 16 * i, 62.45, 0))
        put("HubEdge", frame(-72 + 16 * i, -62.45, 180))
    for i in range(8):
        put("HubEdge", frame(78.45, -53.3 + 15.2 * i, 90))
        put("HubEdge", frame(-78.45, -53.3 + 15.2 * i, -90))
    shops = re.findall(r'menu = "(\w+)", model = "(\w+)", x = %s, z = %s, yaw = %s, sign = \{ at = v3\(([^)]*)\), size = v2\(([^)]*)\), tilt = %s' % (NUM, NUM, NUM, NUM), block("shops"))
    where = {}
    for menu, model, x, z, yaw, at, size, tilt in shops:
        m = where[menu] = frame(float(x), float(z), float(yaw))
        put(model, m)
        words(menu.upper(), panel(m, vec(at), float(tilt)), vec(size)[1] * 0.95, YELLOW)
        words(menu.upper(), panel(m, (0, 0.16, -9), 90), 3.2, WHITE)
    for name in ("props", "boards", "dummies"):
        for model, x, z, yaw in items(name):
            put(model, frame(x, z, yaw))
    for title, x, z, yaw in re.findall(r'model = "(\w+)", title = "\w+", x = %s, z = %s, yaw = %s' % (NUM, NUM, NUM), block("npcs")):
        put(title, frame(float(x), float(z), float(yaw)))
    for model, shop in re.findall(r'model = "(\w+)", title = "\w+", shop = "(\w+)"', block("npcs")):
        put(model, where[shop] @ Matrix.Translation((0, 1.6, 0.4)))
    for x, z in re.findall(r"\{ x = %s, z = %s \}" % (NUM, NUM), block("trampolines")):
        put("HubTrampoline", frame(float(x), float(z), 0))
    for k, (x, z) in enumerate(re.findall(r"\{ x = %s, z = %s \}" % (NUM, NUM), block("pads"))):
        m = frame(float(x), float(z), 0)
        put("HubDropPad", m)
        p = panel(m, (0, 6.7, 6.42), 20)
        words("PLAY WITH FRIENDS", p, 1.45, WHITE, 1.05)
        words("STEP ON TOGETHER", p, 1.0, YELLOW, -0.55)
        words("0/4", p, 0.8, WHITE, -1.6)
    b = block("portal")
    x, z = (float(re.search(r"\b%s = %s" % (k, NUM), b).group(1)) for k in "xz")
    m = frame(x, z, 0)
    put("HubPortal", m)
    sign = vec(re.search(r"sign = \{ at = v3\(([^)]*)\)", b).group(1))
    p = panel(m, sign, 24)
    words("PLAY", p, 2.3, WHITE, 0.45)
    words("GARDENS", p, 0.95, YELLOW, -1.05)
    gx, gy, gz = vec(re.search(r"globe = v3\(([^)]*)\)", b).group(1))
    k = float(re.search(r"globeScale = %s" % NUM, b).group(1))
    put("GlobeGardens", m @ Matrix.Translation((gx, -gz, gy - 40 * k)), k)
    mx, my, mz = vec(re.search(r"mouth = \{ at = v3\(([^)]*)\)", b).group(1))
    for r, col, off in ((1.0, (1, 0.36, 0.02), 0), (0.72, (1, 0.7, 0.08), 0.06), (0.4, (1, 0.95, 0.7), 0.12)):
        bpy.ops.mesh.primitive_circle_add(vertices=32, radius=1, fill_type="NGON")
        ob = bpy.context.object
        ob.data.materials.append(flat("swirl", col))
        ob.matrix_world = m @ Matrix.Translation((mx, -mz + off, my)) @ Matrix.Rotation(-math.pi / 2, 4, "X") @ Matrix.Diagonal((4.9 * r, 2.5 * r, 1, 1))
    for x, z in re.findall(r"v2\(%s, %s\)" % (NUM, NUM), block("arrows")):
        put("HubArrow", frame(float(x), float(z), 180))
    s = re.search(r"x = %s, z = %s" % (NUM, NUM), block("spawn"))
    return float(s.group(1)), float(s.group(2))


def shoot(name, cam_m, fov, size, ortho=None):
    sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.data.clip_end = 2000
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle = math.radians(fov)
    if ortho:
        cam.data.type, cam.data.ortho_scale = "ORTHO", ortho
    cam.matrix_world = cam_m
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = size
    path = os.path.join(OUT, name + ".png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    a = np.empty(im.size[0] * im.size[1] * 4, dtype=np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(-1, 4)
    a[:, :3] = (a[:, :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32))[:, None]
    im.pixels.foreach_set(a.ravel())
    im.filepath_raw = os.path.join(OUT, name + "_grey.png")
    im.file_format = "PNG"
    im.save()


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    draft = "--floor" in args
    if draft:
        args.remove("--floor")
    x, z = build(draft)
    put("NpcPip", frame(x, z, 180))  # stands in for the player
    sc = bpy.context.scene
    world = bpy.data.worlds.new("w")
    sc.world = world
    world.color = (0.05, 0.03, 0.2)
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.background_type = "FLAT", "TEXTURE", "WORLD"
    sh.show_backface_culling = True
    sc.display.render_aa = "8"
    sc.view_settings.view_transform = "Standard"
    name = "hub_floor" if draft else "hub"
    eye = [float(v) for v in args[0].split(",")] if args else [x, z]
    pitch, far = math.radians(38), 52
    at = rx(eye[0], 3, eye[1]) + Vector((0, -far * math.cos(pitch), far * math.sin(pitch)))
    shoot(name + "_spawn" if not args else name + "_view", Matrix.Translation(at) @ Matrix.Rotation(math.pi / 2 - pitch, 4, "X"), 40, (1600, 900))
    if not args:
        shoot(name + "_top", Matrix.Translation((0, 0, 200)), 40, (1500, 1200), 134)
    print("KIT hub pictures done")


main()
