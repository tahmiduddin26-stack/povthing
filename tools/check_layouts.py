"""Checks every arena layout outside of Roblox and draws a map of each.
py -3 tools/check_layouts.py [seeds]   -> report on screen, maps in assets/blender/out/layouts/
Runs the real src/shared modules with the luau command line (rokit) and small stand-ins for Random, Vector3 and Color3."""
import json, math, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHARED = os.path.join(ROOT, "src", "shared")
OUT = os.path.join(ROOT, "assets", "blender", "out", "layouts")
SEEDS = int(sys.argv[1]) if len(sys.argv) > 1 else 12

RUNNER = r'''
local SOURCES = {}
--SOURCES--
local function node(name, parent)
	local n = { Name = name, Parent = parent, kids = {} }
	return setmetatable(n, { __index = function(_, k)
		if k == "FindFirstChild" or k == "WaitForChild" then return function(_, c) return n.kids[c] end end
		return n.kids[k]
	end })
end
local shared = node("Shared", nil)
for path, source in SOURCES do
	local at = shared
	local parts = string.split(path, "/")
	for i, part in parts do
		at.kids[part] = at.kids[part] or node(part, at)
		at = at.kids[part]
	end
	at.path = path
end
local env = setmetatable({}, { __index = getfenv() })
env.Vector3 = { new = function(x, y, z) return { X = x or 0, Y = y or 0, Z = z or 0 } end }
env.Color3 = { fromHex = function(h) return h end, fromRGB = function() return 0 end }
local Rng = {}
Rng.__index = Rng
env.Random = { new = function(seed)
	local r = setmetatable({ s = (seed * 48271 + 11) % 2147483647 }, Rng)
	for _ = 1, 5 do r:raw() end
	return r
end }
function Rng.raw(self) self.s = self.s * 48271 % 2147483647 return self.s / 2147483647 end
function Rng.NextNumber(self, a, b) local v = self:raw() return if a then a + (b - a) * v else v end
function Rng.NextInteger(self, a, b) return a + math.floor(self:raw() * (b - a + 1)) end
local loaded = {}
function env.require(n)
	if loaded[n.path] == nil then
		local f, err = loadstring(SOURCES[n.path], n.path)
		assert(f, err)
		loaded[n.path] = setfenv(f, setmetatable({ script = n }, { __index = env }))()
	end
	return loaded[n.path]
end
local Arena = env.require(shared.kids.Arena)
local Builder = env.require(shared.kids.Layouts.kids.Builder)
local Recipes = env.require(shared.kids.Layouts.kids.Recipes)
local function dump(l)
	local out = {}
	for _, p in l.platforms do
		table.insert(out, `P {p.id} {p.kind} {p.x} {p.z} {p.top} {p.half} {p.halfZ} {p.travel} {p.alongX} {p.phase} {p.angle} {p.hold}`)
	end
	for _, f in l.features do
		table.insert(out, `F {f.id} {f.kind} {f.a.X} {f.a.Y} {f.a.Z} {f.b.X} {f.b.Y} {f.b.Z} {f.half} {f.height} {f.bare == true}`)
	end
	for _, b in l.scenery do
		table.insert(out, `S {b.x} {b.z} {b.bottom} {b.top} {b.half} {b.halfZ}`)
	end
	if l.landmark then
		table.insert(out, `L {l.landmark.x} {l.landmark.z} {l.landmark.turn}`)
	end
	return table.concat(out, "\n")
end
for planet, recipe in Recipes do
	for seed = 1, SEEDS do
		print(`A {planet} {recipe.id} {seed} {recipe.accent} {recipe.shape}`)
		Builder.report = function(what) print("R " .. what) end
		local t = os.clock()
		local one = dump(Arena.make(seed * 7919, planet))
		print(`T {(os.clock() - t) * 1000}`)
		Builder.report = nil
		print(one)
		if dump(Arena.make(seed * 7919, planet)) ~= one then print("R NOT THE SAME TWICE") end
	end
end
'''


