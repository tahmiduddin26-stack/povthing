"""Modelling kit: every mesh in the game is built with this (monsters, bosses, props, guns, outfits).

STYLE  Chunky vinyl toys that read from a high camera. Low poly mesh, rich painted texture:
       the kit sculpts a smooth high-poly version, decimates it, then bakes painted colour,
       patterns, soft shadows, top light and edge highlights into one texture per model.

RULES (the game code depends on them)
  * 1 unit = 1 stud. Z is up. The model FACES +Y. Feet on Z = 0, centred on X = Y = 0.
  * Pieces are separate meshes that swing around a joint. Names allowed: Body (required), Head,
    Jaw, ArmL, ArmR, LegL, LegR, LegBL, LegBR, WingL, WingR, Tail, Extra. L is at -X.
  * Budgets (triangles): monster 1100, elite 2000, boss 5500, prop 500.
  * The game camera looks DOWN at 57 degrees. Faces must point up and forward (look z about 0.75),
    wings and fins must lie flat enough to be seen from above, mouths sit high on the front.

SCRIPT SHAPE
    import kit
    S = kit.Set("gardens")            # one file per set

    @S.model(tris=1100)               # function name = model name
    def Gloopling(m):
        m.piece("Body", joint=(0, 0, 0))
        m.ball((0, 0, 1.2), (1.3, 1.2, 1.1), "#7BE04A", tex="goo", soft="b")
        m.eye((-0.5, 1.0, 1.6), 0.34)

    S.run()

RUN  py -3 run.py gardens.py --only Gloopling --draft     shape check, a few seconds
     py -3 run.py gardens.py --only Gloopling             full bake
     py -3 run.py gardens.py --pack                       merge every baked model into out/gardens.glb
Look at out/<set>/<Name>.png after each run (left: game camera, right: hero view).

SHAPES  Every shape takes: color, tex (pattern), c2 (pattern's second colour), ts (pattern scale),
        soft ("" = its own hard-edged part; any name = melted together with the other shapes in
        this piece that share that name, for organic bodies).
"""

import json
import math
import os
import sys
import time

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
INK = "#1B1830"
MONSTERS = "gardens candy hollow reef docks molten cosmos sands neon diner".split()  # these sets get mean eyes, see mean_eyes()
FIRE, EMBER = "#FFE11A", "#FF5200"  # their eyes: burning yellow, orange round a slit
PIECES = "Body Head Jaw ArmL ArmR LegL LegR LegBL LegBR WingL WingR Tail Extra".split()
TEX = "plain skin goo fur scales stripes spots stone wood metal cloth bone leaf lava crystal feather shell brick glow eye".split()


