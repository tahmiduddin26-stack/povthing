"""Finds holes in finished models. Roblox does not draw back faces, so a missing face lets you look into the model.

    py -3 run.py check_holes.py <set> [set...] [--only Name,Name]

Shoots a grid of rays from 8 game camera directions and 4 low ones. A ray that meets the inside of a surface first looks
through a hole. Prints the share of such rays per model and where the biggest hole is (Blender axes: x right, y front, z up).
"""

import math
import os
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit

GRID = 72
LIMIT = 0.0015  # share of the visible rays


def scan(obs):
    verts, faces = [], []
    names = []
    for o in obs:
        base = len(verts)
        verts += [v.co.copy() for v in o.data.vertices]
        for p in o.data.polygons:
            faces.append([base + i for i in p.vertices])
            names.append(o.name.split("__")[1].split(".")[0])
    tree = BVHTree.FromPolygons(verts, faces)
    lo = Vector([min(v[i] for v in verts) for i in range(3)])
    hi = Vector([max(v[i] for v in verts) for i in range(3)])
    mid, r = (lo + hi) / 2, (hi - lo).length / 2
    worst = {"game": (0, None), "low": (0, None)}
    for kind, pitch, yaws in (("game", 57, range(0, 360, 45)), ("low", 14, range(0, 360, 90))):
        for yaw in yaws:
            a, b = math.radians(pitch), math.radians(yaw)
            back = Vector((math.sin(b) * math.cos(a), math.cos(b) * math.cos(a), math.sin(a)))
            side = Vector((back.y, -back.x, 0)).normalized()
            up = side.cross(back)
            up = up if up.z > 0 else -up
            seen, bad = 0, []
            for i in range(GRID):
                for j in range(GRID):
                    p = mid + back * r * 2 + side * r * (2 * (i + 0.5) / GRID - 1) + up * r * (2 * (j + 0.5) / GRID - 1)
                    loc, n, idx, _ = tree.ray_cast(p, -back)
                    if loc is None:
                        continue
                    seen += 1
                    if n.dot(back) < -0.02:
                        bad.append((loc, names[idx]))
            share = len(bad) / max(seen, 1)
            if share > worst[kind][0]:
                c = sum((q[0] for q in bad), Vector()) / len(bad)
                near = min(bad, key=lambda q: (q[0] - c).length)
                worst[kind] = (share, f"{near[1]} near ({near[0].x:.1f}, {near[0].y:.1f}, {near[0].z:.1f}) seen from yaw {yaw}")
    return worst


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :]
    only = None
    if "--only" in argv:
        i = argv.index("--only")
        only = set(argv[i + 1].split(","))
        argv = argv[:i] + argv[i + 2 :]
    for s in argv:
        d = os.path.join(kit.OUT, s)
        clean = 0
        for f in sorted(os.listdir(d)):
            name = f[:-6]
            if not f.endswith(".blend") or (only and name not in only):
                continue
            bpy.ops.wm.read_factory_settings(use_empty=True)
            with bpy.data.libraries.load(os.path.join(d, f)) as (src, dst):
                dst.objects = [o for o in src.objects if o.startswith(name + "__")]
            worst = scan(dst.objects)
            notes = [f"{k} view {v[0] * 100:.1f}% {v[1]}" for k, v in worst.items() if v[0] > LIMIT]
            if notes:
                print(f"KIT HOLE {s}/{name}: " + "; ".join(notes))
            else:
                clean += 1
        print(f"KIT {s}: {clean} models without holes")


main()
