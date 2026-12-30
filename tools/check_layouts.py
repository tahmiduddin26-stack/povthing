"""Checks every arena layout outside of Roblox and draws a map of each.
py -3 tools/check_layouts.py [seeds] [first planet] [last planet] [sector]   -> report on screen, maps in assets/blender/out/layouts/
All planets take minutes: run a few parts (1 5, 6 10, ...) at the same time. A part does not touch _sheet.png, the picture of all of them.
Runs the real src/shared modules with the luau command line (rokit) and small stand-ins for Random, Vector3 and Color3."""
import json, math, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHARED = os.path.join(ROOT, "src", "shared")
OUT = os.path.join(ROOT, "assets", "blender", "out", "layouts")
SEEDS = int(sys.argv[1]) if len(sys.argv) > 1 else 12
FIRST = int(sys.argv[2]) if len(sys.argv) > 2 else 1
LAST = int(sys.argv[3]) if len(sys.argv) > 3 else 999
AREA = int(sys.argv[4]) if len(sys.argv) > 4 else 1  # sector: 2, 3 and 4 play in other parts of the planet. 2 covers all their shapes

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
local V = {}
local function vec(x, y, z) return setmetatable({ X = x or 0, Y = y or 0, Z = z or 0 }, V) end
V.__add = function(a, b) return vec(a.X + b.X, a.Y + b.Y, a.Z + b.Z) end
V.__sub = function(a, b) return vec(a.X - b.X, a.Y - b.Y, a.Z - b.Z) end
V.__unm = function(a) return vec(-a.X, -a.Y, -a.Z) end
V.__mul = function(a, b)
	if type(a) == "number" then a, b = b, a end
	return if type(b) == "number" then vec(a.X * b, a.Y * b, a.Z * b) else vec(a.X * b.X, a.Y * b.Y, a.Z * b.Z)
end
V.__div = function(a, b) return vec(a.X / b, a.Y / b, a.Z / b) end
V.__index = function(v, k)
	if k == "Magnitude" then return math.sqrt(v.X * v.X + v.Y * v.Y + v.Z * v.Z) end
	if k == "Unit" then return v / math.sqrt(v.X * v.X + v.Y * v.Y + v.Z * v.Z) end
	if k == "Dot" then return function(a, b) return a.X * b.X + a.Y * b.Y + a.Z * b.Z end end
	return nil
end
env.Vector3 = { new = vec }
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
local Swings = env.require(shared.kids.Swings)
-- swings on every anchor from eight sides with every sort of stick and lets the real physics run: how far from its anchor and how deep it gets
local function trySwings(l)
	for _, a in l.anchors do
		if a.kind == "Swing" then
			local widest, lowest, fastest, slowest = 0, 0, 0, 999
			for turn = 0, 7 do
				local angle = turn * math.pi / 4
				local way = vec(math.cos(angle), 0, math.sin(angle))
				for _, stick in { vec(), way, -way, vec(-way.Z, 0, way.X) } do
					for _, rate in { 60, 30 } do
						local offset = way * -a.rope * 0.75 - vec(0, a.rope * 0.6, 0)
						local v = Swings.start(vec(), offset, way)
						local top = 0
						for i = 1, rate * 5 do
							local command
							v, command = Swings.step(v, offset, a.rope, stick, 1 / rate, 165)
							offset += command * (1 / rate)
							widest = math.max(widest, offset.Magnitude)
							lowest = math.max(lowest, -offset.Y)
							if i > rate * 3 then top = math.max(top, v.Magnitude) end
						end
						fastest, slowest = math.max(fastest, top), math.min(slowest, top)
					end
				end
			end
			print(`W {a.id} {widest - a.rope} {lowest} {fastest} {slowest}`)
		end
	end
