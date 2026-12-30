# How the game is put together

Roblox horde shooter seen from above. Monsters flood the floor, platforms are safe for a few seconds, then they sink. Kids 8 to 14, phone first. Phones and tablets play in portrait or landscape, computers and consoles always in landscape.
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
coins: number                            account: { level, xp }          -- account level, from runs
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
  returns `{ coins, accountXp, levelUps, stars, firstClear, unlocked = index?, newMonsters = { model } }`, already saved), `grant(player, { coins?, gun?, hero? }, why)`, `spend(player, price, why)`.
- **The hub's camera:** Roblox's own third-person one (`CameraRig` walk, `GameConfig.Camera.Walk`). Films take it with `CameraRig.shot` / `flying` and `Flight.look` swings over from wherever the player had it. Since it turns: `Hub` thins the portal and its planet when they block the hero.
- **Light:** `Game/LevelLight` moves the daylight of a run (sun with the sector, warm surge, dusk for the final monster, gold gate) and hangs coloured lamps per planet (`LOOKS`). `HubLight` runs the day of the hub (5 minutes, attribute `HubTime` on Lighting stops it). `Glow` has the short lights of explosions, slams and ultimates. Keep lamps weak (about 1): at 3 white monsters burn out. Scenery over 1.8 studs, heroes, bosses and elites cast shadows, the horde only has its round spot.
- **The hub's ground:** `assets/blender/hubfloor.py` paints it and lists the hills (`HILLS`), `hubland.py` builds the tiles (`HubLand<column><row>`), `hubland.py --plan` checks that no hill touches a shop, path or pad and plants the garden into `shared/HubGround` (generated), `hubplants.py` models the plants. You walk on the hills as the tops of big invisible balls (`HubLayout.hills`). The plants are only drawn, by `client/Hub`. Moved a shop? Run `--plan`, `hubland.py`, upload, `rigs.py`.
- `HubService`: builds the hub, spawns players there, pads. `RunService.start(players, levelIndex)` begins a run, `RunService.isPlaying(player)`; when a run ends the run code calls `HubService.returnPlayer(player)`.
- `ShopService`, `RewardService`, `MonetizationService`, `LeaderboardService`: answer `HubAction` through `HubActions.handle(name, fn(player, data) -> (boolean, any))`.

## Client modules
`Bus` (messages), `State` (profile, run), `UI` (kit), `Hud`, `Cards`, `Results`, `Menus`, `Hub` (NPCs, signs), `Sound`, `Music` (tracks and crossfades; files in `assets/music`), `Vfx`, `Motion` (monster animation), `Outfit` (hero clothes and gun on avatars),
`Reveal` (one queue for prizes: `Reveal.show`), `ScreenFx` (2D goo, rings, bursts on a `Timeline`).
Menu colours: `UI.Themes`, one per menu, inherited through the `Theme` attribute: `face` (the band, its own colour), `window` (another hue), `card` and `card2`. The colour of an item goes on a `UI.plate` behind its picture, never on the card. `UI.dye` gives the run's boxes the planet's colour. A menu has tabs only for its own `parts`.
Blur behind menus: `UI.blurWhile(who, isOpen)`, one effect for all of them, it asks every frame. Never make a second BlurEffect.
`src/first` (ReplicatedFirst.First) = the loading picture from the first moment on, without shared code; `Title` = its bar, tips and the curtain between hub and fights; `TitleCast` = the models in it. See VFX.md.
`Game/` = the run itself: `Arena`, `Monsters`, `Arsenal`, `Pickups`, `Movement`, `Camera`.
Every module has `init()` unless noted. `init.client.luau` requires them; modules reach each other through `Bus` and `State` wherever possible.

