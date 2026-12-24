"""Boogie Boulevard as a toy planet: groove rings, a piano keyboard all the way round and a giant record as its ring."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import math

import bmesh
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

import kit
from globekit import *
from kit import shade


def rad(a):
    return math.radians(a)


def _closed_tree(ob, plain=kit._tree):
    """Open sheets have no inside, so they must never hide other faces."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    shut = all(e.is_manifold for e in bm.edges)
    bm.free()
    return plain(ob) if shut else BVHTree.FromPolygons([(0, 0, -999), (1, 0, -999), (0, 1, -999)], [(0, 1, 2)])


kit._tree = _closed_tree

BRASS, brass_ = "#FFC23C", dict(tex="metal", c2="#D8811E")
RED, red_ = "#EE3F54", dict(tex="skin", c2="#B41E58", ts=1.2)
CREAM, cream_ = "#FFF5E0", dict(tex="skin", c2="#F2CFA0", ts=1.2)
BLACK, black_ = "#40385C", dict(tex="skin", c2="#28213E", ts=1.5)
WOOD, wood_ = "#C4743E", dict(tex="wood", c2="#7E3A24", ts=1.2)
KEY = dict(tex="skin", c2="#EED9C0", ts=1.0)


# ---------------------------------------------------------------------- helpers
def aimed(d):
    return tuple(math.degrees(x) for x in Vector(d).to_track_quat("Z", "Y").to_euler())


def sheet(m, prof, color, n=12, lobe=0.0, loc=(0, 0, 0), rot=(0, 0, 0), dip=0.0, **kw):
    """Open skin spun round Z. prof = [(radius, z, lobe share), ...]; it faces the right-hand side of the way it runs:
    up = outwards, then over the lip and down = into the cup. lobe makes every second point stick out (flower horns)."""
    bm = bmesh.new()
    rows = []
    for p in prof:
        r, z, k = (*p, 0)[:3] if len(p) == 2 else p
        if r < 1e-3:
            rows.append([bm.verts.new((0, 0, z))])
            continue
        rows.append([bm.verts.new((r * (1 + lobe * k * (1 if i % 2 else -1)) * math.cos(2 * math.pi * i / n), r * (1 + lobe * k * (1 if i % 2 else -1)) * math.sin(2 * math.pi * i / n), z - (dip * k if i % 2 else 0))) for i in range(n)])
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            j = (i + 1) % n
            q = list(dict.fromkeys([a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]))
            bm.faces.new(q)
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    want = Euler([rad(a) for a in rot]).to_matrix() @ bm.faces[0].normal
    kw.setdefault("smooth", True)
    m._add(bm, loc, rot, color, **kw)
    me = m.pieces[m.current]["parts"][-1]["ob"].data
    if me.polygons[0].normal.dot(want) < 0:
        me.flip_normals()
    return m


def horn(m, p, d, s, out=BRASS, inn=RED, n=10, lobe=0.0, ok=None, ik=None):
    """Flared bell: narrow end at p, opening towards d. 3 long and 2.7 in radius at s = 1."""
    kw = dict(n=n, lobe=lobe, loc=p, rot=aimed(d))
    sheet(m, [(0.45 * s, 0), (0.95 * s, 1.8 * s, 0.3), (2.7 * s, 3.0 * s, 1)], out, **kw, **(ok or brass_))
    sheet(m, [(2.7 * s, 3.0 * s, 1), (0.9 * s, 2.1 * s, 0.3), (0, 1.2 * s)], inn, **kw, **(ik or red_))


def note(m, s=1.0, color=CREAM, c2="#F2CFA0"):
    kw = dict(tex="skin", c2=c2)
    for x, z in ((-1.7, 1.0), (1.7, 1.8)):
        m.lathe((x * s, 0, z * s), [(1.45 * s, -0.7 * s), (1.45 * s, 0.7 * s)], color, rot=(90, 0, 0), sides=7, smooth=False, **kw)
    m.plate((0, 0, 0), [(q * s, z * s) for q, z in ((-1.0, 1.0), (-0.3, 1.0), (-0.3, 5.2), (2.4, 6.0), (2.4, 1.8), (3.1, 1.8), (3.1, 8.0), (-1.0, 6.8))], 1.3 * s, color, **kw)


def drumlet(m, r, h, color, c2, n=10):
    can(m, r * 0.94, r * 0.94, -1.2, h, color, sides=n, tex="skin", c2=c2)
    can(m, r * 1.06, r * 1.06, h - 0.9, h, BRASS, sides=n, **brass_)
    sheet(m, [(r * 0.9, h + 0.03), (0, h + 0.03)], CREAM, n, **cream_)
    for i in range(4):
        q = rad(90 * i + 45)
        cube(m, math.cos(q) * r * 0.98, math.sin(q) * r * 0.98, h * 0.1, h - 0.8, 0.6, 0.6, BRASS, rot=(0, 0, 90 * i + 45), **brass_)


