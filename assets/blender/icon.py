"""Renders one finished model as a UI picture with a clear background and the game's dark outline.
    py -3 run.py icon.py <set> <Model> <yaw> <pitch> <out.png> [size]"""
import math, os, sys
import bpy
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = [a for a in sys.argv[sys.argv.index("--") + 1 :] if not a.endswith("icon.py")]
set_, name, yaw, pitch, out = ARGS[:5]
SIZE = int(ARGS[5]) if len(ARGS) > 5 else 256
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(os.path.join(HERE, "out", set_, name + ".blend")) as (src, dst):
    dst.objects = src.objects
sc = bpy.context.scene
obs = [o for o in dst.objects if o.type == "MESH"]
for o in obs:
    sc.collection.objects.link(o)
    o.hide_render = False  # the last model of a build is saved hidden
bpy.context.view_layer.update()
for o in list(sc.objects):
    if o.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(o)
pts = [o.matrix_world @ v.co for o in obs for v in o.data.vertices]
mid = sum(pts, Vector()) / len(pts)
r = max((p - mid).length for p in pts)
a, b = math.radians(float(yaw)), math.radians(float(pitch))
d = Vector((math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)))
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
sc.collection.objects.link(cam)
cam.data.type = "ORTHO"
cam.data.ortho_scale = r * 2.05
cam.location = mid + d * r * 6
cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
sc.camera = cam
sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN"))
sc.collection.objects.link(sun)
sun.data.energy = 3
sun.rotation_euler = (d + Vector((0.3, 0.2, 0.9))).to_track_quat("Z", "Y").to_euler()
sc.world = sc.world or bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = sc.world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value, bg.inputs[1].default_value = (1, 1, 1, 1), 0.7
sc.render.engine, sc.cycles.samples = "CYCLES", 48
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = SIZE
sc.render.resolution_percentage = 100
sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
sc.render.filepath = os.path.abspath(out)
bpy.ops.render.render(write_still=True)
