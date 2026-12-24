"""Plays the whole game many times with a model of an average player and reports how long everything takes.
py -3 tools/balance.py            the numbers in the game now (NEW below)
py -3 tools/balance.py old        the numbers before the retune
The model, not a measurement: the chance to win is guessed from the player's strength against the planet's monsters.
Numbers are mirrored from Economy.luau, Weapons.luau, Worlds.luau and Monsters.luau: change them together."""
import math, random, statistics, sys

OLD = dict(planets=25, hp=lambda n: 1.16 ** (n - 1), dmg_factor=0.35, scale=lambda n: 1.22 ** (n - 1), fuel=lambda n: 0,
           prices=None, need=lambda l: int(80 + 30 * (l - 1) ** 1.25))


def new_power(n):
    # planet 3 is the first wall, then every planet adds the same again, a little less through the night planets
    if n <= 2:
        return 1.0 + 0.08 * (n - 1)
    return 1.6 + 0.65 * (min(n, 30) - 3) + 0.35 * max(n - 30, 0)


def new_fuel(n):
    # minutes of runs before planet n opens
    if n <= 2:
        return 0
    return 27 if n == 3 else round(12 + (n - 3) * 0.8)


NEW = dict(planets=50, hp=new_power, dmg_factor=0.18, scale=lambda n: 1.0 + 0.14 * (n - 1), fuel=new_fuel,
           need=lambda l: int(80 + 26 * (l - 1) ** 1.1),
           prices=dict(guns=[0, 500, 2500, 8000, 20000, 45000, 0], heroes=[0, 800, 4000, 12000, 30000, 60000, 0, 0, 0]))

HARD = (0.1, 0.14, 0.17, 0.21, 0.38)  # how much of a planet's danger waits in each sector. Together 1: in one go the chance stays the same
GATE_TIME = 15  # seconds from the last monster to the first one of the next sector: the way to the gate and the film

GUNS = [  # id, coins, gems, strength next to the Popper in a real fight
    ("Popper", 0, 0, 1.00), ("Scatter", 900, 0, 1.15), ("Buzz", 2600, 0, 1.28), ("Ranger", 6000, 0, 1.45),
    ("Frostray", 12000, 0, 1.6), ("Boomtube", 24000, 0, 1.8), ("Zapcoil", 0, 450, 1.9),
]
HEROES = [  # coins, gems, strength
    (0, 0, 1.00), (1500, 0, 1.08), (4500, 0, 1.14), (9000, 0, 1.18), (16000, 0, 1.22), (28000, 0, 1.28),
    (0, 400, 1.32), (0, 700, 1.36), (0, 1100, 1.45),
]
PERKS = {  # per level, max, cost, growth, weight on attack, weight on staying alive
    "Damage": (0.04, 25, 60, 1.28, 1, 0), "MaxHp": (0.05, 25, 60, 1.28, 0, 1), "FireRate": (0.025, 20, 90, 1.32, 1, 0),
    "Crit": (0.015, 20, 90, 1.32, 1, 0), "Coins": (0.05, 20, 120, 1.34, 0, 0), "Xp": (0.03, 20, 120, 1.34, 0.25, 0),
    "Magnet": (0.08, 15, 80, 1.3, 0.05, 0), "Slam": (0.08, 15, 80, 1.3, 0.04, 0),
}


def gun_cost(level):
    return math.floor(80 * 1.32 ** (level - 1) / 10) * 10


def perk_cost(name, level):
    _, _, cost, growth, _, _ = PERKS[name]
    return math.floor(cost * growth ** level / 5) * 5


