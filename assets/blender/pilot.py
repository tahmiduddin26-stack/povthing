"""Pilot monsters: one per body style, to prove the kit. Copy these patterns."""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
from kit import INK, shade

S = kit.Set("pilot")


@S.model(tris=1100)
def Gloopling(m):
    g, d = "#6FDB3F", "#2F9E3A"
    m.piece("Body", joint=(0, 0, 0))
    m.ball((0, 0, 1.25), (1.35, 1.25, 1.15), g, tex="goo", c2=d, soft="b")
    m.ball((0, 0, 0.35), (1.75, 1.6, 0.42), "#4CC23A", tex="goo", c2=d, soft="b")
    for a, r, s in ((20, 1.55, 0.42), (140, 1.6, 0.36), (215, 1.5, 0.46), (300, 1.6, 0.38)):
        m.ball((math.cos(math.radians(a)) * r, math.sin(math.radians(a)) * r, 0.24), (s, s, 0.26), "#4CC23A", tex="goo", c2=d, soft="b")
    m.tube([(0.2, -0.2, 2.2), (0.45, -0.35, 2.75), (0.95, -0.4, 2.85)], [0.34, 0.2, 0.12], g, soft="b")
    m.ball((1.05, -0.42, 2.82), 0.27, "#C8FF7A", tex="glow", detail=1)
    m.eye((-0.5, 0.92, 1.68), 0.4, iris="#7A2BD6")
    m.eye((0.52, 0.95, 1.6), 0.34, iris="#7A2BD6")
    m.ball((0, 1.12, 0.98), (0.62, 0.22, 0.26), "#3B1147", detail=1, tex="glow")
    m.teeth((0, 1.3, 1.14), 0.85, 4, 0.26)
    m.ball((0.1, 1.24, 0.82), (0.3, 0.16, 0.12), "#FF6B9D", detail=1)


@S.model(tris=1100)
def Fuzzfang(m):
    f, d = "#8E5BE8", "#4B2AA8"
    m.piece("Body", joint=(0, 0, 0.6))
    m.ball((0, 0, 1.55), (1.15, 1.0, 1.15), f, tex="fur", c2=d, soft="b")
    m.ball((0, 0.5, 1.35), (0.72, 0.62, 0.78), "#E8D4FF", tex="fur", c2="#B48CF0", soft="b")
    m.ball((-0.75, -0.05, 2.5), (0.3, 0.22, 0.5), f, rot=(0, -24, 0), tex="fur", c2=d, soft="b")
    m.ball((0.75, -0.05, 2.5), (0.3, 0.22, 0.5), f, rot=(0, 24, 0), tex="fur", c2=d, soft="b")
    m.eye((-0.4, 0.86, 1.98), 0.36, iris="#FFC21A", lid=d, angry=True)
    m.eye((0.4, 0.86, 1.98), 0.36, iris="#FFC21A", lid=d, angry=True)
    m.ball((0, 1.08, 1.4), (0.6, 0.24, 0.3), "#2A0F3D", detail=1, tex="glow")
    m.teeth((0, 1.27, 1.6), 0.9, 5, 0.3)
    m.teeth((0, 1.22, 1.2), 0.6, 3, 0.24, down=False)
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Arm" + side, joint=(s * 0.95, 0.1, 1.7))
        m.tube([(s * 0.95, 0.1, 1.7), (s * 1.5, 0.35, 1.35), (s * 1.55, 0.75, 1.0)], [0.3, 0.26, 0.3], f, tex="fur", c2=d, soft="a")
        for k in (-1, 0, 1):
            m.cone((s * 1.55 + k * 0.17, 1.05, 0.9), 0.09, 0.34, "#FFF3D2", rot=(-110, 0, 0), sides=5, tex="bone")
        m.piece("Leg" + side, joint=(s * 0.5, 0, 0.75))
        m.ball((s * 0.52, 0.12, 0.3), (0.42, 0.56, 0.32), d, tex="fur", c2=shade(d, 0.6), soft="l")
        m.ball((s * 0.5, 0, 0.7), (0.36, 0.36, 0.4), f, tex="fur", c2=d, soft="l")


