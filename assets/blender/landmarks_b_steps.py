"""Measures the standing tops of the landmarks_b models on the baked mesh and writes src/shared/Landmarks/<Id>.luau.

    py -3 run.py landmarks_b_steps.py [--only Diner,Bone] [--draft]     --draft reads nothing baked: it only checks, writes nothing

A step fails if any of its 13 x 13 rays from above misses the flat top (corners and centre included), if it is smaller than 7 x 7,
if something hangs lower than 9 studs over it, if the body below it is open, or if it cannot be reached by jumps of at most 9 up.
Blocks are solid boxes for big parts nobody stands on. They fail if they stick out of the model or into the 9 studs above a step."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

DST = os.path.join(HERE, "..", "..", "src", "shared", "Landmarks")
SRC = os.path.join(HERE, "out", "landmarks_b")

# planned tops in Blender axes: x, y (front is +y), height, half width on x, half width on y
STEPS = {
    "Diner": [(-15.6, 16.2, 6, 3.7, 3.7), (3.6, 16, 5.6, 3.8, 3.8), (-16.8, 6.4, 12, 3.7, 3.7), (15.6, 11.4, 13, 3.9, 3.9), (-13.6, -3.2, 17.2, 3.7, 3.7), (4, -5, 22.1, 7.2, 7.2)],
    "Bone": [(12.4, 17.4, 6.3, 3.6, 3.6), (-15.8, 7.8, 5.4, 3.7, 3.7), (-15.6, -3, 11.2, 3.7, 3.7), (12.4, 6.2, 13.1, 3.8, 3.8), (-6, -11, 17.6, 3.8, 3.8), (14.6, -3.4, 18.4, 3.7, 3.7), (6, -11.4, 24, 3.8, 3.8)],
    "Glacier": [(-14.6, 13.4, 6.6, 3.7, 3.7), (0.4, -0.2, 6.7, 6.4, 3.5), (-0.6, 8.6, 8, 7, 3.9), (-14.4, -3.6, 15.6, 4.1, 4.1), (14.2, -7, 16.6, 4, 4), (-0.6, -11.6, 24, 4.5, 4.5)],
    "Molten": [(-2.0, 16.28, 5, 3.8, 3.8), (-14.62, 6.51, 8, 3.8, 3.8), (13.26, 8.95, 11, 3.8, 3.8), (-12.6, -8.5, 16, 3.8, 3.8), (13.91, -5.62, 17, 3.8, 3.8), (0, 0, 24.6, 4, 4)],
    "Cocoa": [(-14, 14.4, 6, 4, 4), (15.2, 14.4, 5.5, 3.6, 3.6), (16, 2.6, 12, 3.7, 3.7), (-15.4, 1.8, 13, 3.6, 3.6), (14.6, -11.8, 18.9, 3.9, 3.9), (-11.8, -10.6, 18.4, 4.1, 4.1), (2, -2.6, 25, 4.9, 4.9)],
    "Arcade": [(-1.6, 14.8, 4.6, 3.6, 3.6), (0, -0.8, 9, 10.5, 4.6), (-15.4, 11.6, 10.5, 3.7, 3.7), (-16, -1, 16.8, 3.7, 3.7), (14.4, 13, 17.2, 3.5, 3.5), (0, -14.4, 25.2, 10, 6.2)],
    "Reef": [(0, 10.2, 5.7, 5, 3.9), (15.4, 3, 10.2, 3.6, 3.6), (-15.4, 2.4, 11, 3.8, 3.8), (-15.4, -11.6, 17, 3.7, 3.7), (15.2, -11.6, 18.2, 3.7, 3.7), (-0.4, -11.6, 24.6, 4.5, 4.5)],
    "Picnic": [(-13.6, 13.4, 6.4, 4.7, 4.5), (13.8, 11.4, 8.2, 3.9, 3.9), (-15.4, -2.6, 14, 3.7, 3.7), (0, -7.2, 13, 5.8, 7.4), (12.6, -8, 22, 4.6, 4.6)],
}
# steps that overhang: height their solid part starts at
BOTTOMS = {"Arcade": {5: 8.6, 6: 20.6}, "Reef": {3: 8.8, 6: 15.2}}
# solid boxes: x, y, bottom, top, half width on x, half width on y
BLOCKS = {
    "Diner": [(4, -5, 0, 17.4, 12, 5), (4, -5, 0, 17.4, 5, 12), (4, -5, 0, 19, 9, 9), (-15, 1.6, 0, 8, 5.4, 8.8)],
    "Bone": [(12.4, 11.8, 0, 6, 4, 2.4), (0.4, -10.4, 0, 13, 3.9, 3.9), (11.6, -8, 0, 14, 3, 3), (-11.4, -8.2, 0, 9, 3.1, 3.1), (1.5, -10, 0, 10, 12, 3)],
    "Glacier": [(0, -2.6, 0, 6.5, 10.4, 7.6), (-9.2, -18.5, 0, 16, 1.6, 1.6), (8.2, -18.7, 0, 14, 1.4, 1.4), (-14.2, -16.9, 0, 7, 0.9, 0.6), (13.4, -18, 0, 8, 1, 1), (14.2, 1.5, 0, 12, 2.9, 2.4), (14.2, 6.4, 0, 8.6, 2.9, 2.5), (14.2, 11.4, 0, 5, 2.9, 2.5), (14.2, 15.9, 0, 2, 2.9, 2)],
    "Molten": [(0, 0, 0, 5, 7.2, 7.2), (0, 0, 0, 12, 5.8, 5.8), (0, 0, 0, 23, 4.9, 4.9), (0, 0, 0, 10, 7.6, 3.6), (0, 0, 0, 10, 3.6, 7.6), (0, 0, 0, 22, 6, 2.8), (0, 0, 0, 22, 2.8, 6), (-8.4, 11.2, 12.3, 14.6, 1.3, 1.3), (0, -14, 12.3, 14.6, 1.3, 1.3), (13.95, 1.2, 12.3, 14.6, 1.3, 1.3), (16.6, 0, 0, 10.2, 1.6, 1.6), (9.8, 14.6, 0, 6.5, 1.6, 1.6), (-9.4, -13.9, 0, 9.6, 1.6, 1.6)],
    "Cocoa": [(2, -2.6, 0, 15.4, 6, 6), (2, -2.6, 4.2, 7, 10, 4.4), (2, -2.6, 4.2, 7, 4.4, 10), (2, -2.6, 4.2, 7, 8, 8), (-0.8, -18.4, 0, 2.8, 6, 1)],
    "Arcade": [(0, -17, 0, 24.8, 11.4, 4.4), (0, -14, 0, 9, 11, 7), (0, -0.8, 0, 8.6, 11.4, 5), (14.4, 13, 0, 3, 5.4, 5.4), (14.4, 13, 3, 8.6, 1.9, 1.9), (14.4, 13, 11, 15, 4.2, 4.2), (-1.6, 14.8, 0, 3, 4, 4)],
    "Reef": [(-15.4, 2.4, 0, 8.8, 2.5, 2.5), (-15, -11.6, 0, 15.8, 4.2, 4.2), (15, -11.6, 0, 17, 4.2, 4.2), (0, -11.6, 15.2, 23, 7.2, 4.2), (0, -12.2, 0, 15.2, 9, 2.3), (-9.2, -11.6, 12.6, 16, 2, 4.2), (9.2, -11.6, 12.6, 17, 2, 4.2), (0, 6, 0, 5.4, 7, 5.6), (0, 6, 2, 5.4, 9, 3), (0, 1.6, 5.4, 8.6, 2, 2)],
    "Picnic": [(5.6, -7.2, 0, 12.8, 11.2, 7.7), (5.6, -17.4, 12.8, 17.6, 12.4, 0.4), (5.6, -18.6, 17.6, 23, 12.4, 0.4), (-18.4, -17.6, 0, 10, 0.8, 0.6), (-13.2, -17.6, 0, 10, 0.8, 0.6), (0.2, 17.2, 0.4, 3.8, 1.2, 1.2)],
}
# slides, as in PARKOUR.md: low end, high end (x, y, height), half width
RAMPS = {"Glacier": [((14.2, 20.6, 0.35), (14.2, -1.0, 16.4), 2.9)]}
N = 13


def load(name, draft):
    if draft:
        import kit

        kit.Set.run = lambda self: None
        import landmarks_b as L

        bpy.ops.wm.read_factory_settings(use_empty=True)
        m = kit.Model(name, 5000, 1024)
        dict((d[0], d[1]) for d in L.S.defs)[name](m)
        obs = [q["ob"] for p in m.pieces.values() for q in p["parts"]]
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        with bpy.data.libraries.load(os.path.join(SRC, name + ".blend")) as (src, dst):
            dst.objects = [o for o in src.objects if o.startswith(name + "__")]
        obs = dst.objects
    vs, fs = [], []
    for o in obs:
        b = len(vs)
        vs += [v.co.copy() for v in o.data.vertices]
        fs += [[b + i for i in p.vertices] for p in o.data.polygons]
    return vs, BVHTree.FromPolygons(vs, fs)


def down(tree, x, y):
    hit = tree.ray_cast(Vector((x, y, 60)), Vector((0, 0, -1)))[0]
    return hit.z if hit else -1.0


def grid(x, y, hx, hy):
    return [(x + hx * (2 * i / (N - 1) - 1), y + hy * (2 * j / (N - 1) - 1)) for i in range(N) for j in range(N)]


def measure(tree, step):
    """Returns (x, y, top, hx, hy), problem."""
    x, y, z, hx, hy = step
    for k in range(12):
        hs = sorted(down(tree, *p) for p in grid(x, y, hx, hy))
        top = hs[len(hs) // 2]
        if hs[0] > top - 0.16 and hs[-1] < top + 0.16:
            break
        hx, hy = hx - 0.1, hy - 0.1
    else:
        far = [(round(px, 1), round(py, 1), round(down(tree, px, py), 2)) for px, py in grid(x, y, hx, hy) if abs(down(tree, px, py) - top) > 0.16]
        return (x, y, top, hx, hy), f"not flat: {far[:4]}"
    if abs(top - z) > 0.3:
        return (x, y, top, hx, hy), f"top is {top:.2f}, planned {z}"
    if min(hx, hy) < 3.49:
        return (x, y, top, hx, hy), f"too small: {2 * hx:.1f} x {2 * hy:.1f}"
    for p in grid(x, y, hx, hy):
        hit = tree.ray_cast(Vector((*p, top + 0.4)), Vector((0, 0, 1)), 8.6)[0]
        if hit:
            return (x, y, top, hx, hy), f"only {hit.z - top:.1f} free above ({p[0]:.1f}, {p[1]:.1f})"
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):  # closed down to the floor on every side
        for zz in (0.8, 2.5, 4.5):
            o = Vector((x + dx * 40, y + dy * 40, zz))
            hit = tree.ray_cast(o, Vector((-dx, -dy, 0)))[0]
            if not hit or (hit.x - x) * dx + (hit.y - y) * dy < 1.5:
                return (x, y, top, hx, hy), f"open below at height {zz}"
    return (x, y, top, hx, hy), None


def parts(name):
    """The closed shapes the model is made of: in them inside and outside are clear, in the joined mesh they are not."""
    import kit

    kit.Set.run = lambda self: None
    import landmarks_b as L

    bpy.ops.wm.read_factory_settings(use_empty=True)
    m = kit.Model(name, 5000, 1024)
    {d[0]: d[1] for d in L.S.defs}["Landmark" + name](m)
    trees = [kit._tree(q["ob"]) for p in m.pieces.values() for q in p["parts"]]
    return lambda p: any(kit._inside(t, p) for t in trees)


def filled(inside, x, y, lo, hi, hx, hy, k=5):
    """Share of the box that lies inside the model, and the lowest slice that does not."""
    hits, low = 0, None
    for j in range(k):
        z = lo + 0.3 + (hi - lo - 0.6) * j / (k - 1)
        n = sum(inside(Vector((x + (hx - 0.15) * (a / 2 - 1), y + (hy - 0.15) * (b / 2 - 1), z))) for a in range(5) for b in range(5))
        hits += n
        if n < 15 and low is None:
            low = z
    return hits / (25 * k), low


def solids(name, steps, tree, bad):
    """Checks blocks, overhanging steps and ramps. Returns the Luau lines."""
    inside, lines = parts(name), []
    bottoms = BOTTOMS.get(name, {})
    for i, (x, y, top, hx, hy) in enumerate(steps):
        lo = bottoms.get(i + 1, 0)
        share, low = filled(inside, x, y, lo, top - 0.2, hx, hy, 9)
        if share < 0.75:
            bad.append(f"step {i + 1} is only {share:.0%} filled, first gap at height {low}")
    for i, (x, y, lo, hi, hx, hy) in enumerate(BLOCKS[name]):
        share, low = filled(inside, x, y, lo, hi, hx, hy)
        if share < 0.85:
            bad.append(f"block {i + 1} is only {share:.0%} inside the model, first gap at height {low}")
        for j, (a, b, top, c, d) in enumerate(steps):
            if abs(a - x) < c + hx and abs(b - y) < d + hy and hi > top + 0.01 and lo < top + 9:
                bad.append(f"block {i + 1} reaches into the room above step {j + 1}")
        lines.append((x, y, lo, hi, hx, hy))
    for a, b, half in RAMPS.get(name, []):
        for t in (0.04, 0.25, 0.5, 0.75, 0.94):
            p = Vector(a).lerp(Vector(b), t)
            for s in (-0.9, 0, 0.9):
                z = down(tree, p.x + s * half, p.y)
                if abs(z - p.z) > 0.25:
                    bad.append(f"ramp is {z - p.z:+.2f} off the slide at y {p.y:.1f}")
    # what is still open: tall model with no solid within 4 studs under its surface
    boxes = [(x, y, z, hx, hy) for x, y, z, hx, hy in steps] + [(x, y, hi, hx, hy) for x, y, _, hi, hx, hy in lines]
    loose = 0
    for x in range(-22, 23):
        for y in range(-22, 23):
            h = down(tree, x + 0.01, y + 0.01)
            on_ramp = any(abs(x - a[0]) < half + 1.2 and min(a[1], b[1]) <= y <= max(a[1], b[1]) for a, b, half in RAMPS.get(name, []))
            if h > 4 and not on_ramp and not any(abs(x - a) <= c + 1.5 and abs(y - b) <= d + 1.5 and z > h - 4 for a, b, z, c, d in boxes):
                loose += 1
    print(f"KIT   {name}: {len(lines)} blocks, {len(RAMPS.get(name, []))} ramps, {loose} square studs of tall model without a solid")
    return lines


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :]
    only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else list(STEPS)
    failed = 0
    for name in only:
        vs, tree = load("Landmark" + name, "--draft" in argv)
        lo, hi = [min(v[i] for v in vs) for i in range(3)], [max(v[i] for v in vs) for i in range(3)]
        bad = []
        if max(abs(q) for q in (*lo[:2], *hi[:2])) > 22.6 or abs(lo[2]) > 0.06 or hi[2] > 28:
            bad.append("size out of limits")
        out = []
        for i, s in enumerate(STEPS[name]):
            got, why = measure(tree, s)
            out.append(got)
            if why:
                bad.append(f"step {i + 1} at ({s[0]}, {s[1]}): {why}")
        # every step reachable from the floor
        reached = {i for i, s in enumerate(out) if s[2] <= 9.05}
        while True:
            new = set()
            for i, b in enumerate(out):
                for j in reached:
                    a = out[j]
                    gap = max(abs(a[0] - b[0]) - a[3] - b[3], abs(a[1] - b[1]) - a[4] - b[4])
                    if i not in reached and b[2] - a[2] <= 9.05 and gap <= 7.5:
                        new.add(i)
            if not new:
                break
            reached |= new
        bad += [f"step {i + 1} cannot be reached" for i in range(len(out)) if i not in reached]
        boxes = solids(name, out, tree, bad)
        print(f"KIT {name}: x {lo[0]:.1f}..{hi[0]:.1f}, y {lo[1]:.1f}..{hi[1]:.1f}, z {lo[2]:.2f}..{hi[2]:.1f}, {len(out)} steps, tops {[round(s[2], 2) for s in out]}, {'OK' if not bad else 'BAD'}")
        for b in bad:
            print("KIT   ! " + b)
        failed += len(bad)
        if bad or "--draft" in argv:
            continue
        os.makedirs(DST, exist_ok=True)
        num = lambda v: f"{round(v, 2) + 0:g}"
        rows = [f"\t\t{{ x = {num(x)}, z = {num(-y)}, top = {num(z)}, half = {num(hx - 0.004)}, halfZ = {num(hy - 0.004)}{f', bottom = {BOTTOMS[name][i + 1]}' if i + 1 in BOTTOMS.get(name, {}) else ''} }},\n" for i, (x, y, z, hx, hy) in enumerate(out)]
        extra = "\tblocks = {\n" + "".join(f"\t\t{{ x = {num(x)}, z = {num(-y)}, bottom = {num(lo)}, top = {num(hi)}, half = {num(hx)}, halfZ = {num(hy)} }},\n" for x, y, lo, hi, hx, hy in boxes) + "\t},\n"
        vec = lambda p: f"Vector3.new({num(p[0])}, {num(p[2])}, {num(-p[1])})"
        if name in RAMPS:
            extra += "\tramps = {\n" + "".join(f"\t\t{{ a = {vec(a)}, b = {vec(b)}, half = {num(h)} }},\n" for a, b, h in RAMPS[name]) + "\t},\n"
        with open(os.path.join(DST, name + ".luau"), "w", encoding="utf-8", newline="\n") as f:
            f.write(f"--!strict\n-- Flat tops and solid parts of Landmark{name}, measured on the mesh by assets/blender/landmarks_b_steps.py: do not edit by hand\nreturn {{\n\tsteps = {{\n{''.join(rows)}\t}},\n{extra}}}\n")
    sys.exit(1 if failed else 0)


main()
