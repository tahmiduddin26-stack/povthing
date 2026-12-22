# How the game is put together

Roblox horde shooter seen from above. Monsters flood the floor, platforms are safe for a few seconds, then they sink. Kids 8 to 14, phone first, landscape only.
Everything lives in `src/` and syncs with Rojo. Numbers live in `src/shared`, never in the modules. The server decides everything that matters.

## Rules for all code
- `--!strict`, a header comment saying what the module owns, short functions, no dead code. After every change run `bash check.sh` (formats and checks; must say 0 errors).
- Own only the files named in your task. Need something from another module? Use it as described here. Do not edit it.
- Current Roblox APIs: `InputContext`/`InputAction`/`InputBinding` (not ContextActionService), `UserInputService.PreferredInput` (not TouchEnabled), `player.Presence`,
  joints can be `AnimationConstraint` or `Motor6D` (both have `.Transform`, set it in `RunService.PreSimulation`; never write C0/C1), `LoadCharacterAsync`.
- UI text: UPPERCASE and short, no emoji, no em dashes. Text never pulses or fades by transparency; only the box behind it moves.
- It must run on a phone: pool instances, no `Instance.new` per shot or per kill, no per-frame garbage, anchored parts with CanCollide/CanTouch/CanQuery off and CastShadow off.
- Rojo syncs to the Studio place `povthing`. Only one person playtests at a time: the lead. Do not start a playtest, do not change the place, unless your task says so.

## Shared (`ReplicatedStorage.Shared`)
`GameConfig` numbers, `Monsters` (110, roles, gaits), `Worlds` (`Worlds.level(1..30)`), `Weapons` (guns, abilities, passives, heroes, perks), `Stats` (loadout + cards -> numbers),
`Remotes`, `Protocol` (buffers), `Rigs` (mesh pieces of every model), `Arena` (where platforms stand), `Models` (`Models.build(name)` -> anchored Model at the origin, PrimaryPart = invisible Root at the feet;
`Models.piece(model, piece)` -> a fresh clone of one MeshPart). Meshes wait in `ReplicatedStorage.Models`, prepared by the server. Models face -Z, feet at y = 0.

## Profile (saved by `server/DataService`, sent to the client on every change)
```
coins, gems: number                      account: { level, xp }          -- account level, from runs
gun: string (equipped)                   guns: { [gunId]: level }        -- owned
hero: string (equipped)                  heroes: { [heroId]: true }      -- owned
gadget: string (equipped)                gadgets: { [gadgetId]: true }   -- bought early, the others come with `unlocked` (Skills.owns)
styles: { [styleId]: true }  trail, burst: string (worn, "" = none)  boosts: { [boostId]: count }   -- shared/Extras
perks: { [perkId]: level }               levels: { [tostring(index)]: stars 1..3 }  unlocked: number (newest planet earned, see shared/Planets)
index: { [monsterModel]: kills }         indexClaimed: { [monsterModel]: tier }
stats: { kills, runs, wins, best = seconds, bosses }
daily: { streak, last = day number }     gifts: { day, claimed = { [i]: true }, played = seconds today }
quests: { day, list = { { id, text, goal, have, reward, claimed } } }
pass: { season, xp, free = { [i]: true }, premium = { [i]: true }, owned = boolean }
codes: { [code]: true }                  passes: { [gamepassKey]: true } receipts: { string }
settings: { music, sfx, shake, flash: boolean } tutorial: number
```

## Server modules
- `DataService`: `init()`, `get(player): Profile?`, `changed(player)`, `onLoaded(fn(player, profile))`. Failed load = never save that session.
- `Progress`: `loadout(player): Stats.Loadout`, `finishRun(player, result): rewards` (`result = { level = index, win, time, kills, bosses, byMonster = { [model]: n }, coins, stars }`;
  returns `{ coins, gems, accountXp, levelUps, stars, firstClear, unlocked = index?, newMonsters = { model } }`, already saved), `grant(player, { coins?, gems?, gun?, hero? }, why)`.
- `HubService`: builds the hub, spawns players there, pads. `RunService.start(players, levelIndex)` begins a run, `RunService.isPlaying(player)`; when a run ends the run code calls `HubService.returnPlayer(player)`.
- `ShopService`, `RewardService`, `MonetizationService`, `LeaderboardService`: answer `HubAction` through `HubActions.handle(name, fn(player, data) -> (boolean, any))`.