def _lin(c):
    """#RRGGBB -> linear rgb."""
    c = c.lstrip("#")
    v = [int(c[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]


def shade(c, f):
    """Lighter (f > 1) or darker (f < 1) version of a hex colour."""
    c = c.lstrip("#")
    v = [int(c[i : i + 2], 16) for i in (0, 2, 4)]
    v = [x + (255 - x) * (f - 1) if f > 1 else x * f for x in v]
    return "#%02X%02X%02X" % tuple(int(max(0, min(255, x))) for x in v)


class Model:
    def __init__(self, name, tris, res):
        self.name, self.tris, self.res = name, tris, res
        self.pieces = {}
        self.current = None
        self.ghosts = []
        self.mean = False

    def mannequin(self):
        """Grey Roblox avatar (5 studs tall, faces +Y) shown in previews only, for fitting outfits. Never exported."""
        blocks = [((0, 0, 4.6), (1.2, 1.2, 1.2), 0.3), ((0, 0, 3), (2, 1, 2), 0.1), ((-0.5, 0, 1), (0.98, 1, 2), 0.1), ((0.5, 0, 1), (0.98, 1, 2), 0.1),
                  ((-1.5, 0, 3), (0.98, 1, 2), 0.1), ((1.5, 0, 3), (0.98, 1, 2), 0.1)]
        for loc, size, b in blocks:
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=1)
            bmesh.ops.scale(bm, vec=size, verts=bm.verts)
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=2, affect="EDGES", profile=0.5)
            bm.transform(Matrix.Translation(loc))
            me = bpy.data.meshes.new("ghost")
            bm.to_mesh(me)
            bm.free()
            ob = bpy.data.objects.new("ghost", me)
            bpy.context.scene.collection.objects.link(ob)
            ob.hide_render = True  # must not cast baked shadows on the outfit
            self.ghosts.append(ob)
        return self

    # ------------------------------------------------------------------ structure
    def piece(self, name, joint=(0, 0, 0)):
        """Start (or return to) a piece. joint = the point it swings around."""
        assert name in PIECES, f"unknown piece {name}"
        if name not in self.pieces:
            self.pieces[name] = {"joint": Vector(joint), "parts": []}
        self.current = name
        return self

    def _add(self, bm, loc, rot, color, tex="plain", c2=None, ts=1.0, soft="", smooth=True, eye=None):
        assert self.current, "call piece() first"
        assert tex in TEX, f"unknown tex {tex}: {TEX}"
        if eye and self.mean:
            color, c2 = FIRE, EMBER
            eye.update(size=min(eye["size"], 0.45), slit=True)
        bm.transform(Matrix.Translation(Vector(loc)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4())
        bm.normal_update()  # recalc trusts the stored normals, which are stale after moving the shape
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for f in bm.faces:
            f.smooth = smooth
        me = bpy.data.meshes.new("part")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("part", me)
        bpy.context.scene.collection.objects.link(ob)
        self.pieces[self.current]["parts"].append(
            {"ob": ob, "c": _lin(color), "c2": _lin(c2 or shade(color, 0.62)), "tex": tex, "ts": ts, "soft": soft, "eye": eye}
        )
        return self

    def mirror(self, fn):
        """fn(s) runs for s = -1 (left) and s = +1 (right)."""
        fn(-1)
        fn(1)
        return self

    # ------------------------------------------------------------------ shapes
    def ball(self, loc, r, color, rot=(0, 0, 0), detail=2, **kw):
        """Ellipsoid, r = radius or (rx, ry, rz). detail 1 = 80 tris, 2 = 320 (soft shapes: any)."""
        r = (r, r, r) if not hasattr(r, "__len__") else r
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3 if kw.get("soft") else detail, radius=1)
        bmesh.ops.scale(bm, vec=r, verts=bm.verts)
        return self._add(bm, loc, rot, color, **kw)

    def box(self, loc, size, color, rot=(0, 0, 0), bevel=0.12, taper=1.0, **kw):
        """Bevelled box, size = full size. taper scales the top face (number or (x, y))."""
        tx, ty = taper if hasattr(taper, "__len__") else (taper, taper)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        for v in bm.verts:
            if v.co.z > 0:
                v.co.x *= tx
                v.co.y *= ty
        bmesh.ops.scale(bm, vec=size, verts=bm.verts)
        b = min(bevel, min(size) * 0.45)
        if b > 0:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=1, affect="EDGES", profile=0.5)
        kw.setdefault("smooth", False)
        return self._add(bm, loc, rot, color, **kw)

    def lathe(self, loc, profile, color, rot=(0, 0, 0), sides=12, **kw):
        """Spin a list of (radius, z) points around Z: pots, shells, hats, jars, mushrooms, barrels."""
        bm = bmesh.new()
        rings = []
        for r, z in profile:
            if r < 1e-3:
                rings.append([bm.verts.new((0, 0, z))])
            else:
                rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / sides), r * math.sin(2 * math.pi * i / sides), z)) for i in range(sides)])
        for a, b in zip(rings, rings[1:]):
            for i in range(sides):
                j = (i + 1) % sides
                q = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
                q = list(dict.fromkeys(q))
                if len(q) >= 3:
                    bm.faces.new(q)
        for ring in (rings[0], rings[-1]):
            if len(ring) > 2:
                bm.faces.new(ring)
        return self._add(bm, loc, rot, color, **kw)

    def cyl(self, loc, r, h, color, rot=(0, 0, 0), sides=12, top=None, bevel=0.06, **kw):
        """Cylinder along Z centred on loc; top = top radius."""
        t = r if top is None else top
        b = min(bevel, h * 0.3, r * 0.4)
        prof = [(max(r - b, 0), -h / 2), (r, -h / 2 + b), (t, h / 2 - b), (max(t - b, 0), h / 2)] if b > 0 else [(r, -h / 2), (t, h / 2)]
        return self.lathe(loc, prof, color, rot, sides, **kw)

    def cone(self, loc, r, h, color, rot=(0, 0, 0), sides=8, **kw):
        """Cone along Z, centred on loc, point up."""
        return self.lathe(loc, [(r, -h / 2), (0, h / 2)], color, rot, sides, **kw)

    def torus(self, loc, r, thick, color, rot=(0, 0, 0), sides=14, ring=6, **kw):
        bm = bmesh.new()
        rows = [
            [
                bm.verts.new(
                    ((r + thick * math.cos(2 * math.pi * j / ring)) * math.cos(2 * math.pi * i / sides), (r + thick * math.cos(2 * math.pi * j / ring)) * math.sin(2 * math.pi * i / sides), thick * math.sin(2 * math.pi * j / ring))
                )
                for j in range(ring)
            ]
            for i in range(sides)
        ]
        for i in range(sides):
            for j in range(ring):
                bm.faces.new((rows[i][j], rows[(i + 1) % sides][j], rows[(i + 1) % sides][(j + 1) % ring], rows[i][(j + 1) % ring]))
        return self._add(bm, loc, rot, color, **kw)

    def tube(self, points, radii, color, sides=8, curve=True, **kw):
        """Tapered tube through points: horns, tentacles, tails, limbs, handles. End radius ~0 = pointed."""
        pts = [Vector(p) for p in points]
        radii = [radii] * len(pts) if not hasattr(radii, "__len__") else list(radii)
        if curve and len(pts) > 2:  # Catmull-Rom so few points give a smooth bend
            np_, nr = [], []
            for i in range(len(pts) - 1):
                p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
                for t in (0, 0.5):
                    np_.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t**3))
                    nr.append(radii[i] + (radii[i + 1] - radii[i]) * t)
            pts, radii = np_ + [pts[-1]], nr + [radii[-1]]
        bm = bmesh.new()
        rings = []
        up = Vector((0.013, 0.021, 1)).normalized()
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            # carry the ring's direction along the path: recomputing it twists the tube where the path turns vertical
            x = d.cross(up) if i == 0 else x - d * x.dot(d)
            x = x.normalized() if x.length > 1e-3 else d.orthogonal().normalized()
            y = d.cross(x).normalized()
            if rings and radii[i] < 0.02:
                rings.append([bm.verts.new(p)])
                continue
            rings.append([bm.verts.new(p + (x * math.cos(2 * math.pi * j / sides) + y * math.sin(2 * math.pi * j / sides)) * max(radii[i], 0.02)) for j in range(sides)])
        for a, b in zip(rings, rings[1:]):
            for j in range(sides):
                q = [a[j % len(a)], a[(j + 1) % sides % len(a)], b[(j + 1) % sides % len(b)], b[j % len(b)]]
                q = list(dict.fromkeys(q))
                if len(q) >= 3:
                    bm.faces.new(q)
        for ring in (rings[0], rings[-1]):
            if len(ring) > 2:
                bm.faces.new(ring)
        return self._add(bm, (0, 0, 0), (0, 0, 0), color, **kw)

    def plate(self, loc, outline, thick, color, rot=(0, 0, 0), bevel=0.0, **kw):
        """Flat cut-out: outline = list of (x, z) points, extruded along Y. Wings, fins, signs, crowns, leaves."""
        bm = bmesh.new()
        vs = [bm.verts.new((x, -thick / 2, z)) for x, z in outline]
        f = bm.faces.new(vs)
        ex = bmesh.ops.extrude_face_region(bm, geom=[f])
        bmesh.ops.translate(bm, vec=(0, thick, 0), verts=[v for v in ex["geom"] if isinstance(v, bmesh.types.BMVert)])
        if bevel > 0:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES", profile=0.5)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        kw.setdefault("smooth", False)
        return self._add(bm, loc, rot, color, **kw)

    def crystal(self, loc, r, h, color, rot=(0, 0, 0), sides=6, **kw):
        """Faceted gem spike standing on loc."""
        kw.setdefault("tex", "crystal")
        kw.setdefault("smooth", False)
        return self.lathe(loc, [(r * 0.7, 0), (r, h * 0.3), (r * 0.72, h * 0.72), (0, h)], color, rot, sides, **kw)

    # ------------------------------------------------------------------ faces
    def eye(self, loc, r, look=(0, 1, 0.75), iris="#3A2A6B", white="#FFFFFF", pupil=INK, size=0.62, slit=False, lid=None, lid_open=0.6, angry=False, sad=False, glow=False):
        """Painted cartoon eye. size = iris size 0..1, slit = cat/reptile pupil. lid = colour of an eyelid,
        lid_open 0..1 (0.25 sleepy, 0.6 normal, 0.9 wide), angry/sad tilts it. glow = one flat bright colour (use white= for the colour)."""
        d = Vector(look).normalized()
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=r)
        bm.transform(d.to_track_quat("Z", "Y").to_matrix().to_4x4())
        side = -1 if loc[0] < 0 else 1
        self._add(bm, loc, (0, 0, 0), white, tex="glow" if glow else "eye", c2=iris,
                  eye=None if glow else {"c": Vector(loc), "d": d, "size": size, "slit": slit, "pupil": _lin(pupil)})
        if lid and self.mean and not glow:
            self.pieces[self.current]["parts"][-1]["eye"]["lid"] = lid  # mean_eyes() makes it
        elif lid:
            # a cap over the back and top of the eye; its rim crosses the iris lid_open of the way up
            right = d.cross(Vector((0, 0, 1))).normalized()
            up = right.cross(d).normalized()
            t = math.radians(24 if angry else -20 if sad else 0)
            up = (up * math.cos(t) + Vector((-side, 0, 0)) * math.sin(t)).normalized()
            cut = math.radians(-4 + 52 * lid_open)
            n = -math.sin(cut) * d + math.cos(cut) * up
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=r * 1.09)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context="VERTS")
            edge = [e for e in bm.edges if e.is_boundary]
            if edge:
                bmesh.ops.contextual_create(bm, geom=edge)
            bm.transform(n.to_track_quat("Z", "Y").to_matrix().to_4x4())
            self._add(bm, loc, (0, 0, 0), lid, tex="plain", smooth=True)
        return self

    def tooth(self, loc, r, h, color="#FFF3D2", down=True, rot=(0, 0, 0)):
        return self.cone(loc, r, h, color, rot=(180 + rot[0], rot[1], rot[2]) if down else rot, sides=5, tex="bone")

    def teeth(self, center, width, n, h, down=True, color="#FFF3D2", bow=0.0):
        """Row of n teeth across X at center; bow pushes the outer ones back along Y."""
        for i in range(n):
            t = 0 if n == 1 else (i / (n - 1)) * 2 - 1
            self.tooth((center[0] + t * width / 2, center[1] - bow * t * t, center[2]), width / n * 0.48, h * (1 - 0.25 * abs(t)), color, down)
        return self

    def spikes(self, center, radius, n, r, h, color, tilt=60, start=0, arc=360, **kw):
        """Ring of cones around Z pointing outwards. tilt 0 = straight up, 90 = flat out."""
        kw.setdefault("tex", "bone")
        for i in range(n):
            a = math.radians(start + arc * i / (n if arc == 360 else max(n - 1, 1)))
            d = Vector((math.cos(a) * math.sin(math.radians(tilt)), math.sin(a) * math.sin(math.radians(tilt)), math.cos(math.radians(tilt))))
            p = Vector(center) + Vector((math.cos(a), math.sin(a), 0)) * radius + d * h * 0.4
            e = d.to_track_quat("Z", "Y").to_euler()
            self.cone(p, r, h, color, rot=tuple(math.degrees(x) for x in e), sides=kw.get("sides", 5), **{k: v for k, v in kw.items() if k != "sides"})
        return self