def loud(m, w, h):
    """Speaker cabinet with the cone looking up."""
    cube(m, 0, 0, -1.4, h, w, w, "#5A4A7C", **black_)
    cube(m, 0, 0, h - 1.0, h - 0.3, w * 1.05, w * 1.05, BRASS, **brass_)
    r = w * 0.46
    sheet(m, [(r, h - 0.05), (r * 0.9, h + 0.7), (r * 0.72, h + 0.7)], CREAM, 9, smooth=False, **cream_)
    sheet(m, [(r * 0.72, h + 0.7), (r * 0.3, h + 0.08)], RED, 9, **red_)
    sheet(m, [(r * 0.3, h + 0.08), (0, h + 0.8)], BRASS, 9, **brass_)


def guitar(m, color, c2):
    body = [(0, -1.2), (2.2, -0.8), (2.9, 0.8), (2.0, 2.4), (2.7, 4.2), (1.6, 4.7), (0.7, 3.9), (-0.7, 3.9), (-1.6, 4.4), (-2.4, 3.8), (-1.8, 2.4), (-2.9, 0.8), (-2.2, -0.8)]
    m.plate((0, 0, 0), body, 1.8, color, tex="skin", c2=c2)
    m.plate((0, 0, 0), [(-1.3, 0), (1.3, 0), (1.0, 3.6), (-1.0, 3.6)], 2.1, CREAM, **cream_)
    cube(m, 0, 0, 3.4, 8.4, 1.1, 1.5, WOOD, **wood_)
    m.plate((0, 0, 8.2), [(-0.8, 0), (0.8, 0), (1.2, 2.0), (0, 2.5), (-1.2, 1.8)], 1.2, color, tex="skin", c2=c2)
    for z in (9.1,):
        cube(m, 0, 0, z, z + 0.6, 3.6, 0.6, BRASS, **brass_)


def trumpet(m, s=1.0, inn=RED, ik=None):
    m.torus((0, 0, 1.6 * s), 1.8 * s, 0.42 * s, BRASS, rot=(90, 0, 0), sides=6, ring=3, smooth=False, **brass_)
    beam(m, (0.6 * s, 0, -1), (0.6 * s, 0, 5.2 * s), 0.55 * s, 0.6 * s, BRASS, sides=5, **brass_)
    horn(m, (0.6 * s, 0, 4.8 * s), (0.15, 0.3, 1), 1.4 * s, n=9, inn=inn, ik=ik)
    for z in (2.4, 3.8):
        cube(m, -0.6 * s, 0, z * s, (z + 0.8) * s, 2.2 * s, 0.8 * s, CREAM, **cream_)


TILT = Euler((rad(-12), rad(-27), 0)).to_matrix()  # plane of the record


def record(m):
    """Flat disc round the ball: red label, black vinyl with a light groove. In short pieces, so the texture packs well."""
    n, k = 24, 4
    ed = [(31.9, 34.0, RED, red_), (34.0, 36.3, "#5A4D88", black_), (36.3, 36.9, "#8474B8", black_), (36.9, 39.4, "#5A4D88", black_)]
    P = lambda r, i, z: TILT @ Vector((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z))
    H = 0.45
    strips = [(a, H if a > 32 else 0, b, H, c, w, (0, 0, 1)) for a, b, c, w in ed] + [(a, -H if a > 32 else 0, b, -H, c, w, (0, 0, -1)) for a, b, c, w in (ed[0], (34.0, 39.4, *ed[1][2:]))]
    strips += [(39.4, H, 39.4, -H, "#4A4070", black_, None)]
    for r0, z0, r1, z1, c, w, up in strips:
        for s in range(0, n, k):
            bm = bmesh.new()
            A = [bm.verts.new(P(r0, i, z0)) for i in range(s, s + k + 1)]
            B = [bm.verts.new(P(r1, i, z1)) for i in range(s, s + k + 1)]
            for i in range(k):
                bm.faces.new((A[i], B[i], B[i + 1], A[i + 1]))
            m._add(bm, (0, 0, 0), (0, 0, 0), c, smooth=False, **{**w, "ts": 2})
            me = m.pieces["Body"]["parts"][-1]["ob"].data
            f = me.polygons[0]
            want = TILT @ Vector(up) if up else f.center.normalized()
            if f.normal.dot(want) < 0:
                me.flip_normals()


