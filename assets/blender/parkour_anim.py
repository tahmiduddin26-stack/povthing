"""Parkour clips for R15 avatars: keyframed on an armature, looked at from the game's camera, baked to src/shared/AnimData.luau.

    py -3 run.py parkour_anim.py                      bake everything (and save assets/anim/parkour.blend)
    py -3 run.py parkour_anim.py --sheet Flip,Bar     bake and render contact sheets of these clips ("all" = all)

Poses are written in Roblox joint space, degrees, facing -Z = the way the hero travels:
+X swings an arm or thigh forward and bends an elbow, -X bends a knee and leans the body forward,
+Z takes a right limb out to the side (left limbs: -Z). hip = the whole body around the hips.
"""

import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SHEETS = os.path.join(HERE, "out", "anim")
FPS = 30
STEP = 2  # frames between two baked keys
GROUND = -3.0

JOINTS = {  # name: (parent, pivot)
    "LowerTorso": (None, (0, -0.8, 0)),
    "UpperTorso": ("LowerTorso", (0, -0.6, 0)),
    "Head": ("UpperTorso", (0, 1.0, 0)),
    "RightUpperArm": ("UpperTorso", (1.5, 0.75, 0)),
    "RightLowerArm": ("RightUpperArm", (1.5, -0.05, 0)),
    "RightHand": ("RightLowerArm", (1.5, -0.8, 0)),
    "LeftUpperArm": ("UpperTorso", (-1.5, 0.75, 0)),
    "LeftLowerArm": ("LeftUpperArm", (-1.5, -0.05, 0)),
    "LeftHand": ("LeftLowerArm", (-1.5, -0.8, 0)),
    "RightUpperLeg": ("LowerTorso", (0.5, -1.0, 0)),
    "RightLowerLeg": ("RightUpperLeg", (0.5, -1.85, 0)),
    "RightFoot": ("RightLowerLeg", (0.5, -2.7, 0)),
    "LeftUpperLeg": ("LowerTorso", (-0.5, -1.0, 0)),
    "LeftLowerLeg": ("LeftUpperLeg", (-0.5, -1.85, 0)),
    "LeftFoot": ("LeftLowerLeg", (-0.5, -2.7, 0)),
}
ORDER = list(JOINTS)
SHORT = {
    "hip": "LowerTorso", "chest": "UpperTorso", "head": "Head",
    "ra": "RightUpperArm", "re": "RightLowerArm", "rh": "RightHand",
    "la": "LeftUpperArm", "le": "LeftLowerArm", "lh": "LeftHand",
    "rl": "RightUpperLeg", "rk": "RightLowerLeg", "rf": "RightFoot",
    "ll": "LeftUpperLeg", "lk": "LeftLowerLeg", "lf": "LeftFoot",
}
# follow-through: the farther from the hips, the later a joint arrives (frames)
LAG = {"chest": 0.5, "head": 1.2, "ra": 0.8, "la": 0.8, "re": 1.6, "le": 1.6, "rh": 2.2, "lh": 2.2, "rk": 0.5, "lk": 0.5, "rf": 1.0, "lf": 1.0}


def P(**k):
    """a pose; a bare number means (x, 0, 0)"""
    out = {}
    for name, v in k.items():
        out[name] = v if isinstance(v, tuple) else (v, 0, 0)
    return out


def mix(base, **k):
    out = dict(base)
    out.update(P(**k))
    return out


def mirror(pose):
    out = {}
    for name, v in pose.items():
        if name == "pos":
            out[name] = (-v[0], v[1], v[2])
            continue
        other = {"r": "l", "l": "r"}.get(name[0], name[0]) + name[1:] if len(name) == 2 else name
        out[other] = (v[0], -v[1], -v[2])
    return out


# the gun arm of the clips: only seen where the clip takes the arm away from the aim
GUN = dict(ra=(50, 0, -14), re=(35, 0, 0))

# ---- on the ground ---------------------------------------------------------------------------------------------------
IDLE = P(hip=(-3, 0, 0), chest=(-3, 0, 0), rl=(18, 0, 13), rk=-28, rf=(10, 0, -9), ll=(8, 0, -13), lk=-24, lf=(14, 0, 9), la=(30, 0, -14), le=50, **GUN)
# a long bounding stride: a short push on the ground, then a split in the air. The free (left) arm pumps hard
RUN_CONTACT = P(hip=(-15, 14, 0), chest=(-9, -26, 0), head=(20, 8, 0), rl=(50, 0, 2), rk=-14, rf=14, ll=(-46, 0, -3), lk=-82, lf=-34, la=(78, 0, -14), le=88, ra=(-45, 0, 10), re=62)
RUN_DOWN = P(hip=(-19, 7, -4), chest=(-12, -12, 3), head=(24, 4, 0), rl=(16, 0, 2), rk=-36, rf=18, ll=(20, 0, -4), lk=-136, lf=-30, la=(40, 0, -18), le=92, ra=(-20, 0, 12), re=70)
RUN_PUSH = P(hip=(-18, -4, -3), chest=(-11, 8, 2), head=(22, -3, 0), rl=(-40, 0, 2), rk=-12, rf=-40, ll=(88, 0, -4), lk=-112, lf=-6, la=(-28, 0, -24), le=70, ra=(18, 0, 12), re=74)
RUN_FLY = P(hip=(-14, -13, 0), chest=(-8, 24, 0), head=(18, -8, 0), rl=(-58, 0, 3), rk=-48, rf=-44, ll=(92, 0, -3), lk=-58, lf=10, la=(-64, 0, -30), le=62, ra=(44, 0, 8), re=68)
RUN_REACH = P(hip=(-13, -15, 0), chest=(-8, 27, 0), head=(18, -9, 0), rl=(-50, 0, 3), rk=-88, rf=-40, ll=(70, 0, -3), lk=-14, lf=18, la=(-74, 0, -24), le=70, ra=(52, 0, 8), re=64)

