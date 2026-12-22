"""Lays 5 x 5 ground tiles with random quarter turns, like the game does, and renders them from the game camera.
    py -3 run.py floor_check.py shroom honey ...      writes out/floors/<name>.png"""
import math, os, random, sys
import bpy
from mathutils import Euler, Vector
HERE = os.path.dirname(os.path.abspath(__file__))
for name in [a for a in sys.argv[sys.argv.index("--") + 1 :] if not a.endswith(".py")]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path = os.path.join(HERE, "out", name + "_env", name.capitalize() + "Tile.blend")
    with bpy.data.libraries.load(path) as (src, dst):
        dst.objects = src.objects
    sc = bpy.context.scene
    random.seed(3)
    for o in [o for o in dst.objects if o.type == "MESH"]:
        for x in range(-2, 3):
            for y in range(-2, 3):
                c = o.copy()
                c.location = (x * 32, y * 32, 0)
                c.rotation_euler = Euler((0, 0, random.randrange(4) * math.pi / 2))
                sc.collection.objects.link(c)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    d = Vector((0, -math.cos(math.radians(57)), math.sin(math.radians(57))))
    cam.location, cam.data.angle = d * 125, math.radians(60)
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
    sc.collection.objects.link(sun)
    sun.data.energy = 2.5
    sun.rotation_euler = (0.5, 0.2, 0)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value, bg.inputs[1].default_value = (1, 1, 1, 1), 0.6
    sc.render.engine, sc.cycles.samples = "CYCLES", 16
    sc.render.resolution_x, sc.render.resolution_y = 640, 360
    sc.view_settings.view_transform = "Standard"
    sc.render.filepath = os.path.join(HERE, "out", "floors", name + ".png")
    bpy.ops.render.render(write_still=True)
