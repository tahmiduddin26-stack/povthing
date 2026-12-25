"""Looks for places a hero gets into but not out of: closed pockets on the floor and between boxes, and slots too narrow to turn in.
py -3 tools/check_stuck.py [seeds] [first planet] [last planet] [sector]   -> one line per place, the same arguments as check_layouts.py
TRAP = closed in and roofed over, JUMP = open above but no way out on foot, SLOT = a body gets in sideways and jams.
Works on a grid with the invisible boxes of the layout. Platforms that move are left out, Builder keeps 3 studs round them and Movement handles being hit by one."""
import math
import numpy as np
from check_layouts import AREA, run

CELL = 0.5
HALF = EDGE = 99 if AREA == 5 else 123  # the invisible wall round the arena, ArenaView.buildGround
N = int(HALF * 2 / CELL) + 1
AXIS = np.linspace(-HALF, HALF, N)
STEP_UP, TALL = 1.8, 5.2  # what the legs walk over, the head
WIDE, SLIM = 1.15, 0.6  # radius a hero needs to turn round, and to slip in sideways
MOVING = ("Orbit", "Wheel", "Metronome", "Mover", "Lift")
JUMPS = {"walk": 0, "jump": 9.5, "double": 19}


def boxes(a):
    """(x, z, half along, half across, cos, sin, bottom, top)"""
    out = []
    for p in a["P"]:
        if p["kind"] not in MOVING:
            out.append((p["x"], p["z"], p["half"], p["halfZ"], 1, 0, p["bottom"], 5 if p["kind"] == "Cannon" else p["top"]))
    for x, z, bottom, top, hx, hz in a["S"]:
        out.append((x, z, hx, hz, 1, 0, bottom, top))
    for f in a["F"]:
        (ax, ay, az), (bx, by, bz) = f["a"], f["b"]
        long = math.hypot(bx - ax, bz - az)
        if f["kind"] in ("Wall", "Net"):
            out.append(((ax + bx) / 2, (az + bz) / 2, long / 2, 1, (bx - ax) / long, (bz - az) / long, ay, ay + f["height"]))
        elif f["kind"] == "Ramp":  # as stairs
            n = max(math.ceil(by - ay), 1)
            for i in range(n):
                k = (i + 0.5) / n
                out.append((ax + (bx - ax) * k, az + (bz - az) * k, long / n / 2, f["half"], (bx - ax) / long, (bz - az) / long, ay, ay + (by - ay) * (i + 1) / n))
    return out


def near(box, room):
    """the part of the grid round a box, and which of its cells are closer than `room`"""
    x, z, hx, hz, c, s, _, _ = box
    ex, ez = hx * abs(c) + hz * abs(s) + room, hx * abs(s) + hz * abs(c) + room
    i0, i1 = np.searchsorted(AXIS, [x - ex, x + ex])
    k0, k1 = np.searchsorted(AXIS, [z - ez, z + ez])
    dx, dz = AXIS[i0:i1, None] - x, AXIS[None, k0:k1] - z
    u, v = np.maximum(np.abs(dx * c + dz * s) - hx, 0), np.maximum(np.abs(dz * c - dx * s) - hz, 0)
    return (slice(i0, i1), slice(k0, k1)), u * u + v * v < room * room - 1e-6


def label(mask, corners=False):
    """numbers the connected parts of a mask from 1 on, row by row in runs"""
    owner, runs = [], []
    before = []
    touch = 1 if corners else 0

    def top(i):
        while owner[i] != i:
            owner[i] = owner[owner[i]]
            i = owner[i]
        return i

    for row in range(mask.shape[0]):
        flips = np.flatnonzero(np.diff(np.concatenate(([0], mask[row].view(np.int8), [0]))))
        now, first = [], 0
        for start, end in flips.reshape(-1, 2):
            mine = len(owner)
            owner.append(mine)
            while first < len(before) and before[first][1] + touch <= start:
                first += 1
            i = first
            while i < len(before) and before[i][0] < end + touch:
                owner[top(before[i][2])] = top(mine)
                i += 1
            now.append((start, end, mine))
            runs.append((row, start, end, mine))
        before = now
    out, names = np.zeros(mask.shape, np.int32), {}
    for row, start, end, mine in runs:
        out[row, start:end] = names.setdefault(top(mine), len(names) + 1)
    return out, len(names)


def grown(mask):
    """the mask and the cells up to 1.1 studs from it"""
    out = mask.copy()
    for i in range(-2, 3):
        for k in range(-2, 3):
            if i * i + k * k <= 5:
                out[2:-2, 2:-2] |= mask[2 + i : N - 2 + i, 2 + k : N - 2 + k]
    return out