JUMP_PUSH = P(hip=(-16, 8, 0), chest=(-10, -14, 0), head=(14, 0, 0), rl=(-34, 0, 4), rk=-10, rf=-48, ll=(66, 0, -5), lk=-92, lf=-20, la=(120, 0, -34), le=40, **GUN)
JUMP_UP = P(hip=(-14, 6, 0), chest=(0, -10, 0), head=(12, 0, 0), rl=(-56, 0, 8), rk=-52, rf=-46, ll=(100, 0, -8), lk=-62, lf=-10, la=(150, 0, -56), le=16, **GUN)
FALL_A = P(hip=(-4, 6, 5), chest=(-6, -8, -6), head=(10, 0, 0), rl=(68, 0, 18), rk=-70, rf=-10, ll=(-34, 0, -20), lk=-52, lf=-34, la=(130, 0, -84), le=24, **GUN)
FALL_B = P(hip=(-2, -4, -5), chest=(-10, 6, 6), head=(10, 0, 0), rl=(20, 0, 28), rk=-60, rf=-30, ll=(64, 0, -22), lk=-84, lf=-10, la=(96, 0, -100), le=36, **GUN)
SQUASH = P(hip=(-22, 0, 0), chest=(-26, 0, 0), head=(26, 0, 0), rl=(92, 0, 26), rk=-112, rf=(42, 0, -20), ll=(82, 0, -26), lk=-112, lf=(50, 0, 20), la=(-30, 0, -62), le=30, **GUN)
TUCK = P(chest=(-42, 0, 0), head=(-26, 0, 0), rl=(118, 0, 8), rk=-128, rf=-20, ll=(118, 0, -8), lk=-128, lf=-20, la=(62, 0, 16), le=70, ra=(62, 0, -16), re=70)
SKID = P(hip=(26, 22, -6), chest=(-14, -10, 4), head=(-10, 0, 0), rl=(38, 0, 10), rk=-6, rf=28, ll=(26, 0, -16), lk=-84, lf=16, la=(40, 0, -95), le=20, **GUN)


def tuck(turn, **k):
    return mix(TUCK, hip=(turn, 0, 0), **k)


def swim(pose, turn, **k):
    return mix(pose, hip=turn, **k)


SPREAD = P(chest=(14, 0, 0), head=(34, 0, 0), ra=(20, 0, 104), re=22, la=(20, 0, -104), le=22, rl=(-6, 0, 34), rk=-38, rf=-30, ll=(-6, 0, -34), lk=-38, lf=-30)
SUPER = P(chest=(12, 0, 0), head=(46, 0, 0), la=(176, 0, 8), le=4, ra=(150, 0, 6), re=6, rl=(-10, 0, 4), rk=-8, rf=-50, ll=(6, 0, -4), lk=-22, lf=-50)
HANG = P(chest=(4, 0, 0), head=(14, 0, 0), la=(176, 0, 6), le=6, ra=(176, 0, -6), re=6)

WALL_LEAN = 36


def wall(pose, bob):
    """running along a wall on the left: feet to the wall, head away from it, the left hand slides along"""
    x, y, _ = pose["hip"]
    return mix(pose, hip=(x + 2, y, -WALL_LEAN), chest=(-6, -y, 9), head=(6, 0, 10), la=(38, 0, -112), le=10, ra=(50, 0, -8), re=40, pos=(0.5, bob, 0))


CLIMB_A = P(hip=(4, 14, 14), chest=(-6, -18, -18), head=(30, 6, 6), la=(182, 0, -6), le=2, ra=(70, 0, 36), re=96, rl=(122, 0, 46), rk=-128, rf=10, ll=(-18, 0, -10), lk=-8, lf=-40, pos=(0, 0.22, 0))
CLIMB_B = P(hip=(14, 0, 0), chest=(-16, 0, 0), head=(32, 0, 0), la=(128, 0, -30), le=70, ra=(128, 0, 30), re=70, rl=(56, 0, 40), rk=-92, rf=-6, ll=(56, 0, -40), lk=-92, lf=-6, pos=(0, -0.3, 0))

ZIP_A = P(hip=(18, 14, 15), chest=(-6, -10, -10), head=(8, 0, 0), la=(178, 0, 12), le=2, rl=(84, 0, 10), rk=-42, rf=-22, ll=(62, 0, -8), lk=-78, lf=-20, **GUN)
ZIP_B = mix(ZIP_A, hip=(24, -10, -13), chest=(-6, 8, 9), rl=(70, 0, 8), rk=-64, ll=(82, 0, -8), lk=-52)
RAIL_A = P(hip=(-8, -68, 0), chest=(-8, 30, 5), head=(0, 30, 0), rl=(42, 0, 42), rk=-74, rf=(24, 0, -34), ll=(42, 0, -42), lk=-74, lf=(24, 0, 34), la=(0, 0, -98), le=18, **GUN)
RAIL_B = mix(RAIL_A, hip=(-14, -56, 13), chest=(-14, 28, -18), la=(30, 0, -60), le=34, rl=(52, 0, 40), rk=-88, ll=(34, 0, -44), lk=-62)
SLIDE = P(hip=(42, 0, 0), chest=(-22, 0, 0), head=(-14, 0, 0), rl=(46, 0, 8), rk=-6, rf=8, ll=(66, 0, -10), lk=-112, lf=-10, la=(-62, 0, -30), le=16, pos=(0, -1.42, 0), **GUN)
SLAM = P(hip=(-14, 0, 0), chest=(-16, 0, 0), head=(-14, 0, 0), rl=(104, 0, 10), rk=-112, rf=20, ll=(-8, 0, -12), lk=-96, lf=-40, la=(172, 0, -24), le=12, **GUN)
DASH = P(hip=(-46, 0, 0), chest=(-8, 0, 0), head=(38, 0, 0), rl=(74, 0, 4), rk=-60, rf=-20, ll=(-32, 0, -4), lk=-14, lf=-50, la=(-58, 0, -30), le=8, **GUN)


