"""Measures the standing tops of the landmarks in set a on the finished meshes and writes src/shared/Landmarks/<Id>.luau.

    py -3 run.py check_landmarks_a.py [--only Gardens,Sands]

Every top: a 5 x 5 grid of rays straight down (corners, edges, middle) must all hit the mesh at the same height, nothing may
hang lower than 9 studs above it, it is at least 7 x 7. Every top must be reachable: at most 9 up and a short hop away.
"""

import json
import os
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
SET = "landmarks_a"
LUAU = os.path.join(HERE, "..", "..", "src", "shared", "Landmarks")
NOTES = {
    "Gardens": "giant watering can with a spiral of leaves",
    "Sands": "half-buried sphinx",
    "Shroom": "toadstool house with its neighbours and a fallen trunk",
    "Docks": "icebreaker, containers and a harbour crane",
    "Candy": "birthday cake, wafer bridge and macaron tower",
    "Neon": "four roofs with a billboard",
    "Honey": "burst beehive with a stair of wax cells",
    "Hollow": "crooked haunted mansion",
    "Lagoon": "lighthouse with tiki decks and a slide",
}
MAX_UP, MAX_GAP, CLEAR, FLAT = 9.1, 7.0, 9.0, 0.16


def gap(a, b):
    dx = max(0, abs(a[0] - b[0]) - a[3] - b[3])
    dy = max(0, abs(a[1] - b[1]) - a[4] - b[4])
    return (dx * dx + dy * dy) ** 0.5


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :]
    only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else list(NOTES)
    os.makedirs(LUAU, exist_ok=True)
    for w in only:
        name = "Landmark" + w
        bpy.ops.wm.read_factory_settings(use_empty=True)
        with bpy.data.libraries.load(os.path.join(HERE, "out", SET, name + ".blend")) as (src, dst):
            dst.objects = [o for o in src.objects if o.startswith(name + "__")]
        verts, faces = [], []
        for o in dst.objects:
            n = len(verts)
            verts += [v.co.copy() for v in o.data.vertices]
            faces += [[n + i for i in p.vertices] for p in o.data.polygons]
        tree = BVHTree.FromPolygons(verts, faces)
        lo = [min(v[i] for v in verts) for i in range(3)]
        hi = [max(v[i] for v in verts) for i in range(3)]
        data = json.load(open(os.path.join(HERE, "out", "_steps_" + SET, name + ".json")))
        bad, done = [], []
        for x, y, top, hx, hy, bottom in data["steps"]:
            zs, low = [], None
            for i in range(5):
                for j in range(5):
                    p = Vector((x + hx * 0.995 * (i / 2 - 1), y + hy * 0.995 * (j / 2 - 1), top + 1.0))
                    hit = tree.ray_cast(p, Vector((0, 0, -1)))[0]
                    zs.append(hit.z if hit else -99.0)
                    # look up from the top, and down from the clearance height in case only a back face is there
                    for q, d in ((Vector((p.x, p.y, top + 0.3)), 1), (Vector((p.x, p.y, top + CLEAR)), -1)):
                        h = tree.ray_cast(q, Vector((0, 0, d)))[0]
                        if h and top + 0.3 < h.z < top + CLEAR and (low is None or h.z < low[2]):
                            low = (round(h.x, 1), round(h.y, 1), round(h.z, 1))
            t = sorted(zs)[12]
            tag = f"({x}, {y}, {top})"
            if min(zs) < t - FLAT or max(zs) > t + FLAT or abs(t - top) > 0.3:
                bad.append(f"{tag} not flat or off the mesh: {min(zs):.2f} to {max(zs):.2f}, {sum(abs(z - t) > FLAT for z in zs)} of 25 rays")
            if low:
                bad.append(f"{tag} something above it at {low}")
            if min(hx, hy) < 3.5:
                bad.append(f"{tag} too small: {hx} x {hy}")
            done.append([x, y, round(t, 2), hx, hy, bottom])
        reach = {i for i, s in enumerate(done) if s[2] <= MAX_UP}
        grew = True
        while grew:
            new = {i for i, s in enumerate(done) if i not in reach and any(s[2] - done[k][2] <= MAX_UP and gap(s, done[k]) <= MAX_GAP for k in reach)}
            reach |= new
            grew = bool(new)
        bad += [f"({s[0]}, {s[1]}, {s[2]}) cannot be reached" for i, s in enumerate(done) if i not in reach]
        for x, y, b0, t0, hx, hy in data["blocks"]:
            tag = f"block ({x}, {y}, {b0} to {t0})"
            for s in done:
                if abs(x - s[0]) < hx + s[3] and abs(y - s[1]) < hy + s[4] and t0 > s[2] and b0 < s[2] + CLEAR:
                    bad.append(f"{tag} blocks the top ({s[0]}, {s[1]}, {s[2]})")
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):  # from outside the mesh must come before the block
                for k in (0.15, 0.5, 0.85):
                    face = Vector((x + dx * hx, y + dy * hy, b0 + (t0 - b0) * k))
                    if tree.ray_cast(face - Vector((dx, dy, 0)), Vector((dx, dy, 0)))[0] is None:  # one stud of slack
                        bad.append(f"{tag} sticks out of the mesh towards ({dx}, {dy}) at height {face.z:.1f}")
        size = " x ".join(f"{hi[i] - lo[i]:.1f}" for i in range(3))
        far = max(-lo[0], hi[0], -lo[1], hi[1])
        print(f"KIT {name}: {len(done)} tops, highest {max(s[2] for s in done)}, size {size}, lowest {lo[2]:.1f}, reaches {far:.1f} from the middle, " + ("OK" if not bad else f"{len(bad)} PROBLEMS"))
        for b in bad:
            print("KIT   ! " + b)
        rows = []
        f = lambda v: "0" if abs(v) < 0.005 else f"{v:.2f}".rstrip("0").rstrip(".")
        for x, y, t, hx, hy, b in sorted(done, key=lambda s: s[2]):  # Blender y is Roblox -z
            rows.append(f"\t\t{{ x = {f(x)}, z = {f(-y)}, top = {f(t)}, half = {f(hx)}, halfZ = {f(hy)}{f', bottom = {f(b)}' if b else ''} }},")
        more = "\tblocks = {\n" + "".join(f"\t\t{{ x = {f(x)}, z = {f(-y)}, bottom = {f(b)}, top = {f(t)}, half = {f(hx)}, halfZ = {f(hy)} }},\n" for x, y, b, t, hx, hy in data["blocks"]) + "\t},\n"
        if data["ramps"]:
            v3 = lambda p: f"Vector3.new({f(p[0])}, {f(p[2])}, {f(-p[1])})"
            more += "\tramps = {\n" + "".join(f"\t\t{{ a = {v3(a)}, b = {v3(b)}, half = {f(h)} }},\n" for a, b, h in data["ramps"]) + "\t},\n"
        with open(os.path.join(LUAU, w + ".luau"), "w", encoding="utf-8", newline="\n") as out:
            out.write(f"--!strict\n-- Standing tops of {name} ({NOTES[w]}), measured on the mesh by assets/blender/check_landmarks_a.py\nreturn {{\n\tsteps = {{\n" + "\n".join(rows) + "\n\t},\n" + more + "}\n")


main()