def bundle():
    parts = []
    for folder, _, files in os.walk(SHARED):
        for f in files:
            rel = os.path.relpath(os.path.join(folder, f), SHARED).replace("\\", "/")[:-5]
            if f.endswith(".luau") and (rel in ("Arena", "GameConfig") or rel.split("/")[0] in ("Layouts", "Landmarks")):
                text = open(os.path.join(folder, f), encoding="utf8").read()
                parts.append(f'SOURCES["{rel}"] = [====[\n{text}]====]')
    return RUNNER.replace("--SOURCES--", "\n".join(parts)).replace("SEEDS do", f"{SEEDS} do")


def run():
    with tempfile.NamedTemporaryFile("w", suffix=".luau", delete=False, encoding="utf8") as f:
        f.write(bundle())
    done = subprocess.run(["luau", f.name], capture_output=True, text=True, cwd=ROOT)
    os.unlink(f.name)
    if done.returncode or done.stderr:
        sys.exit(done.stderr + done.stdout[-2000:])
    arenas = []
    for line in done.stdout.splitlines():
        w = line.split()
        if not w:
            continue
        if w[0] == "A":
            arenas.append(dict(planet=int(w[1]), id=w[2], seed=int(w[3]), accent=w[4], shape=" ".join(w[5:]), P=[], F=[], S=[], L=None, R=[], ms=0))
        elif w[0] == "P":
            k = ("x", "z", "top", "half", "halfZ", "travel")
            p = dict(id=int(w[1]), kind=w[2], alongX=w[9] == "true", phase=float(w[10]), angle=float(w[11]), hold=float(w[12]))
            p.update(zip(k, map(float, w[3:9])))
            arenas[-1]["P"].append(p)
        elif w[0] == "F":
            v = list(map(float, w[3:11]))
            arenas[-1]["F"].append(dict(bare=w[-1] == "true", id=int(w[1]), kind=w[2], a=v[0:3], b=v[3:6], half=v[6], height=v[7]))
        elif w[0] == "S":
            arenas[-1]["S"].append(list(map(float, w[1:])))
        elif w[0] == "L":
            arenas[-1]["L"] = list(map(float, w[1:]))
        elif w[0] == "T":
            arenas[-1]["ms"] = float(w[1])
        elif w[0] == "R":
            arenas[-1]["R"].append(line[2:])
    return arenas


# ground plans ------------------------------------------------------------------------------------------------------
def poly_of_platform(p):
    hx, hz = p["half"], p["halfZ"]
    if p["kind"] == "Mover":
        hx, hz = (hx + p["travel"], hz) if p["alongX"] else (hx, hz + p["travel"])
    x, z = p["x"], p["z"]
    return [(x - hx, z - hz), (x + hx, z - hz), (x + hx, z + hz), (x - hx, z + hz)]


def poly_of_strip(a, b, half):
    dx, dz = b[0] - a[0], b[2] - a[2]
    d = math.hypot(dx, dz) or 1
    nx, nz = -dz / d * half, dx / d * half
    return [(a[0] + nx, a[2] + nz), (b[0] + nx, b[2] + nz), (b[0] - nx, b[2] - nz), (a[0] - nx, a[2] - nz)]


def gap(p, q):
    best = -1e9
    for poly in (p, q):
        for i in range(4):
            ex, ez = poly[(i + 1) % 4][0] - poly[i][0], poly[(i + 1) % 4][1] - poly[i][1]
            d = math.hypot(ex, ez)
            if d < 1e-6:
                continue
            nx, nz = -ez / d, ex / d
            a = [x * nx + z * nz for x, z in p]
            b = [x * nx + z * nz for x, z in q]
            best = max(best, min(b) - max(a), min(a) - max(b))
    return best


def solid_polys(a):
    out = []
    for p in a["P"]:
        if p["kind"] != "Orbit":
            out.append((f'{p["kind"]}{p["id"]}', p["kind"], poly_of_platform(p), p["id"]))
    for f in a["F"]:
        if f["kind"] in ("Wall", "Net", "Ramp") and not f["bare"]:
            out.append((f'{f["kind"]}{f["id"]}', f["kind"], poly_of_strip(f["a"], f["b"], f["half"]), None))
        elif f["kind"] == "Fan":
            x, _, z = f["a"]
            h = f["half"]
            out.append((f'Fan{f["id"]}', "Fan", [(x - h, z - h), (x + h, z - h), (x + h, z + h), (x - h, z + h)], None))
    for x, z, bottom, top, hx, hz in a["S"]:
        if bottom < 4:
            out.append(("Scenery", "Solid", [(x - hx, z - hz), (x + hx, z - hz), (x + hx, z + hz), (x - hx, z + hz)], None))
    if a["L"]:
        lx, lz, _ = a["L"]
        for n, _, poly, _ in [o for o in out if o[1] == "Solid"]:
            if any(abs(x - lx) > 23.5 or abs(z - lz) > 23.5 for x, z in poly):
                a["R"].append(f"{n} of the landmark is wider than 44 x 44")
    return out