def bar(turn, leg, knee, **k):
    return mix(HANG, hip=(turn, 0, 0), rl=(leg, 0, 5), rk=knee, rf=-40, ll=(leg - 8, 0, -5), lk=knee - 6, lf=-40, **k)


# name: (frames, loop, plant, meta, keys). plant = the lowest foot rests on the floor, plus the pose's own height.
# meta: aim = chest turns to the target, level = chest stays upright, right / left = that arm holds the gun at the target
GROUND_META = dict(aim=1, level=0.45, right=1, left=1)
# running leans and twists more, and only the gun arm stays on the target
RUN_META = dict(aim=1, level=0.22, right=1, left=0.1)
AIR_META = dict(aim=1, level=0.5, right=1, left=0)
FREE = dict(aim=0, level=0, right=0, left=0)
ONE_HAND = dict(aim=0.7, level=0.15, right=1, left=0)
THROW_META = dict(aim=0.25, level=0.1, right=1, left=0)

# half a cycle is 10 frames: on the ground up to frame 4, then 6 frames of flight
RUN_KEYS = {0: RUN_CONTACT, 2: mix(RUN_DOWN, pos=(0, -0.2, 0)), 4: mix(RUN_PUSH, pos=(0, 0.35, 0)), 6: mix(RUN_FLY, pos=(0, 0.75, 0)), 8: mix(RUN_REACH, pos=(0, 0.5, 0))}
RUN_KEYS.update({f + 10: mirror(p) for f, p in list(RUN_KEYS.items())})
# squeezed to 16 frames: along a wall the hero is faster and takes quicker steps
WALL_KEYS = {f * 0.8: wall(p, 0.1 if f % 10 >= 6 else 0) for f, p in RUN_KEYS.items()}

