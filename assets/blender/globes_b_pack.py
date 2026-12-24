"""Packs the globes_b set: every planet has its own script (globe_<id>.py), this one only merges what they baked.

    py -3 run.py globes_b_pack.py --pack
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

S = kit.Set("globes_b")
for _id in ("Carnival", "Teapot", "Lab", "Topsy", "Music"):
    S.defs.append(("Globe" + _id, None, 0, 0))
S.run()
