"""Writes src/shared/GateFacts.luau from assets/blender/gates/*.json (see assets/blender/GATES.md).
py -3 tools/gen_gates.py      Blender x, y, up become Roblox x, up, -y"""
import glob, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AXES = {"x": (1, 0, 0), "y": (0, 0, -1), "z": (0, 1, 0)}


def n(x):
    return ("%.3f" % x).rstrip("0").rstrip(".").replace("-0", "0") if abs(x) < 0.0005 else ("%.3f" % x).rstrip("0").rstrip(".")


def vec(x, y, up):
    return f"Vector3.new({n(x)}, {n(up)}, {n(-y)})"


def main():
    rows = []
    for path in sorted(glob.glob(os.path.join(ROOT, "assets", "blender", "gates", "*.json"))):
        d = json.load(open(path, encoding="utf8"))
        m = d.get("mover") or {"kind": "none"}
        kind = m["kind"]
        axis = AXES[m.get("axis", "x")]
        by = m.get("by", [0, 0, 0])
        rows.append(
            f'\t{os.path.basename(path)[:-5]} = {{ mouth = {vec(*d["mouth"])}, radius = {n(d["radius"])}, up = {str(d["faces"] == "up").lower()}, '
            f'mover = "{kind}", axis = Vector3.new({", ".join(n(a) for a in axis)}), open = {n(m.get("open", 0))}, by = {vec(*by)}, seat = {n(d["seat"])} }},'
        )
    text = """--!strict
-- Written by tools/gen_gates.py, do not edit. Where the mouth of every planet's gate is and how its moving part opens. Front = -Z.

export type Facts = {
	mouth: Vector3,
	radius: number,
	up: boolean, -- it opens to the sky, not to the front
	mover: string, -- "hinge" (axis, open in degrees), "slide" (by), "spin" (axis) or "none"
	axis: Vector3,
	open: number,
	by: Vector3,
	seat: number, -- where the hero sits, stands or holds on, on the ride
}

local GateFacts = {}

GateFacts.plain = { mouth = Vector3.new(0, 5, -0.5), radius = 3.5, up = false, mover = "none", axis = Vector3.zAxis, open = 0, by = Vector3.zero, seat = 1 } :: Facts

GateFacts.list = {
""" + "\n".join(rows) + """
} :: { [string]: Facts }

return GateFacts
"""
    open(os.path.join(ROOT, "src", "shared", "GateFacts.luau"), "w", encoding="utf8", newline="\n").write(text)
    print(len(rows), "gates")


main()
