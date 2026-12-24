"""Mean colour of every arena floor tile seen from above (TINTS in src/shared/GroundColors.luau). Run it again after painting a tile.

    blender -b --factory-startup -P floor_tints.py      prints lines to paste
"""

import glob
import os

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

HERE = os.path.dirname(os.path.abspath(__file__))
HALF, STEPS = 16, 64  # a tile is 32 wide

for path in sorted(glob.glob(os.path.join(HERE, "out", "*_env", "*Tile.blend"))):
    bpy.ops.wm.open_mainfile(filepath=path)
    image = bpy.data.images.load(path[:-6] + "_tex.png")
    w, h = image.size
    pixels = np.array(image.pixels[:]).reshape(h, w, 4)
    corners, faces, uvs = [], [], []
    for o in bpy.data.objects:
        if o.type == "MESH" and "__" in o.name:
            first, uv = len(corners), o.data.uv_layers.active.data
            corners += [o.matrix_world @ v.co for v in o.data.vertices]
            o.data.calc_loop_triangles()
            for t in o.data.loop_triangles:
                faces.append([first + v for v in t.vertices])
                uvs.append([Vector((*uv[loop].uv, 0)) for loop in t.loops])
    tree, seen = BVHTree.FromPolygons(corners, faces), []
    for i in range(STEPS * STEPS):
        x, y = ((k + 0.5) / STEPS * 2 * HALF - HALF for k in divmod(i, STEPS))
        at, _, face, _ = tree.ray_cast(Vector((x, y, 200)), Vector((0, 0, -1)))
        if at:
            u = barycentric_transform(at, *[corners[v] for v in faces[face]], *uvs[face])
            c = pixels[int(u.y % 1 * h) % h, int(u.x % 1 * w) % w, :3]
            seen.append(np.where(c < 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4))  # light adds up in linear colours
    c = np.mean(seen, 0)
    c = np.where(c < 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    print(f"\t{os.path.basename(path)[:-10]} = Color3.fromHex(\"{''.join('%02X' % int(x * 255 + 0.5) for x in c)}\"),", flush=True)
