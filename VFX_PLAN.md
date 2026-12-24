# BIGGER VFX PLAN

The timing rules stay the ones in VFX.md (tell, gather, hold, hit, echo, settle; goo and toys; three tones; at most one accent).

## Why the effects still look small
Almost every effect is made of flat particles and plain parts, with 4 textures of our own. Bigger numbers of the same pieces would only add noise.
The step up is new shapes and new animated textures, made in Blender.

## 1. The Blender kit (build first, everything else uses it)

| Meshes (low poly, painted, tinted in game) | Used by |
|---|---|
| Goo splash crown, goo pillar | kills of elites and bosses, spawns, ultimates |
| Shockwave ring with a thick lip, ground crack disc | slam, quake, boss landing |
| Slash crescent, spiral ribbon | saws, boomerang, hook swing, dash |
| Ice spikes, rock spikes, candy shards | freeze, quake, traps |
| Meteor, lightning fork, vortex funnel | meteor, storm, black hole |

| Flipbooks (rendered in Blender, 4 x 4 frames) | Used by |
|---|---|
| Goo splat, toon explosion, smoke puff | every blast |
| Electric arc, frost burst, fire lick | the three elements |
| Impact star, speed swirl | hits, launches |

About 14 meshes and 8 flipbooks, uploaded to the group the same way as the models.

## 2. Waves

| Wave | What gets bigger | Why this order |
|---|---|---|
| 1 | The 10 ultimates, each with its own mesh, floor mark and camera beat | pressed on purpose and watched |
| 2 | The 8 guns (own muzzle, shot and impact) and 10 abilities (a clear look for each level, a showpiece at max level) | on screen all the time |
| 3 | Monsters: ways of arriving (burst from the floor, drop as goo, climb over the edge), ways of dying by element, boss entrance, phase change and death | makes the horde feel alive |
| 4 | Parkour and hook: rope, swing arcs, launch rings, chain counter bursts, speed swirl | goes with the new swing points |
| 5 | Planets: weather and air for each family of planets, an arrival shot, something alive in the distance | stops planets feeling alike |
| 6 | Hub and menus: fountain, portal, stall idles, level and pass moments | polish |

## Budgets
- One shared pool and one quality switch. Phones get fewer pieces, never a missing warning or hit.
- Own effects in full, team mates' one step lower.
- At most one "event" effect at a time; a second one plays short.
- Target: 60 fps with 150 monsters and 4 players on a phone. Measured after every wave; a wave is not done until it holds.
- No more than three bright full screen flashes a second. LESS FLASHING and SHAKE stay honoured.

## How each wave is checked
FxPreview shows an effect without earning it (Studio only). Capture the hit frame, then 0.1 s and 0.5 s later, on desktop and phone size.