@S.model(tris=2300, res=1024)
def GlobeMusic(m):
    g = Globe(m)
    axis = np.array(Euler((rad(8), rad(24), 0)).to_matrix() @ Vector((0, 0, 1)))
    e1 = np.cross(axis, (0, 1, 0.0))
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(axis, e1)

    def paint(p):
        p.base("#3560EA", "#2A46C4", "skin", 2.0)
        q = np.abs((p.lat / 9.0) % 1 - 0.5) * 9.0  # record grooves
        p.layer(0.8 - q, "#2A4CCB", soft=0.5)
        q = np.abs((p.lat / 9.0 + 0.5) % 1 - 0.5) * 9.0
        p.layer(0.35 - q, "#5B80FA", soft=0.4)
        t = np.degrees(np.arcsin(np.clip(p.d @ axis, -1, 1)))
        a = np.degrees(np.arctan2(p.d @ e2, p.d @ e1)) % 360
        band = 13 - np.abs(t)
        p.layer(band + 3.4, BRASS, "#D8811E", "metal", up=0.5, soft=0.4, rim="#1E2F8C", rimw=1.0)
        p.layer(band, "#FFF8E8", "#F2D9B4", "skin", up=0.5, soft=0.3)
        w = 360 / 42
        gap = np.abs((a / w) % 1 - 0.5) * w
        p.layer(gap - w / 2 + 0.55, "#6A5570", soft=0.25, only=smooth(band, 0, 0.6))
        j = np.floor(a / w + 0.5).astype(int) % 7  # black keys sit on the joints: two, then three
        c = np.abs((a / w + 0.5) % 1 - 0.5) * w
        key = np.where(np.isin(j, (1, 2, 4, 5, 6)), np.minimum(2.3 - c, np.minimum(t + 2.0, band)), -9)
        p.layer(key, "#3A3158", "#241C3E", "plain", up=0.9, soft=0.3)
        for lat, lon, r in ((-52, 20, 15), (-50, -120, 14), (47, 180, 19)):  # drum skins
            f = p.disc(lat, lon, r)
            p.layer(f, RED, "#B41E58", "skin", up=0.5, soft=0.4, rim="#1E2F8C", rimw=0.9)
            p.layer(f - 2.4, CREAM, "#F2CFA0", "skin", soft=0.4)
            p.layer(1.0 - np.abs(f - 5.0), BRASS, "#D8811E", soft=0.3)

    g.ball(paint)

    def at(lat, lon, *a, **k):
        q = TILT.transposed() @ Vector(aim(lat, lon))
        off = abs(math.degrees(math.asin(q.z)))
        if off < 15:
            print(f"KIT NOTE landmark at {lat}, {lon} is {off:.0f} degrees from the record")
        far = math.degrees(math.acos(float(aim(lat, lon) @ aim(47, 180))))
        if far < 33:
            print(f"KIT NOTE landmark at {lat}, {lon} is {far:.0f} degrees from the landing spot")
        return g.at(lat, lon, *a, **k)

    with at(86, 0, 1.12, sink=0.5) as m:  # gramophone on the pole
        cube(m, 0, -1.2, -1.2, 3.0, 7.4, 6.6, WOOD, **wood_)
        cube(m, 0, -1.2, 2.2, 3.1, 8.2, 7.4, WOOD, **wood_)
        sheet(m, [(2.9, 3.1), (2.8, 3.6), (0, 3.6)], "#4A4070", 11, loc=(0, -1.0, 0), smooth=False, **black_)
        beam(m, (-1.8, -3.8, 2.8), (-0.6, -3.2, 5.0), 0.6, 0.7, BRASS, **brass_)
        horn(m, (-0.4, -3.4, 4.4), (0.1, 0.62, 0.8), 1.75, RED, CREAM, n=16, lobe=0.09, ok=red_, ik=cream_)
    with at(44, -54, 1.05, spin=-15) as m:
        guitar(m, RED, "#B41E58")
    with at(-40, -62, 1.05, spin=25) as m:
        guitar(m, BRASS, "#E0801E")
    for lat, lon, s, sp, c in ((44, 58, 1.1, 20, RED), (-1, -94, 1.1, -60, CREAM), (-50, 50, 1.05, 30, RED)):
        with at(lat, lon, s, spin=sp) as m:
            trumpet(m, 1.0, c, red_ if c == RED else cream_)
    for lat, lon, r, h, c, c2 in ((-42, -12, 4.2, 4.0, RED, "#B41E58"), (1, 50, 3.8, 3.6, RED, "#B41E58"), (45, -102, 3.8, 5.0, WOOD, "#7E3A24")):
        with at(lat, lon, spin=lon) as m:
            drumlet(m, r, h, c, c2)
    for lat, lon, w, h in ((8, 100, 6.4, 5.6), (4, -134, 6.2, 5.0), (-86, 0, 7.4, 6.0)):
        with at(lat, lon, spin=20) as m:
            loud(m, w, h)
    for lat, lon, s, le in ((31, -12, 1.25, 62), (-36, 172, 1.25, -55)):
        with at(lat, lon, s, lean=le, spin=180 if le < 0 else 0, sink=0.6) as m:
            note(m)
    with g.space() as m:
        record(m)
    g.done()


S.run()
