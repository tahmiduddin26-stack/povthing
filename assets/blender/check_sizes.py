"""Checks finished models against the sizes and names in PROPS.md.

    py -3 check_sizes.py gardens_env [more sets]     exit code 1 if anything is wrong
"""

import json
import os
import sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

# name: (x, y, z size in Blender axes, tolerance on x/y, tolerance on z, max tris, pieces)
ENV = {
    "Tile": (32, 32, 2, 0.05, 0.31, 345, ["Body"]),
    "Wall": (16, 5, 9, 0.8, 2, 575, ["Body"]),
    "Cap": (12, 12, 3, 1, 0.1, 575, ["Body"]),
    "Column": (9, 9, 8, 1, 0.05, 290, ["Body"]),
    "Tower": (14, 14, 6, 1.5, 3, 920, ["Body"]),
    "Bouncer": (8, 8, 3, 1, 1, 575, ["Body", "Extra"]),
    "Mover": (12, 8, 2, 1, 0.6, 460, ["Body"]),
    "Crumble": (8, 8, 2, 1, 0.1, 405, ["Body"]),
    "Cannon": (7, 9, 7, 2.5, 2.5, 920, ["Body", "Head"]),
}
NAMES = {
    "heroes": "HeroRookie HeroSlammer HeroVolt HeroFrostine HeroKaboom HeroShade HeroDisco HeroNova HeroChomp HeroFang",
    "arsenal": "GunPopper GunScatter GunBuzz GunRanger GunBoomtube GunZapcoil GunFrostray GunStarcannon ArmOrbitSaw ArmTurret ArmStrikeRocket ArmSpikeTrap ArmBoomerang ArmGooGrenade ArmDrone ArmTotem ArmFrostOrb ArmBlackHole",
    "loot": "LootGemSmall LootGemMedium LootGemLarge LootGemBoss LootCoin LootCoinPile LootHeart LootMagnet LootBomb LootStar LootPotion LootKey LootSkyCrate LootChestWood LootChestGold LootChestCosmic LootGift LootTrophy",
    "npcs": "NpcSarge NpcMadame NpcFizz NpcPip NpcVex NpcTally",
    "hubbase": "HubTile HubEdge HubDropPad HubDropPod HubGate HubFountain HubLamp HubBench HubPlanter HubSign HubTrampoline HubDummy HubBoard HubAntenna HubBlimp",
    "hubshops": "ShopWeapons ShopHeroes ShopPerks ShopStore ShopIndex ShopRewards ShopPass",
}


def load(s):
    d = os.path.join(OUT, s)
    if not os.path.isdir(d):
        return {}
    return {f[:-5]: json.load(open(os.path.join(d, f))) for f in sorted(os.listdir(d)) if f.endswith(".json")}


def box(m):
    ps = m["pieces"].values()
    lo = [min(p["center"][i] - p["size"][i] / 2 for p in ps) for i in range(3)]
    hi = [max(p["center"][i] + p["size"][i] / 2 for p in ps) for i in range(3)]
    return lo, hi  # Roblox axes: x, up, depth


def check(s):
    models, bad = load(s), []
    if s.endswith("_env"):
        w = s[:-4].capitalize()
        for k, (x, y, z, txy, tz, tris, pieces) in ENV.items():
            m = models.get(w + k)
            if not m:
                bad.append(f"{w}{k}: missing")
                continue
            lo, hi = box(m)
            size = [hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1]]
            for name, got, want, tol in (("X", size[0], x, txy), ("Y", size[1], y, txy), ("Z", size[2], z, tz)):
                if abs(got - want) > tol:
                    bad.append(f"{w}{k}: {name} is {got:.2f}, should be {want} (+-{tol})")
            if abs(lo[1]) > 0.06:
                bad.append(f"{w}{k}: bottom is at Z = {lo[1]:.2f}, should be 0")
            if m["tris"] > tris:
                bad.append(f"{w}{k}: {m['tris']} tris, limit {tris}")
            if sorted(m["pieces"]) != sorted(pieces):
                bad.append(f"{w}{k}: pieces {sorted(m['pieces'])}, should be {sorted(pieces)}")
        props = [n for n in models if n.startswith(w + "Prop")]
        if len(props) != 5:
            bad.append(f"{w}: {len(props)} props, should be 5")
        if not any(box(models[n])[1][1] >= 9 for n in props):
            bad.append(f"{w}: no tall prop (10+ studs)")
    else:
        for n in NAMES[s].split():
            if n not in models:
                bad.append(f"{n}: missing")
        for n, m in models.items():
            lo, _ = box(m)
            if s != "heroes" and abs(lo[1]) > 0.1 and n != "HubBlimp":
                bad.append(f"{n}: bottom is at Z = {lo[1]:.2f}, should be 0")
        t = models.get("HubTile")
        if t:
            lo, hi = box(t)
            if abs(hi[0] - lo[0] - 32) > 0.05 or abs(hi[2] - lo[2] - 32) > 0.05:
                bad.append("HubTile: must be exactly 32 x 32")
    print(f"{s}: {len(models)} models, " + ("OK" if not bad else f"{len(bad)} problems"))
    for b in bad:
        print("  ! " + b)
    return not bad


if __name__ == "__main__":
    sys.exit(0 if all([check(s) for s in sys.argv[1:]]) else 1)
