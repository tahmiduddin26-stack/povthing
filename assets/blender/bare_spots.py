"""Finds the bare patch of every globe where the real arena stands during a flight (TOPS in src/client/FlightSpace.luau).
The arena reaches 24 degrees out from the middle, so the nearest landmark must be further away than that.
Not too far from the pole, or the burger would lie on its side.

    blender -b --factory-startup -P bare_spots.py      prints lines to paste, in Roblox directions
"""

import glob
import math
import os

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
UP = 0.62  # smallest height of the spot, 1 = the pole
n = 8000
i = np.arange(n) + 0.5
polar, turn = np.arccos(1 - 2 * i / n), math.pi * (1 + 5**0.5) * i
spots = np.stack([np.cos(turn) * np.sin(polar), np.sin(turn) * np.sin(polar), np.cos(polar)], 1)
spots = spots[spots[:, 2] > UP]
for path in sorted(p for folder in ("globes", "globes_b") for p in glob.glob(os.path.join(HERE, "out", folder, "*.blend"))):
    name = os.path.basename(path)[5:-6]
    if name == "Hub":
        continue  # its plaza is on the pole
    bpy.ops.wm.open_mainfile(filepath=path)
    points = []
    for o in bpy.data.objects:
        if o.type == "MESH":
            for face in o.data.polygons:
                corners = [o.matrix_world @ o.data.vertices[v].co for v in face.vertices]
                points += corners + [sum(corners[1:], corners[0]) / len(corners)]
    points = np.array(points) - (0, 0, 40)
    r = np.linalg.norm(points, axis=1)
    high = points[r > 31.2] / r[r > 31.2][:, None]
    free = np.degrees(np.arccos(np.clip(spots @ high.T, -1, 1))).min(1)
    x, y, z = spots[free.argmax()]
    near = np.degrees(np.arccos(np.clip(points / r[:, None] @ spots[free.argmax()], -1, 1))) < 24
    print(f"\t{name} = Vector3.new({x:.3f}, {z:.3f}, {-y:.3f}), -- {free.max():.0f} free, ground {r[near].min():.1f} to {r[near].max():.1f}", flush=True)