class Player:
    def __init__(self, rng):
        self.rng = rng
        self.skill = rng.gauss(0, 0.15)
        self.coins, self.gems = 0, 0
        self.perks = {k: 0 for k in PERKS}
        self.guns = {0: 1}
        self.gun = 0
        self.heroes = {0}
        self.cleared = 0
        self.stars = {}
        self.saves = {}  # planet -> sector to go on with
        self.minutes = 0.0
        self.runs = 0
        self.acc, self.xp = 1, 0
        self.log = {}
        self.unlocks = []
        self.fuel = 0.0
        self.open = 2
        self.maxed = None
        self.last = 0
        self.guncost = [g[1] for g in GUNS]
        self.herocost = [h[0] for h in HEROES]

    def attack(self, perks=None, gun=None, level=None):
        perks = perks or self.perks
        gun = self.gun if gun is None else gun
        level = level or self.guns.get(gun, 1)
        a = GUNS[gun][3] * (1 + 0.14 * (level - 1)) * max(HEROES[h][2] for h in self.heroes)
        a *= (1 + 0.04 * perks["Damage"]) * (1 + 0.025 * perks["FireRate"]) * (1 + 0.015 * perks["Crit"])
        a *= (1 + 0.03 * perks["Xp"]) ** 0.25
        return a

    def life(self, perks=None):
        perks = perks or self.perks
        return 1 + 0.05 * perks["MaxHp"]

    def chance(self, cfg, n):
        hp = cfg["hp"](n)
        hurt = 1 + (hp - 1) * cfg["dmg_factor"]
        hours = self.minutes / 60
        practice = 0.55 * (1 - math.exp(-hours / 6))  # an average player gets better at dodging and picking cards
        edge = 0.7 * math.log(self.attack() / hp) + 0.3 * math.log(self.life() / hurt) + 1.0 + practice + self.skill
        return 1 / (1 + math.exp(-3.2 * edge))

    def shop(self):
        while True:
            options = []  # (worth per coin, cost, action)
            now = self.attack() ** 0.7 * self.life() ** 0.3
            for name, (_, most, *_rest) in PERKS.items():
                lv = self.perks[name]
                if lv >= most:
                    continue
                cost = perk_cost(name, lv)
                trial = dict(self.perks)
                trial[name] += 1
                gain = math.log(self.attack(trial) ** 0.7 * self.life(trial) ** 0.3 / now)
                if name == "Coins":
                    gain = 0.02  # players like income early
                if name in ("Magnet", "Slam"):
                    gain = 0.006
                options.append((gain / cost, cost, ("perk", name)))
            lv = self.guns[self.gun]
            if lv < 20:
                cost = gun_cost(lv)
                options.append((0.7 * math.log(self.attack(level=lv + 1) / self.attack()) / cost, cost, ("level", self.gun)))
            for i, (_, _c, gems, _s) in enumerate(GUNS):
                coins = self.guncost[i]
                if i in self.guns:
                    continue
                if coins:
                    # a new gun starts at level 1: players save for it when it is clearly better, the levels follow
                    gain = 0.7 * math.log(GUNS[i][3] / GUNS[self.gun][3]) + 0.12
                    options.append((gain / coins, coins, ("gun", i)))
                elif self.gems >= gems:
                    self.gems -= gems
                    self.guns[i] = 1
                    self.unlocks.append((self.minutes, "gun " + GUNS[i][0]))
            for i, (_c, gems, strength) in enumerate(HEROES):
                coins = self.herocost[i]
                if i in self.heroes:
                    continue
                best = max(HEROES[h][2] for h in self.heroes)
                if coins:
                    gain = 0.7 * max(math.log(strength / best), 0) + 0.06
                    options.append((gain / coins, coins, ("hero", i)))
                elif self.gems >= gems:
                    self.gems -= gems
                    self.heroes.add(i)
                    self.unlocks.append((self.minutes, "hero %d" % i))
            options.sort(reverse=True, key=lambda o: o[0])
            # a new gun or hero is bought the moment it can be: they are what players want most
            options.sort(key=lambda o: not (o[2][0] in ("gun", "hero") and o[1] <= self.coins))
            # saving up: with a new gun or hero a couple of runs away, the upgrades wait
            goals = [o[1] for o in options if o[2][0] in ("gun", "hero")]
            goal = min(goals) if goals else 0
            if goals and self.coins < goal <= self.coins + 2 * self.last:
                return
            bought = False
            for _, cost, (kind, key) in options[:3]:
                if cost > self.coins:
                    continue
                self.coins -= cost
                if kind == "perk":
                    self.perks[key] += 1
                elif kind == "level":
                    self.guns[key] += 1
                elif kind == "gun":
                    self.guns[key] = self.guns.get(self.gun, 1) // 2 + 1 if False else 1
                    if GUNS[key][3] > GUNS[self.gun][3] * (1 + 0.14 * (self.guns[self.gun] - 1)) * 0.6:
                        self.gun = key
                    self.unlocks.append((self.minutes, "gun " + GUNS[key][0]))
                else:
                    self.heroes.add(key)
                    self.unlocks.append((self.minutes, "hero %d" % key))
                bought = True
                break
            # an owned gun that got better with levels is picked up again
            self.gun = max(self.guns, key=lambda g: self.attack(gun=g))
            if not bought:
                return

    def run(self, cfg):
        target = min(self.cleared + 1, self.open, cfg["planets"])
        # stuck for a while: go back one planet to farm, as people do
        if self.cleared >= 2 and self.chance(cfg, target) < 0.3 and self.rng.random() < 0.35:
            target = self.cleared
        first = self.runs == 0
        length = 130 if first else 240
        p = self.chance(cfg, target)
        # sector by sector: a beaten one is saved, the next try starts behind it (Progress.saveSector)
        begin = sector = self.saves.get(target, 1)
        time = 0
        win = first
        if first:
            time = length + 25
            sector = 5
        while not first:
            if self.rng.random() < p ** (HARD[sector - 1]):
                time += 25 if sector == 5 else length / 4
                if sector == 5:
                    win = True
                    break
                sector += 1
            else:
                time += (25 if sector == 5 else length / 4) * self.rng.uniform(0.3, 1)
                break
        self.saves[target] = 1 if win else sector
        gates = sector - begin
        coins_scale = cfg["scale"](target)
        kills = time * 4.2 * min(1, 0.55 + 0.2 * math.log1p(self.attack()))
        pickups = kills * 0.16 + (36 + 60 if win else 18 * (time > 90)) + 35
        pickups += 6 * gates  # the end of every sector (Sectors.Coins)
        kept = min(pickups, 80) + max(pickups - 80, 0) * 0.25
        base = 75 if win else 35 * min(time / 90, 1)
        coins = (base + kept) * coins_scale
        if first:
            coins = max(coins, 120)
        coins *= 1 + 0.05 * self.perks["Coins"]
        self.coins += int(coins)
        self.last = coins + 45 * coins_scale
        self.runs += 1
        self.minutes += (time + 50 + GATE_TIME * gates) / 60  # results, shop and the flight
        stars = 0
        if win:
            stars = 1 + (begin == 1 and self.rng.random() < p) + (self.rng.random() < p * 0.8)
        xp = 30 * min(time / 90, 1) + min(kills, 600) * 0.1 + (30 + stars * 5 if win else 0)
        self.xp += int(xp * (1 + (target - 1) * 0.036))
        while self.acc < 100 and self.xp >= cfg["need"](self.acc):
            self.xp -= cfg["need"](self.acc)
            self.acc += 1
            self.gems += 50 if self.acc % 10 == 0 else 25 if self.acc % 5 == 0 else 5
        self.gems += 6  # index, golden monster, gifts and quests, spread over runs
        self.coins += int(45 * coins_scale)  # gifts, quests, daily and season pass, spread over runs
        if win:
            if target > self.cleared:
                self.cleared = target
                self.gems += 30 if target % 2 == 0 else 10
                self.log[target] = self.minutes
            if stars == 3 and self.stars.get(target, 0) < 3:
                self.gems += 12
            self.stars[target] = max(stars, self.stars.get(target, 0))
        if time >= 45 and self.open < cfg["planets"]:
            self.fuel = min(self.fuel + min(time, 330) / 60, cfg["fuel"](self.open + 1))
        if self.open < cfg["planets"] and self.cleared >= self.open and self.fuel >= cfg["fuel"](self.open + 1):
            self.fuel -= cfg["fuel"](self.open + 1)
            self.open += 1
        self.shop()
        if self.maxed is None and len(self.guns) == len(GUNS) and len(self.heroes) == len(HEROES) \
                and all(self.perks[k] >= PERKS[k][1] for k in PERKS) and self.guns[self.gun] >= 20:
            self.maxed = self.minutes