## Client modules
`Bus` (messages), `State` (profile, run), `UI` (kit), `Hud`, `Cards`, `Results`, `Menus`, `Hub` (NPCs, signs), `Sound`, `Vfx`, `Motion` (monster animation), `Outfit` (hero clothes and gun on avatars),
`Reveal` (one queue for prizes: `Reveal.show`), `ScreenFx` (2D goo, rings, bursts on a `Timeline`).
Menu colours: `UI.Themes`, one per menu, inherited through the `Theme` attribute; `UI.dye` gives the run's boxes the planet's colour. A menu has tabs only for its own `parts`.
Blur behind menus: `UI.blurWhile(who, isOpen)`, one effect for all of them, it asks every frame. Never make a second BlurEffect.
`src/first` (ReplicatedFirst.First) = the loading picture from the first moment on, without shared code; `Title` = its bar, tips, JUMP IN and the curtain between hub and fights; `TitleCast` = the models in it. See VFX.md.
`Game/` = the run itself: `Arena`, `Monsters`, `Arsenal`, `Pickups`, `Movement`, `Camera`.
Every module has `init()` unless noted. `init.client.luau` requires them; modules reach each other through `Bus` and `State` wherever possible.

`Game/Parkour` = the automatic moves (stepped by `Movement`), `Animator` = keyframed clips from `shared/AnimData` on avatars (driven by `Outfit` while a gun is out).
HOOK and GADGET: numbers and target picking in `shared/Skills`, what they do in `server/Skills` (one per run, on the run clock), ropes and gadgets on screen in `Game/Skills`.
`RunAction` "Hook" `{ kind, id, dx, dz }` and "Gadget" `{ dx, dz }`; answers to everybody by `RunEvent`: `HookUsed`, `GadgetUsed` (both with `wait` = cooldown), `GadgetBang` (spring box), `GadgetOver` (gone without a pop).
The pull itself is a parkour move (`Parkour.hook`), so it counts for FLOW and chains into the others.
Numbers and geometry of the moves: `shared/Moves`. Clips are made in `assets/blender/parkour_anim.py`. Team mates see moves through the unreliable `Move` remote (`server/MoveRelay`, which also keeps the FLOW damage bonus).