def mean_eyes(m):
    """Every monster eye gets a dark, heavy lid that dips towards the nose. Runs when the model is finished, so heads
    that were turned or moved later are right too. Rows of tiny eyes only glow. A single eye gets a flat scowl."""
    for pn, p in m.pieces.items():
        eyes = [q for q in p["parts"] if q["eye"]]
        for q in eyes:
            q["eye"]["r"] = max((v.co - q["eye"]["c"]).length for v in q["ob"].data.vertices)
        if not eyes:
            continue
        most = max(q["eye"]["r"] for q in eyes)
        big = [q["eye"] for q in eyes if q["eye"]["r"] > most * 0.5]
        if len(big) > 5:
            continue
        mid = sum(e["c"].x for e in big) / len(big)
        m.current = pn
        for e in big:
            r, d = e["r"], e["d"]
            right = d.cross(Vector((0, 0, 1))).normalized()
            up = right.cross(d).normalized()
            off = e["c"].x - mid
            side = 0 if abs(off) < r * 0.3 else 1 if off > 0 else -1
            t = math.radians(27)
            if side:
                up = (up * math.cos(t) + Vector((-side, 0, 0)) * math.sin(t)).normalized()
            cut = math.radians(13 if side else 9)
            n = math.cos(cut) * up - math.sin(cut) * d
            bm = bmesh.new()
            bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=6, radius=r * 1.12)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context="VERTS")
            bmesh.ops.contextual_create(bm, geom=[x for x in bm.edges if x.is_boundary])
            bm.transform(n.to_track_quat("Z", "Y").to_matrix().to_4x4())
            m._add(bm, e["c"], (0, 0, 0), shade(e.get("lid") or "#5A3F7A", 0.42), tex="plain")