`Game/Parkour` = the automatic moves (stepped by `Movement`), `Animator` = keyframed clips from `shared/AnimData` on avatars (driven by `Outfit` while a gun is out).
HOOK and GADGET: numbers and target picking in `shared/Skills`, what they do in `server/Skills` (one per run, on the run clock), ropes and gadgets on screen in `Game/Skills`.
`RunAction` "Hook" `{ kind, id, dx, dz }` and "Gadget" `{ dx, dz }`; answers to everybody by `RunEvent`: `HookUsed`, `GadgetUsed` (both with `wait` = cooldown), `GadgetBang` (spring box), `GadgetOver` (gone without a pop).
The pull itself is a parkour move (`Parkour.hook`), so it counts for FLOW and chains into the others.
HOOK ANCHORS (rings to swing on and launch from, free, for everybody): numbers and physics in `shared/Swings`, places in `shared/Layouts/Anchors` (part of the layout, checked by `tools/check_layouts.py`),
looks in `Game/Anchors`, aiming, camera and chain counter in `Game/Swinger`, ropes in `Game/Ropes`, knock-overs and chain rewards in `server/Swings`. The hub's are `HubLayout.swings`, run by `client/HubSwing` without the server. It only tells the server which hook it holds (`HubSwing`, relayed by `server/MoveRelay`), so others see the rope.
A swing held until the rope slips (`Swing.Time`) comes back after `Swing.Tired` seconds, the button counts them down; letting go in time costs nothing and launches always work.
`RunAction` "Swing" `{ id }` (0 = let go); `RunEvent` `Swing` `{ userId, id }` to everybody, `SwingChain` `{ count, coins }` to the player.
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
| `SurgeWarning`, `SurgeStart`, `SurgeEnd` | the finale of a sector |
| `Sector` | a new sector began |
| `Gate`, `GateThrough` | the gate to the next sector opens; a player went in |
| `BossPhase`, `BossMove` | phase; `{ move, position }` |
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
| `SwingStarted`, `SwingLow`, `SwingLaunch`, `SwingChain` | nothing, position of the lowest point, position, count of anchors in a row |
| `ComboMilestone` | count (10, 25, 50, 100, 150, 200, ...) |
| `TeachSlam` | true while the tutorial explains the slam: the SLAM button beats |
| `TeachUlt` | the same for the ultimate |
| `Film` | seconds: the opening film begins (the curtain leaves, the music goes down). `FilmEnd` when it is over |
| `SchoolOver` | the training is over, the first sector begins |
| `PowerSpawn`, `PowerTaken`, `PowerEnd` | something on the floor: `{ kind, position }`, `{ kind, position, mine }`, `{ kind }` (my own effect ran out). Kinds: `GameConfig.Powerups.Kinds` |
| `Toast` | text, kind |
Fired by the UI, for the run code: `PickCard` (i), `Reroll`, `Smart` (dash or slam), `UltPressed`, `HookPressed`, `GadgetPressed`, `RevivePressed`, `LeavePressed`, `ResultsClosed`.
Fired by the hub: `PlayPressed` when a countdown to a flight starts, `FlyCount` (seconds left or nil), `PadCount` (the same for the party pad you stand on), `OpenMenu` (name: "Weapons", "Heroes", "Perks", "Store", "Index", "Rewards", "Pass", "Quests", "Settings", "Play"). Only the cross closes a menu (B on a controller), or a run that starts: not a tap outside, not walking away.
Fired by the menus: `MenuShown` (open), the hub HUD hides behind them.
Big effects: `Vfx` (pools, quality, shake, `Vfx.flash` for every full screen flash, `Vfx.dim`), `Pieces` (parts lent to one effect), `FxKit` (loads the kit meshes and flipbooks in the background; until then `Pieces` and `Vfx` draw a simpler spare), `Strokes` (rings, cracks, stars),
`Timeline` (beats), and on top of them `Ults` and `Moments`. Looks of guns and abilities: `GunFx`, `AbilityFx`, counted by `Small`. Timing sheet: VFX.md.
Input actions live in `client/Input` (JumpRequest is Roblox's own): SMART = E, LeftShift, ButtonX; ULT = Q, ButtonY; HOOK = F, ButtonR1 (held at anchors, `Input.held`); cards = 1 2 3, D-pad or left stick + A; menu close = B; leave a run = View, twice. Hub on a pad: Y play, X friends, LB settings, D-pad up goal, View cursor.
Controller: `client/Cursor` turns Roblox's own cursor on while a menu is open and stops the hero and the camera meanwhile. If it cannot come, the D-pad selects buttons. `Input.chip` draws the sticker of the real button (Xbox or PlayStation).
To test the look without a pad set the attribute `TestPad` on the player in Studio; for a real one open Studio's Controller Emulator before pressing play.

## Sectors and bosses
A run is 5 sectors (`shared/Sectors`): four fights with a twist each, picked per planet, and the boss. **Planet 1 is short** (`Sectors.Short`): 1, 2, then 5. The boss is sector 5 everywhere in the code (arena, light, music, statistics, saves); what players read goes through `Sectors.shown` and `Sectors.count`, an old save in sector 3 or 4 through `Sectors.fit`. Its boss has `GameConfig.ShortBoss` of the health, and after it the results ask CONTINUE or HUB (`choose` in `End`): nobody flies on by themself. Planet 1 starts with `Sectors.opening`: all its monsters at once, a ring, a big one, few shots (`Swarm.shots`).
**Sticker** (`client/Sticker`): FREE COINS!, UPGRADE! and so on, only when true: on the HUB button of the results and over the right stand in the hub. `RunService.stepWaves` runs them, each ends in a surge and pays coins and health.
**Sectors 1 to 4 end by clearing, not by the clock:** `quota` (`Sectors.Quota`) says how many monsters one player has to clear, a crew that many each. New ones only come while `run.left` allows it, so the floor is empty at the end. After `Sectors.Patience` seconds without a kill the last `Sectors.Stragglers` give up.
`host.plan` = seconds of the plan (0 to `run.length`), it moves with the monsters cleared. Toughness, spawn speed, elites, thieves and the golden monster follow it, everything physical follows `run.clock`. The surge starts with `Sectors.SurgeLeft` of them left. `Sync` carries `left` and `all` for the HUD, `Travel` carries `need` for the card in `SectorTrip`.
Bosses (`shared/Bosses` numbers and sets, `server/BossMoves` behaviour) get more moves at 66% and 33% health. The client draws them in `Game/Threats`. Admin command `NextSector` jumps ahead, and ends the wait at an open gate.
**Between two sectors:** the last monster of a sector is swept away, everybody down gets up, and `Progress.saveSector` writes `profile.saves[level]` (sector, level, cards) for each player.
Then two of the planet's gates open side by side in the open middle of the arena (`Arena.open`; `GameConfig.Gate`: 30 s, or 10 s after the first one went in) and the whole crew leaves together. The buttons for them (`Onward`, 1 or 2) count as gone in from wherever the player stands, HUB leaves with the sector saved. `run.gate` stands still for the fight; run messages: `Gate`, `Through`, `Travel`, `Go`, `Sector`.
- **The ground:** `client/Game/GroundTones` lays three see-through shapes (`assets/blender/ground.py`) over the tiles, in six tones of the floor's own colour from `shared/GroundColors`, turned and mixed differently in every sector. Platforms stand in five shades of the planet's colour (`GroundColors.shade`, `GroundColors.tint`), except the ones that crumble. The little planets get their shades from `assets/blender/tones.py` when they are baked.
- **The boss shows itself:** after the cheer `Game/BossTease` drops the planet's final monster on the gate's place, it roars, throws every hero near it off their feet (`Movement.knock`, no health lost, each client its own hero) and flees into the gate as that rises. Client only; its times hang on `Gate.Opens`.
- **Its chest:** as it flees it loses a chest (`Game/BossChest`). `Progress.openChest` rolls one for each player at the end of the sector (`Sectors.Chest`: a few coins, 1 in 20 a jackpot, sure after `Sure`; `profile.dryChests` counts) and it is paid at once; `run.hidden` keeps it out of the counter until the lid is up. Never sell it. Test: `ChestJackpot` = true on ServerStorage.
- **Two gates** (`shared/Doors`): each has a prize (coins, one more card break with a legendary card, health, a revive) and a twist, one "big" and one "many" (`door` in `Sectors.twists`). `run.door` is won by clearing that sector (`payDoor`), before the boss on the way in. When the crew went into different ones, chance decides between those (`chosenDoor`). The save keeps the twist and the prize, but never the one before the boss: it would pay twice.
- **What it is for:** `Gate` carries `prize` (`Progress.prize`: coins a win pays at least, and the planet it leads to on a first win). `SectorTrip` shows it on its card, unless the gate has a prize to win.
- **The cheer:** while the gate rises (`GameConfig.Gate.Opens`) `client/Cheer` lets every hero throw the gun up, catch it and jump, through `Outfit.overlays`. Running on is allowed, then only the arms join in. `CameraRig.hero` flies down in front of the hero for it and back up, and the HUD is hidden meanwhile (`Hud.hushed`).
- **Looks:** `shared/Gates` = what is different on each of the 30 worlds (way in, pose, tunnel, way out, colours, the call). `shared/GateFacts` = where the mouth and the moving part are, written by `tools/gen_gates.py` from `assets/blender/gates/*.json`.
  Models `Gate<Id>` (Body, Extra) and `Ride<Id>`: `assets/blender/gates_a.py`, `gates_b.py`, `gates_c.py`.
- **Own hero:** `client/Outline` draws a red line around it during a run, through the crowd.
- **Client:** `Game/Gates` = the gate in the arena, `SectorTrip` = the film (skip after 1 s). The arena is rebuilt during the ride.
  To look at a film from the hub in Studio set the attribute `TripTest` = 1 to 30 on the player.
- **New place:** `Arena.make(seed, planet, area)`: sectors 2 to 4 borrow the layout of another planet, in this planet's look. The time of day moves on too.
- **Coming back:** starting a planet with a save goes to that sector with the same cards. A win deletes the save, `StartOver { level }` too. `tools/check_layouts.py` takes a sector as its 4th argument.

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

## Joining a running game (server/Joins, client/Joining, GameConfig.Join)

**Switched off** (`GameConfig.Join.Open = false`): PLAY, the portal and the picker are always solo, a crew only starts from the friend pads.

- Every player in a run carries `RunPlanet` next to `RunId`. `client/Joining` reads them: `playing(planet)` for the map ("2 PLAYING"), `pick(planet)` = the game JOIN would take me to.
- Whenever the planet has a game with room, the planet picker and the countdown show SOLO and JOIN side by side. Nothing joins by itself: an untouched countdown starts solo. Party pads always start a new run.
- `HubAction`: `Join { level }`, `JoinCancel`, `PlayNow` (SOLO on the countdown). `PlaySolo { level?, solo? }`: `solo` = picked in the picker, the countdown does not ask again (`FlySolo`). A refused `Join` holds a running countdown (`FlyAt` = huge).
- Friends and party mates first (they may take you to a planet you cannot go to yourself, with helper power), else the fullest game; strangers need the planet open and the power cap met.
- Crew loading or fighting: `RunService.board` at once: `Start` (from = 0, they fly from the hub), then what is already there (`Spawns`, `Platform`, `Boss`, `BossPhase`, `Lair`, `Power`, `Golden`, `Surge`), then everything that follows; the client queues it all until its arena stands. Elites and bosses get tougher with the crew.
- Crew picking cards, at a gate or on the results: the player is held (`JoinRun`, `JoinName`, `JoinWhen`), 20 s at most, then flies on their own (`HubService.flyAlone`); the same when the game ends or fills up.
- Until their arena stands the newcomer is not a target, gets automatic cards and nobody waits for them (except at a run's first start). Then they drop in front of the crew, safe for `Join.Safe` s, knocking monsters back.
- Pay, time and kills count from arrival (`Fighter.joinedAt`, `RunResult.share`); a late arrival's win needs `Join.StarShare` of the run for stars and the clear.
- `RunEvent` to the crew: `Incoming { userId, name }`, `Joined` (crew entry), `Arrived { userId, name, at, fall }`, `Left { userId, name }`, `Waiting { name, more }`.

## When everybody is down
`RunService.stepFallen`: once nobody stands, the run message `Fallen` { seconds, hope } goes out. With a revive left (free or bought) the crew has `Run.FallTime` seconds,
GET UP (`Revive`) or GIVE UP (`GiveUp`) end it earlier. With none left the results come after `Run.WipeTime`, nobody waits for nothing.
**Toasts:** `UI.toastLane(above)`: at the bottom of the screen in a fight, never over the hero; under the top row in the hub.

## Fingers, eyes and settings (client/UI)
- **Near taps:** on touch a button that is drawn smaller than about 1 cm (`FINGER`) also answers to a tap just beside it. `UI.wire` buttons do it by themselves, others call `UI.reach(button, press)`. The drawing stays small.
- **Text on phones:** `UI.label` never goes below 24 design pixels when `UI.small()` (about 12 points). Leave enough height for it.
- **Roblox settings:** text size makes labels bigger as far as the box allows, transparency darkens `UI.dim`, reduced motion (`UI.still()`, `Vfx.calm`) takes away shake, zoom, spinning and bouncing. New effects must ask it.
- **Stands:** menus only open with both feet on the ground (`Hub.grounded`) and ignore presses for `WALK_IN` seconds (`UI.deaf`), so a jump never buys something.

## Picking up a team mate (client/Rescue, the look only)

The server counts (`Down`, `Reviving`, `Player.ReviveRange`, `ReviveTime`). A hero who is down sits on the floor with stars around the head, inside a circle of exactly `ReviveRange` that fills up while somebody helps. The helper's left hand reaches out on a line of light, the gun goes on shooting. `Revived` calls `Rescue.up`: pull, spin, fists up. Poses go through `Outfit.overlays`, client/Cheer goes first. R15 heroes stay upright while down (no PlatformStand), old R6 avatars still fall over. client/PowerHud points an arrow at whoever is down out of sight. `client/NameTags` puts names over all other players and a DOWN! HELP! sign over whoever is down. Outside the circle the progress fades slowly (`ReviveFade`), the server's circle is a little wider (`ReviveLate`). While somebody helps, all monsters walk and get ready at `ReviveCalm` of their speed (`Host.calm`; `Rescue.calm` for the look); attacks that were announced go on as usual. While anybody is down the crew gets no XP and no cards open. Whoever stands in the circle cannot be hurt, nor for `Player.HelperSafe` seconds after the pull, and who got up is safe for `ReviveSafe`: the run message `Safe` { userId, seconds } draws the bubble (0 = they walked away). No monster gets near who is down: `Target.shelter` (server/Horde `shelter`) grows to `ReviveRange` at `ShelterSpeed` and carries everybody to its edge, bosses too; client/Rescue draws it as a dome. Once nobody stands the world still runs for `ShelterTime`, so the last one down gets it too. The camera comes closer to a hero who is down (`CameraRig.setClose`, `Camera.Down`), hides platforms in the way and stays until the jump is over. The revive card keeps to the lower edge on every screen (`Hud.placeDown`), all buttons and Roblox's own stick are away meanwhile.

## Who the monsters go for (server/Horde `choose`, `hunt`, `idlest`, GameConfig.Crowd)

Guns shoot the closest monster, but a boss in range comes first unless something is within `GameConfig.Aim.Beside` of the hero (`Arsenal.pickTarget`). A shot meant for the boss keeps its last hit for it, so small ones in the way do not use it up.

Alone: always you. With more players standing, regular monsters take the closest one, but a player with a crowd behind them already seems further away, and the one they chase seems a little closer, so a horde shares itself out without flickering. Elites and bosses walk over to one player, stay after them for 7 s, then it is the next one's turn. New groups are meant for whoever has the fewest behind them and never appear within 46 studs of anybody. Players on the floor are left alone.
Per extra player: 55% more monsters appear, 13 more fit on the field, elites and bosses have 50% more health.

## Getting hurt (src/server/Guard.luau, GameConfig.Player.Guard)
After every hit a hero is safe for 0.75 s. On top of that a horde only gets 30 percent of their health in one go, then nothing hurts for 2 s (teal health bar, short bubble). Bosses ignore this.
RunEvent "Hurt" carries `guard` = the seconds of safety when that hit was the one.

## Climbing (src/server/Climb.luau, GameConfig.Climb)
Monsters pile up against whatever a player stands on. Besides platforms that is every top in `layout.perches` (walls and parts of the centrepiece, made in `Arena.perches`); their surface ids go on after the platforms.
A small crowd builds a thin ladder, a big one a wide heap. Leaping packs only take monsters the pile can spare (`Climb.pack`), and aim at where a moving platform will be (`Climb.ahead`).

## Camping (src/server/Camp.luau, GameConfig.Camp)
Staying within 13 studs on a high spot for more than 3.5 s builds heat (full at 9 s). Heat removes the high ground bonus,
makes climbing and leaping monsters tougher against that player, speeds up piles, adds spawns, and sends packs that leap up
(from the crowd, or out of the ground at the foot of the tower). Moving on keeps 35 percent of it, the floor cools it down.
The client gets RunEvent "Camp" { heat } and uses the same `GameConfig.toughness`, so its damage numbers match.

## Coins and Robux
There is one currency, coins. HeroShade, HeroDisco, HeroFang and HeroNova are sold for Robux (`Economy.HERO_PASSES`), STAR CANNON too.
Level 1 amounts (`Economy.scaledCoins`, `Economy.scaled`) grow with the planet: rewards, duplicates and boost prices. Saves from the time of gems are converted once on load (`DataService`, `Economy.COINS_PER_OLD_GEM`).
The XP crystals monsters drop are called `gem` in the code, but never on screen.

## What coins buy besides guns, heroes and gadgets (shared/Extras)
Styles are only for looks: trails (`client/Trails`, player attribute `Trail`) and kill effects (`client/KillFx`, own kills only, called through `Vfx.killStyle`). Sold in `Menus/Style`, a tab for each kind in the HEROES menu.
Boosts are used up in a run by `Progress.useBoost`: Revive and Reroll after the free ones, Coins by a run that counts (adds the run's coins once more, without pass and server multipliers). Sold in `Menus/Boosts`.
The run message `Cards` carries `packed` = bought rerolls left.

## Smooth monsters (client/Game/Track.luau)
The server steps 20 times a second and sends positions 10 times. Each client keeps the last six places of a monster and draws a curve
through them 0.15 to 0.36 s behind the server; the delay follows how late packets come. The run clock follows an averaged offset.

## Lairs (server/Lairs.luau, client/Game/Lairs.luau, GameConfig.Lairs)
Monsters with `e.mind` do not chase: dens sleep around a chest (state Sleep, no auto-aim) and wake when somebody is close or they are hit,
patrols march in a column from planet 2, thieves run off with coins. Beating the whole group pays everybody. RunEvent "Lair".

## Pickups on the floor (server/Powerups, client/Game/Powerups, client/PowerHud, GameConfig.Powerups)
Health packs and power-ups (Rage, Speed, Shield, Magnet, Bomb) appear 40 to 95 studs from everybody, so players have a reason to run. At most 1 and 2 at a time, on the run clock.
The server decides where, when and who takes one (feet within 5 studs, up to 8 high). A health pack comes sooner while somebody is low, and full health does not take it. All of it ends with the sector.
Rage and Speed are hidden cards (`Stats.powerCard(kind)`, "~Rage") that travel in `Build` like the rampage bonus. Shield is checked in `hurt`. While a Magnet pulls, `Pickups` from any distance count.
RunEvent `Power`, to everybody: `{ what = "spawn", id, kind, x, z, seconds }`, `{ what = "gone", id }`, `{ what = "taken", id, kind, userId, seconds }` (0 = works at once), `{ what = "end", kind, userId }`.
Models `Power<Kind>`, a coloured ball while one is missing. `PowerHud` shows what is running under the health, and at most two arrows on the edge of the screen: to a health pack below 60% health, and to the nearest power-up.
Admin command `Power { kind }` puts one in front of you.

## The first run: opening film and training (client/Intro, client/Coach, client/Waymark, server/School)

- **Who:** a player with no runs and `profile.tutorial` below `GameConfig.School.Done`, planet 1, sector 1. Everybody can see it again: SETTINGS, PLAY THE TUTORIAL (`HubAction "Training"`), which pays nothing, touches no saved planet and ends in the hub.
- **Start:** `data.school` in `Start` is "first" or "again". `Game.build` then plays `Intro.play` (8 s, and it waits at the top of the leap until they press SMASH, 8 s at most) in the finished arena, before `RunStart`. The film is worked out from its clock, a skip sets the clock to 7.3 s. In Studio the player attribute `IntroSpeed` slows it down (0 = stands still).
- **Training:** `run.school` is there: no waves, lairs, golden monsters or powerups, nobody is hurt, one card break. `Coach` leads through three lessons (move, shoot, jump; seven when played again from SETTINGS) and sends `RunAction "Lesson"` ("Shoot", "Slam", "Ult" bring monsters once, `GameConfig.School.Lessons`; "Over" ends it). After `School.Longest` seconds the server ends it by itself.
- **Many and weak:** the first planet shows a horde (`GameConfig.Swarm`, one entry per sector: how many times more, their health, their damage). In sector 1 and in the training every hit of the first gun kills. In sectors 1 and 2 nobody can go down: health stops at `floor`. Elites, sleepers, the golden one and the final monster keep their health.
- **After it:** `RunEvent` `SchoolOver` `{ lead }`. The clock never goes back: `run.lead` = seconds of training, and sectors, difficulty and the timer count from there. Leaving during the first training saves nothing, it comes again.
- **Later hints:** crystals, hop, slam and ult are shown in the fight right after the first training (`Coach.teachLater`). Client only: who leaves that run does not get them again.
- **Skip:** the SKIP chip, or D-pad up on a controller (input context `School`, on only during the training).
- **Statistics** (`Progress`, only sent by the published game): custom event `RunEnded` (value = seconds; planet, sector, Won/Died/Left), funnel `Planets` (`MILES`, planets opened), funnel `Robux` (offer opened, bought; item, pass or product, hub or run).
- **More of them** (`server/Journal`, which lists all): funnels `Minutes` (how long a visit lasts), `New Players` (planets 1 to 4, step by step), `Run` (sector by sector, by planet), `Hub` (arrived, countdown, flew off), `Shop` (opened, bought); events `VisitEnded` (where they were when they left), `PlanetStarted`, `GunAndHero`, `RunCoins`, `HeroChanged`, `GunChanged`, `MenuOpened`. Roblox allows 10 funnels, 9 are used, and a step that is left out counts as done. `LogStats` = true on ServerStorage prints them in Studio.
- **Funnel:** `RunAction "Taught"` and the film log `GameConfig.School.Steps` in order as the funnel "Tutorial" (`Progress.tutorial`), first training only. `School.reached` is the last step logged; do not call it `step`, that is the method.

## Coming back (server/Reminders, server/Badges, client/Menus/Tomorrow, client/StylePicture)

- Planet 3 opens the moment planet 2 is beaten. Planets 4 to 6 need 5, 8 and 11 minutes of runs, later ones 15 to 50
  (`shared/Planets`, the same numbers in `tools/balance.py`: 4 planets in 30 minutes, the whole game in 37 hours).
  The galaxy map says HOW TO GET FUEL on the planet that waits for it (`Menus/Play`, `buildFuel`). A new way to earn fuel needs a line there.
- `daily.streak` counts the days played: a missed day costs nothing. Who leaves without claiming gets that day's reward with the
  next visit (`payForgotten` in `RewardService`), so what a screen promises for tomorrow is always true (`Economy.tomorrow`).
- Day 2 gives the BUZZ gun (`Economy.DAILY_GUNS`), coins for who has it. Days 7, 8 and 14 add a style never for sale: `prize = day`
  in `shared/Extras`. A new prize is a new entry with `prize`, nothing else. The other days pay coins (`Economy.dailyReward`).
- The results show TOMORROW with the name when it is something to keep, until the DAILY page was seen that day (`client/Results`).
- The DAILY page comes up by itself once a day (`profile.tomorrow`): back in the hub after a run, 8 minutes played today, standing
  still in nobody's way (`HubHud.showTomorrow`). It claims today's reward first, then shows tomorrow's.
- Badges are read from the save on every change, ids in `GameConfig.Badges`, pictures from `assets/ui/badge.py`. Roblox gives 5 free
  ones a day and a badge can never be deleted.
- Passes and products have their ids in `shared/Economy`, pictures in `assets/ui/store` (the same `badge.py`). The game shows the price Roblox has, so change a price on both sides.
- Every gun is also sold at max level (`Economy.GUN_MAX`, products with `maxGun`, the gun included), always dearer than its pass.
- Notifications sleep until `GameConfig.Reminder.MessageId` is set. To wake them (the game needs 100 visits first):
  1. Creator Dashboard, the game, Engagement, Notifications: make the text `Your day {day} reward is ready: {reward}`, put its id there.
  2. Make an Open Cloud key with `user.user-notification` read and write, store it as the game's secret `NOTIFY_KEY`.
  3. Game Settings, Security: Allow HTTP Requests.

## INVITE FRIENDS (server/InviteService, client/Menus/Friends, GameConfig.Invite)

- 5 new players who each play 10 minutes pay for PROF. VOLT (his price in coins for who has him), once. New = no run and no training in the save when they first come through an invite (`ReferredByPlayerId`).
- `profile.friends`: `by`, `time`, `done` belong to the one who came, `count`, `claimed` to the one who invites.
- The list of friends is a data store of its own (`<DataStoreName>_invites`, key = the inviter), because the inviter may be offline. In Studio it only lives in memory; attributes on ServerStorage for tests: `PretendFriends` = 3 makes three friends count, `InvitedBy` = a user id makes the next new player an invited one.

## RAMPAGE and the rare moments (server/Rampage, server/Legends, server/Golden, numbers in GameConfig)
The server decides all of it. One object of each per run, on the run clock (stands still during cards), gone with the run.
- **Meter** (`GameConfig.Rampage`): own kills fill it, after a pause it drains, a hit costs part of a tier, going down empties it. Kills while camping count less.
  Tiers 0..5: none, HOT, WILD, RAMPAGE, UNSTOPPABLE, MONSTROUS. Over the top of tier 5 = OVERDRIVE.
- **Bonuses** (fire rate, damage, move speed, pickup reach): `GameConfig.Rampage.Bonus[1..6]`, 6 = overdrive. They travel as the hidden card `Stats.RAMPAGE` ("~Rampage" = 1..6)
  in the usual `Build` message, and `Stats.compute` applies them, so client and server count the same. Lists of cards on screen must skip ids that are in no `Weapons` list.
- **Monster shots:** `Run.MaxShots` caps those in the air per player they are meant for (`shotsAt` in `server/Horde`), further shooters hold fire. Final monsters are not capped.
- **Safe dash:** `RunAction` "Dash" makes the hero safe for `Player.DashSafe` seconds, at most every `DashSafeEvery`. "Slammed" does the same when a slam hits the ground (`SlamSafe`, `SlamSafeEvery`).
- **Dash in overdrive:** the client's Movement must use `GameConfig.Rampage.DashCooldown` instead of `Player.DashCooldown` between `Overdrive` on and off.
- **Chains** (`GameConfig.Chain`): kills in overdrive and some legendary cards queue booms and bolts. They go off every 0.1 s, with a limit per player and a limit on how far a chain goes.
- **Golden monster** (`GameConfig.Golden`): an ordinary monster of the planet, one a run, runs in bursts. Everybody gets the coins at once.
- **Massacre** (`GameConfig.Massacre`): many own kills in a short window. Coins for everybody, experience, and points for the meter.
- **Legendary cards** (`Weapons.legendaries`, chance and pity in `GameConfig.Legendary`): `kind = "legendary"`, `legendary = true`, `level = 1`. Title, blurb, color and icon are in the list. A reroll keeps one that is on offer.

RunEvent payloads. Every `Vector3` is a position in the WORLD (the arena's origin is already added).
| Message | Data | To |
|---|---|---|
| `Rampage` | `{ tier = 0..5, fill = 0..1 }`: fill = way from this tier to the next. In overdrive tier = 5 and fill = time that is left. At most 5 a second | its player |
| `Overdrive` | `{ on, seconds }`: seconds = how long it lasts (0 with `on = false`). It stands still during cards, so the end is always its own message | its player |
| `Golden` | `{ state = "spawn", id, at, coins = 0 }` after its `Spawns` packet; `{ state = "dead", id, at, coins }` before its `Kills` packet. coins = 0: it got away | everybody |
| `Massacre` | `{ count, at }`: at = middle of the last kills | everybody |
| `Legendary` | `{ id, title, blurb }` | who took it |
| `Chain` | `{ from, to = { Vector3 }, kind }`: "boom" = an explosion at `from` and at every point of `to` (`GameConfig.Chain.BoomRadius`); "bolt" = lightning from `from` to every point of `to` | everybody |

Player attribute `Ghosts` (0..6, nil = none) for the card GHOST PARADE: ghost i of n flies at angle `clock * GameConfig.Legendary.GhostSpin + i / n * 2 pi`,
`(cos, sin) * GhostRing` studs from the hero in X and Z, 3 studs up (`clock` = run clock). Each strike is also a `Chain` "bolt" from the ghost.

## Power, gun cards and planets 26 to 30
- `shared/Power`: one number for how strong a player is (new player = 100) and what a planet asks for. Bands needed / yours (`GameConfig.Danger`): up to 1 ready, up to 2 tough, up to 3 not safe, above 3 too dangerous = cannot be started. `client/Verdict` draws them (picker, countdown, results; the portal sign and party pad lines use `Power.looks`).
  The server enforces it: `RunService.canStart / pick / strongest` (a crew counts its strongest; a saved run and TEST POWER are always allowed), used by every start in `HubService.launch` and `flyOn`. Pads carry the attribute `Power`, the run's `End` message `power` and `locked`. The curve lives in `Worlds`, `tools/gen_worlds.py` and `tools/balance.py`: change all three.
- PLAY never picks a NOT SAFE planet: `Power.safest` steps back to the hardest one that is ready or tough (a saved run on the wanted planet stays). The picker still lets players choose NOT SAFE. After a loss there the main button of the results is UPGRADE, which opens weapons or perks in the hub.
- Gun cards (`Weapons.gunCards`, at most `GameConfig.Run.MaxGunCards`) change the shots of the gun in hand. One at level 5 plus a second one offers the gun's own evolution (`Weapons.gunEvolutions`). `Stats.gun` works the numbers out for client and server.
- The level up screen is calm on purpose: no rings, stars, toasts or stamps over the cards. The cards picked so far are shown there (YOUR CARDS), not during the fight.
- Planets 26 to 30 have their own kits, centrepieces and layouts: wheels (Carnival), tea geysers (Teapot), tubes (Lab), portals (Topsy), metronome arms (Music). Their monsters are mixes of existing ones.
- Admin: TEST POWER makes your runs as strong as each planet asks for.
- Admin: PLAY AS NEW (`server/Trial`) goes to a reserved server as a new player: empty save in memory, and no saving, leaderboards, badges, reminders, statistics or buying. MY SAVE leads back. New code that keeps or counts something about a player asks `DataService.canSave` or `Trial.is` first. In Studio it stays on the server: `DataService.pretend` puts the real save aside (that one is what gets written) and the first run starts. Attribute `Trial` = true on ServerStorage before Play does it from the start.

## Levels in a run, crews, settings
- **Levels:** `GameConfig` `xpFor`, `LevelsPerSector` (3, then the bar stays full until the next sector), `CardGap` (seconds between two card screens), `CardTime` (when it runs out, `pickFor` takes a random card of the offer). All in `RunService.addXp`, one level at a time.
- **Crews:** more players = more monsters (`SpawnPerExtraPlayer`), tougher bosses (`HpPerExtraPlayer`), tougher and harder hitting monsters (`CrewHp`, `CrewDamage`). The first planets are gentle alone (`DamageScale`), less so with friends (`DamageScaleCrew`). XP is divided by the spawn factor, so friends do not level faster.
- **Volume:** `settings.music` and `settings.sfx` are 0 to 1. Old saves had booleans, `DataService.volumes` converts them.
- **Calm music:** `client/Sound` plays the card screen's muffled music during the ride between sectors too (Bus `Trip`).
- **Sound of the ride:** `client/TripSound`, called by `SectorTrip` with the film's own clock: cues for every way in and way out, a note for every ring of light in the tunnel, a tune per kind of tunnel. A new `enter`, `leave` or `path` in `shared/Gates` needs its line there.
  Wind and pull are beds (`Sound.bed`: goes on until it is asked for with loudness 0); `SectorTrip`'s `finish` ends them, also when the film is called off. Films use `Sound.cue` (loudness, pitch, side), not `Sound.play` with a place: the camera is far away.
- **Always landscape:** `src/first/Screen` locks every device to it (`default.project.json` sets the same for the first moment). There is no portrait choice any more. The upright layouts below are still in the code, but no player gets to see them.
- **Menus upright:** a menu fills the whole screen: 700 design pixels wide, as high as the screen allows (at least 1100, `shapeNow`), its colours go on under the notch. The header shares the row of Roblox's own buttons when title, wallet and cross fit beside them (`BESIDE`), or stands below. Every page has its own layout for it (`menu.upright()`, sizes from `area.Size`). Lying it stays a window of 1100 x 500. Turning the phone builds the window and the open page again.
- **The look of the vendors:** `Menus/Stand`, for both shapes: a night sky with a beam in the item's colour and a podium (`Stand.light`, small on a card `Stand.art`), white names on a dark plate (`Stand.namePlate`). Upright guns, gadgets, heroes, style, perks, boosts, the store and quests are all `Stand.build`: stage, facts (`side`), cards three across, and a bar with the buttons at the lower edge (`deal`). The pass has only the stage (`Stand.stage`) and the bar (`Stand.dealBar`), with its two lanes between them.
- **Upright layouts:** a layout asks `UI.isUpright()` (720 x 1280 instead of 1280 x 720). The camera has its own values in `GameConfig.Camera.Upright`. The right side of the top row stands beside Roblox's buttons, the left and the middle below them (`UI.topRow`). Done: loading, tutorial, fight, upgrade cards, down card, results (`layOut` in Results), hub. Only shrunk to fit so far (`UI.atLeast`): menus, intro, flights, sector trip, reveals.
- **Testing on a phone in Studio:** set the attribute `NoSave` = true on ServerStorage first (Studio only: everybody is a new player and nothing is saved), then `StudioDeviceSimulatorService:SetDeviceAsync("iphone_13")` and a normal Play. It does not reach the windows of a multiplayer test. Remove `NoSave` afterwards.
- **Two players in Studio:** `StudioTestService:ExecuteMultiplayerTestAsync(2, {})` from the edit side, results come back through `EndTest`. The test players save under the user ids -1 and -2.

## Size of the arena and of bosses
- **Arena:** `GameConfig.Arena`, 8 tiles of 32 studs. Sector 5 (the boss) uses `BossTileSize` 26: same recipe, `Builder.fit` scales the finished layout on x and z (0.8), heights stay, the anchors are hung afterwards. Code that needs the edge takes `play` or `half` of the layout, never `Arena.PLAY_HALF`. After a change run `tools/check_layouts.py` and `check_stuck.py` for sectors 1, 2 and 5 (`EDGE` in both).
- **Final monsters:** `Bosses.Size` (1.25 of the model, hit box too), guardians `Bosses.Guardian` on top of that.
- **Number of monsters:** one share per player (`Run.SpawnPerExtraPlayer` = 1): spawn rate, surge, rings, boss helpers and the most at a time, up to `MaxEnemiesEver`. XP is divided by the same number, so levels come as fast as alone. Dens and patrols too, their coins are split. Elites and bosses stay single.

## Planets with stick and JUMP only

`GameConfig.Flow.Planets` lists them: all 50. The older recipe layouts are only used for a planet that is switched off there.

- Map: a few big rocks per sector (kind `Rock`) with treasure on top (`server/Chests`, `client/Game/Chests`). `Big.pick` chooses: sector 1 is the world's own map (`shared/Layouts/Homes`, planet 1 in `Big`), sectors 2 to 4 come from a pool of 12, sector 5 from 4 boss maps.
- Look: `shared/Blocks` says per world what the rocks are made of (`rocks.py`: stone, `rocks2.py`: cake, ice, built) and their colours. They must stand out from the ground.
- Rocks that break: `shared/Brittle` picks them with the map (about three, never one that a rock, cable, ramp or chest depends on, and adds some on open ground), `server/Breaking` wears them out: heroes standing on them, shots, landings and slams. It sends `Chip` (id, wear, place of the hit), `ArenaView.chip` adds cracks in three stages (`ArenaGear.cracks`), then `Platform` as for every sinking platform, but it stays broken until the next sector (`Arena.drop`). Shots end in these rocks. Nothing wears in the tutorial and while the gates are open. Numbers: `GameConfig.Brittle`.
- Planet 1 is built from the grey stone kit `gardens_stone.py`; `gardens_env.py`, the old meadow, is not used any more.
- After a change to a map run `tools/check_layouts.py` and `tools/check_stuck.py` for all sectors: both must say 0.
- Climbing: run into a rock (`Parkour`, move `Scale`). JUMP in the air is the double jump; dash and slam are only on their own button.
- `client/Game/Autopilot` presses the rest: a swing when the hero goes under it, GADGET, HOOK. Those buttons and keys are off there (`Hud`, `Input`). ULT keeps its button and key and is only ever fired by the player. The hub swings work the same way (`HubSwing`).
- Camera: third person, low behind the hero (`Flow.Camera`), never first person. `Game/CameraMoves` turns it by itself (`Flow.Camera.Turn`): after the hero, and to the boss or the open gate while there is one. By hand too: right mouse button, a finger on the right side, the right stick. Every move has its own picture: close on climbs and rocks, wide on ropes and zips, steep for a slam; not without SCREEN SHAKE. It comes closer instead of going through the landmark and looks over the fence from outside. Lower for the gate and the boss (`CameraRig.setShow`), wider when the boss is on the near side (`Flow.Camera.Near`). An arrow at the edge points to a boss out of sight (`FrenzyHud`). Rocks in front of the hero turn clear (`ArenaView.seeThrough`).
- Regular monsters have `Flow.Health` times the health, so they live long enough to climb: `First` on planets 1 and 2, `Later` after that.
