"""Pipeline proof: two throwaway monsters, one with an obvious left/right and front/back."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

k = kit.Kit("pipeline_test")

m = k.model("Gloopling")
m.piece("Body", joint=(0, 0, 0))
m.ball((0, 0, 1.15), (1.35, 1.25, 1.15), "#7BE04A")
m.ball((0, 0, 0.35), (1.6, 1.5, 0.38), "#4FB82E")
m.ball((0.55, -0.3, 2.1), 0.28, "#B6F48A", detail=1)
m.eye((-0.48, 0.95, 1.55), 0.36)
m.eye((0.48, 0.95, 1.55), 0.36)
m.box((0, 1.2, 0.95), (0.9, 0.25, 0.32), kit.INK, bevel=0.1)
m.tooth((-0.2, 1.33, 1.02), 0.1, 0.24)
m.tooth((0.2, 1.33, 1.02), 0.1, 0.24)
m.piece("ArmL", joint=(-1.2, 0.2, 1.1))
m.ball((-1.55, 0.35, 0.95), (0.38, 0.38, 0.38), "#FF4D6D", detail=1)  # red = left
m.piece("ArmR", joint=(1.2, 0.2, 1.1))
m.ball((1.55, 0.35, 0.95), (0.38, 0.38, 0.38), "#4DA3FF", detail=1)  # blue = right

b = k.model("Buzzer")
b.piece("Body", joint=(0, 0, 1.5))
b.ball((0, -0.2, 1.5), (0.8, 1.15, 0.8), "#FFC233")
b.torus((0, -0.25, 1.5), 0.78, 0.12, kit.INK, rot=(90, 0, 0), sides=12)
b.cone((0, -1.5, 1.45), 0.2, 0.6, kit.INK, rot=(90, 0, 0), sides=6)
b.eye((-0.36, 0.75, 1.75), 0.34)
b.eye((0.36, 0.75, 1.75), 0.34)
b.piece("WingL", joint=(-0.5, -0.1, 2.1))
b.ball((-1.3, -0.3, 2.4), (0.85, 0.42, 0.08), "#DDF6FF", rot=(0, 14, 10), detail=1)
b.piece("WingR", joint=(0.5, -0.1, 2.1))
b.ball((1.3, -0.3, 2.4), (0.85, 0.42, 0.08), "#DDF6FF", rot=(0, -14, -10), detail=1)

k.finish(max_tris=900)