# ---------------------------------------------------------------------- painting
class Painter:
    """Builds the Cycles materials whose emission is the finished, hand-painted looking colour."""

    def __init__(self, radius, height):
        self.radius, self.height = radius, height
        self.cache = {}
        self.eyes = []  # mean eyes: they light up the skin around them

    def material(self, tex):
        if tex in self.cache:
            return self.cache[tex]
        mat = bpy.data.materials.new("paint_" + tex)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        N, L = nt.nodes.new, nt.links.new

        def val(x):
            n = N("ShaderNodeValue")
            n.outputs[0].default_value = x
            return n.outputs[0]

        def math_(op, a, b=None, c=None, clamp=False):
            n = N("ShaderNodeMath")
            n.operation = op
            n.use_clamp = clamp
            for i, x in enumerate((a, b, c)):
                if x is None:
                    continue
                if isinstance(x, (int, float)):
                    n.inputs[i].default_value = x
                else:
                    L(x, n.inputs[i])
            return n.outputs[0]

        def ramp(x, lo, hi):  # smoothstep
            n = N("ShaderNodeMapRange")
            n.interpolation_type = "SMOOTHSTEP"
            L(x, n.inputs["Value"])
            n.inputs["From Min"].default_value = lo
            n.inputs["From Max"].default_value = hi
            return n.outputs["Result"]

        def mix(f, a, b, mode="MIX"):
            n = N("ShaderNodeMix")
            n.data_type = "RGBA"
            n.blend_type = mode
            ins = [s for s in n.inputs if s.type == "RGBA"]
            fac = n.inputs[0]
            if isinstance(f, (int, float)):
                fac.default_value = f
            else:
                L(f, fac)
            for s, x in zip(ins, (a, b)):
                if isinstance(x, (tuple, list)):
                    s.default_value = (*x, 1)
                else:
                    L(x, s)
            return next(o for o in n.outputs if o.type == "RGBA")

        def attr(name, out="Color"):
            n = N("ShaderNodeAttribute")
            n.attribute_name = name
            return n.outputs[out]

        def scaled(v, sx, sy, sz):
            n = N("ShaderNodeVectorMath")
            n.operation = "MULTIPLY"
            L(v, n.inputs[0])
            n.inputs[1].default_value = (sx, sy, sz)
            return n.outputs[0]

        def noise(v, scale, detail=2.0, dist=0.0):
            n = N("ShaderNodeTexNoise")
            L(v, n.inputs["Vector"])
            n.inputs["Scale"].default_value = scale
            n.inputs["Detail"].default_value = detail
            n.inputs["Distortion"].default_value = dist
            return next(o for o in n.outputs if o.name in ("Factor", "Fac"))

        def voronoi(v, scale, feature="F1", out="Distance", rnd=1.0):
            n = N("ShaderNodeTexVoronoi")
            n.feature = feature
            L(v, n.inputs["Vector"])
            n.inputs["Scale"].default_value = scale
            n.inputs["Randomness"].default_value = rnd
            return n.outputs[out]

        def wobble(v, amount, scale):
            n = N("ShaderNodeTexNoise")
            L(v, n.inputs["Vector"])
            n.inputs["Scale"].default_value = scale
            col = next(o for o in n.outputs if o.type == "RGBA")
            s = N("ShaderNodeVectorMath")
            s.operation = "SUBTRACT"
            L(col, s.inputs[0])
            s.inputs[1].default_value = (0.5, 0.5, 0.5)
            m = N("ShaderNodeVectorMath")
            m.operation = "MULTIPLY_ADD"
            L(s.outputs[0], m.inputs[0])
            m.inputs[1].default_value = (amount,) * 3
            L(v, m.inputs[2])
            return m.outputs[0]

        def bright(c, k=1.5, add=0.05):
            """Brighter, still saturated."""
            n = N("ShaderNodeVectorMath")
            n.operation = "MULTIPLY_ADD"
            L(c, n.inputs[0])
            n.inputs[1].default_value = (k,) * 3
            n.inputs[2].default_value = (add,) * 3
            return n.outputs[0]

        def val_shift(c, f, amount):
            """Brighten / darken c by (f - 0.5) * amount."""
            k = math_("MULTIPLY_ADD", math_("SUBTRACT", f, 0.5), amount, 1.0)
            n = N("ShaderNodeVectorMath")
            n.operation = "SCALE"
            L(c, n.inputs[0])
            L(k, n.inputs["Scale"])
            return n.outputs[0]

        col, col2 = attr("Col"), attr("Col2")
        geo = N("ShaderNodeNewGeometry")
        pos = geo.outputs["Position"]
        # pattern space: a model always spans about 2 units, so patterns look alike at every size
        ps = N("ShaderNodeVectorMath")
        ps.operation = "SCALE"
        L(pos, ps.inputs[0])
        L(math_("MULTIPLY", attr("Ts", "Fac"), 1.0 / self.radius), ps.inputs["Scale"])
        p = ps.outputs[0]
        brush = noise(scaled(p, 1, 1, 0.55), 3.2, 4, 0.6)  # broad uneven brushwork on everything
        c = val_shift(col, brush, 0.34)
        ao_power, edge_power, light_power = 1.0, 0.5, 1.0

        if tex == "skin":
            v = voronoi(wobble(p, 0.12, 5), 7)
            c = mix(math_("MULTIPLY", ramp(v, 0.26, 0.14), 0.45), c, col2)
            c = mix(math_("MULTIPLY", ramp(noise(p, 2.2, 2), 0.5, 0.75), 0.35), c, col2)
        elif tex == "goo":
            b = voronoi(p, 3.4, "SMOOTH_F1")
            c = mix(math_("MULTIPLY", ramp(b, 0.62, 0.2), 0.7), c, bright(col, 1.55, 0.03))
            ringv = voronoi(p, 6.5)
            ringm = math_("MULTIPLY", ramp(ringv, 0.16, 0.2), ramp(ringv, 0.27, 0.22))
            c = mix(math_("MULTIPLY", ringm, 0.55), c, bright(col, 1.9, 0.16))
            c = mix(math_("MULTIPLY", ramp(noise(p, 2.4, 1), 0.52, 0.72), 0.6), c, col2)
            edge_power = 0.3
        elif tex == "fur":
            q = wobble(p, 0.25, 2.6)
            s1 = noise(scaled(q, 12, 12, 2.4), 1.0, 2)
            s2 = noise(scaled(q, 30, 30, 7), 1.0, 1)
            c = mix(math_("MULTIPLY", ramp(s1, 0.54, 0.34), 0.8), c, col2)
            c = mix(math_("MULTIPLY", ramp(s2, 0.55, 0.7), 0.6), c, bright(col, 1.6, 0.05))
        elif tex in ("scales", "feather"):
            sz = 0.62 if tex == "feather" else 1.0
            q = scaled(p, 7.5, 7.5, 7.5 * sz)
            e = voronoi(q, 1.0, "DISTANCE_TO_EDGE", rnd=0.55)
            f1 = voronoi(q, 1.0, rnd=0.55)
            c = mix(math_("MULTIPLY", ramp(f1, 0.2, 0.62), 0.6), c, col2)
            c = mix(math_("MULTIPLY", ramp(e, 0.09, 0.02), 0.85), c, mix(0.6, col2, (0.02, 0.01, 0.05)))
            c = mix(math_("MULTIPLY", ramp(f1, 0.26, 0.05), 0.6), c, bright(col, 1.6, 0.05))
        elif tex == "stripes":
            w = N("ShaderNodeTexWave")
            w.bands_direction = "Y"
            L(wobble(p, 0.35, 2.2), w.inputs["Vector"])
            w.inputs["Scale"].default_value = 1.15
            c = mix(ramp(w.outputs["Fac"] if "Fac" in w.outputs else w.outputs[1], 0.52, 0.62), c, val_shift(col2, brush, 0.3))
        elif tex == "spots":
            v = voronoi(wobble(p, 0.1, 6), 3.6, rnd=0.85)
            c = mix(ramp(v, 0.31, 0.27), c, val_shift(col2, brush, 0.3))
            c = mix(math_("MULTIPLY", math_("MULTIPLY", ramp(v, 0.31, 0.29), ramp(v, 0.22, 0.26)), 0.35), c, (0.02, 0.01, 0.05))
        elif tex in ("stone", "brick"):
            q = wobble(p, 0.3, 3.5)
            n = noise(p, 5.5, 6)
            c = mix(ramp(n, 0.36, 0.62), mix(0.5, c, col2), c)
            if tex == "stone":
                e = voronoi(q, 2.3, "DISTANCE_TO_EDGE")
                c = mix(math_("MULTIPLY", ramp(e, 0.045, 0.012), 0.8), c, mix(0.5, col2, (0.02, 0.015, 0.05)))
                c = mix(math_("MULTIPLY", math_("MULTIPLY", ramp(e, 0.03, 0.06), ramp(e, 0.12, 0.06)), 0.45), c, bright(col, 1.5, 0.03))
            else:
                bk = N("ShaderNodeTexBrick")
                r = N("ShaderNodeVectorRotate")
                r.rotation_type = "X_AXIS"
                r.inputs["Angle"].default_value = math.radians(90)
                L(wobble(p, 0.04, 8), r.inputs["Vector"])
                L(r.outputs[0], bk.inputs["Vector"])
                bk.inputs["Scale"].default_value = 3.2
                bk.inputs["Mortar Size"].default_value = 0.03
                c = mix(math_("MULTIPLY", next(o for o in bk.outputs if o.name in ("Fac", "Factor")), 0.8), c, col2)
            edge_power = 0.9
        elif tex == "wood":
            w = N("ShaderNodeTexWave")
            w.bands_direction = "X"
            L(wobble(scaled(p, 1, 1, 0.22), 0.5, 2.0), w.inputs["Vector"])
            w.inputs["Scale"].default_value = 3.4
            w.inputs["Distortion"].default_value = 2.2
            wf = next(o for o in w.outputs if o.name in ("Fac", "Factor"))
            c = mix(math_("MULTIPLY", ramp(wf, 0.35, 0.9), 0.75), c, col2)
            c = mix(math_("MULTIPLY", ramp(noise(scaled(p, 18, 18, 2), 1, 2), 0.58, 0.7), 0.5), c, bright(col, 1.5, 0.03))
            edge_power = 0.8
        elif tex == "metal":
            c = val_shift(c, noise(scaled(p, 3, 3, 26), 1, 2), 0.3)
            scr = noise(scaled(wobble(p, 0.2, 3), 34, 3, 3), 1, 1)
            c = mix(math_("MULTIPLY", ramp(scr, 0.68, 0.74), 0.5), c, bright(col, 1.6, 0.1))
            c = mix(math_("MULTIPLY", ramp(noise(p, 3.2, 5), 0.6, 0.72), 0.5), c, col2)
            edge_power = 1.35
        elif tex == "cloth":
            wx = N("ShaderNodeTexWave")
            wx.bands_direction = "DIAGONAL"
            L(p, wx.inputs["Vector"])
            wx.inputs["Scale"].default_value = 15
            c = val_shift(c, next(o for o in wx.outputs if o.name in ("Fac", "Factor")), 0.2)
            folds = noise(scaled(p, 4, 4, 1.1), 1, 2, 0.8)
            c = mix(math_("MULTIPLY", ramp(folds, 0.5, 0.36), 0.6), c, col2)
        elif tex == "bone":
            c = mix(math_("MULTIPLY", ramp(noise(scaled(p, 9, 9, 2), 1, 4), 0.5, 0.7), 0.6), c, col2)
            pit = voronoi(p, 11)
            c = mix(math_("MULTIPLY", ramp(pit, 0.14, 0.08), 0.5), c, col2)
            edge_power = 0.9
        elif tex == "leaf":
            sep = N("ShaderNodeSeparateXYZ")
            L(p, sep.inputs[0])
            ax = math_("ABSOLUTE", sep.outputs[0])
            vein = math_("PINGPONG", math_("ADD", math_("MULTIPLY", ax, 3.2), math_("MULTIPLY", math_("ADD", sep.outputs[1], sep.outputs[2]), -4.2)), 0.5)
            c = mix(math_("MULTIPLY", ramp(vein, 0.1, 0.03), 0.7), c, bright(col, 1.6, 0.06))
            c = mix(math_("MULTIPLY", ramp(noise(p, 3, 3), 0.42, 0.66), 0.5), c, col2)
        elif tex == "lava":
            q = wobble(p, 0.4, 3)
            e = voronoi(q, 2.8, "DISTANCE_TO_EDGE")
            c = mix(math_("MULTIPLY", ramp(noise(p, 7, 5), 0.4, 0.66), 0.5), c, mix(0.35, col, (0.5, 0.35, 0.4)))
            hot = ramp(e, 0.11, 0.025)
            c = mix(hot, c, col2)
            c = mix(ramp(e, 0.045, 0.01), c, mix(0.6, col2, (1, 0.95, 0.5)))
            ao_power = 0.6
        elif tex == "crystal":
            sep = N("ShaderNodeSeparateXYZ")
            L(geo.outputs["True Normal"], sep.inputs[0])
            facet = math_("MULTIPLY_ADD", math_("ADD", math_("MULTIPLY", sep.outputs[0], 0.6), math_("MULTIPLY", sep.outputs[1], 0.4)), 0.5, 0.5)
            c = mix(ramp(facet, 0.25, 0.8), mix(0.75, col, col2), bright(col, 1.35, 0.06))
            streak = noise(scaled(p, 5, 5, 1.2), 1, 1, 0.5)
            c = mix(math_("MULTIPLY", ramp(streak, 0.62, 0.68), 0.4), c, (1, 1, 1))
            edge_power, light_power = 1.2, 0.6
        elif tex == "shell":
            sep = N("ShaderNodeSeparateXYZ")
            L(p, sep.inputs[0])
            rad = N("ShaderNodeVectorMath")
            rad.operation = "LENGTH"
            L(wobble(p, 0.08, 4), rad.inputs[0])
            rid = math_("PINGPONG", math_("MULTIPLY", rad.outputs["Value"], 5.5), 0.5)
            c = mix(math_("MULTIPLY", ramp(rid, 0.2, 0.42), 0.7), c, col2)
        elif tex == "eye":
            # iris, pupil and glints painted straight from the eye's look direction
            rel = N("ShaderNodeVectorMath")
            rel.operation = "SUBTRACT"
            L(pos, rel.inputs[0])
            L(attr("EyeC", "Vector"), rel.inputs[1])
            nr = N("ShaderNodeVectorMath")
            nr.operation = "NORMALIZE"
            L(rel.outputs[0], nr.inputs[0])
            look = attr("EyeD", "Vector")

            def dot(a, b):
                n = N("ShaderNodeVectorMath")
                n.operation = "DOT_PRODUCT"
                L(a, n.inputs[0])
                if isinstance(b, tuple):
                    n.inputs[1].default_value = b
                else:
                    L(b, n.inputs[1])
                return n.outputs["Value"]

            ang = math_("ARCCOSINE", dot(nr.outputs[0], look))
            size = attr("EyeS", "Fac")
            q = math_("DIVIDE", ang, size)  # 1 = iris rim
            slit = attr("EyeSlit", "Fac")
            side = N("ShaderNodeVectorMath")
            side.operation = "CROSS_PRODUCT"
            L(look, side.inputs[0])
            side.inputs[1].default_value = (0, 0, 1)
            sx = math_("ABSOLUTE", math_("DIVIDE", dot(nr.outputs[0], side.outputs[0]), size))
            pup = mix(slit, ramp(q, 0.6, 0.54), math_("MULTIPLY", ramp(sx, 0.2, 0.14), ramp(q, 0.95, 0.85)))
            irisc = mix(ramp(q, 0.5, 1.0), mix(0.22, col2, (1, 1, 1)), mix(0.35, col2, (0, 0, 0)))
            if self.eyes:  # fire: almost white by the pupil, a thin orange rim
                irisc = mix(ramp(q, 0.45, 1.0), (1.0, 0.86, 0.22), col2)
            c = mix(math_("MULTIPLY", ramp(q, 1.25, 1.0), 0.35), col, col2)
            c = mix(ramp(q, 1.04, 0.97), c, irisc)
            c = mix(pup, c, attr("EyeP"))
            up = N("ShaderNodeVectorMath")
            up.operation = "ADD"
            L(look, up.inputs[0])
            up.inputs[1].default_value = (0.24, 0.0, 0.3)
            un = N("ShaderNodeVectorMath")
            un.operation = "NORMALIZE"
            L(up.outputs[0], un.inputs[0])
            g = math_("DIVIDE", math_("ARCCOSINE", dot(nr.outputs[0], un.outputs[0])), size)
            if self.eyes:
                ao_power, edge_power, light_power = 0.0, 0.0, 0.1
            else:
                c = mix(ramp(g, 0.3, 0.24), c, (1, 1, 1))
                ao_power, edge_power, light_power = 0.55, 0.0, 0.35
        elif tex == "glow":
            c = val_shift(col, brush, 0.12)
            ao_power, edge_power, light_power = 0.0, 0.0, 0.25

        # painted light: feet cool and dark, crowns warm and bright (the camera looks down on them)
        sep = N("ShaderNodeSeparateXYZ")
        L(pos, sep.inputs[0])
        h = ramp(math_("DIVIDE", sep.outputs[2], self.height), -0.05, 1.0)
        nrm = N("ShaderNodeSeparateXYZ")
        L(geo.outputs["Normal"], nrm.inputs[0])
        top = ramp(nrm.outputs[2], -0.7, 0.95)
        lit = math_("MULTIPLY_ADD", h, 0.4, math_("MULTIPLY", top, 0.6))
        cool = mix(0.55 * light_power, c, (0.42, 0.36, 0.78), "MULTIPLY")
        warm = mix(light_power, c, (1.3, 1.2, 1.02), "MULTIPLY")
        c = mix(ramp(lit, 0.12, 0.62), cool, c)
        c = mix(math_("MULTIPLY", ramp(lit, 0.62, 1.0), 0.75), c, warm)
        if ao_power > 0:
            ao = N("ShaderNodeAmbientOcclusion")
            ao.samples = 12
            ao.inputs["Distance"].default_value = self.radius * 0.6
            occ = math_("MULTIPLY", ramp(ao.outputs["AO"], 0.95, 0.25), 0.85 * ao_power)
            c = mix(occ, c, mix(1.0, c, (0.24, 0.17, 0.42), "MULTIPLY"))
        if edge_power > 0:
            bev = N("ShaderNodeBevel")
            bev.samples = 6
            L(attr("Edge", "Fac"), bev.inputs["Radius"])
            dp = N("ShaderNodeVectorMath")
            dp.operation = "DOT_PRODUCT"
            L(bev.outputs[0], dp.inputs[0])
            L(geo.outputs["Normal"], dp.inputs[1])
            crease = math_("MULTIPLY", ramp(dp.outputs["Value"], 0.985, 0.86), math_("GREATER_THAN", attr("Edge", "Fac"), 0.0001))
            point = math_("MULTIPLY", ramp(geo.outputs["Pointiness"], 0.53, 0.62), attr("Soft", "Fac"))
            e = math_("MULTIPLY", math_("MAXIMUM", crease, point), 0.7 * edge_power, clamp=True)
            c = mix(e, c, bright(c, 1.5, 0.07))
        if self.eyes and tex != "eye":
            glow = None
            for e in self.eyes:
                far = N("ShaderNodeVectorMath")
                far.operation = "DISTANCE"
                L(pos, far.inputs[0])
                far.inputs[1].default_value = e["c"]
                q = math_("DIVIDE", far.outputs["Value"], e["r"])
                one = math_("MULTIPLY", ramp(q, 1.13, 1.17), ramp(q, 1.8, 1.05))
                glow = one if glow is None else math_("MAXIMUM", glow, one)
            c = mix(math_("MULTIPLY", glow, 0.6), c, tuple(_lin("#FF9A12")))
        sat = N("ShaderNodeHueSaturation")
        sat.inputs["Saturation"].default_value = 1.0
        L(c, sat.inputs["Color"])
        c = sat.outputs[0]
        em = N("ShaderNodeEmission")
        L(c, em.inputs["Color"])
        o = N("ShaderNodeOutputMaterial")
        L(em.outputs[0], o.inputs["Surface"])
        t = N("ShaderNodeTexImage")
        t.name = "TARGET"
        self.cache[tex] = mat
        return mat