def play(cfg, seed, hours=80):
    p = Player(random.Random(seed))
    if cfg["prices"]:
        p.guncost, p.herocost = cfg["prices"]["guns"], cfg["prices"]["heroes"]
    half = None
    while p.cleared < cfg["planets"] and p.minutes < hours * 60:
        p.run(cfg)
        if half is None and p.minutes >= 30:
            half = (p.cleared, len(p.unlocks), sum(p.perks.values()), p.guns[p.gun], p.acc)
    return p, half


def report(cfg, people=24):
    all_ = [play(cfg, s) for s in range(people)]
    med = lambda xs: statistics.median(xs)
    h = [x[1] for x in all_]
    print("at 30 minutes: planets %d, guns+heroes %d, perk levels %d, gun level %d, account level %d"
          % tuple(med([v[i] for v in h]) for i in range(5)))
    for n in (2, 3, 4, 5, 8, 10, 15, 20, 25, 30, 35, 40, 45, cfg["planets"]):
        if n > cfg["planets"]:
            continue
        t = [p.log.get(n, 80 * 60) for p, _ in all_]
        print("  planet %2d beaten after %6.1f h   (quick 10%% %5.1f, slow 10%% %5.1f)"
              % (n, med(t) / 60, sorted(t)[people // 10] / 60, sorted(t)[people * 9 // 10] / 60))
    done = [p for p, _ in all_]
    print("new guns and heroes, minutes played:", " ".join("%s@%d" % (name.replace("gun ", "").replace("hero ", "H"), when) for when, name in done[0].unlocks))
    print("everything bought after %.1f h" % (med([p.maxed or 9999*60 for p in done]) / 60))
    print("finished all: %d of %d, runs %d, account level %d" % (sum(p.cleared == cfg["planets"] for p in done), people,
                                                              med([p.runs for p in done]), med([p.acc for p in done])))
    print("owned at the end: guns %.1f/7, heroes %.1f/9, perk levels %d/160, gun level %d/20, coins unspent %d"
          % (statistics.mean(len(p.guns) for p in done), statistics.mean(len(p.heroes) for p in done),
             med([sum(p.perks.values()) for p in done]), med([p.guns[p.gun] for p in done]), med([p.coins for p in done])))



if __name__ == "__main__":
    report(OLD if "old" in sys.argv else NEW)
