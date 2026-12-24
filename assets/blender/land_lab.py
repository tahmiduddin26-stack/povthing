"""Landmark of GOO LAB: a giant round flask boiling on its burner stand. Way up: petri dish, lab stool and test tube rack on
the left, beaker and generator on the right, the rubber stopper of the flask on top."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from landkit import *
from lab_env import (AMB, GLASS, GREEN, LIQ, NAVY, SKY, STEEL, VIO, WHITE, atom, band, bolt, bubble, coil, dial, drip,
                     hazard, wall_dot)

K = lambda tex, c2, ts=3: dict(tex=tex, c2=c2, ts=ts)
white_, steel_, navy_, yel_ = K("skin", "#C9D0F0", 4), K("metal", "#7C84B8", 2.5), K("skin", "#1D1A48"), K("skin", "#F29A1E")
glass_, goo_, vio_, amb_ = K("crystal", "#8CC4F6", 1.5), K("goo", "#1FB35A", 2.5), K("goo", "#4A22CC", 2.5), K("skin", "#F0701E")
YEL = "#FFD02E"
VS = K("skin", "#4A22CC")


@landmark
def LandmarkLab(m):
    # ------------------------------------------------ lab floor
    chunk(m, octo(43, 6), 0, 0.9, "#AEB6D6", ch=0.4, drop=0.45, tex="skin", c2="#8F97BE", ts=5)
    for t in (-14, -7, 0, 7, 14):
        for a in (0, 90):
            ribbon(m, turned([(t, -20.6 if abs(t) < 14.5 else -14), (t, 20.6)], a), [0.28, 0.28], 0.94 + 0.01 * (a > 0), "#767DA8", tex="plain")
    hazard(m, (-13.5, 20.1), (13.5, 20.1), 1.3, 0.98, 14)

    # ------------------------------------------------ the flask on its stand
    fx, fy, fz, R = 2.0, -3.0, 12.4, 8.3
    n = 18
    ball = lambda z: math.sqrt(max(0.0, R * R - (z - fz) ** 2))
    lv = [15.0 + 0.9 * math.sin(rad(40 * i)) for i in range(n)]
    at = lambda z: [(*q, z) for q in ngon(n, ball(z), fx, fy)]
    wave = [(*polar(ball(lv[i]), 360 * i / n, fx, fy), lv[i]) for i in range(n)]
    sweep(m, [at(4.35), at(5.4), at(7.6), at(10.0), at(12.4), wave], GREEN, **{**goo_, "smooth": True})
    sweep(m, [wave, at(17.4), at(19.0), [(*q, 20.6) for q in ngon(n, 4.7, fx, fy)]], GLASS, **{**glass_, "smooth": True})
    hoop(m, [(ngon(n, r, fx, fy), z) for r, z in ((4.6, 19.6), (5.7, 19.9), (5.9, 20.5), (5.6, 21.0), (4.6, 21.0))], WHITE, **white_)
    drum(m, fx, fy, [(4.7, 20.4), (5.35, 21.7), (5.2, 22.0)], AMB, n=n, **amb_)
    ringpaint(m, fx, fy, 22.0, 4.2, 4.7, WHITE, n=n, tex="plain")
    flask = [(-0.5, 1.0), (0.5, 1.0), (0.4, 0.75), (0.4, 0.15), (1.0, -0.8), (0.75, -1.0), (-0.75, -1.0), (-1.0, -0.8), (-0.4, 0.15), (-0.4, 0.75)]
    ic = lambda pts, k, o=0.0: [(fx - a * k, fy - b * k + o) for a, b in pts]
    decal(m, ic(flask, 2.9), 22.06, WHITE, tex="plain")
    decal(m, ic([(0.52, -0.1), (0.8, -0.75), (0.65, -0.86), (-0.65, -0.86), (-0.8, -0.75), (-0.52, -0.1)], 2.9), 22.1, GREEN, **goo_)
    step(m, fx, fy, 22.0, 3.6)
    # bubbles in the goo, shine on the glass, measuring marks
    q = random.Random(2)
    for i in range(17):
        a, z = (35 + 21.2 * i) % 360, q.uniform(8.6, 13.4)
        nrm = Vector((*polar(ball(z), a), z - fz)).normalized()
        c = Vector((fx, fy, fz)) + nrm * (R + 0.03)
        s = Vector((-nrm.y, nrm.x, 0)).normalized()
        t = nrm.cross(s)
        patch(m, [c + s * u + t * v for u, v in ngon(8, q.uniform(0.35, 0.95))], "#D6FF8A" if i % 4 else VIO, up=nrm, tex="plain")
    for a, w, z0, z1 in ((128, 9, 16.4, 18.7), (112, 4, 16.6, 18.4), (300, 8, 16.4, 18.6)):
        P = []
        for b, z in ((a - w, z0), (a + w, z0), (a + w * 0.8, z1), (a - w * 0.8, z1)):
            P.append((*polar(ball(z) + 0.16, b, fx, fy), z))
        patch(m, P, "#FFFFFF", up=(math.cos(rad(a)), math.sin(rad(a)), 0.8), tex="plain")
    for i, z in enumerate((9.2, 10.3, 11.4, 12.5)):
        w = 13 if i % 2 else 8
        P = [(*polar(ball(zz) + 0.14, b, fx, fy), zz) for b, zz in ((66 - w, z), (66, z), (66 + w, z), (66 + w, z + 0.35), (66, z + 0.35), (66 - w, z + 0.35))]
        patch(m, P, NAVY, up=(math.cos(rad(66)), math.sin(rad(66)), 0), tex="plain")
    for a, w, L in ((70, 2.2, 2.6), (92, 1.4, 1.6), (205, 2.0, 2.2), (330, 2.0, 2.4)):  # foam pressing out under the stopper
        drip(m, *polar(5.75, a, fx, fy), 20.7, a, w, L, th=0.7)
    # stand: ring on four bent legs, burner with a flame
    hoop(m, [(ngon(n, r, fx, fy), z) for r, z in ((6.0, 6.3), (7.5, 6.5), (7.7, 7.2), (7.4, 7.9), (6.6, 7.7))], VIO, **VS)
    for i in range(4):
        a = 45 + 90 * i
        m.tube([(*polar(7.2, a, fx, fy), 7.1), (*polar(8.4, a, fx, fy), 4.0), (*polar(9.0, a, fx, fy), 0.8)], [0.62, 0.62, 0.7], VIO, sides=6, curve=False, smooth=False, **VS)
        drum(m, *polar(9.0, a, fx, fy), [(1.35, 0.8), (1.0, 1.6)], NAVY, n=8, **navy_)
    drum(m, fx, fy, [(2.6, 0.8), (2.6, 1.5), (1.5, 1.9)], STEEL, n=12, **steel_)
    drum(m, fx, fy, [(1.1, 1.8), (1.1, 3.0), (1.5, 3.2)], STEEL, n=10, **steel_)
    for i in range(7):
        a = 360 / 7 * i
        tongue(m, (*polar(1.0, a, fx, fy), 2.9), 2.5, 0.75, SKY if i % 2 else AMB, tip=polar(0.6, a))
    m.tube([(fx + 1.8, fy + 1, 1.5), (fx + 5, fy + 5.6, 1.35), (10.6, 4.6, 1.3), (12.4, 1.8, 1.8)], 0.5, YEL, sides=6, smooth=True, **yel_)

    # ------------------------------------------------ A: petri dish
    x, y, z = -12.6, 12.8, 3.6
    drum(m, x, y, [(5.0, 0.6), (4.9, 1.6)], STEEL, n=16, **steel_)
    drum(m, x, y, [(4.6, 1.4), (6.1, 1.9), (6.1, 2.6)], GLASS, n=16, **glass_)
    rim(m, ngon(16, 6.35, x, y), ngon(16, 5.6, x, y), 2.3, z + 0.06, WHITE, ch=0.15, **white_)
    drum(m, x, y, [(5.65, 3.0), (5.65, z)], "#F3FFC9", n=16, tex="skin", c2="#D2F59A", ts=3)
    for k, (a, d, r) in enumerate(((60, 2.7, 1.5), (190, 2.5, 1.7), (300, 2.9, 1.3), (125, 3.9, 0.7), (250, 4.3, 0.6))):
        c = polar(d, a, x, y)
        col, kw = (VIO, vio_) if k % 2 else (GREEN, goo_)
        decal(m, pool(60 + k, 10, r, 0.1, *c), z + 0.06, col, **kw)
        spot(m, *c, z + 0.06, r * 0.5, "#C9B4FF" if k % 2 else "#DFFFA0", n=8, tex="plain")
    for k, (a, d) in enumerate(((20, 1.0), (92, 1.9), (225, 0.6), (345, 4.4), (150, 1.6))):
        spot(m, *polar(d, a, x, y), z, 0.35, AMB, n=6, tex="plain")
    for a in (100, 170, 20):
        drip(m, *polar(6.35, a, x, y), z - 0.05, a, 1.8, 2.0, th=0.5)
    step(m, x, y, z, 4.0)

    # ------------------------------------------------ B: lab stool
    x, y, z = -16.0, 0.0, 10.0
    for i in range(4):
        a = 45 + 90 * i
        bar(m, (*polar(3.1, a, x, y), 8.6), (*polar(4.7, a, x, y), 0.8), 0.95, STEEL, sides=6, **steel_)
        drum(m, *polar(4.7, a, x, y), [(0.85, 0.8), (0.7, 1.5)], NAVY, n=7, **navy_)
    hoop(m, [(ngon(16, r, x, y), w) for r, w in ((3.9, 3.4), (4.5, 3.4), (4.5, 4.0), (3.9, 4.0))], YEL, **yel_)
    drum(m, x, y, [(1.0, 4.6), (1.0, 8.4)], STEEL, n=8, **steel_)
    drum(m, x, y, [(4.6, 8.1), (5.2, 8.4), (5.2, 9.0)], STEEL, n=16, **steel_)
    drum(m, x, y, [(5.25, 8.9), (5.5, 9.3), (5.35, 9.8), (5.0, 10.0)], VIO, n=16, **VS)
    ringpaint(m, x, y, z, 3.6, 4.1, "#B9A2FF", n=16, tex="plain")
    spot(m, x, y, z, 1.0, "#B9A2FF", n=10, tex="plain")
    step(m, x, y, z, 3.7)

    # ------------------------------------------------ C: test tube rack
    x, y, z = -12.4, -13.2, 15.5
    chunk(m, rect(10.4, 9.2, x, y), 0.8, 2.2, WHITE, ch=0.25, drop=0.35, **white_)
    for s in (-1, 1):
        m.box((x + s * 4.55, y, 8.2), (0.9, 7.6, 13.0), WHITE, bevel=0.15, **white_)
        m.box((x + s * 4.6, y, 8.2), (1.0, 4.6, 8.0), "#B9A2FF", bevel=0, **VS)
    m.box((x, y - 3.2, 7.8), (8.6, 0.6, 11.6), NAVY, bevel=0, **navy_)
    m.box((x, y, 8.3), (8.6, 7.0, 0.7), STEEL, bevel=0, **steel_)
    chunk(m, rect(10.4, 9.2, x, y), z - 1.2, z, WHITE, ch=0.22, drop=0.3, **white_)
    for i, (f, (c, kw)) in enumerate(zip((10.6, 6.6, 12.2), (LIQ[2], LIQ[0], LIQ[1]))):
        tx = x - 2.8 + 2.8 * i
        for ty in (y + 2.0,):
            m.lathe((tx, ty, 0), [(0.5, 2.4), (1.25, 3.4), (1.25, f)], c, sides=12, **{**kw, "ts": 2.5})
            m.lathe((tx, ty, 0), [(1.26, f), (1.26, 14.6)], GLASS, sides=12, **glass_)
            hoop(m, [(ngon(12, r, tx, ty), w) for r, w in ((1.2, 13.2), (1.62, 13.3), (1.62, 14.0), (1.2, 14.1))], WHITE, **white_)
        for j, ty in enumerate((y - 2.4, y + 0.1, y + 2.6)):
            c2, k2 = LIQ[(i + j) % 4]
            spot(m, tx, ty, z, 1.05, NAVY, n=12, tex="plain")
            spot(m, tx, ty, z, 0.78, c2, n=10, lift=0.1, **{**k2, "ts": 2.5})
    step(m, x, y, z, 4.0)

    # ------------------------------------------------ E: beaker of violet goo with a lid of crust
    x, y, z = 13.6, 12.6, 7.4
    lip = lambda r, k=1.1: [polar(r + (k if i == 3 else 0), 22.5 * i, x, y) for i in range(16)]
    lv = [4.6 + 0.5 * math.sin(rad(67.5 * i)) for i in range(16)]
    sweep(m, [[(*p, 0.8) for p in lip(5.2, 0)], [(*p, 1.4) for p in lip(5.5, 0)], [(*p, w) for p, w in zip(lip(5.5, 0), lv)]], VIO, **vio_)
    sweep(m, [[(*p, w) for p, w in zip(lip(5.5, 0), lv)], [(*p, 6.8) for p in lip(5.5, 0)]], GLASS, **glass_)
    hoop(m, [(lip(r, k), w) for r, k, w in ((5.4, 0, 6.2), (6.0, 1.0, 6.8), (6.0, 1.1, 7.35), (5.75, 1.0, z + 0.05), (5.3, 0.6, z + 0.05))], WHITE, **white_)
    chunk(m, lip(5.35, 0.6), 6.8, z, "#E4FFC0", ch=0.05, tex="skin", c2="#BDF27E", ts=3)
    spot(m, x, y, z, 4.5, WHITE, n=16, lift=0.05, **white_)
    atom(m, x, y, z + 0.1, 3.9)
    for i, (a, w, s) in enumerate(((101, 2.4, 0.6), (33, 3.2, 0.5), (146, 3.3, 0.5), (11, 2.0, 0.7), (326, 2.8, 0.6), (281, 2.2, 0.5))):
        c = Vector((*polar(5.44, a), w))
        s2 = Vector((-math.sin(rad(a)), math.cos(rad(a)), 0))
        patch(m, [Vector((x, y, 0)) + c + s2 * u + Vector((0, 0, v)) for u, v in ngon(7, s)], "#C9B4FF", up=c, tex="plain")
    step(m, x, y, z, 3.9)

    # ------------------------------------------------ F: generator
    x, y, z = 15.6, -1.6, 14.5
    B = lambda w: octo(w, 1.0, x=x, y=y)
    loft(m, [(B(10.4), 0.8), (B(10.4), 1.8), (B(9.6), 2.2)], NAVY, **navy_)
    loft(m, [(B(9.0), 2.0), (B(9.0), 13.4)], VIO, **VS)
    for w in (4.6, 9.2):
        loft(m, [(B(9.5), w), (B(9.5), w + 0.7)], YEL, **yel_)
    loft(m, [(B(9.2), 12.4), (B(10.2), 13.2), (B(10.2), 14.2), (B(9.8), z)], WHITE, **white_)
    for k in range(4):  # stripes round the edge of the deck
        with moved(m, (x, y, 0), (0, 0, 90 * k)):
            hazard(m, (-3.7, 4.25), (3.7, 4.25), 0.7, z + 0.05, 6)
    b = [(-0.15, -1.0), (0.62, 0.2), (0.12, 0.2), (0.5, 1.0), (-0.62, -0.12), (-0.08, -0.12)]
    spot(m, x, y, z, 3.0, NAVY, n=14, tex="plain")
    decal(m, [(x - a * 2.6, y - c * 2.6) for a, c in b], z + 0.1, "#FFE45A", tex="plain")
    step(m, x, y + 0.5, z, 3.7, 3.5)
    dial(m, (x - 1.6, y + 4.5, 11.0), (90, 0, 180), 1.5, needle=120)
    dial(m, (x + 2.1, y + 4.5, 11.0), (90, 0, 180), 1.2, needle=40)
    dial(m, (x + 4.5, y, 11.0), (90, 0, 90), 1.6, needle=75)
    for i in range(3):  # buttons, slots
        m.cyl((x - 2.4 + 2.4 * i, y + 4.6, 7.2), 0.75, 0.7, (GREEN, AMB, SKY)[i], rot=(90, 0, 0), sides=8, bevel=0.1, tex="glow")
        front(m, rect(6.0, 0.5), y + 4.56, NAVY, x=x, z=2.7 + 0.75 * i if i < 2 else 8.5, tex="plain")
        patch(m, [(x + 4.56, y + u, 6.0 + i + v) for u, v in rect(6.0, 0.45)], NAVY, up=(1, 0, 0), tex="plain")
    for s in (-1, 1):
        coil(m, x + s * 4.35, y - 4.3, z - 0.2, 0.85, 2.0, turns=3, sides=8, color=AMB, ball=GREEN)

    # ------------------------------------------------ back right: condenser dripping into a cone flask
    x, y = 13.4, -15.2
    m.lathe((x, y, 0), [(4.0, 0.8), (4.4, 1.5), (3.2, 4.2)], AMB, sides=14, tex="goo", c2="#F0701E", ts=2.5)
    m.lathe((x, y, 0), [(3.2, 4.2), (1.6, 7.6), (1.5, 9.0)], GLASS, sides=14, **glass_)
    m.lathe((x, y, 0), [(1.5, 8.8), (2.1, 9.1), (2.1, 9.7), (1.7, 9.9)], WHITE, sides=14, smooth=False, **white_)
    hel = [(*polar(2.3, -60 - 45 * i, x, y), 20.0 - 0.42 * i) for i in range(21)] + [(x, y, 11.0), (x, y, 9.4)]
    m.tube([(6.4, -8.2, 17.0), (7.4, -9.6, 19.6), (9.6, -12.4, 21.6), (13.0, -15.0, 21.6)] + hel, 0.62, "#A6F25C", sides=6, curve=False, smooth=True, **goo_)
    m.lathe((x, y, 0), [(0.7, 9.6), (0.7, 21.5), (1.3, 21.8), (1.3, 23.2)], STEEL, sides=8, smooth=False, **steel_)
    bubble(m, x, y, 24.0, 1.3, AMB, sides=9, **amb_)

    # ------------------------------------------------ spill and small things in front
    p = pool(14, 14, 4.6, 0.16, 0.4, 13.4, 1.05, 0.85)
    chunk(m, p, 0.8, 1.3, GREEN, ch=0.45, **{**goo_, "smooth": True})
    for a, d, r in ((30, 2.2, 1.0), (170, 2.4, 0.7), (280, 1.4, 0.8), (100, 2.8, 0.5)):
        bubble(m, *polar(d, a, 0.4, 13.4), 1.3, r, "#B8FF6A", sides=9)
    with moved(m, (-5.4, 8.2, 2.3), (0, 90, 62)):  # fallen beaker
        m.lathe((0, 0, 0), [(1.5, 0), (1.6, 0.3), (1.6, 3.6), (2.0, 4.0), (1.6, 4.05), (1.4, 3.6), (1.4, 0.6), (0, 0.5)], GLASS, sides=12, **glass_)
        band(m, [(1.66, 0.4), (1.66, 1.8)], GREEN, 12, **goo_)
    # molecule on the floor at the left edge
    M = [((-19.0, -8.6, 2.0), 1.5, VIO), ((-17.4, -6.8, 2.8), 1.0, GREEN), ((-19.4, -6.6, 3.8), 0.85, AMB)]
    for c, r, col in M:
        m.lathe(c, [(0, -r), (r * 0.72, -r * 0.7), (r, 0), (r * 0.72, r * 0.7), (0, r)], col, sides=9, tex="goo", ts=2.5)
    for c, _, _ in M[1:]:
        bar(m, M[0][0], c, 0.6, STEEL, sides=6, **steel_)


S.run()