end
local function dump(l)
	local out = {}
	for _, p in l.platforms do
		table.insert(out, `P {p.id} {p.kind} {p.x} {p.z} {p.top} {p.half} {p.halfZ} {p.travel} {p.alongX} {p.phase} {p.angle} {p.hold} {p.bottom or 0}`)
	end
	for _, f in l.features do
		table.insert(out, `F {f.id} {f.kind} {f.a.X} {f.a.Y} {f.a.Z} {f.b.X} {f.b.Y} {f.b.Z} {f.half} {f.height} {f.bare == true}`)
	end
	for _, b in l.scenery do
		table.insert(out, `S {b.x} {b.z} {b.bottom} {b.top} {b.half} {b.halfZ}`)
	end
	for _, a in l.anchors do
		table.insert(out, `H {a.id} {a.kind} {a.x} {a.y} {a.z} {a.rope}`)
	end
	if l.landmark then
		table.insert(out, `L {l.landmark.x} {l.landmark.z} {l.landmark.turn}`)
	end
	return table.concat(out, "\n")
end
for planet, recipe in Recipes do
	if planet < FIRST or planet > LAST then continue end
	for seed = 1, SEEDS do
		print(`A {planet} {recipe.id} {seed} {recipe.accent} {recipe.shape}`)
		Builder.report = function(what) print("R " .. what) end
		local t = os.clock()
		local one = dump(Arena.make(seed * 7919, planet))
		print(`T {(os.clock() - t) * 1000}`)
		Builder.report = nil
		print(one)
		if seed == 1 then trySwings(Arena.make(seed * 7919, planet)) end
		if dump(Arena.make(seed * 7919, planet)) ~= one then print("R NOT THE SAME TWICE") end
	end
