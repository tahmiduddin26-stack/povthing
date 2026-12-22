"""Measures the standing tops of the landmarks on the baked mesh and writes src/shared/Landmarks/<Id>.luau.

    py -3 run.py landmarks_c_check.py [LandmarkSwamp ...]

For every declared top: 9 x 9 rays down (corners included) must land within 0.3 of one height, nothing may hang lower than
9 studs above it (no collision box either), it is at least 7 x 7, and it can be reached from the floor or another top (9 up, 7 across). No file is written
for a model that fails.

THIN gives the underside of tops that overhang. BLOCKS are collision boxes for big parts nobody is meant to stand on: every
sampled point of their sides must be inside the mesh or at most SLACK outside it."""

import json
import os
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
SET = os.path.join(HERE, "out", "landmarks_c")
DEST = os.path.normpath(os.path.join(HERE, "..", "..", "src", "shared", "Landmarks"))
DOWN = Vector((0, 0, -1))
N = 9
TEXT = {
    "Swamp": "Standing tops of the witch's tree house: stump, cauldron, toadstool, deck, lookout.",
    "Wreck": "Standing tops of the broken pirate ship: crate, bow and stern decks, crow's nest.",
    "Sundae": "Standing tops of the giant sundae: cookie and wafer ways up, the glass, the waffle disc.",
    "Forge": "Standing tops of the clockwork tower: anvil, gears, furnace, tower gear.",
    "Sunken": "Standing tops of the drowned temple: altar, column stump, podium, fallen column bridge, roof.",
    "Jungle": "Standing tops of the carnivorous plant: leaves, pitchers, the tongue.",
    "Station": "Standing tops of the launch pad: pad, control block, fuel tanks, gantry.",
    "Cosmos": "Standing tops of the saucer crash: sawn-off crystals and the saucer hatch.",
}

SLACK = 0.75
# step number in the model script (from 1) -> underside of its slab; without it the step is solid down to the floor
THIN = {
    "Swamp": {1: 12.6, 4: 9.4, 5: 18.9},
    "Wreck": {6: 20.2},
    "Sundae": {1: 11.4, 2: 19.4},
    "Sunken": {2: 15.4},
    "Jungle": {1: 15.6, 2: 3.2, 3: 9.6},
    "Station": {3: 16.6},
    "Cosmos": {1: 12.0},
}
# x, y, bottom, top, half x, half y (Blender axes)
BLOCKS = {
    "Swamp": [(-8.2, -9, 0, 12.6, 4.2, 4.2), (-8, -13.2, 12.6, 14.3, 10.8, 6.8), (-9.5, -14, 14.3, 18.8, 5, 3.9), (-9.5, -14, 18.8, 20.2, 5.6, 4.6), (-9.2, -14.2, 20.2, 23, 2.3, 1.9),
              (9.6, 10.2, 1.6, 7.6, 5.8, 5.8), (15.6, -3.4, 0, 9.4, 2, 2), (10.8, -15, 0, 18.9, 1.8, 1.8)],
    "Wreck": [(-10.2, 0, 1.5, 7.1, 9.8, 6), (9.4, 0, 1.2, 5, 3.8, 6), (3.4, 0, 0, 20.2, 0.8, 0.8)],
    "Sundae": [(0, -6.8, 0, 2.4, 6.4, 6.4), (0, -6.8, 2.4, 6, 3.6, 3.6), (0, -6.8, 6, 10.6, 6, 6), (0, -6.8, 10.6, 14.8, 7.7, 7.7), (5.6, -12.6, 14.8, 19.2, 3.3, 3.3), (5.6, -12.6, 19.2, 24, 1.1, 1.1),
               (-5.4, -12.4, 14.8, 19.4, 3, 3), (0.6, 15.4, 0, 4, 1.9, 1.9)],
    "Forge": [(0, -6.5, 0, 19.8, 4.9, 4.9), (0, -6.5, 0, 19.8, 6.6, 3), (0, -6.5, 0, 19.8, 3, 6.6)],
    "Sunken": [(-8.6, -13, 0, 4.7, 11.9, 7.4), (-8.6, -13.9, 4.7, 15.2, 8.9, 5.2), (-8.6, -13.3, 15.2, 17.7, 12, 7.7), (-13.6, -13.3, 17.7, 21, 4, 4), (-13.6, -13.3, 21, 23.4, 2.2, 2.2),
               (12.6, -17.2, 0, 11, 5.8, 0.7)],
    "Jungle": [(0, -8, 0, 14.6, 3.4, 3.4), (0, -8, 14.6, 17.6, 5.8, 5.8), (0, -17.2, 17.6, 21.4, 5.6, 0.9), (-12.6, 13.2, 0, 3.2, 2, 2), (-15.2, 0.6, 0, 9.6, 2, 2)],
    "Station": [(0, 0, 0, 2.75, 19.6, 8), (0, 0, 0, 2.75, 8, 19.6), (0, 0, 0, 2.75, 13.8, 13.8), (2.4, -6.4, 2.75, 6.4, 2.2, 2.2), (2.4, -6.4, 6.4, 18.4, 3.1, 3.1), (2.4, -6.4, 18.4, 22, 1.8, 1.8),
                (-14.6, -9.6, 2.75, 16.6, 3.7, 3.7), (-5.8, -9.6, 17, 18, 3.6, 2)],
    "Cosmos": [(0.4, -5.7, 6, 12, 4, 4), (0, -4.4, 3.8, 7.2, 6.4, 4.4)],
}