def dist_point_poly(x, z, poly):
    inside, best = True, 1e9
    sign = 0
    for i in range(4):
        (x1, z1), (x2, z2) = poly[i], poly[(i + 1) % 4]
        ex, ez = x2 - x1, z2 - z1
        cross = ex * (z - z1) - ez * (x - x1)
        if cross * sign < 0:
            inside = False
        sign = sign or cross
        L = ex * ex + ez * ez
        k = max(0, min(1, ((x - x1) * ex + (z - z1) * ez) / L)) if L else 0
        best = min(best, math.hypot(x - x1 - ex * k, z - z1 - ez * k))
    return 0 if inside else best


def air(rise, double=True):
    """seconds in the air until you stand `rise` higher, 0 when it is too high"""
    g, v = 165, math.sqrt(2 * 165 * 10)
    up, t = 10, v / g
    if double:
        up += 58 * 58 / (2 * g)
        t += 58 / g
    if up - 0.6 < rise:
        return 0
    return t + math.sqrt(2 * (up - rise) / g)


STEP = 3


def check(a):
    solid = solid_polys(a)
    bad = list(a["R"])
    landmark_ids = {p["id"] for p in a["P"][:40] if p["kind"] == "Solid"}
    for i, (n1, k1, p1, id1) in enumerate(solid):
        for x, z in p1:
            if max(abs(x), abs(z)) > 120.01:
                bad.append(f"{n1} outside")
                break
        if gap(p1, [(-20, 14), (20, 14), (20, 38), (-20, 38)]) < -0.01:
            bad.append(f"{n1} on the start")
        for n2, k2, p2, id2 in solid[i + 1:]:
            if k1 == k2 == "Solid":
                continue
            g = gap(p1, p2)
            if g < -0.26:
                bad.append(f"{n1} x {n2} overlap {g:.1f}")
    for p in a["P"]:
        if p["kind"] == "Orbit":
            near, far = p["travel"] - p["half"] * 1.42, p["travel"] + p["half"] * 1.42
            if max(abs(p["x"]), abs(p["z"])) + far > 120:
                bad.append("Orbit outside")
            for n, _, poly, _ in solid:
                d = dist_point_poly(p["x"], p["z"], poly)
                e = max(math.hypot(x - p["x"], z - p["z"]) for x, z in poly)
                if d < far and e > near:
                    bad.append(f'Orbit{p["id"]} x {n}')
    # the floor: can a small (1.5) and a bulky (3) monster or player get everywhere?
    walls = [s for s in solid if s[1] != "Fan"]
    n = int(236 / STEP)
    for r, need in ((1.5, 0.99), (3, 0.97)):
        ok = {}
        for i in range(n + 1):
            for k in range(n + 1):
                x, z = -118 + i * STEP, -118 + k * STEP
                hit = False
                for _, _, poly, _ in walls:
                    if min(q[0] for q in poly) - r < x < max(q[0] for q in poly) + r and min(q[1] for q in poly) - r < z < max(q[1] for q in poly) + r and dist_point_poly(x, z, poly) < r:
                        hit = True
                        break
                if not hit:
                    ok[(i, k)] = True
        start = (int(118 / STEP), int((118 + 26) / STEP))
        seen, todo = {start}, [start]
        while todo:
            i, k = todo.pop()
            for c in ((i + 1, k), (i - 1, k), (i, k + 1), (i, k - 1)):
                if c in ok and c not in seen:
                    seen.add(c)
                    todo.append(c)
        if len(seen) / len(ok) < need:
            bad.append(f"floor for radius {r}: only {len(seen) / len(ok):.3f} connected")
        a[f"floor{r}"] = len(seen) / len(ok)
    # hopping: from every platform to another one without the floor, and everything within reach from the floor
    P = a["P"]
    hop = {p["id"]: set() for p in P}
    def span(p):
        return (p["x"], p["z"], p["half"], p["halfZ"])
    for p in P:
        for q in P:
            if p is q:
                continue
            if p["kind"] == "Cannon":  # throws you far
                hop[p["id"]].add(q["id"])
                continue
            up = 33 if p["kind"] == "Bouncer" else None
            moving = [t["travel"] if t["kind"] in ("Mover", "Orbit") else 0 for t in (p, q)]
            dx = abs(p["x"] - q["x"]) - p["half"] - q["half"] - (moving[0] if p["alongX"] or p["kind"] == "Orbit" else 0) - (moving[1] if q["alongX"] or q["kind"] == "Orbit" else 0)
            dz = abs(p["z"] - q["z"]) - p["halfZ"] - q["halfZ"] - (moving[0] if not p["alongX"] or p["kind"] == "Orbit" else 0) - (moving[1] if not q["alongX"] or q["kind"] == "Orbit" else 0)
            d = math.hypot(max(dx, 0), max(dz, 0))
            ptop = p["top"] + (p["travel"] if p["kind"] == "Lift" else 0)
            if p["kind"] == "Cannon":
                ptop = 5
            t = air(q["top"] - ptop) if not up else (1.6 if q["top"] < 30 else 0)
            if d < 25 * t * 0.8:
                hop[p["id"]].add(q["id"])
    # rides from platform to platform
    def owner(v, y):
        near = [(max(abs(p["x"] - v[0]) - p["half"], abs(p["z"] - v[2]) - p["halfZ"]), p["id"]) for p in P if abs(p["top"] - y) < 1.5]
        return min(near)[1] if near and min(near)[0] < 8 else None
    for f in a["F"]:
        if f["kind"] in ("Zip", "Rail", "Ring"):
            up, down = {"Zip": (7.5, 7), "Rail": (0.75, 0.75), "Ring": (7, 0)}[f["kind"]]
            i, j = owner(f["a"], f["a"][1] - up), owner(f["b"], f["b"][1] - down)
            if i is None or j is None:
                bad.append(f'{f["kind"]}{f["id"]} hangs in the air')
                continue
            hop[i].add(j)
            if f["kind"] == "Rail":
                hop[j].add(i)
    reached = {p["id"] for p in P if p["top"] <= 16}
    todo = list(reached)
    while todo:
        for q in hop[todo.pop()]:
            if q not in reached:
                reached.add(q)
                todo.append(q)
    for p in P:
        if p["id"] not in reached:
            bad.append(f'{p["kind"]}{p["id"]} top {p["top"]} out of reach')
        if not hop[p["id"]] and p["kind"] != "Bouncer":
            bad.append(f'{p["kind"]}{p["id"]} at {p["x"]:.0f},{p["z"]:.0f} is a dead end')
    # biggest group you can hop round in for ever
    back = {i: set() for i in hop}
    for i, s in hop.items():
        for j in s:
            back[j].add(i)
    best = 0
    for p in P[:]:
        def flood(g):
            s, t = {p["id"]}, [p["id"]]
            while t:
                for q in g[t.pop()]:
                    if q not in s:
                        s.add(q)
                        t.append(q)
            return s
        best = max(best, len(flood(hop) & flood(back)))
        if best > len(P) * 0.5:
            break
    a["loop"] = best / len(P)
    if a["loop"] < 0.7:
        bad.append(f'only {a["loop"]:.2f} of the platforms hang together')
    count = len([p for p in P if p["kind"] != "Solid"])
    if count > 74 or len(a["F"]) > 32:
        bad.append(f'budget: {count} platforms, {len(a["F"])} features')
    return bad


