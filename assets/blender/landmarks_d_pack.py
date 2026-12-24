"""Packs the landmarks_d set: every planet has its own script (land_<id>.py), this one only merges what they baked.

    py -3 run.py landmarks_d_pack.py --pack
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

S = kit.Set("landmarks_d")
for _id in ("Carnival", "Teapot", "Lab", "Topsy", "Music"):
    S.defs.append(("Landmark" + _id, None, 0, 0))
S.run()
