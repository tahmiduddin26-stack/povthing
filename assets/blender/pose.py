"""Swing test: shows finished models mid-animation, to catch gaps and clipping before they reach the game.

    py -3 run.py pose.py <set> [Name,Name]     writes out/<set>/_pose_<Name>.png

Four frames per model, from the game camera then the front: legs and arms swung 35 degrees one way, then the other way,
jaw open 25, wings 35, head turned 20, tail 25. Jaw follows Head; Extra follows its parent in PARENTS.
"""

import json
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit
from rigs import parent_of

SWING = {
    "ArmL": (35, 0, 0), "ArmR": (-35, 0, 0), "LegL": (-35, 0, 0), "LegR": (35, 0, 0), "LegBL": (35, 0, 0), "LegBR": (-35, 0, 0),
    "WingL": (0, 35, 0), "WingR": (0, -35, 0), "Head": (0, 0, 20), "Jaw": (-25, 0, 0), "Tail": (0, 0, 25), "Extra": (0, 0, 0), "Body": (0, 0, 0),
}


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :]
    s = argv[0]
    d = os.path.join(kit.OUT, s)
    names = argv[1].split(",") if len(argv) > 1 else sorted(f[:-6] for f in os.listdir(d) if f.endswith(".blend"))
    for name in names:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
        with bpy.data.libraries.load(os.path.join(d, name + ".blend")) as (src, dst):
            dst.objects = [o for o in src.objects if o.startswith(name + "__")]
        man = json.load(open(os.path.join(d, name + ".json")))
        obs = {o.name.split("__")[1].split(".")[0]: o for o in dst.objects}
        joints = {p: Vector((r["joint"][0], -r["joint"][2], r["joint"][1])) for p, r in man["pieces"].items()}
        for o in obs.values():
            sc.collection.objects.link(o)
            o.hide_render = False  # baking leaves some pieces hidden
        vs = [v.co for o in obs.values() for v in o.data.vertices]
        height, reach = max(v.z for v in vs), max(max(abs(v.x), abs(v.y)) for v in vs)
        span = max(reach * 2.6, height * 1.35)

        def local(p, sign):
            x, y, z = (math.radians(a * sign) for a in SWING[p])
            j = joints[p]
            return Matrix.Translation(j) @ Euler((x, y, z)).to_matrix().to_4x4() @ Matrix.Translation(-j)

        def world(p, sign):
            up = parent_of(name, p, man["pieces"])
            return (world(up, sign) if up else Matrix.Identity(4)) @ local(p, sign)

        w = bpy.data.worlds.new("w")
        sc.world, w.color = w, (0.20, 0.22, 0.28)
        sc.render.engine = "BLENDER_WORKBENCH"
        sh = sc.display.shading
        sh.light, sh.color_type, sh.background_type, sh.show_shadows, sh.shadow_intensity, sh.show_specular_highlight = "STUDIO", "TEXTURE", "WORLD", True, 0.25, False
        sh.show_backface_culling = True  # like Roblox
        sc.view_settings.view_transform, sc.view_settings.exposure = "Standard", 0.85
        sc.render.resolution_x = sc.render.resolution_y = 420
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        cam.data.type, cam.data.ortho_scale, cam.data.clip_end = "ORTHO", span * 1.1, 1000 * span
        sc.collection.objects.link(cam)
        sc.camera = cam
        shots = []
        for ang, turn in ((33, math.pi - 0.5), (76, math.pi - 0.75)):
            for sign in (1, -1):
                for p, o in obs.items():
                    o.matrix_world = Matrix.Rotation(turn, 4, "Z") @ world(p, sign)
                a = math.radians(ang)
                cam.location = (0, -5 * span * math.sin(a), height * 0.46 + 5 * span * math.cos(a))
                cam.rotation_euler = (a, 0, 0)
                f = os.path.join(d, f"_p{len(shots)}_{name}.png")
                sc.render.filepath = f
                bpy.ops.render.render(write_still=True)
                shots.append(f)
        kit._tile(shots, 4, os.path.join(d, f"_pose_{name}.png"))
        for f in shots:
            os.remove(f)
        print(f"KIT posed {name}")


main()