# maps ----------------------------------------------------------------------------------------------------------------
def draw(a, size=480):
    im = Image.new("RGB", (size, size + 26), "#20242c")
    d = ImageDraw.Draw(im)
    s = size / 256
    X = lambda x: (x + 128) * s
    Z = lambda z: (z + 128) * s + 26
    font = ImageFont.load_default(14)
    d.rectangle([X(-120), Z(-120), X(120), Z(120)], fill="#39404d")
    if a["L"]:
        x, z, _ = a["L"]
        d.rectangle([X(x - 22), Z(z - 22), X(x + 22), Z(z + 22)], fill="#5b4a70")
    for p in a["P"]:
        k = p["kind"]
        level = min(p["top"] / 22, 1)
        c = tuple(int(u + (v - u) * level) for u, v in zip((70, 110, 90), (235, 250, 200)))
        c = {"Bouncer": (255, 80, 160), "Cannon": (255, 60, 50), "Mover": (80, 170, 255), "Lift": (170, 110, 255), "Orbit": (90, 220, 255)}.get(k, c)
        x, z = p["x"], p["z"]
        if k == "Mover":
            q = poly_of_platform(p)
            d.rectangle([X(q[0][0]), Z(q[0][1]), X(q[2][0]), Z(q[2][1])], outline=c)
        if k == "Orbit":
            r = p["travel"]
            d.ellipse([X(x - r), Z(z - r), X(x + r), Z(z + r)], outline=c)
            x, z = x + math.cos(p["phase"] * 2 * math.pi) * r, z + math.sin(p["phase"] * 2 * math.pi) * r
        d.rectangle([X(x - p["half"]), Z(z - p["halfZ"]), X(x + p["half"]), Z(z + p["halfZ"])], fill=c, outline="#101010" if k != "Crumble" else "#ff9030")
        if k == "Cannon":
            r = math.radians(p["angle"])
            d.line([X(x), Z(z), X(x + math.sin(r) * 14), Z(z + math.cos(r) * 14)], fill=c, width=3)
    colour = {"Zip": "#ffe14a", "Rail": "#ff9a2e", "Bar": "#ffffff", "Wall": "#d05cff", "Net": "#58e070", "Ring": "#ff4fd8", "Ramp": "#c9a26a", "Fan": "#7ff"}
    for f in a["F"]:
        A, B, c = f["a"], f["b"], colour[f["kind"]]
        if f["kind"] == "Fan":
            d.ellipse([X(A[0] - 4.5), Z(A[2] - 4.5), X(A[0] + 4.5), Z(A[2] + 4.5)], outline=c, width=3)
        elif f["kind"] == "Ramp":
            d.polygon([(X(x), Z(z)) for x, z in poly_of_strip(A, B, f["half"])], fill=c)
        else:
            d.line([X(A[0]), Z(A[2]), X(B[0]), Z(B[2])], fill=c, width={"Wall": 4, "Net": 4, "Rail": 3}.get(f["kind"], 2))
            if f["kind"] == "Ring":
                d.ellipse([X(A[0] - 3), Z(A[2] - 3), X(A[0] + 3), Z(A[2] + 3)], outline=c, width=2)
    d.ellipse([X(-3), Z(23), X(3), Z(29)], fill="white")
    d.text((6, 5), f'{a["planet"]} {a["id"]}: {a["shape"]}', fill="white", font=font)
    return im