def survey(solid, levels, radius):
    """for every level the height of the first thing over a body standing there"""
    masks = [(b, *near(b, radius)) for b in solid]
    edge = np.abs(AXIS) > EDGE - radius
    roofs = []
    for y in levels:
        roof = np.full((N, N), 99.0)
        roof[edge, :] = roof[:, edge] = 0
        for b, where, mask in masks:
            if b[7] > y + STEP_UP:
                part = roof[where]
                part[mask] = np.minimum(part[mask], max(b[6], y + STEP_UP))
        roofs.append(roof)
    return roofs


def pairs(a, b, mask):
    code = np.unique(a[mask].astype(np.int64) * 100000 + b[mask])
    return [(int(c // 100000), int(c % 100000)) for c in code if c % 100000]


def look(a):
    solid = boxes(a)
    levels = sorted({0.0} | {round(b[7] * 2) / 2 for b in solid if b[7] > STEP_UP})
    ground = []
    for y in levels:
        on = np.zeros((N, N), bool)
        for b in solid:
            if abs(b[7] - y) <= 0.26:
                where, mask = near(b, 0.4)
                on[where] |= mask
        on = on if y else ~on
        for b in solid:
            if y + 0.26 < b[7] <= y + STEP_UP:  # the feet stand on this one instead
                where, mask = near(b, 0.4)
                on[where] &= ~mask
        ground.append(on)
    roofs = survey(solid, levels, WIDE)
    labels, count = [], 0
    for y, roof in zip(levels, roofs):
        l, n = label(roof >= y + TALL)
        l[l > 0] += count
        labels.append(l)
        count += n
    ways = {name: set() for name in JUMPS}
    for i, y in enumerate(levels):
        falling = (labels[i] > 0) & ~ground[i]
        for k in range(i - 1, -1, -1):
            ways["walk"] |= set(pairs(labels[i], labels[k], falling & ground[k]))
            falling &= ~ground[k]
        for k in range(i + 1, len(levels)):
            up = levels[k] - y
            if up > JUMPS["double"]:
                break
            high = (labels[i] > 0) & (roofs[i] >= levels[k] + TALL) & (labels[k] > 0)
            for name, reach in JUMPS.items():
                if up <= max(reach, STEP_UP):
                    ways[name] |= set(pairs(labels[i], labels[k], high))
    main = labels[0][int((HALF + 0) / CELL), int((HALF + 26) / CELL)]

    def leads_out(names):
        back = {}
        for name in names:
            for p, q in ways[name]:
                back.setdefault(q, set()).add(p)
        seen, todo = {main}, [main]
        while todo:
            for p in back.get(todo.pop(), ()):
                if p not in seen:
                    seen.add(p)
                    todo.append(p)
        return seen

    out = {name: leads_out(["walk", name]) for name in JUMPS}
    lx, lz = a["L"][:2] if a["L"] else (0, 0)
    found = []

    def note(kind, y, cells, extra=""):
        x, z = AXIS[cells[0]].mean(), AXIS[cells[1]].mean()
        size = f"{np.ptp(AXIS[cells[0]]) + CELL:.0f}x{np.ptp(AXIS[cells[1]]) + CELL:.0f}"
        part = " of the centrepiece" if a["L"] and max(abs(x - lx), abs(z - lz)) < 23 else ""
        found.append((kind, y, len(cells[0]) * CELL * CELL, f"{kind} {extra}at {x:.1f}, {z:.1f} (from the middle of the centrepiece {x - lx:.1f}, {z - lz:.1f}), feet {y}, {size} studs{part}"))

    for i, y in enumerate(levels):
        stand = (labels[i] > 0) & ground[i]
        for n in np.unique(labels[i][stand]):
            if n not in out["walk"]:
                cells = np.nonzero((labels[i] == n) & stand)
                if len(cells[0]) >= 3:
                    note("TRAP" if n not in out["double"] else "JUMP", y, cells, "" if n in out["jump"] else "(double jump) " if n in out["double"] else "")
    # slots: only from the floor and from low tops, higher ones are fallen through
    slim = survey(solid, levels, SLIM)
    for i, y in enumerate(levels):
        tight = (slim[i] >= y + TALL) & ~grown(labels[i] > 0) & ground[i]
        l, n = label(tight, True)
        for m in range(1, n + 1):
            cells = np.nonzero(l == m)
            if len(cells[0]) >= 4:
                note("SLOT", y, cells)
    return found


def main():
    seen = {}
    arenas = run()
    for a in arenas:
        for kind, y, size, text in look(a):
            seen.setdefault((a["planet"], a["id"], text), []).append(a["seed"])
    for (planet, name, text), seeds in seen.items():
        print(f"{planet:2} {name:9} {text}  seeds {','.join(map(str, seeds))}")
    print(f"{len(arenas)} arenas, {len(seen)} places")


if __name__ == "__main__":
    main()