def outside(tree, p):
    """How far p is outside the mesh, 0 = inside (two of three level rays leave the mesh more often than they enter)."""
    votes = 0
    for d in (Vector((0.83, 0.55, 0.04)), Vector((-0.71, 0.69, 0.05)), Vector((0.12, -0.99, 0.03))):
        d, o, n = d.normalized(), p.copy(), 0
        while True:
            hit, normal, _, _ = tree.ray_cast(o, d)
            if hit is None:
                break
            n += 1 if normal.dot(d) > 0 else -1
            o = hit + d * 1e-4
        votes += n > 0
    return 0.0 if votes > 1 else tree.find_nearest(p)[3]


def block_check(tree, b):
    x, y, z0, z1, hx, hy = b
    worst, far, count, out = 0.0, None, 0, 0
    for i in range(5):
        z = z0 + 0.2 + (z1 - z0 - 0.4) * i / 4
        if z < 0.7:
            continue  # ground plates have no sole
        for k in range(24):
            t = -1 + 2 * (k % 6) / 5
            px, py = ((t, -1), (1, t), (t, 1), (-1, t))[k // 6]
            p = Vector((x + hx * px, y + hy * py, z))
            d = outside(tree, p)
            count, out = count + 1, out + (d > 0)
            if d > worst:
                worst, far = d, p
    return worst, far, out / max(count, 1)


def num(v):
    return f"{round(v, 2):g}"


def gap(a, b):
    return max(abs(a[0] - b[0]) - a[3] - b[3], abs(a[1] - b[1]) - a[4] - b[4], 0)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :]
    names = argv or ["Landmark" + k for k in TEXT]
    for name in names:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        with bpy.data.libraries.load(os.path.join(SET, name + ".blend")) as (src, dst):
            dst.objects = [o for o in src.objects if o.startswith(name + "__")]
        verts, faces = [], []
        for o in dst.objects:
            base = len(verts)
            verts += [v.co.copy() for v in o.data.vertices]
            faces += [[base + i for i in p.vertices] for p in o.data.polygons]
        tree = BVHTree.FromPolygons(verts, faces)
        lo = [min(v[i] for v in verts) for i in range(3)]
        hi = [max(v[i] for v in verts) for i in range(3)]
        steps, bad = json.load(open(os.path.join(SET, name + "_steps.txt"))), []
        out = []
        for i, (x, y, top, hx, hy) in enumerate(steps):
            tag = f"step {i + 1} at ({x}, {y}, {top})"
            zs = []
            for a in range(N):
                for b in range(N):
                    p = Vector((x + hx * (2 * a / (N - 1) - 1), y + hy * (2 * b / (N - 1) - 1), 0))
                    hit = tree.ray_cast(Vector((p.x, p.y, top + 8.99)), DOWN)[0]  # starts under anything 9 above
                    zs.append(hit.z if hit else -99)
                    if not hit or abs(hit.z - top) > 0.3:
                        bad.append(f"{tag}: ray at ({p.x:.1f}, {p.y:.1f}) lands on {hit.z if hit else 'nothing'}")
            zs.sort()
            z = zs[len(zs) // 4]  # the deck itself, not the paint on it
            out.append([x, y, z, hx, hy])
            if min(hx, hy) < 3.5:
                bad.append(f"{tag}: smaller than 7 x 7")
            print(f"KIT   {name} {tag}: {2 * hx:g} x {2 * hy:g}, measured {z:.2f}, spread {zs[0]:.2f} to {zs[-1]:.2f}")
        key = name[len("Landmark") :]
        thin, blocks = THIN.get(key, {}), BLOCKS.get(key, [])
        for i, s in enumerate(out):
            s.append(thin.get(i + 1))
        for b in blocks:
            worst, far, share = block_check(tree, b)
            line = f"block {b}: {share * 100:.0f}% of samples outside, at most {worst:.2f}" + (f" near ({far.x:.1f}, {far.y:.1f}, {far.z:.1f})" if far else "")
            print("KIT   " + line)
            if worst > SLACK:
                bad.append(line)
        for i, s in enumerate(out):
            worst, far, share = block_check(tree, (s[0], s[1], s[5] or 0, s[2], s[3], s[4]))
            print(f"KIT   box of step {i + 1}: {share * 100:.0f}% of samples outside, at most {worst:.2f}" + (f" near ({far.x:.1f}, {far.y:.1f}, {far.z:.1f})" if far else ""))
        solids = [(f"block {b}", *b) for b in blocks] + [(f"step {i + 1}", s[0], s[1], s[5] or 0, s[2], s[3], s[4]) for i, s in enumerate(out)]
        for tag, x, y, z0, z1, hx, hy in solids:
            for i, s in enumerate(out):
                if abs(x - s[0]) < hx + s[3] - 1e-6 and abs(y - s[1]) < hy + s[4] - 1e-6 and z1 > s[2] + 0.01 and z0 < s[2] + 9 and tag != f"step {i + 1}":
                    bad.append(f"{tag} is in the 9 studs above step {i + 1}")
        reached = [s for s in out if s[2] <= 9]
        while True:
            more = [s for s in out if s not in reached and any(s[2] - r[2] <= 9 and gap(s, r) <= 7 for r in reached)]
            if not more:
                break
            reached += more
        bad += [f"top at {s[:3]} cannot be reached" for s in out if s not in reached]
        size = [round(h - l, 1) for l, h in zip(lo, hi)]
        if max(size[:2]) > 46.5 or hi[2] > 26.3 or abs(lo[2]) > 0.1:
            bad.append(f"size {size}, z from {lo[2]:.2f} to {hi[2]:.2f}")
        print(f"KIT {name}: size {size}, x {lo[0]:.1f}..{hi[0]:.1f}, y {lo[1]:.1f}..{hi[1]:.1f}, {len(out)} tops, " + ("OK" if not bad else f"{len(bad)} PROBLEMS"))
        for b in bad[:14]:
            print("KIT   ! " + b)
        if bad:
            continue
        os.makedirs(DEST, exist_ok=True)
        low = lambda b: f", bottom = {num(b)}" if b else ""
        rows = "".join(f"\t\t{{ x = {num(x)}, z = {num(-y if y else 0)}, top = {num(z)}, half = {num(hx)}, halfZ = {num(hy)}{low(b)} }},\n" for x, y, z, hx, hy, b in sorted(out, key=lambda s: s[2]))
        solid = "".join(f"\t\t{{ x = {num(x)}, z = {num(-y if y else 0)}, bottom = {num(z0)}, top = {num(z1)}, half = {num(hx)}, halfZ = {num(hy)} }},\n" for x, y, z0, z1, hx, hy in blocks)
        with open(os.path.join(DEST, key + ".luau"), "w", newline="\n") as f:
            f.write(f"--!strict\n-- {TEXT[key]} Measured on the model, at turn 0.\nreturn {{\n\tsteps = {{\n{rows}\t}},\n\tblocks = {{\n{solid}\t}},\n}}\n")


main()