# ---------------------------------------------------------------------- building
def _attrs(me, n):
    out = {}
    for name, kind in (("Col", "FLOAT_COLOR"), ("Col2", "FLOAT_COLOR"), ("EyeP", "FLOAT_COLOR"), ("Ts", "FLOAT"), ("EyeC", "FLOAT_VECTOR"), ("EyeD", "FLOAT_VECTOR"), ("EyeS", "FLOAT"), ("EyeSlit", "FLOAT"), ("Edge", "FLOAT"), ("Soft", "FLOAT")):
        out[name] = me.attributes.new(name, kind, "POINT")
    return out


def _paint_rigid(part, painter):
    me = part["ob"].data
    a = _attrs(me, len(me.vertices))
    e = part["eye"]
    dims = [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)]
    flat = not any(f.use_smooth for f in me.polygons)
    width = min(painter.radius * 0.04, min(dims) * 0.12) if flat else 0.0
    for i in range(len(me.vertices)):
        a["Col"].data[i].color = (*part["c"], 1)
        a["Col2"].data[i].color = (*part["c2"], 1)
        a["Ts"].data[i].value = part["ts"]
        a["Edge"].data[i].value = width
        if e:
            a["EyeC"].data[i].vector = e["c"]
            a["EyeD"].data[i].vector = e["d"]
            a["EyeS"].data[i].value = 0.35 + e["size"] * 0.85
            a["EyeSlit"].data[i].value = 1.0 if e["slit"] else 0.0
            a["EyeP"].data[i].color = (*e["pupil"], 1)
    me.materials.clear()
    me.materials.append(painter.material(part["tex"]))