### Bus messages
Fired by the run code, for HUD, sound and effects:
| Message | Data |
|---|---|
| `RunStart` | run (State.run) |
| `RunEnd` | `{ win, time, kills, rewards, level, team = { { name, userId, kills } } }`, State.run is nil after RESULTS closes |
| `Kill` | `{ monster = Monsters entry, position, combo, mine = boolean, color, radius, hold }`: `hold` = seconds it still swells before it bursts, 0 for most |
| `Hit` | `{ position, amount, crit, monster }` (own hits only) |
| `Hurt` | amount |
| `Heal` | amount |
| `XpGain`, `CoinGain` | amount |
| `LevelUp` | new level |
| `Cards` | `{ choices = { { id, kind = "ability"/"passive"/"evolve"/"heal", level, title, blurb } }, rerolls, ends = os.clock() time }`, nil when they close |
| `SurgeWarning`, `SurgeStart`, `SurgeEnd` | |
| `Elite`, `Boss` | `{ title }` when it arrives |
| `BossDown` | |
| `UltReady`, `Ult` | `{ player, hero, position, seconds, at }`: `at` = server time of the press, it hits `Weapons.ULT_IMPACT` later |
| `Beat` | from the big effects, for sound: `{ what = "Ult"/"Boss"/"Elite"/"Arrive"/"Surge"/"Pack", beat = "tell"/"gather"/"pop"/"hold"/"hit"/"echo", position, mine, id = ultimate, k }` |
| `Arrive` | a boss falls from the sky: `{ time, radius, color, where = function }` |
| `Down`, `Revived` | player |
| `Jump`, `DoubleJump`, `Dash`, `SlamStart`, `Slam`, `Land` | position |
| `Shot` | `{ gun, position, mine }` |
| `PlatformCrack`, `PlatformSink`, `Bounce`, `Cannon` | position |
| `Siege` | position where monsters start to pile up against a platform |
| `Move`, `Flow` | parkour: `{ name = clip, position, direction, flow }` when a move starts, `{ level = 1..5, position }` when the chain grows |
| `Grind`, `Skid` | `{ kind = clip, position }` about 11 times a second during long moves, position |
| `ComboMilestone` | count (10, 25, 50, 100, 150, 200, ...) |
| `Toast` | text, kind |
Fired by the UI, for the run code: `PickCard` (i), `Reroll`, `Smart` (dash or slam), `UltPressed`, `HookPressed`, `GadgetPressed`, `RevivePressed`, `LeavePressed`, `ResultsClosed`.
Fired by the hub: `PlayPressed` when a countdown to a flight starts, `FlyCount` (seconds left or nil), `OpenMenu` (name: "Weapons", "Heroes", "Perks", "Store", "Index", "Rewards", "Pass", "Quests", "Settings", "Play"), `CloseMenu`.
Fired by the menus: `MenuShown` (open), the hub HUD hides behind them.
Big effects: `Vfx` (pools, quality, shake, `Vfx.flash` for every full screen flash, `Vfx.dim`), `Pieces` (parts lent to one effect), `Strokes` (rings, cracks, stars),
`Timeline` (beats), and on top of them `Ults` and `Moments`. Timing sheet: VFX.md.
Input actions live in `client/Input` (JumpRequest is Roblox's own): SMART = E, LeftShift, ButtonX; ULT = Q, ButtonY; cards = 1 2 3, D-pad + A; menu close = B.

## The galaxy (25 planets, one run each)
`Worlds.list` has 25 planets (generated by `tools/gen_worlds.py`), a level is a planet: `Worlds.level(i).world == i`, `level.id` is its number. No stages any more.
Monsters belong to 10 `Worlds.families`; `finalIsBoss` is true on the ten planets that end with a big boss. `world.kit` = prefix of the arena models, `Globe<world.id>` = its little planet
(round, about 80 studs across, centre 40 above its feet; may be missing in `Rigs.models` while it is still being made: then use a coloured ball).
- **Flow:** win -> Results shows FLY TO <NEXT PLANET> and HUB. FLY sends `RunAction "FlyNext"`; the first press (or 20 s) takes everybody still there. HUB leaves as before.
  The server calls `RunService.start(players, level + 1, from)` with `from` = the planet index they stand on, 0 = the hub (party pads, portal), nil = no trip (brand-new players: the curtain).
  The run start message carries `from`. The client plays the trip while the arena builds: zoom out until the arena is a globe, the hero flies to the next globe, dives through the clouds, lands.
  The run's clock starts only after everybody has landed or the server's loading limit is over.
  The trip is one shot: `client/FlightPath` = camera maths in planet radii, `client/FlightSpace` = planets, landing places, clouds, sky and light, `client/FlightGround` = the real arena while a planet is under it, `client/Flight` = heroes and scenes.
  A 600 stud globe is pushed under the real arena (250 under the hub) while the camera sees only floor. The arena bends over the globe, then sinks into a round patch of its own colour (the hub's floor becomes a round plaza that swallows the shops and lets the toy ones out); once nothing real is left, the globe is swapped for a toy one far away. Landing is the same backwards.
  `assets/blender/bare_spots.py` finds where an arena fits on a globe, `floor_tints.py` measures the colour of the patch.
- **Bus:** `Flight` ({ from, to = level }) when a trip starts, `FlightEnd` when the hero has landed, `Launch` (position), `Dive` (position) for sound and effects.
- **Portal and PLAY:** standing in the yellow portal and the HUD's yellow PLAY button (`PlaySolo { level? }`) do the same: the server counts down from 5 and then starts the run.
  The player carries `FlyAt` (server time, nil = staying), `FlyLevel` and `FlyPortal` (true = walking out calls it off). `PlayStop` is LEAVE, CANCEL and opening a menu.
  Without a level the trip goes to `Planets.next`, the first planet that is not finished. PLANETS opens menu `Play`, the galaxy map; its GO starts the same countdown.
- **Open planets:** `shared/Planets` is the only place that decides: 1 and 2 from the start, every other one after a win on the one before (`profile.unlocked` still counts from 1).
- **PLAY WITH FRIENDS:** `FindPad` puts the player in front of the nearest pad with room, facing it; the HUD explains the pad and offers Roblox's invite prompt.
- **Party pads:** the two pink pads start with 2 players or more. The planet is the first one somebody in the group has not finished, until the leader picks another. Who may not go there alone is a guest:
  `Helper.raise` lifts their gun and perks for that run. A win opens one planet at most, the crew flies on together to `run.next`.
- Results fires `FlyPressed` (Game sends `FlyNext`); after a loss the same action restarts the planet without a trip. `RunEnd` also carries `next` and `seconds`. `FlightEnd` always follows `Flight`; its position is nil when the trip was called off.

## Camping (src/server/Camp.luau, GameConfig.Camp)
Staying within 13 studs on a high spot for more than 3.5 s builds heat (full at 9 s). Heat removes the high ground bonus,
makes climbing and leaping monsters tougher against that player, speeds up piles, adds spawns, and sends packs that leap up
(from the crowd, or out of the ground at the foot of the tower). Moving on keeps 35 percent of it, the floor cools it down.
The client gets RunEvent "Camp" { heat } and uses the same `GameConfig.toughness`, so its damage numbers match.

## What gems buy besides guns, heroes and gadgets (shared/Extras)
Styles are only for looks: trails (`client/Trails`, player attribute `Trail`) and kill effects (`client/KillFx`, own kills only, called through `Vfx.killStyle`). Sold in `Menus/Style`.
Boosts are used up in a run by `Progress.useBoost`: Revive and Reroll after the free ones, Coins by a run that counts. Sold in `Menus/Boosts`.
The run message `Cards` carries `packed` = bought rerolls left.

## Smooth monsters (client/Game/Track.luau)
The server steps 20 times a second and sends positions 10 times. Each client keeps the last six places of a monster and draws a curve
through them 0.15 to 0.36 s behind the server; the delay follows how late packets come. The run clock follows an averaged offset.

## Lairs (server/Lairs.luau, client/Game/Lairs.luau, GameConfig.Lairs)
Monsters with `e.mind` do not chase: dens sleep around a chest (state Sleep, no auto-aim) and wake when somebody is close or they are hit,
patrols march in a column from planet 2, thieves run off with coins. Beating the whole group pays everybody. RunEvent "Lair".

## RAMPAGE and the rare moments (server/Rampage, server/Legends, server/Golden, numbers in GameConfig)
The server decides all of it. One object of each per run, on the run clock (stands still during cards), gone with the run.
- **Meter** (`GameConfig.Rampage`): own kills fill it, after a pause it drains, a hit costs part of a tier, going down empties it. Kills while camping count less.
  Tiers 0..5: none, HOT, WILD, RAMPAGE, UNSTOPPABLE, MONSTROUS. Over the top of tier 5 = OVERDRIVE.
- **Bonuses** (fire rate, damage, move speed, pickup reach): `GameConfig.Rampage.Bonus[1..6]`, 6 = overdrive. They travel as the hidden card `Stats.RAMPAGE` ("~Rampage" = 1..6)
  in the usual `Build` message, and `Stats.compute` applies them, so client and server count the same. Lists of cards on screen must skip ids that are in no `Weapons` list.
- **Dash in overdrive:** the client's Movement must use `GameConfig.Rampage.DashCooldown` instead of `Player.DashCooldown` between `Overdrive` on and off.
- **Chains** (`GameConfig.Chain`): kills in overdrive and some legendary cards queue booms and bolts. They go off every 0.1 s, with a limit per player and a limit on how far a chain goes.
- **Golden monster** (`GameConfig.Golden`): an ordinary monster of the planet, one a run, runs in bursts. Everybody gets the coins at once and the gems with the run's rewards.
- **Massacre** (`GameConfig.Massacre`): many own kills in a short window. Coins for everybody, experience, and points for the meter.
- **Legendary cards** (`Weapons.legendaries`, chance and pity in `GameConfig.Legendary`): `kind = "legendary"`, `legendary = true`, `level = 1`. Title, blurb, color and icon are in the list. A reroll keeps one that is on offer.

RunEvent payloads. Every `Vector3` is a position in the WORLD (the arena's origin is already added).
| Message | Data | To |
|---|---|---|
| `Rampage` | `{ tier = 0..5, fill = 0..1 }`: fill = way from this tier to the next. In overdrive tier = 5 and fill = time that is left. At most 5 a second | its player |
| `Overdrive` | `{ on, seconds }`: seconds = how long it lasts (0 with `on = false`). It stands still during cards, so the end is always its own message | its player |
| `Golden` | `{ state = "spawn", id, at, coins = 0, gems = 0 }` after its `Spawns` packet; `{ state = "dead", id, at, coins, gems }` before its `Kills` packet. coins = 0 and gems = 0: it got away | everybody |
| `Massacre` | `{ count, at }`: at = middle of the last kills | everybody |
| `Legendary` | `{ id, title, blurb }` | who took it |
| `Chain` | `{ from, to = { Vector3 }, kind }`: "boom" = an explosion at `from` and at every point of `to` (`GameConfig.Chain.BoomRadius`); "bolt" = lightning from `from` to every point of `to` | everybody |

Player attribute `Ghosts` (0..6, nil = none) for the card GHOST PARADE: ghost i of n flies at angle `clock * GameConfig.Legendary.GhostSpin + i / n * 2 pi`,
`(cos, sin) * GhostRing` studs from the hero in X and Z, 3 studs up (`clock` = run clock). Each strike is also a `Chain` "bolt" from the ghost.