CLIPS = {
    "Idle": (44, True, True, GROUND_META, {
        0: IDLE,
        14: mix(IDLE, hip=(-8, 0, -4), chest=(-10, 0, 5), rl=(36, 0, 16), rk=-58, rf=(22, 0, -11), ll=(24, 0, -10), lk=-50, lf=(26, 0, 9)),
        30: mix(IDLE, hip=(-4, 0, 4), chest=(-4, 0, -4), rl=(20, 0, 10), rk=-32, rf=(12, 0, -9), ll=(18, 0, -16), lk=-42, lf=(24, 0, 9)),
    }),
    "Run": (20, True, True, RUN_META, RUN_KEYS),
    "Jump": (12, False, False, AIR_META, {0: mix(SQUASH, la=(-40, 0, -20)), 2: JUMP_PUSH, 6: JUMP_UP, 12: mix(JUMP_UP, rl=(-16, 0, 8), rk=-52, ll=(76, 0, -8), la=(140, 0, -56))}),
    "Fall": (18, True, False, AIR_META, {0: FALL_A, 9: FALL_B}),
    "Land": (11, False, True, GROUND_META, {
        0: mix(SQUASH, hip=(-14, 0, 0), rl=(52, 0, 16), rk=-58, rf=8, ll=(12, 0, -16), lk=-58, lf=10, la=(40, 0, -90)),
        2: P(hip=(-30, 16, 0), chest=(-30, -18, 0), head=(34, 0, 0), rl=(108, 0, 24), rk=-126, rf=44, ll=(-16, 0, -30), lk=-112, lf=-36, la=(78, 0, 6), le=14, ra=(-34, 0, 56), re=30),
        5: mix(SQUASH, hip=(-16, 6, 0), chest=(-12, -6, 0), rl=(60, 0, 18), rk=-74, rf=18, ll=(14, 0, -18), lk=-60, lf=12, la=(10, 0, -66)),
        8: mix(IDLE, hip=(4, 0, 0), chest=(4, 0, 0), rl=(8, 0, 9), rk=-8, rf=2, ll=(4, 0, -9), lk=-8, lf=6, la=(40, 0, -26)),
        11: IDLE,
    }),
    "Hop": (18, False, False, AIR_META, {
        0: mix(SQUASH, la=(-60, 0, -10)),
        3: P(hip=(-18, 8, 0), chest=(-2, -16, 0), head=(14, 0, 0), rl=(-62, 0, 4), rk=-22, rf=-50, ll=(86, 0, -4), lk=-80, lf=-20, la=(100, 0, -44), le=30, **GUN),
        7: P(hip=(-22, 4, 0), chest=(8, -8, 0), head=(18, 0, 0), rl=(-84, 0, 8), rk=-26, rf=-50, ll=(112, 0, -8), lk=-14, lf=-20, la=(-58, 0, -96), le=6, **GUN),
        12: P(hip=(-18, 0, 0), chest=(2, 0, 0), head=(14, 0, 0), rl=(-52, 0, 12), rk=-74, rf=-40, ll=(92, 0, -10), lk=-30, lf=-10, la=(10, 0, -104), le=20, **GUN),
        18: mix(FALL_B, la=(60, 0, -90)),
    }),
    # the flips. The gun arm lets go of the target for these, like the air jump's flip always did
    "HopFlip": (19, False, False, FREE, {
        0: mix(JUMP_PUSH, hip=(6, 0, 0), chest=(16, 0, 0), la=(168, 0, -20), ra=(150, 0, 18)),
        3: mix(JUMP_UP, hip=(-46, 0, 0), chest=(-10, 0, 0), la=(130, 0, -24), ra=(120, 0, 24), rl=(-30, 0, 10), ll=(90, 0, -8)),
        6: tuck(-135, chest=(-30, 0, 0), pos=(0, 0.2, 0)),
        10: tuck(-240, pos=(0, 0.3, 0)),
        13: tuck(-315, chest=(-6, 0, 0), head=(0, 0, 0), rl=(78, 0, 30), rk=-54, ll=(40, 0, -34), lk=-40, la=(60, 0, -110), ra=(60, 0, 110), le=20, re=20),
        16: mix(FALL_A, hip=(-356, 0, 0), chest=(6, 0, 0), rl=(74, 0, 22), rk=-34, ll=(-46, 0, -20), lk=-40, la=(110, 0, -100), ra=(40, 0, 70)),
        19: mix(FALL_A, hip=(-366, 0, 0)),
    }),
    "HopSpin": (19, False, False, FREE, {
        0: mix(JUMP_PUSH, hip=(-10, -20, 0), la=(60, 0, 40), ra=(80, 0, 40)),
        4: mix(SPREAD, hip=(-30, 90, 16), rl=(48, 0, 26), rk=-20, ll=(-58, 0, -26), lk=-36),
        9: mix(SPREAD, hip=(-46, 200, 22), rl=(66, 0, 30), rk=-16, ll=(-66, 0, -30), lk=-30, ra=(20, 0, 128), la=(20, 0, -128)),
        14: mix(SPREAD, hip=(-24, 310, 8), rl=(30, 0, 40), rk=-60, ll=(-30, 0, -36), lk=-70),
        19: mix(FALL_A, hip=(-10, 360, 0)),
    }),
    "HopDive": (20, False, False, FREE, {
        0: mix(JUMP_PUSH, hip=(-26, 0, 0), la=(60, 0, -20), ra=(60, 0, 20)),
        4: mix(SUPER, hip=(-74, 0, 0), rl=(-28, 0, 16), rk=-12, ll=(36, 0, -12), lk=-60, la=(166, 0, -26), ra=(166, 0, 26)),
        8: mix(SUPER, hip=(-104, 0, 0), rl=(-20, 0, 22), rk=-58, ll=(-4, 0, -22), lk=-30, la=(150, 0, -34), ra=(150, 0, 34)),
        12: tuck(-205),
        15: tuck(-300, rl=(100, 0, 12), ll=(70, 0, -16), lk=-80),
        18: mix(FALL_A, hip=(-354, 0, 0), rl=(66, 0, 22), ll=(-30, 0, -20), la=(100, 0, -96), ra=(40, 0, 60)),
        20: mix(FALL_A, hip=(-362, 0, 0)),
    }),
    # the air jump: a fast, very tight front flip that snaps open into a split
    "Flip": (17, False, False, FREE, {
        0: mix(JUMP_UP, hip=(14, 0, 0), chest=(22, 0, 0), head=(16, 0, 0), la=(172, 0, -26), ra=(160, 0, 22), rl=(-44, 0, 6), ll=(-6, 0, -6), lk=-72),
        3: tuck(-70, chest=(-30, 0, 0)), 6: tuck(-165, pos=(0, 0.15, 0)), 9: tuck(-255, pos=(0, 0.15, 0)),
        12: tuck(-325, chest=(4, 0, 0), head=(10, 0, 0), rl=(84, 0, 24), rk=-30, ll=(-40, 0, -24), lk=-34, la=(40, 0, -112), ra=(40, 0, 112), le=14, re=14),
        15: mix(FALL_A, hip=(-356, 0, 0), chest=(10, 0, 0), rl=(56, 0, 26), rk=-30, ll=(-42, 0, -24), lk=-40, la=(80, 0, -110), ra=(50, 0, 60)),
        17: mix(FALL_A, hip=(-362, 0, 0)),
    }),
    "Twist": (22, False, False, FREE, {
        0: mix(SUPER, hip=(-40, 0, 0), la=(90, 0, 10), ra=(90, 0, -10)),
        4: mix(SUPER, hip=(-78, 90, 0)), 8: mix(SUPER, hip=(-84, 200, 0)), 12: mix(SUPER, hip=(-84, 310, 0)), 16: mix(SPREAD, hip=(-70, 360, 0)),
        22: mix(FALL_A, hip=(-6, 360, 0)),
    }),
    "Star": (20, False, False, FREE, {
        0: mix(SQUASH, la=(20, 0, 20), ra=(20, 0, -20)),
        4: P(hip=(12, 0, 0), chest=(16, 0, 0), head=(16, 0, 0), ra=(20, 0, 142), re=4, la=(20, 0, -142), le=4, rl=(4, 0, 52), rk=-4, rf=-36, ll=(4, 0, -52), lk=-4, lf=-36),
        11: P(hip=(4, 0, 0), chest=(8, 0, 0), head=(10, 0, 0), ra=(20, 0, 118), re=16, la=(20, 0, -118), le=16, rl=(14, 0, 40), rk=-26, rf=-30, ll=(14, 0, -40), lk=-26, lf=-30),
        20: FALL_B,
    }),
    "Updraft": (32, True, False, dict(aim=0, level=0, right=0.75, left=0), {
        0: mix(SPREAD, hip=(-64, 6, 8)), 8: mix(SPREAD, hip=(-58, 0, 0), ra=(10, 0, 94), la=(10, 0, -94), rk=-54, lk=-26),
        16: mix(SPREAD, hip=(-64, -6, -8)), 24: mix(SPREAD, hip=(-58, 0, 0), ra=(30, 0, 112), la=(30, 0, -112), rk=-26, lk=-54),
    }),
    "Superman": (16, True, False, dict(aim=0, level=0, right=0.6, left=0), {
        0: mix(SUPER, hip=(-76, 5, 0)), 8: mix(SUPER, hip=(-72, -5, 0), rl=(6, 0, 4), rk=-22, ll=(-10, 0, -4), lk=-8),
    }),
    "Vault": (13, False, False, dict(aim=0.3, level=0, right=0.8, left=0), {
        0: P(hip=(-26, 0, 0), chest=(-16, 0, 0), head=(20, 0, 0), la=(92, 0, -10), le=8, rl=(62, 0, 14), rk=-72, rf=-20, ll=(-50, 0, 0), lk=-24, lf=-40, **GUN),
        4: P(hip=(-30, 20, 66), chest=(-12, 0, -26), head=(20, 0, -26), la=(14, 0, -30), le=0, rl=(84, 0, 54), rk=-12, rf=-30, ll=(34, 0, 50), lk=-86, lf=-30, pos=(0.4, 0.55, 0), **GUN),
        7: P(hip=(-8, 10, 50), chest=(-6, 0, -18), head=(10, 0, -12), la=(-30, 0, -40), le=4, rl=(100, 0, 40), rk=-10, rf=-10, ll=(70, 0, 30), lk=-40, lf=-20, pos=(0.3, 0.45, 0), **GUN),
        10: P(hip=(-16, 0, 6), chest=(-8, 0, -4), head=(16, 0, 0), la=(-60, 0, -58), le=12, rl=(70, 0, 8), rk=-16, rf=10, ll=(-24, 0, -4), lk=-96, lf=-30, **GUN),
        13: RUN_DOWN,
    }),
    "Mantle": (14, False, False, FREE, {
        0: mix(HANG, hip=(14, 0, 0), chest=(14, 0, 0), rl=(-30, 0, 8), rk=-44, rf=-40, ll=(8, 0, -8), lk=-70, lf=-40),
        3: mix(HANG, hip=(-4, -10, 12), chest=(-12, 0, -10), la=(130, 0, -30), le=78, ra=(130, 0, 30), re=78, rl=(96, 0, 46), rk=-104, rf=-10, ll=(-14, 0, -8), lk=-22, lf=-40),
        7: P(hip=(-46, 14, 30), chest=(-20, -10, -12), head=(42, 0, -14), la=(20, 0, -22), le=0, ra=(34, 0, 26), re=8, rl=(108, 0, 62), rk=-66, rf=24, ll=(-40, 0, -14), lk=-58, lf=-46, pos=(0, 0.3, 0)),
        11: P(hip=(-30, 0, 4), chest=(-20, 0, 0), head=(32, 0, 0), la=(-60, 0, -52), le=20, ra=(-30, 0, 40), re=40, rl=(96, 0, 10), rk=-92, rf=16, ll=(-18, 0, -6), lk=-96, lf=-30, pos=(0, -0.1, 0)),
        14: RUN_DOWN,
    }),
    "WallLeft": (16, True, False, dict(aim=0.7, level=0.1, right=1, left=0), WALL_KEYS),
    "WallRight": (16, True, False, dict(aim=0.7, level=0.1, right=1, left=0), {f: mirror(p) for f, p in WALL_KEYS.items()}),
    "WallKick": (17, False, False, dict(aim=0, level=0, right=0.3, left=0), {
        0: P(hip=(-20, 0, 0), chest=(-20, 0, 0), rl=(20, 0, 8), rk=-100, rf=30, ll=(30, 0, -8), lk=-104, lf=30, la=(60, 0, -20), le=60, **GUN),
        3: P(hip=(-52, 0, 0), chest=(10, 0, 0), head=(36, 0, 0), rl=(-30, 0, 6), rk=-4, rf=-50, ll=(74, 0, -6), lk=-92, lf=-20, la=(150, 0, -30), le=6, **GUN),
        8: P(hip=(-20, 120, 0), chest=(-20, 0, 0), rl=(84, 0, 10), rk=-100, rf=-20, ll=(84, 0, -10), lk=-100, lf=-20, la=(60, 0, 10), le=80, **GUN),
        12: P(hip=(-6, 270, 0), chest=(-6, 0, 0), rl=(60, 0, 24), rk=-60, rf=-20, ll=(40, 0, -24), lk=-60, lf=-20, la=(40, 0, -70), le=40, **GUN),
        17: mix(FALL_A, hip=(0, 360, 0)),
    }),
    "Climb": (16, True, False, FREE, {0: CLIMB_A, 4: CLIMB_B, 8: mirror(CLIMB_A), 12: mix(CLIMB_B, hip=(5, 0, 0))}),
    "Zip": (30, True, False, ONE_HAND, {0: ZIP_A, 15: ZIP_B}),
    "Rail": (26, True, True, ONE_HAND, {0: RAIL_A, 13: RAIL_B}),
    "Bar": (17, False, False, FREE, {
        0: bar(-62, -4, -30), 4: bar(-40, -30, -52, chest=(12, 0, 0)), 8: bar(0, 10, -30, chest=(8, 0, 0)), 12: bar(42, 62, -8, chest=(-14, 0, 0)), 17: bar(72, 34, -4, chest=(6, 0, 0)),
    }),
    "Roll": (16, False, False, FREE, {
        0: mix(SQUASH, hip=(-48, 0, 0), chest=(-14, 0, 0), head=(20, 0, 0), la=(130, 0, -14), ra=(130, 0, 14), le=8, re=8, rl=(60, 0, 10), rk=-48, ll=(-28, 0, -10), lk=-70, pos=(0, -0.6, 0)),
        3: tuck(-118, la=(100, 0, -20), ra=(120, 0, 10), rl=(96, 0, 14), rk=-96, pos=(0, -1.15, 0)),
        6: tuck(-205, pos=(0, -1.1, 0)),
        9: tuck(-285, rl=(104, 0, 10), ll=(84, 0, -18), lk=-104, pos=(0, -1.1, 0)),
        12: tuck(-345, chest=(-20, 0, 0), head=(16, 0, 0), rl=(98, 0, 18), rk=-108, rf=22, ll=(-12, 0, -18), lk=-108, lf=-20, la=(20, 0, -86), ra=(-10, 0, 60), le=20, re=30, pos=(0, -0.8, 0)),
        16: mix(RUN_DOWN, hip=(-379, 7, -4), pos=(0, -0.08, 0)),
    }),
    "Slide": (16, True, False, ONE_HAND, {0: SLIDE, 8: mix(SLIDE, hip=(38, 0, 4), chest=(-18, 0, -4), rl=(52, 0, 10), la=(-54, 0, -46), le=26)}),
    "Skid": (10, False, True, dict(aim=0.8, level=0.2, right=1, left=0), {
        0: mix(RUN_CONTACT, la=(20, 0, -60)), 3: SKID, 6: mix(SKID, hip=(20, 10, -4)), 10: RUN_DOWN,
    }),
    "Dash": (9, False, False, dict(aim=0.5, level=0, right=1, left=0), {0: mix(RUN_DOWN, la=(20, 0, -20)), 2: DASH, 6: mix(DASH, hip=(-40, 0, 0), rl=(80, 0, 4), ll=(-40, 0, -4)), 9: RUN_FLY}),
    "Slam": (12, False, False, dict(aim=0.3, level=0, right=1, left=0), {0: tuck(-20, la=(170, 0, -30)), 4: SLAM, 12: mix(SLAM, hip=(-18, 0, 0), rl=(110, 0, 12))}),
    # the left arm throws, the right one keeps shooting
    "HookThrow": (10, False, False, THROW_META, {
        0: mix(RUN_DOWN, hip=(-4, 18, 0), chest=(4, 26, 0), la=(-50, 0, -70), le=70),
        2: mix(FALL_B, hip=(-10, -10, 0), chest=(-14, -28, 0), la=(96, 0, 10), le=2),
        7: mix(FALL_B, hip=(-8, -8, 0), chest=(-10, -24, 0), la=(92, 0, 8), le=4), 10: mix(FALL_B, la=(80, 0, -10), le=20),
    }),
    "Hook": (14, True, False, THROW_META, {
        0: mix(SUPER, hip=(-52, -14, 6), chest=(6, -8, 0), ra=(50, 0, -14), re=35, rl=(-8, 0, 12), rk=-52, ll=(34, 0, -8), lk=-92),
        7: mix(SUPER, hip=(-46, -8, -6), chest=(8, -4, 0), ra=(50, 0, -14), re=35, rl=(4, 0, 14), rk=-66, ll=(22, 0, -10), lk=-76),
    }),
    "GadgetThrow": (14, False, False, THROW_META, {
        0: mix(RUN_DOWN, hip=(4, 20, 0), chest=(12, 28, 0), la=(150, 0, -40), le=86), 3: mix(RUN_DOWN, hip=(8, 26, 0), chest=(16, 34, 0), la=(188, 0, -34), le=96),
        6: mix(RUN_DOWN, hip=(-16, -14, 0), chest=(-22, -34, 0), la=(84, 0, 12), le=6), 10: mix(RUN_DOWN, hip=(-12, -8, 0), chest=(-16, -20, 0), la=(30, 0, 14), le=16), 14: RUN_DOWN,
    }),
}
# clips that must hit a moment of the game: where in the clip it happens is written next to the move in shared/Moves.luau

B = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # Roblox -> Blender axes
BT = B.transposed()


def r2b(v):
    return Vector((v[0], -v[2], v[1]))


def rot(r):
    x, y, z = (math.radians(a) for a in r)
    return Matrix.Rotation(x, 3, "X") @ Matrix.Rotation(y, 3, "Y") @ Matrix.Rotation(z, 3, "Z")


def build_rig():
    arm = bpy.data.armatures.new("R15")
    ob = bpy.data.objects.new("R15", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for name, (_, pivot) in JOINTS.items():
        b = arm.edit_bones.new(name)
        b.head = r2b(pivot)
        b.tail = b.head + Vector((0, 0.35, 0))  # along +Y with no roll: bone axes = world axes
    for name, (parent, _) in JOINTS.items():
        if parent:
            arm.edit_bones[name].parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for b in ob.pose.bones:
        b.rotation_mode = "XYZ" if b.name == "LowerTorso" else "QUATERNION"
    return ob


def hip_euler(r):
    # whole turns must survive, so the hips are keyed as angles. Rx Ry Rz in Roblox = X, Z, -Y in Blender axes,
    # in Blender's "XYZ" notation the last letter is applied last, so the order asked for is "YZX"
    return (math.radians(r[0]), -math.radians(r[2]), math.radians(r[1]))


def author(ob):
    ob.pose.bones["LowerTorso"].rotation_mode = "YZX"
    ob.animation_data_create()
    actions = {}
    for name, (frames, loop, _, _, keys) in CLIPS.items():
        action = bpy.data.actions.new("PK_" + name)
        action.use_fake_user = True
        ob.animation_data.action = action
        times = sorted(keys)
        for short, joint in SHORT.items():
            bone = ob.pose.bones[joint]
            lag = LAG.get(short, 0)
            last = None
            plan = [(t, keys[t]) for t in times]
            if loop:
                plan = [(t - frames, keys[t]) for t in times] + plan + [(t + frames, keys[t]) for t in times]
            for t, pose in plan:
                r = pose.get(short, (0, 0, 0))
                # the ends of a one-shot stay put, everything between arrives late
                at = t + lag if loop or 0 < t < frames else t
                if short == "hip":
                    bone.rotation_euler = hip_euler(r)
                    bone.location = r2b(pose.get("pos", (0, 0, 0)))
                    bone.keyframe_insert("rotation_euler", frame=at)
                    bone.keyframe_insert("location", frame=at)
                    continue
                q = (B @ rot(r) @ BT).to_quaternion()
                if last and last.dot(q) < 0:
                    q = -q
                last = q.copy()
                bone.rotation_quaternion = q
                bone.keyframe_insert("rotation_quaternion", frame=at)
        actions[name] = action
    return actions


REST = {n: Matrix.Translation(p) for n, (_, p) in JOINTS.items()}


def forward(quats, pos):
    """world matrices of all joints in Roblox axes"""
    out = {}
    for name, (parent, pivot) in JOINTS.items():
        local = quats[name].to_matrix().to_4x4()
        if parent:
            out[name] = out[parent] @ Matrix.Translation(Vector(pivot) - Vector(JOINTS[parent][1])) @ local
        else:
            out[name] = Matrix.Translation(Vector(pivot) + Vector(pos)) @ local
    return out


def lowest_foot(world):
    low = 99
    for side in ("Right", "Left"):
        m = world[side + "Foot"]
        for x in (-0.45, 0.45):
            for z in (-0.5, 0.5):
                low = min(low, (m @ Vector((x, -0.3, z))).y)
    return low


def bake(ob, actions):
    scene = bpy.context.scene
    baked = {}
    for name, (frames, loop, plant, _, _) in CLIPS.items():
        ob.animation_data.action = actions[name]
        rows = []
        times = list(range(0, frames, STEP)) + [frames]
        for f in times:
            scene.frame_set(f)
            quats = {}
            for bone in ob.pose.bones:
                q = bone.rotation_euler.to_quaternion() if bone.name == "LowerTorso" else bone.rotation_quaternion.normalized()
                quats[bone.name] = (BT @ q.to_matrix() @ B).to_quaternion()
            l = ob.pose.bones["LowerTorso"].location
            pos = [l.x, l.z, -l.y]
            if plant:
                pos[1] += GROUND - lowest_foot(forward(quats, (pos[0], 0, pos[2])))
            rows.append((f / FPS, pos, quats))
        baked[name] = rows
    return baked


def num(v, digits=1000):
    return str(int(round(v * digits)))


def export(baked):
    lines = [
        "--!strict",
        "-- GENERATED by assets/blender/parkour_anim.py from keyframed Blender actions. Change the poses there and run it again.",
        "-- keys: one row per key = time, x, y, z of the hips, then a quaternion x, y, z, w per joint in the order of `joints`. All in thousandths.",
        "-- aim = how far the chest turns to the target, level = how upright it stays, right and left = how much that arm holds the gun on the target.",
        "",
        "export type Clip = { loop: boolean, length: number, aim: number, level: number, right: number, left: number, keys: { number } }",
        "",
        "local AnimData = {}",
        "",
        "AnimData.joints = { %s }" % ", ".join('"%s"' % j for j in ORDER),
        "",
        "-- stylua: ignore",
        "AnimData.clips = {",
    ]
    for name, rows in baked.items():
        frames, loop, _, meta, _ = CLIPS[name]
        lines.append("\t%s = {" % name)
        lines.append("\t\tloop = %s, length = %.4f, aim = %s, level = %s, right = %s, left = %s," % (str(loop).lower(), frames / FPS, meta["aim"], meta["level"], meta["right"], meta["left"]))
        lines.append("\t\tkeys = {")
        for t, pos, quats in rows:
            v = [num(t)] + [num(p) for p in pos]
            for j in ORDER:
                q = quats[j]
                v += [num(q.x), num(q.y), num(q.z), num(q.w)]
            lines.append("\t\t\t" + ",".join(v) + ",")
        lines.append("\t\t},")
        lines.append("\t},")
    lines += ["} :: { [string]: Clip }", "", "return AnimData", ""]
    path = os.path.join(ROOT, "src", "shared", "AnimData.luau")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    print("KIT wrote", path, os.path.getsize(path) // 1024, "KB", len(baked), "clips")


# ---- contact sheets --------------------------------------------------------------------------------------------------
PARTS = {  # center, size, colour: roughly a hero in the game's chunky suit
    "LowerTorso": ((0, -0.8, 0), (1.9, 0.5, 1.05), (0.16, 0.2, 0.42)),
    "UpperTorso": ((0, 0.2, 0), (2.1, 1.6, 1.2), (0.12, 0.55, 0.85)),
    "Head": ((0, 1.7, 0), (1.35, 1.3, 1.35), (1.0, 0.72, 0.5)),
    "RightUpperArm": ((1.5, 0.35, 0), (0.85, 1.2, 0.85), (0.95, 0.35, 0.2)),
    "RightLowerArm": ((1.5, -0.45, 0), (0.8, 0.8, 0.8), (0.95, 0.45, 0.25)),
    "RightHand": ((1.5, -0.95, 0), (0.85, 0.35, 0.85), (1, 0.8, 0.6)),
    "LeftUpperArm": ((-1.5, 0.35, 0), (0.85, 1.2, 0.85), (0.98, 0.78, 0.15)),
    "LeftLowerArm": ((-1.5, -0.45, 0), (0.8, 0.8, 0.8), (1.0, 0.85, 0.3)),
    "LeftHand": ((-1.5, -0.95, 0), (0.85, 0.35, 0.85), (1, 0.8, 0.6)),
    "RightUpperLeg": ((0.5, -1.4, 0), (0.92, 0.95, 0.95), (0.75, 0.2, 0.15)),
    "RightLowerLeg": ((0.5, -2.25, 0), (0.86, 0.9, 0.9), (0.85, 0.28, 0.18)),
    "RightFoot": ((0.5, -2.85, -0.1), (0.95, 0.3, 1.2), (0.2, 0.2, 0.25)),
    "LeftUpperLeg": ((-0.5, -1.4, 0), (0.92, 0.95, 0.95), (0.8, 0.6, 0.1)),
    "LeftLowerLeg": ((-0.5, -2.25, 0), (0.86, 0.9, 0.9), (0.9, 0.7, 0.15)),
    "LeftFoot": ((-0.5, -2.85, -0.1), (0.95, 0.3, 1.2), (0.2, 0.2, 0.25)),
}


def box(name, center, size, color):
    bpy.ops.mesh.primitive_cube_add(size=1)
    ob = bpy.context.object
    ob.name = name
    ob.data.transform(Matrix.Translation(r2b(center)) @ Matrix.Diagonal((size[0], size[2], size[1], 1)))
    bevel = ob.modifiers.new("b", "BEVEL")
    bevel.width, bevel.segments = 0.12, 2
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    ob.data.materials.append(m)
    return ob


def arm_aim(side):
    return Matrix.Rotation(math.radians(side * 27), 3, "Y") @ Matrix.Rotation(math.radians(52), 3, "X")


def held(quats, meta):
    """the same thing client/Outfit does with the gun on top of a clip, target straight ahead"""
    q = {k: v.copy() for k, v in quats.items()}
    lean = (q["LowerTorso"] @ q["UpperTorso"]).slerp(Quaternion(), meta["level"])
    q["UpperTorso"] = q["LowerTorso"].inverted() @ lean
    q["Head"] = q["Head"].slerp(Quaternion(), 0.7 * meta["aim"])
    for side, name in ((1, "Right"), (-1, "Left")):
        w = meta[name.lower()]
        q[name + "UpperArm"] = q[name + "UpperArm"].slerp(lean.inverted() @ arm_aim(side).to_quaternion(), w)
        q[name + "LowerArm"] = q[name + "LowerArm"].slerp(Quaternion(), w)
    return q


def sheets(ob, baked, names):
    scene = bpy.context.scene
    ob.animation_data.action = None
    scene.render.engine = "BLENDER_WORKBENCH"
    shade = scene.display.shading
    shade.light, shade.color_type, shade.show_shadows, shade.show_cavity = "STUDIO", "MATERIAL", True, True
    scene.world = bpy.data.worlds.new("w")
    ob.hide_render = True
    cols, cell = 8, 210
    views = [("game", 57, -60), ("side", 12, -90)]
    os.makedirs(SHEETS, exist_ok=True)
    parts = {}
    for name, (c, s, col) in PARTS.items():
        parts[name] = box("P_" + name, c, s, col)
    for x in (-0.28, 0.28):
        parts["eye%s" % x] = box("eye", (x, 1.8, -0.68), (0.2, 0.32, 0.06), (0.05, 0.05, 0.08))
    parts["gun"] = box("gun", (1.35, -1.55, -0.45), (0.55, 1.9, 0.75), (0.1, 0.9, 0.75))
    owner = {"eye-0.28": "Head", "eye0.28": "Head", "gun": "RightUpperArm"}
    floor = box("floor", (0, GROUND - 0.1, 0), (400, 0.2, 400), (0.42, 0.46, 0.62))
    floor.modifiers.clear()
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = "ORTHO"
    gap = 8.0
    made = {}
    for i, (key, ob_part) in enumerate(parts.items()):
        ob_part.name = "src_" + key
    for view, pitch, turn in views:
        for page in range(0, len(names), 6):
            rows = names[page:page + 6]
            for old in list(made):
                bpy.data.objects.remove(made.pop(old))
            pr = math.radians(pitch)
            right = Vector((1, 0, 0))
            up = Vector((0, math.sin(pr), math.cos(pr)))  # screen up, in Blender axes
            down_floor = gap / math.sin(pr) if pitch > 30 else 0
            for r, name in enumerate(rows):
                data, meta = baked[name], CLIPS[name][3]
                for c in range(cols):
                    # evenly spread, a loop without its repeated last key
                    last = len(data) - (2 if CLIPS[name][1] else 1)
                    t, pos, quats = data[round(c * last / (cols - 1))]
                    world = forward(held(quats, meta), pos)
                    spot = Vector(((c - (cols - 1) / 2) * gap, 0, 0)) + (Vector((0, -r * down_floor, 0)) if down_floor else Vector((0, 0, -r * gap)))
                    place = Matrix.Translation(spot) @ Matrix.Rotation(math.radians(turn), 4, "Z")
                    for key, src in parts.items():
                        joint = owner.get(key, key)
                        inst = bpy.data.objects.new("i", src.data)
                        inst.modifiers.new("b", "BEVEL").width = 0.12
                        inst.modifiers["b"].segments = 2
                        m = world[joint] @ REST[joint].inverted()
                        inst.matrix_world = place @ B.to_4x4() @ m @ BT.to_4x4()
                        scene.collection.objects.link(inst)
                        made[(r, c, key)] = inst
            for p in parts.values():
                p.hide_render = True
            floor.hide_render = pitch < 30
            scene.render.resolution_x = cols * cell
            scene.render.resolution_y = len(rows) * cell
            cam.data.ortho_scale = max(cols, len(rows)) * gap
            mid = Vector((0, -(len(rows) - 1) / 2 * down_floor, 0)) if down_floor else Vector((0, 0, -(len(rows) - 1) / 2 * gap))
            back = Vector((0, -math.cos(pr), math.sin(pr)))
            cam.location = mid + back * 150
            cam.data.clip_end = 1000
            cam.rotation_euler = (math.pi / 2 - pr, 0, 0)
            scene.render.filepath = os.path.join(SHEETS, "%s_%d.png" % (view, page // 6 + 1))
            bpy.ops.render.render(write_still=True)
            print("KIT sheet", scene.render.filepath, rows)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.context.scene.render.fps = FPS
    ob = build_rig()
    actions = author(ob)
    baked = bake(ob, actions)
    export(baked)
    folder = os.path.join(ROOT, "assets", "anim")
    os.makedirs(folder, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(folder, "parkour.blend"))
    if "--sheet" in args:
        which = args[args.index("--sheet") + 1]
        sheets(ob, baked, list(CLIPS) if which == "all" else which.split(","))


main()