def _active(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def _join(obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


def _tris(ob):
    return sum(len(f.vertices) - 2 for f in ob.data.polygons)


def _fuse(parts, tris, painter, radius):
    """Melt shapes into one organic high-poly mesh, colour it from its sources, decimate a copy."""
    trees = []
    for p in parts:
        bm = bmesh.new()
        bm.from_mesh(p["ob"].data)
        trees.append(BVHTree.FromBMesh(bm))
        bm.free()
    high = _join([p["ob"] for p in parts])
    _active(high)
    span = max(high.dimensions)
    r = high.modifiers.new("r", "REMESH")
    r.mode = "VOXEL"
    r.voxel_size = max(span / 70, 0.012)
    r.use_smooth_shade = True
    s = high.modifiers.new("s", "SMOOTH")
    s.factor = 0.5
    s.iterations = 7
    bpy.ops.object.modifier_apply(modifier="r")
    bpy.ops.object.modifier_apply(modifier="s")
    me = high.data
    a = _attrs(me, len(me.vertices))
    near = []
    soft = radius * 0.035
    for i, v in enumerate(me.vertices):
        ds = [t.find_nearest(v.co)[3] or 0.0 for t in trees]
        best = min(range(len(ds)), key=ds.__getitem__)
        near.append(best)
        ws = [math.exp(-max(0.0, d - ds[best]) / soft) for d in ds]
        tot = sum(ws)
        for key, src in (("Col", "c"), ("Col2", "c2")):
            a[key].data[i].color = (*[sum(w * p[src][k] for w, p in zip(ws, parts)) / tot for k in range(3)], 1)
        a["Ts"].data[i].value = parts[best]["ts"]
        a["Soft"].data[i].value = 1.0
    me.materials.clear()
    texes = list(dict.fromkeys(p["tex"] for p in parts))
    for t in texes:
        me.materials.append(painter.material(t))
    for f in me.polygons:
        f.material_index = texes.index(parts[near[f.vertices[0]]]["tex"])
        f.use_smooth = True
    low = high.copy()
    low.data = high.data.copy()
    bpy.context.scene.collection.objects.link(low)
    _active(low)
    d = low.modifiers.new("d", "DECIMATE")
    d.ratio = min(1.0, tris / max(1, _tris(low)))
    d.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="d")
    return low, high


RAY = Vector((0.31, 0.47, 0.826)).normalized()


def _inside(tree, p):
    """Is p inside the closed mesh behind this tree? (odd number of walls along a ray)"""
    n, o = 0, p
    while n < 24:
        hit = tree.ray_cast(o, RAY)
        if hit[0] is None:
            return n % 2 == 1
        n += 1
        o = hit[0] + RAY * 1e-4
    return False


def _tree(ob):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def _outward(ob):
    """Turn every closed shell of a shape right side out. Roblox does not draw back faces, so an inside-out shape is invisible."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    todo, wrong = set(bm.faces), []
    while todo:
        first = todo.pop()
        stack, shell = [first], [first]
        while stack:
            for e in stack.pop().edges:
                for g in e.link_faces:
                    if g in todo:
                        todo.discard(g)
                        stack.append(g)
                        shell.append(g)
        if any(len(e.link_faces) != 2 for f in shell for e in f.edges):
            continue  # an open sheet has no inside
        c = first.verts[0].co.copy()
        if sum(f.calc_area() * f.normal.dot(f.calc_center_median() - c) for f in shell) < 0:
            wrong += shell
    if wrong:
        bmesh.ops.reverse_faces(bm, faces=wrong)
        bm.to_mesh(ob.data)
    bm.free()
    return bool(wrong)


def _samples(f):
    """Points spread over a face. Corners and centre alone miss the visible middle of a long face."""
    c = f.calc_center_median()
    mids = [(e.verts[0].co + e.verts[1].co) / 2 for e in f.edges]
    return [c, *mids, *((m + c) / 2 for m in mids), *((v.co + c) / 2 for v in f.verts)]


def _cull(ob, trees, height):
    """Drop faces buried in other shapes of the same piece, and soles that only the floor can see
    (height -1 = keep soles: a lifted foot would look hollow)."""
    me = ob.data
    buried = [any(_inside(t, v.co) for t in trees) for v in me.vertices]
    bm = bmesh.new()
    bm.from_mesh(me)
    dead = []
    for f in bm.faces:
        sole = f.normal.z < -0.96 and max(v.co.z for v in f.verts) < height * 0.03
        if sole or (all(buried[v.index] for v in f.verts) and all(any(_inside(t, p) for t in trees) for p in _samples(f))):
            dead.append(f)
    if len(dead) < len(bm.faces):
        bmesh.ops.delete(bm, geom=dead, context="FACES")
        bm.to_mesh(me)
    bm.free()


def _unwrap(lows, eyes):
    bpy.ops.object.select_all(action="DESELECT")
    for o in lows:
        while o.data.uv_layers:
            o.data.uv_layers.remove(o.data.uv_layers[0])
        o.data.uv_layers.new(name="UVMap")
        o.select_set(True)
    bpy.context.view_layer.objects.active = lows[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, scale_to_bounds=False)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in eyes:  # faces are what players look at: give eyes four times the pixels
        for l in o.data.uv_layers[0].data:
            l.uv *= 2.0
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    # AABB is instant; the CONVEX search burns every core for 2 to 30 s to gain 6% sharpness
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="ADD", margin=0.004, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")


def _gpu():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            on = False
            for d in prefs.devices:
                d.use = d.type == kind
                on = on or d.use
            if on:
                sc.cycles.device = "GPU"
                return kind
        except Exception:
            continue
    sc.cycles.device = "CPU"
    return "CPU"


def _pad(img):
    """Grow colours outwards into the empty pixels only, so seams and mipmaps never show black."""
    import numpy as np

    w, h = img.size
    a = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    a = a.reshape(h, w, 4)
    full = a[..., 3] > 0.5
    print(f"KIT   texture used {full.mean() * 100:.0f}%")
    col = a[..., :3] * full[..., None]
    mean = col.sum((0, 1)) / max(full.sum(), 1)
    for _ in range(max(6, w // 48)):
        acc, cnt = np.zeros_like(col), np.zeros((h, w), dtype=np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            m = np.roll(full, (dy, dx), (0, 1))
            acc += np.roll(col, (dy, dx), (0, 1)) * m[..., None]
            cnt += m
        new = ~full & (cnt > 0)
        col[new] = acc[new] / cnt[new][:, None]
        full = full | new
    col[~full] = mean
    a[..., :3], a[..., 3] = col, 1.0
    img.pixels.foreach_set(a.ravel())
    img.update()


class Set:
    def __init__(self, name):
        self.name = name
        self.defs = []
        self.dir = os.path.join(OUT, name)

    def model(self, tris=1100, res=512):
        def deco(fn):
            self.defs.append((fn.__name__, fn, tris, res))
            return fn

        return deco

    def run(self):
        argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
        only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else None
        os.makedirs(self.dir, exist_ok=True)
        if "--pack" in argv:
            return self.pack()
        names = [d[0] for d in self.defs]
        assert len(set(names)) == len(names), "duplicate model names"
        for want in only or []:
            assert want in names, f"no model called {want} in {self.name}: {names}"
        for name, fn, tris, res in self.defs:
            if only and name not in only:
                continue
            t = time.time()
            self._build(name, fn, tris, res, "--draft" in argv)
            print(f"KIT {name} done in {time.time() - t:.1f}s")

    def _build(self, name, fn, tris, res, draft):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        m = Model(name, tris, res)
        m.mean = self.name in MONSTERS
        fn(m)
        if m.mean:
            mean_eyes(m)
        assert "Body" in m.pieces, name + " needs a Body piece"
        turned = sum(_outward(q["ob"]) for p in m.pieces.values() for q in p["parts"])
        if turned:
            print(f"KIT {name}: turned {turned} inside-out shapes the right way")
        pts = [v.co for p in m.pieces.values() for q in p["parts"] for v in q["ob"].data.vertices]
        height = max(p.z for p in pts)
        radius = max(max(abs(p.x), abs(p.y)) for p in pts)
        radius = max(radius, height / 2) * 0.8
        painter = Painter(radius, height)
        if m.mean:
            painter.eyes = [q["eye"] for p in m.pieces.values() for q in p["parts"] if q["eye"]][:10]

        clock = time.time()
        trees = {pn: [(q, _tree(q["ob"])) for q in p["parts"]] for pn, p in m.pieces.items()}
        groups, rigid_tris = [], 0
        for pn, p in m.pieces.items():
            soft = {}
            for q in p["parts"]:
                if q["soft"]:
                    soft.setdefault(q["soft"], []).append(q)
                else:
                    _paint_rigid(q, painter)
                    _cull(q["ob"], [t for o, t in trees[pn] if o is not q], height if pn == "Body" else -1)
                    rigid_tris += _tris(q["ob"])
            for key, qs in soft.items():
                area = sum(f.area for q in qs for f in q["ob"].data.polygons)
                groups.append((pn, qs, math.sqrt(area)))
        room = max(tris - rigid_tris, 90 * max(1, len(groups)))
        if rigid_tris > tris * 0.8 and groups:
            print(f"KIT WARNING {name}: hard parts already use {rigid_tris} of {tris} tris")
        total = sum(g[2] for g in groups) or 1

        jobs = {pn: [] for pn in m.pieces}  # piece -> [(low, high or None, is_eye)]
        for pn, qs, w in groups:
            others = [t for o, t in trees[pn] if not any(o is q for q in qs)]
            low, high = _fuse(qs, max(70, int(room * w / total)), painter, radius)
            _cull(low, others, height if pn == "Body" else -1)
            jobs[pn].append((low, high, False))
        for pn, p in m.pieces.items():
            for eye in (False, True):
                qs = [q for q in p["parts"] if not q["soft"] and bool(q["eye"]) == eye]
                if qs:
                    jobs[pn].append((_join([q["ob"] for q in qs]), None, eye))
        t_mesh = time.time() - clock
        lows = [j[0] for js in jobs.values() for j in js]
        for o in lows:
            _active(o)
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.quads_convert_to_tris()
            bpy.ops.object.mode_set(mode="OBJECT")

        if draft:
            img = None
        else:
            clock = time.time()
            _unwrap(lows, [j[0] for js in jobs.values() for j in js if j[2]])
            t_uv = time.time() - clock
            clock = time.time()
            img = self._bake(name, jobs, lows, res, radius)
            t_bake = time.time() - clock
        clock = time.time()
        self._export(name, m, jobs, img, tris)
        t_save = time.time() - clock
        clock = time.time()
        self._render(name, m, height, radius, draft)
        print(f"KIT   mesh {t_mesh:.1f}s, unwrap {0 if draft else t_uv:.1f}s, bake {0 if draft else t_bake:.1f}s, save {t_save:.1f}s, preview {time.time() - clock:.1f}s")

    def _bake(self, name, jobs, lows, res, radius):
        kind = _gpu()
        sc = bpy.context.scene
        sc.cycles.samples = 24
        sc.cycles.use_denoising = False
        img = bpy.data.images.new(name + "_tex", res, res, alpha=True)
        img.generated_color = (0, 0, 0, 0)
        for mat in bpy.data.materials:
            t = mat.node_tree and mat.node_tree.nodes.get("TARGET")
            if t:
                t.image = img
                mat.node_tree.nodes.active = t
        b = sc.render.bake
        b.margin = 0  # padding is added once at the end: per-piece padding paints over neighbours
        b.use_clear = False
        highs = [j[1] for js in jobs.values() for j in js if j[1]]
        for o in highs + lows:
            o.hide_render = False
        # decimated bodies must not shadow their own high-poly source while it is being painted
        softs = [j[0] for js in jobs.values() for j in js if j[1]]
        for js in jobs.values():
            for low, high, _ in js:
                for o in softs:
                    o.hide_render = o is not low
                bpy.ops.object.select_all(action="DESELECT")
                low.select_set(True)
                bpy.context.view_layer.objects.active = low
                if high:
                    high.select_set(True)
                    b.use_selected_to_active = True
                    b.cage_extrusion = radius * 0.09
                    b.max_ray_distance = radius * 0.22
                else:
                    b.use_selected_to_active = False
                bpy.ops.object.bake(type="EMIT")
        _pad(img)
        path = os.path.join(self.dir, name + "_tex.png")
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        img.pack()
        print("KIT baked on", kind)
        return img

    def _export(self, name, m, jobs, img, budget):
        final = bpy.data.materials.new(name)
        final.use_nodes = True
        nt = final.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Roughness"].default_value = 0.7
        if img:
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = img
            nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
        else:
            a = nt.nodes.new("ShaderNodeAttribute")
            a.attribute_name = "Col"
            nt.links.new(a.outputs["Color"], bsdf.inputs["Base Color"])
        entry = {"pieces": {}, "tris": 0}
        self.final = []
        for pn, js in jobs.items():
            if not js:
                continue
            for _, high, _ in js:
                if high:
                    bpy.data.objects.remove(high)
            ob = _join([j[0] for j in js])
            ob.name = ob.data.name = f"{name}__{pn}"
            ob.data.materials.clear()
            ob.data.materials.append(final)
            for f in ob.data.polygons:
                f.material_index = 0
            if img:
                for at in ("Col", "Col2", "EyeP", "Ts", "EyeC", "EyeD", "EyeS", "EyeSlit", "Edge", "Soft"):
                    if at in ob.data.attributes:
                        ob.data.attributes.remove(ob.data.attributes[at])
            vs = [v.co for v in ob.data.vertices]
            lo = Vector([min(v[i] for v in vs) for i in range(3)])
            hi = Vector([max(v[i] for v in vs) for i in range(3)])
            c, s, j = (lo + hi) / 2, hi - lo, m.pieces[pn]["joint"]
            entry["tris"] += _tris(ob)
            # Blender (x, y, z) facing +Y -> Roblox (x, z, -y) facing -Z
            entry["pieces"][pn] = {"size": [round(s.x, 3), round(s.z, 3), round(s.y, 3)], "center": [round(c.x, 3), round(c.z, 3), round(-c.y, 3)], "joint": [round(j.x, 3), round(j.z, 3), round(-j.y, 3)]}
            self.final.append(ob)
        over = " OVER BUDGET" if entry["tris"] > budget * 1.15 else ""
        print(f"KIT {name}: {entry['tris']} tris of {budget}{over}, {len(entry['pieces'])} pieces")
        if img:
            with open(os.path.join(self.dir, name + ".json"), "w") as f:
                json.dump(entry, f)
            bpy.data.libraries.write(os.path.join(self.dir, name + ".blend"), set(self.final), fake_user=True, compress=True)

    def _render(self, name, m, height, radius, draft):
        """Left: the game's high camera. Right: hero view from the front."""
        sc = bpy.context.scene
        if m.ghosts:
            self.final = self.final + m.ghosts
            height, radius = max(height, 5.2), max(radius, 2.2)
        span = max(radius * 2.5, height * 1.15)
        clones = []
        for i, (x, turn) in enumerate(((0, math.pi - 0.5), (span * 1.5, math.pi - 0.55))):
            for ob in self.final:
                o = ob if i == 0 else ob.copy()
                if i:
                    sc.collection.objects.link(o)
                o.rotation_euler = (0, 0, turn)
                o.location = (x, 0, 0)
                clones.append(o)
        w = bpy.data.worlds.new("w")
        sc.world = w
        w.color = (0.20, 0.22, 0.28)
        # Workbench: no shader compiling, a preview costs a fraction of a second
        sc.render.engine = "BLENDER_WORKBENCH"
        sh = sc.display.shading
        sh.light = "STUDIO"
        sh.color_type = "VERTEX" if draft else "TEXTURE"
        sh.background_type = "WORLD"
        sh.show_shadows = True
        sh.shadow_intensity = 0.25
        sh.show_specular_highlight = False
        sh.show_backface_culling = True  # Roblox hides back faces, so holes must show here too
        sc.display.render_aa = "8"
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.exposure = 0.85
        if draft:
            for ob in self.final:
                ca = ob.data.color_attributes
                if "Col" in ca:
                    ca.active_color = ca["Col"]
        sc.render.resolution_x = sc.render.resolution_y = 560
        paths = []
        for i, (x, ang) in enumerate(((0, 33), (span * 1.5, 74))):
            cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
            cam.data.type = "ORTHO"
            cam.data.ortho_scale = span * 1.22
            a = math.radians(ang)
            cam.location = (x, -20 * span * math.sin(a) / 4, height * 0.46 + 20 * span * math.cos(a) / 4)
            cam.rotation_euler = (a, 0, 0)
            cam.data.clip_end = 1000 * span
            sc.collection.objects.link(cam)
            sc.camera = cam
            for k, o in enumerate(clones):
                o.hide_render = (k >= len(self.final)) != bool(i)
            p = os.path.join(self.dir, f"_{name}_{i}.png")
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            paths.append(p)
        _tile(paths, 2, os.path.join(self.dir, name + ("_draft" if draft else "") + ".png"))
        for p in paths:
            os.remove(p)

    def pack(self):
        """Merge every baked model of this set into one GLB (one upload) plus one manifest."""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        manifest, missing = {}, []
        for name, *_ in self.defs:
            path = os.path.join(self.dir, name + ".blend")
            if not os.path.exists(path):
                missing.append(name)
                continue
            with bpy.data.libraries.load(path) as (src, dst):
                dst.objects = [o for o in src.objects if o.startswith(name + "__")]
            for ob in dst.objects:
                bpy.context.scene.collection.objects.link(ob)
                ob.location, ob.rotation_euler = (0, 0, 0), (0, 0, 0)
                ob.data.transform(Matrix.Rotation(math.pi, 4, "Z"))  # Roblox's importer turns it back
            with open(os.path.join(self.dir, name + ".json")) as f:
                manifest[name] = json.load(f)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, self.name + ".glb"), export_format="GLB", export_apply=True, export_yup=True, export_image_format="JPEG", export_jpeg_quality=92)
        with open(os.path.join(OUT, self.name + ".json"), "w") as f:
            json.dump(manifest, f)
        size = os.path.getsize(os.path.join(OUT, self.name + ".glb")) / 1e6
        print(f"KIT packed {len(manifest)} models, {size:.1f} MB (upload limit 20){' MISSING ' + ', '.join(missing) if missing else ''}")
        shots = [os.path.join(self.dir, n + ".png") for n in manifest]
        _tile([s for s in shots if os.path.exists(s)], 4, os.path.join(OUT, self.name + "_sheet.png"), scale=0.45)


