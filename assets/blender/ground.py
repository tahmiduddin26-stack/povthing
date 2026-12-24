"""The painted patches on every planet's ground: flat shapes without colour, client/Game/GroundTones tints them.

    py -3 run.py ground.py      writes out/ground.glb, out/ground.json and out/ground_sheet.png

Every model has two pieces, one inside the other like paper cuts: Body is the whole patch, Extra its middle.
A speck far below makes each mesh a deep box: Roblox draws see-through things from far to near by their middle,
so the patches always come before shadows, rings and warnings and never tint them.
"""

import json
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
WIDE, CELLS = 440, 170
DOWN = -1500


def noise(seed, waves, n=CELLS + 1):
    """Smooth hills, `waves` of them over the ground, 0 to 1, evenly spread."""
    big = 256
    f = np.fft.fft2(np.random.default_rng(seed).normal(size=(big, big)))
    k = np.hypot(*np.meshgrid(np.fft.fftfreq(big) * big, np.fft.fftfreq(big) * big))
    v = np.real(np.fft.ifft2(f * np.exp(-((k / waves) ** 2))))
    order = np.empty(big * big)
    order[np.argsort(v, axis=None)] = np.linspace(0, 1, big * big)
    order, at = order.reshape(big, big), np.linspace(0, big - 1, n)
    i = np.minimum(at.astype(int), big - 2)
    t = at - i
    rows = order[i] * (1 - t)[:, None] + order[i + 1] * t[:, None]
    return rows[:, i] * (1 - t) + rows[:, i + 1] * t


def flat(name, field, level, z):
    """Everything where the field is above the level, cut smoothly (marching squares)."""
    n = field.shape[0]
    x = np.linspace(-1, 1, n)
    border = np.maximum(abs(x)[:, None], abs(x)[None, :])
    field = field - np.clip((border - 0.9) / 0.1, 0, 1) * 1.2 - level  # patches end by themselves before the rim
    bm, known = bmesh.new(), {}

    def vert(key, p):
        if key not in known:
            known[key] = bm.verts.new((p[0], p[1], z))
        return known[key]

    step = WIDE / (n - 1)
    for i in range(n - 1):
        for j in range(n - 1):
            ring = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            vals = [field[c] for c in ring]
            if max(vals) <= 0:
                continue
            face = []
            for a in range(4):
                p, q, u, w = ring[a], ring[(a + 1) % 4], vals[a], vals[(a + 1) % 4]
                if u > 0:
                    face.append(vert(p, (p[0] * step - WIDE / 2, p[1] * step - WIDE / 2)))
                if (u > 0) != (w > 0):
                    t = u / (u - w)
                    face.append(vert(tuple(sorted((p, q))), ((p[0] + (q[0] - p[0]) * t) * step - WIDE / 2, (p[1] + (q[1] - p[1]) * t) * step - WIDE / 2)))
            if len(set(face)) >= 3:
                bm.faces.new(face)
    bm.normal_update()
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(7), verts=bm.verts, edges=bm.edges)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    bm.faces.new([bm.verts.new((a, b, DOWN)) for a, b in ((0, 0), (0.05, 0), (0, 0.05))])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def hills(a, b):
    return noise(a, 6) * 0.88 + noise(b, 20) * 0.12


way = 1 - abs(noise(12, 4) * 0.92 + noise(13, 18) * 0.08 - 0.5) * 2
isles = noise(14, 11)
MODELS = {
    "GroundShade": [(hills(5, 6), 0.56), (hills(5, 6), 0.72)],
    "GroundSecond": [(hills(31, 32), 0.6), (hills(31, 32), 0.77)],
    "GroundWays": [(np.maximum(way - 0.8, (isles - 0.85) * 1.4), 0), (np.maximum(way - 0.905, (isles - 0.93) * 1.4), 0)],
}

bpy.ops.wm.read_factory_settings(use_empty=True)
manifest = {}
for model, levels in MODELS.items():
    pieces, tris = {}, 0
    for piece, (field, level), z in zip(("Body", "Extra"), levels, (0, 0.01)):
        ob = flat(f"{model}__{piece}", field, level, z)
        vs = [v.co for v in ob.data.vertices]
        lo, hi = (Vector([f(v[i] for v in vs) for i in range(3)]) for f in (min, max))
        c, size = (lo + hi) / 2, hi - lo
        tris += len(ob.data.polygons)
        pieces[piece] = {"size": [round(size.x, 3), round(size.z, 3), round(size.y, 3)], "center": [round(c.x, 3), round(c.z, 3), round(-c.y, 3)], "joint": [0, 0, 0]}
        ob.data.transform(Matrix.Rotation(math.pi, 4, "Z"))  # Roblox's importer turns it back, as in kit.pack
    manifest[model] = {"pieces": pieces, "tris": tris}
    print("GROUND", model, tris, "tris", pieces["Body"]["size"])
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "ground.glb"), export_format="GLB", export_apply=True, export_yup=True)
with open(os.path.join(OUT, "ground.json"), "w") as f:
    json.dump(manifest, f)

if "--nosheet" not in sys.argv:
    sc = bpy.context.scene
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    cam.data.type, cam.data.ortho_scale, cam.location = "ORTHO", WIDE * 3.1, (WIDE, 0, 50)
    cam.data.clip_end = 100
    sc.camera = cam
    for k, model in enumerate(MODELS):
        for ob in [o for o in sc.objects if o.name.startswith(model)]:
            ob.location.x = k * WIDE
            mat = bpy.data.materials.new(ob.name)
            mat.diffuse_color = (0.02, 0.18, 0.08, 1) if ob.name.endswith("Body") else (0.01, 0.06, 0.05, 1)
            ob.data.materials.append(mat)
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light, sc.display.shading.color_type = "FLAT", "MATERIAL"
    sc.render.resolution_x, sc.render.resolution_y = 1500, 500
    sc.render.filepath = os.path.join(OUT, "ground_sheet.png")
    bpy.ops.render.render(write_still=True)