end
'''


def bundle():
    parts = []
    for folder, _, files in os.walk(SHARED):
        for f in files:
            rel = os.path.relpath(os.path.join(folder, f), SHARED).replace("\\", "/")[:-5]
            if f.endswith(".luau") and (rel in ("Arena", "GameConfig", "Swings", "Brittle") or rel.split("/")[0] in ("Layouts", "Landmarks")):
                text = open(os.path.join(folder, f), encoding="utf8").read()
                parts.append(f'SOURCES["{rel}"] = [====[\n{text}]====]')
    return RUNNER.replace("--SOURCES--", "\n".join(parts)).replace("SEEDS do", f"{SEEDS} do").replace("7919, planet)", f"7919, planet, {AREA})").replace("< FIRST or planet > LAST then", f"< {FIRST} or planet > {LAST} then")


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
            arenas.append(dict(planet=int(w[1]), id=w[2], seed=int(w[3]), accent=w[4], shape=" ".join(w[5:]), P=[], F=[], S=[], L=None, H=[], W=[], R=[], ms=0))
        elif w[0] == "P":
            k = ("x", "z", "top", "half", "halfZ", "travel")
            p = dict(id=int(w[1]), kind=w[2], alongX=w[9] == "true", phase=float(w[10]), angle=float(w[11]), hold=float(w[12]), bottom=float(w[13]))
            p.update(zip(k, map(float, w[3:9])))
            arenas[-1]["P"].append(p)
        elif w[0] == "F":
            v = list(map(float, w[3:11]))
            arenas[-1]["F"].append(dict(bare=w[-1] == "true", id=int(w[1]), kind=w[2], a=v[0:3], b=v[3:6], half=v[6], height=v[7]))
        elif w[0] == "S":
            arenas[-1]["S"].append(list(map(float, w[1:])))
        elif w[0] == "L":
            arenas[-1]["L"] = list(map(float, w[1:]))
        elif w[0] == "H":
            arenas[-1]["H"].append(dict(id=int(w[1]), kind=w[2], x=float(w[3]), y=float(w[4]), z=float(w[5]), rope=float(w[6])))
        elif w[0] == "W":
            arenas[-1]["W"].append(list(map(float, w[1:])))
        elif w[0] == "T":
            arenas[-1]["ms"] = float(w[1])
        elif w[0] == "R":
            arenas[-1]["R"].append(line[2:])
    return arenas


# ground plans ------------------------------------------------------------------------------------------------------
def poly_of_platform(p):
    hx, hz = p["half"], p["halfZ"]
    if p["kind"] in ("Mover", "Wheel", "Metronome"):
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
        if p["kind"] not in ("Orbit", "Wheel", "Metronome"):
            out.append((f'{p["kind"]}{p["id"]}', p["kind"], poly_of_platform(p), p["id"]))
    for f in a["F"]:
        if f["kind"] in ("Wall", "Net", "Ramp") and not f["bare"]:
            out.append((f'{f["kind"]}{f["id"]}', f["kind"], poly_of_strip(f["a"], f["b"], f["half"]), None))
        elif f["kind"] in ("Fan", "Geyser"):
            x, _, z = f["a"]
            h = f["half"]
            out.append((f'Fan{f["id"]}', "Fan", [(x - h, z - h), (x + h, z - h), (x + h, z + h), (x - h, z + h)], None))
    for x, z, bottom, top, hx, hz in a["S"]:
        if bottom < 4:
            out.append(("Scenery", "Solid", [(x - hx, z - hz), (x + hx, z - hz), (x + hx, z + hz), (x - hx, z + hz)], None))
    if a["L"]:
        lx, lz, _ = a["L"]
        for n, _, poly, _ in [o for o in out if o[1] == "Solid"]:
            if any(abs(x - lx) > 23.5 * SCALE or abs(z - lz) > 23.5 * SCALE for x, z in poly):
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


STEP = 1.5
EDGE = 96 if AREA == 5 else 120  # Arena.PLAY_HALF, a boss (sector 5) has a smaller arena
SCALE = EDGE / 120  # Builder.fit


# hook anchors: checked apart from the code that hangs them, by sampling the places a swinging body can be -------------
def boxes(a):
    """every solid thing as (x, z, hx, hz, turn, bottom, top), platforms that travel at several places of their way"""
    out = []
    for p in a["P"]:
        top = 5 if p["kind"] == "Cannon" else p["top"] + (p["travel"] if p["kind"] == "Lift" else p["travel"] * 2 if p["kind"] == "Wheel" else 0)
        spots = [(p["x"], p["z"])]
        if p["kind"] == "Orbit":
            spots = [(p["x"] + math.cos(i * math.pi / 8) * p["travel"], p["z"] + math.sin(i * math.pi / 8) * p["travel"]) for i in range(16)]
        elif p["kind"] in ("Mover", "Wheel", "Metronome"):
            spots = [(p["x"] + (i * p["travel"] / 2 if p["alongX"] else 0), p["z"] + (0 if p["alongX"] else i * p["travel"] / 2)) for i in range(-2, 3)]
        out += [(x, z, p["half"], p["halfZ"], 0, 0, top) for x, z in spots]
    for x, z, bottom, top, hx, hz in a["S"]:
        out.append((x, z, hx, hz, 0, bottom, top))
    for f in a["F"]:
        if f["kind"] in ("Wall", "Net", "Ramp"):
            (ax, ay, az), (bx, _, bz) = f["a"], f["b"]
            out.append(((ax + bx) / 2, (az + bz) / 2, math.hypot(bx - ax, bz - az) / 2, f["half"], math.atan2(bz - az, bx - ax), 0, ay + f["height"]))
    return out


def ray_free(p, q, solid):
    for x, z, hx, hz, turn, low, top in solid:
        c, s = math.cos(turn), math.sin(turn)
        a, b = [((v[0] - x) * c + (v[2] - z) * s, v[1], -(v[0] - x) * s + (v[2] - z) * c) for v in (p, q)]
        t0, t1 = 0, 1
        for u, v, lo, hi in ((a[0], b[0], -hx, hx), (a[1], b[1], low, top), (a[2], b[2], -hz, hz)):
            d = v - u
            if abs(d) < 1e-9:
                if u <= lo or u >= hi:
                    t0 = 2
                continue
            m, n = sorted(((lo - u) / d, (hi - u) / d))
            t0, t1 = max(t0, m), min(t1, n)
        if t0 < t1:
            return False
    return True


REACH = 48  # Swings.Range


def check_anchors(a):
    bad, solid, H = [], boxes(a), a["H"]
    if len(H) < 7 or not any(h["kind"] == "Launch" for h in H):
        bad.append(f"only {len(H)} anchors")
    for h in H:
        name = f'{h["kind"]}{h["id"]}'
        near = [o for o in solid if math.hypot(o[0] - h["x"], o[1] - h["z"]) < h["rope"] + 4 + math.hypot(o[2], o[3])]
        hits = set()
        for i in range(24):  # the body: feet 3 under its middle, 1.5 wide, everywhere on ropes of several lengths
            for k in range(-8, 5):
                for part in (1, 0.75, 0.5):
                    e, w, r = k * math.pi / 16, i * math.pi / 12, h["rope"] * part
                    x, y, z = h["x"] + math.cos(w) * math.cos(e) * r, h["y"] + math.sin(e) * r, h["z"] + math.sin(w) * math.cos(e) * r
                    if y - 3 < 1.9:
                        hits.add("the floor")
                    if max(abs(x), abs(z)) + 1.5 > EDGE + 2:
                        hits.add("the wall")
                    for ox, oz, hx, hz, turn, low, top in near:
                        c, s = math.cos(turn), math.sin(turn)
                        u, v = abs((x - ox) * c + (z - oz) * s) - hx, abs(-(x - ox) * s + (z - oz) * c) - hz
                        if y - 3 < top and y + 2 > low and math.hypot(max(u, 0), max(v, 0)) < 1.5:
                            hits.add(f"something {top:.0f} high at {ox:.0f},{oz:.0f}")
        bad += [f"{name} swings into {what}" for what in hits]
        here = (h["x"], h["y"], h["z"])
        spots = [(p["x"], p["top"] + 3.5, p["z"]) for p in a["P"] if p["kind"] not in ("Orbit", "Mover", "Cannon", "Wheel", "Metronome")]
        ground = [(x, 3.5, z) for x in range(6 - EDGE, EDGE - 5, 6) for z in range(6 - EDGE, EDGE - 5, 6) if math.dist((x, 3.5, z), here) < REACH - 1]

        def outside(g, o):
            c, s = math.cos(o[4]), math.sin(o[4])
            u, v = abs((g[0] - o[0]) * c + (g[2] - o[1]) * s) - o[2], abs(-(g[0] - o[0]) * s + (g[2] - o[1]) * c) - o[3]
            return math.hypot(max(u, 0), max(v, 0)) >= 1

        ground = [g for g in ground if all(outside(g, o) for o in solid)]

        def seen(places):
            return sum(1 for s in places if math.dist(s, here) < REACH - 1 and ray_free(s, here, solid))

        h["roofs"], h["ground"] = seen(spots), seen(ground)
        if h["ground"] < 5:
            bad.append(f'{name} is only seen from {h["ground"]} places on the floor')
        links = [o for o in H if o is not h and math.hypot(o["x"] - h["x"], o["z"] - h["z"]) < 50 and ray_free(here, (o["x"], o["y"], o["z"]), solid)]
        h["links"] = len(links)
        if not links:
            bad.append(f"{name} leads nowhere")
    if H:
        seen_, todo = {1}, [H[0]]
        while todo:
            h = todo.pop()
            for o in H:
                if o["id"] not in seen_ and math.hypot(o["x"] - h["x"], o["z"] - h["z"]) < 50:
                    seen_.add(o["id"])
                    todo.append(o)
        if len(seen_) < len(H):
            bad.append("the anchors do not hang together")
        if not any(math.dist((0, 3.5, 26), (h["x"], h["y"], h["z"])) < REACH + 6 for h in H):
            bad.append("no anchor near the start")
    for i, wide, low, fast, slow in a["W"]:
        if wide > 1 or fast > 79 or slow < 30:
            bad.append(f"swing {i:.0f}: {wide:.1f} over its rope, speed {slow:.0f} to {fast:.0f}")
    return bad


def check(a):
    solid = solid_polys(a)
    bad = list(a["R"])
    landmark_ids = {p["id"] for p in a["P"][:40] if p["kind"] == "Solid"}
    for i, (n1, k1, p1, id1) in enumerate(solid):
        for x, z in p1:
            if max(abs(x), abs(z)) > EDGE + (0.8 if AREA == 5 else 0.01):
                bad.append(f"{n1} outside")
                break
        if gap(p1, [(x * SCALE, z * SCALE) for x, z in ((-20, 14), (20, 14), (20, 38), (-20, 38))]) < -0.01:
            bad.append(f"{n1} on the start")
        for n2, k2, p2, id2 in solid[i + 1:]:
            if k1 == k2 == "Solid" or k1 == k2 == "Rock" and any(p["id"] in (id1, id2) and p["bottom"] for p in a["P"]):
                continue
            g = gap(p1, p2)
            if g < -0.26:
                bad.append(f"{n1} x {n2} overlap {g:.1f}")
    for p in a["P"]:
        if p["kind"] == "Orbit":
            near, far = p["travel"] - p["half"] * 1.42, p["travel"] + p["half"] * 1.42
            if max(abs(p["x"]), abs(p["z"])) + far > EDGE:
                bad.append("Orbit outside")
            for n, _, poly, _ in solid:
                d = dist_point_poly(p["x"], p["z"], poly)
                e = max(math.hypot(x - p["x"], z - p["z"]) for x, z in poly)
                if d < far and e > near:
                    bad.append(f'Orbit{p["id"]} x {n}')
    # the floor: can a small (1.5) and a bulky (3) monster or player get everywhere?
    walls = [s for s in solid if s[1] != "Fan"]
    n = int((EDGE * 2 - 3) / STEP)
    for r, need in ((1.5, 0.99), (3, 0.97)):
        ok = {}
        for i in range(n + 1):
            for k in range(n + 1):
                x, z = 1.5 - EDGE + i * STEP, 1.5 - EDGE + k * STEP
                hit = False
                for _, _, poly, _ in walls:
                    if min(q[0] for q in poly) - r < x < max(q[0] for q in poly) + r and min(q[1] for q in poly) - r < z < max(q[1] for q in poly) + r and dist_point_poly(x, z, poly) < r:
                        hit = True
                        break
                if not hit:
                    ok[(i, k)] = True
        start = (int((EDGE - 1.5) / STEP), int((EDGE - 1.5 + 26) / STEP))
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
            moving = [t["travel"] if t["kind"] in ("Mover", "Orbit", "Wheel", "Metronome") else 0 for t in (p, q)]
            dx = abs(p["x"] - q["x"]) - p["half"] - q["half"] - (moving[0] if p["alongX"] or p["kind"] == "Orbit" else 0) - (moving[1] if q["alongX"] or q["kind"] == "Orbit" else 0)
            dz = abs(p["z"] - q["z"]) - p["halfZ"] - q["halfZ"] - (moving[0] if not p["alongX"] or p["kind"] == "Orbit" else 0) - (moving[1] if not q["alongX"] or q["kind"] == "Orbit" else 0)
            d = math.hypot(max(dx, 0), max(dz, 0))
            ptop = p["top"] + (p["travel"] if p["kind"] == "Lift" else p["travel"] * 2 if p["kind"] == "Wheel" else 0)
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
        if f["kind"] == "Geyser":
            if owner(f["b"], f["b"][1]) is None:
                bad.append(f'Geyser{f["id"]} aims at nothing')
        if f["kind"] in ("Zip", "Rail", "Ring", "Tube", "Portal"):
            up, down = {"Tube": (3.4, 3.4), "Portal": (0, 0), "Zip": (7.5, 7), "Rail": (0.75, 0.75), "Ring": (7, 0)}[f["kind"]]
            i, j = owner(f["a"], f["a"][1] - up), owner(f["b"], f["b"][1] - down)
            if i is None or j is None:
                bad.append(f'{f["kind"]}{f["id"]} hangs in the air')
                continue
            hop[i].add(j)
            if f["kind"] in ("Rail", "Tube", "Portal"):
                hop[j].add(i)
    reached = {p["id"] for p in P if p["top"] <= 16}
    todo = list(reached)
    while todo:
        for q in hop[todo.pop()]:
            if q not in reached:
                reached.add(q)
                todo.append(q)
    rocky = any(p["kind"] == "Rock" for p in P)  # climbed from the floor, the way on may lead over it
    for p in [] if rocky else P:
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
    if a["loop"] < 0.7 and not rocky:
        bad.append(f'only {a["loop"]:.2f} of the platforms hang together')
    count = len([p for p in P if p["kind"] != "Solid"])
    if count > 74 or len(a["F"]) > 32:
        bad.append(f'budget: {count} platforms, {len(a["F"])} features')
    return bad + check_anchors(a)


# maps ----------------------------------------------------------------------------------------------------------------
def draw(a, size=480):
    im = Image.new("RGB", (size, size + 26), "#20242c")
    d = ImageDraw.Draw(im)
    s = size / (EDGE + 8) / 2
    X = lambda x: (x + EDGE + 8) * s
    Z = lambda z: (z + EDGE + 8) * s + 26
    font = ImageFont.load_default(14)
    d.rectangle([X(-EDGE), Z(-EDGE), X(EDGE), Z(EDGE)], fill="#39404d")
    if a["L"]:
        x, z, _ = a["L"]
        d.rectangle([X(x - 22 * SCALE), Z(z - 22 * SCALE), X(x + 22 * SCALE), Z(z + 22 * SCALE)], fill="#5b4a70")
    for p in a["P"]:
        k = p["kind"]
        level = min(p["top"] / 22, 1)
        c = tuple(int(u + (v - u) * level) for u, v in zip((70, 110, 90), (235, 250, 200)))
        c = {"Bouncer": (255, 80, 160), "Cannon": (255, 60, 50), "Mover": (80, 170, 255), "Lift": (170, 110, 255), "Orbit": (90, 220, 255), "Wheel": (255, 150, 220), "Metronome": (120, 150, 255)}.get(k, c)
        x, z = p["x"], p["z"]
        if k in ("Mover", "Wheel", "Metronome"):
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
    colour = {"Zip": "#ffe14a", "Rail": "#ff9a2e", "Bar": "#ffffff", "Wall": "#d05cff", "Net": "#58e070", "Ring": "#ff4fd8", "Ramp": "#c9a26a", "Fan": "#7ff", "Tube": "#66ffd9", "Portal": "#c46bff", "Geyser": "#ffffff"}
    for f in a["F"]:
        if f["kind"] in ("WheelFrame", "Arm"):
            continue
        A, B, c = f["a"], f["b"], colour[f["kind"]]
        if f["kind"] == "Fan":
            d.ellipse([X(A[0] - 4.5), Z(A[2] - 4.5), X(A[0] + 4.5), Z(A[2] + 4.5)], outline=c, width=3)
        elif f["kind"] == "Ramp":
            d.polygon([(X(x), Z(z)) for x, z in poly_of_strip(A, B, f["half"])], fill=c)
        else:
            d.line([X(A[0]), Z(A[2]), X(B[0]), Z(B[2])], fill=c, width={"Wall": 4, "Net": 4, "Rail": 3}.get(f["kind"], 2))
            if f["kind"] == "Ring":
                d.ellipse([X(A[0] - 3), Z(A[2] - 3), X(A[0] + 3), Z(A[2] + 3)], outline=c, width=2)
    for h in a["H"]:
        x, z, c = h["x"], h["z"], "#7cf23f" if h["kind"] == "Swing" else "#ff5a3c"
        if h["kind"] == "Swing":
            d.ellipse([X(x - h["rope"]), Z(z - h["rope"]), X(x + h["rope"]), Z(z + h["rope"])], outline=c)
        d.ellipse([X(x - 3), Z(z - 3), X(x + 3), Z(z + 3)], fill=c, outline="black")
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
            print(f'{a["planet"]:2} {a["id"]:9} {count} platforms, {len(a["F"])} features {kinds}, hop {a["loop"]:.2f}, floor {a["floor3"]:.2f}, {a["ms"]:.0f} ms, {len(a["H"])} anchors ({min((h["links"] for h in a["H"]), default=0)}+ links), ropes {min((h["rope"] for h in a["H"]), default=0):.0f} to {max((h["rope"] for h in a["H"]), default=0):.0f}')
            draw(a).save(os.path.join(OUT, f'{a["planet"]:02}_{a["id"]}.png'))
        if bad:
            print(f'   {a["id"]} seed {a["seed"]}: ' + "; ".join(bad[:8]) + (f" and {len(bad) - 8} more" if len(bad) > 8 else ""))
    if len(sys.argv) > 3:
        print(f"{len(arenas)} arenas, {total} problems")
        return
    sheet = Image.new("RGB", (5 * 380, 6 * 400))
    for i in first:
        sheet.paste(draw(first[i], 374), (((i - 1) % 5) * 380, ((i - 1) // 5) * 400))
    sheet.save(os.path.join(OUT, "_sheet.png"))
    print(f"{len(arenas)} arenas, {total} problems")


if __name__ == "__main__":
    main()