def _tile(paths, cols, out, scale=1.0):
    """Stitch PNGs into a grid without needing any Python image library."""
    import numpy as np

    tiles = []
    for p in paths:
        im = bpy.data.images.load(p)
        if scale != 1.0:
            im.scale(int(im.size[0] * scale), int(im.size[1] * scale))
        wpx, hpx = im.size
        a = np.empty(wpx * hpx * 4, dtype=np.float32)
        im.pixels.foreach_get(a)
        tiles.append(a.reshape(hpx, wpx, 4))
        bpy.data.images.remove(im)
    if not tiles:
        return
    hpx, wpx = max(t.shape[0] for t in tiles), max(t.shape[1] for t in tiles)
    rows = math.ceil(len(tiles) / cols)
    sheet = np.ones((rows * hpx, cols * wpx, 4), dtype=np.float32)
    for i, t in enumerate(tiles):
        r, c = rows - 1 - i // cols, i % cols
        sheet[r * hpx : r * hpx + t.shape[0], c * wpx : c * wpx + t.shape[1]] = t
    im = bpy.data.images.new("sheet", cols * wpx, rows * hpx, alpha=True)
    im.pixels.foreach_set(sheet.ravel())
    im.filepath_raw = out
    im.file_format = "PNG"
    im.save()