@S.model(tris=1100)
def Skullwing(m):
    m.piece("Body", joint=(0, 0, 1.8))
    b, d = "#F4E7C8", "#B08E62"
    m.ball((0, 0, 2.0), (0.95, 0.95, 0.88), b, tex="bone", c2=d, soft="b")
    m.box((0, 0.45, 1.3), (0.95, 0.75, 0.55), b, tex="bone", c2=d, soft="b", bevel=0.15)
    for s in (-1, 1):
        m.ball((s * 0.4, 0.78, 1.95), (0.34, 0.26, 0.36), "#2B1030", detail=1, tex="glow")
        m.ball((s * 0.4, 0.98, 1.95), 0.15, "#FF5A1F", detail=1, tex="glow")
        m.tube([(s * 0.6, 0.1, 2.6), (s * 1.05, 0.0, 3.0), (s * 1.0, 0.35, 3.45)], [0.26, 0.18, 0.0], "#A8407A", tex="shell", c2="#5A1C48", sides=7)
    m.cone((0, 0.92, 1.6), 0.13, 0.24, "#2B1030", sides=4, tex="glow")
    m.teeth((0, 0.84, 1.02), 0.8, 5, 0.26, color="#FFF9E8")
    for s in (-1, 1):
        m.piece("Wing" + ("L" if s < 0 else "R"), joint=(s * 0.75, -0.2, 2.1))
        pts = [(0, 0), (0.7, 0.85), (1.6, 1.05), (2.35, 0.55), (1.95, 0.1), (1.6, -0.35), (1.25, 0.0), (0.85, -0.5), (0.5, -0.15)]
        m.plate((s * 0.7, -0.2, 2.15), [(s * x, z) for x, z in pts], 0.1, "#D93A6E", rot=(-62, 0, 0), tex="leaf", c2="#6E1545")
        m.tube([(s * 0.7, -0.2, 2.2), (s * 1.4, -0.95, 2.62), (s * 2.3, -1.12, 2.72), (s * 3.05, -0.68, 2.45)], [0.15, 0.13, 0.1, 0.05], "#8E1F57", sides=5)


@S.model(tris=2000)
def Rubblor(m):
    st, d = "#8D93AD", "#4A4E6E"
    m.piece("Body", joint=(0, 0, 1.6))
    m.box((0, 0, 2.9), (3.2, 2.1, 2.3), st, bevel=0.45, taper=0.86, tex="stone", c2=d, soft="b")
    m.box((0, 0.1, 1.7), (2.0, 1.5, 1.1), shade(st, 0.85), bevel=0.3, tex="stone", c2=d, soft="b")
    m.box((-0.9, -0.2, 4.15), (1.4, 1.3, 0.6), "#6FC24A", rot=(0, -8, 12), bevel=0.2, tex="fur", c2="#3B8A35", soft="moss")
    m.box((1.1, -0.3, 4.05), (0.8, 0.9, 0.4), "#6FC24A", rot=(0, 10, -8), bevel=0.15, tex="fur", c2="#3B8A35", soft="moss")
    m.piece("Head", joint=(0, 0.7, 3.7))
    m.box((0, 1.0, 3.75), (1.5, 1.2, 1.1), st, bevel=0.25, tex="stone", c2=d, soft="h")
    m.box((0, 1.5, 4.1), (1.55, 0.35, 0.32), d, bevel=0.1, tex="stone", c2=shade(d, 0.6))
    for s in (-1, 1):
        m.eye((s * 0.38, 1.6, 3.82), 0.2, white="#6BF2FF", glow=True)
    m.box((0, 1.62, 3.35), (0.95, 0.14, 0.14), INK, bevel=0.04, tex="glow")
    for s in (-1, 1):
        side = "L" if s < 0 else "R"
        m.piece("Arm" + side, joint=(s * 1.7, 0, 3.5))
        m.box((s * 2.15, 0.1, 3.3), (1.0, 1.1, 1.1), st, bevel=0.25, tex="stone", c2=d, soft="a")
        m.box((s * 2.35, 0.35, 2.3), (0.8, 0.85, 1.2), d, bevel=0.2, tex="stone", c2=shade(d, 0.6), soft="a2")
        m.box((s * 2.4, 0.55, 1.25), (1.35, 1.35, 1.2), st, bevel=0.3, tex="stone", c2=d, soft="a3")
        m.crystal((s * 2.3, -0.2, 3.75), 0.28, 1.1, "#4FE3FF", c2="#1C7FD6", rot=(10, s * 28, 0))
        m.crystal((s * 2.65, 0.1, 3.6), 0.2, 0.75, "#4FE3FF", c2="#1C7FD6", rot=(0, s * 52, 0))
        m.piece("Leg" + side, joint=(s * 0.7, 0, 1.4))
        m.box((s * 0.8, 0.1, 0.65), (1.1, 1.3, 1.3), d, bevel=0.25, taper=0.85, tex="stone", c2=shade(d, 0.6), soft="l")


S.run()
