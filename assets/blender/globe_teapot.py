"""Planet of Teapot Terrace: the planet itself is a round teapot (lid and knob on the north pole, spout and handle on the
sides, a scalloped saucer round the south), with cups, cake stands and macarons standing on its mint glaze."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from globekit import *

WHITE, COB, ROSE, GOLD = "#F8FBFF", "#2F5FD0", "#FF9BB5", "#FFC93C"
W2, C2, R2, G2 = "#C9D8F6", "#1E3A9C", "#F0608E", "#D98A1E"
TEA, LEMON, BERRY = "#D07A2A", "#FFE45E", "#E8386E"


def flower(p, lat, lon, r, c=ROSE, c2=R2, spin=0):
    """China flower: five round petals between cobalt leaves."""
    x, y = p.flat(lat, lon, spin)
    p.layer(star_field(x, y, r * 1.75, 0.42, 5, 36), COB, C2)
    q, a = np.hypot(x, y), np.arctan2(x, -y)
    p.layer(r * (0.78 + 0.24 * np.abs(np.cos(a * 2.5))) - q, c, c2, rim=WHITE, rimw=0.7)
    p.layer(r * 0.3 - q, GOLD, G2)


def teacup(m, c, c2, r=3.6):
    can(m, r * 1.45, r * 1.5, -1.2, 0.7, WHITE, sides=9, c2=W2)
    m.lathe((0, 0, 0.6), [(r * 0.55, 0), (r * 0.95, r * 0.55), (r * 1.05, r * 1.25), (r * 0.85, r * 1.25), (r * 0.8, r * 1.05)], c, sides=8, c2=c2)
    can(m, r * 0.8, r * 0.78, r * 1.1, r * 1.1 + 0.75, TEA, sides=8, tex="goo")
    m.tube([(r * 0.9, 0, r * 1.45), (r * 1.7, 0, r * 1.35), (r * 1.6, 0, r * 0.65), (r * 0.85, 0, r * 0.6)], 0.55, GOLD, sides=4, curve=False, tex="metal")


def macarons(m, cols, r=3.0):
    z = -0.6
    for c, c2 in cols:
        m.lathe((0, 0, z), [(r * 0.85, 0), (r, r * 0.38)], c, sides=8, c2=c2, tex="skin")
        can(m, r * 0.84, r * 0.84, z + r * 0.36, z + r * 0.62, WHITE, sides=8)
        m.lathe((0, 0, z), [(r, r * 0.6), (r * 0.74, r * 1.0), (0, r * 1.08)], c, sides=8, c2=c2, tex="skin")
        z += r * 0.98
        r *= 0.86


def stand(m):
    can(m, 2.6, 0.8, -1, 1.6, COB, sides=7, c2=C2)
    beam(m, (0, 0, 0), (0, 0, 9.6), 0.55, 0.5, GOLD, sides=4, tex="metal")
    for z, r in ((1.8, 4.4), (5.2, 3.2), (8.0, 2.1)):
        can(m, r * 0.7, r, z, z + 0.7, WHITE, sides=7, c2=W2)
    for i in range(4):
        c, k2 = ((ROSE, R2), (LEMON, "#F5B92E"))[i % 2]
        x, y = 2.9 * math.cos(1.57 * i), 2.9 * math.sin(1.57 * i)
        can(m, 1.05, 0.9, 2.3, 3.9, c, x, y, 6, c2=k2)
    bead(m, 0, 0, 10.1, 1.0, BERRY, sides=5, tex="goo")


def sugar(m):
    for x, y, z, s, t, c, c2 in ((-1.7, 0.4, -0.6, 3.4, 12, WHITE, W2), (1.9, -0.5, -0.6, 3.2, -20, "#E9B46C", "#C07A34"), (0.2, 0.2, 2.7, 3.0, 35, WHITE, W2)):
        m.box((x, y, z + s / 2), (s, s, s), c, rot=(0, 0, t), bevel=0, c2=c2, tex="bone")


@S.model(tris=2300, res=1024)
def GlobeTeapot(m):
    g = Globe(m)

    def paint(p):
        p.base("#5FB8A0", "#48A08C", "skin", 1.6)
        lon = np.radians(p.lon)
        # lace band round the belly
        wave = np.abs(np.sin(lon * 9))
        lace = np.minimum(p.lat + 12 + 5 * wave, 12 + 5 * wave - p.lat)
        p.layer(lace, WHITE, W2, "plain", up=0.35, soft=0.4)
        hole = (np.degrees(lon) % 20) - 10
        for s in (-1, 1):
            p.layer(1.5 - np.hypot(hole, p.lat - s * 11.5), "#5FB8A0", "#48A08C", soft=0.3)
            p.layer(0.55 - np.abs(p.lat - s * 7.4), COB, C2, soft=0.25)
        # embroidered dots
        i, e = p.cells(scattered(150, 5))
        pts = scattered(150, 5)
        q = np.degrees(np.arccos(np.clip((p.d * pts[i]).sum(1), -1, 1)))
        p.layer(1.0 - q, "#A6E2CE", soft=0.3, only=(np.abs(p.lat) > 21).astype(float))
        for k in range(9):
            flower(p, 0, 40 * k + 0, 4.4, *((ROSE, R2) if k % 2 else ("#7FA4F2", COB)))
        # lid: cobalt cap with a gold edge and white drops
        w = np.abs(np.sin(lon * 6))
        p.layer(p.lat - 62, COB, C2, "plain", up=0.7, soft=0.4, rim=GOLD, rimw=2.6)
        p.layer(p.lat - 74 + 4 * w, WHITE, W2, soft=0.4)
        # south: white china foot under the saucer
        p.layer(-p.lat - 40, WHITE, W2, "plain", soft=0.4, rim=GOLD, rimw=1.8)

    g.ball(paint)
    with g.at(90, 0, sink=0.5) as m:  # knob
        m.lathe((0, 0, 0), [(3.6, -0.6), (2.2, 1.6), (2.4, 2.6)], GOLD, sides=10, c2=G2, tex="metal")
        m.lathe((0, 0, 2.2), [(2.2, 0), (4.3, 1.5), (4.5, 3.2), (2.8, 4.9), (0, 5.4)], ROSE, sides=11, c2=R2, tex="skin")
    with g.space() as m:
        # spout to the viewer's right, handle to the left
        m.tube([(-25, 0, -9), (-31, 0, -5), (-32.8, 0, 4), (-34.4, 0, 12)], [7.6, 5.0, 3.6, 2.9], WHITE, sides=9, curve=False, c2=W2)
        m.tube([(-34.0, 0, 10), (-34.4, 0, 12.4)], [3.6, 3.9], GOLD, sides=9, curve=False, c2=G2, tex="metal")
        m.tube([(-34.3, 0, 11.6), (-34.5, 0, 13.0)], [3.0, 2.6], TEA, sides=8, curve=False, tex="goo")
        m.tube([(24, 0, 17), (31.2, 0, 19.2), (35.6, 0, 12), (36.4, 0, 1), (32.6, 0, -9), (25.5, 0, -11)], [2.6, 2.7, 2.6, 2.5, 2.4, 2.6], COB, sides=7, curve=False, c2=C2)
        # saucer
        n = 26
        lob = [0.92 if i % 2 == 0 else 1.0 for i in range(n)]
        bm = bmesh.new()
        rows = []
        for i in range(n):
            a = 2 * math.pi * i / n
            rows.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r, z in ((18.4, -22.8), (33.2 * lob[i], -20.0), (33.4 * lob[i], -18.6), (21.5, -20.8))])
        for i in range(n):
            a, b = rows[i], rows[(i + 1) % n]
            for j in range(4):
                bm.faces.new((a[j], b[j], b[(j + 1) % 4], a[(j + 1) % 4]))
        m._add(bm, (0, 0, 0), (0, 0, 0), WHITE, c2=W2, smooth=False)
        cut(m, 4, 13)
        for i in range(13):  # cobalt leaves on the saucer, seen from above
            a = 2 * math.pi * (i + 0.5) / 13
            u, v = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
            h = lambda r: Vector((0, 0, -20.8 + (r - 21.5) * 2.2 / 11.9 + 0.12))
            bm = bmesh.new()
            f = bm.faces.new([bm.verts.new(u * r + v * w + h(r)) for r, w in ((26.0, 0), (29.0, -1.6), (31.6, 0), (29.0, 1.6))])
            m._add(bm, (0, 0, 0), (0, 0, 0), COB if i % 2 else ROSE, smooth=False, c2=C2)
            me = g.parts[-1]["ob"].data
            if me.polygons[0].normal.z < 0:
                me.flip_normals()
    for lat, lon, c, c2, s in ((24, 26, ROSE, R2, 1.0), (30, -150, COB, C2, 1.0), (-22, -34, COB, C2, 0.85)):
        with g.at(lat, lon, s, spin=lon) as m:
            teacup(m, c, c2)
    for lat, lon in ((26, -38), (22, 160)):
        with g.at(lat, lon) as m:
            stand(m)
    for lat, lon, cols in ((-20, 20, ((ROSE, R2), (LEMON, "#F5B92E"))), (28, 118, ((LEMON, "#F5B92E"), (ROSE, R2))), (-22, -140, ((ROSE, R2), (LEMON, "#F5B92E")))):
        with g.at(lat, lon) as m:
            macarons(m, cols)
    for lat, lon in ((-20, 130), (26, -112)):
        with g.at(lat, lon, spin=20) as m:
            sugar(m)
    g.done()


S.run()