def main():
    os.makedirs(OUT, exist_ok=True)
    arenas = run()
    first, total = {}, 0
    for a in arenas:
        bad = check(a)
        total += len(bad)
        if a["seed"] == 1:
            first[a["planet"]] = a
            kinds = {}
            for f in a["F"]:
                kinds[f["kind"]] = kinds.get(f["kind"], 0) + 1
            count = len([p for p in a["P"] if p["kind"] != "Solid"])
            print(f'{a["planet"]:2} {a["id"]:9} {count} platforms, {len(a["F"])} features {kinds}, hop {a["loop"]:.2f}, floor {a["floor3"]:.2f}, {a["ms"]:.0f} ms')
            draw(a).save(os.path.join(OUT, f'{a["planet"]:02}_{a["id"]}.png'))
        if bad:
            print(f'   {a["id"]} seed {a["seed"]}: ' + "; ".join(bad[:8]) + (f" and {len(bad) - 8} more" if len(bad) > 8 else ""))
    sheet = Image.new("RGB", (5 * 380, 5 * 400))
    for i in first:
        sheet.paste(draw(first[i], 374), (((i - 1) % 5) * 380, ((i - 1) // 5) * 400))
    sheet.save(os.path.join(OUT, "_sheet.png"))
    print(f"{len(arenas)} arenas, {total} problems")


main()
