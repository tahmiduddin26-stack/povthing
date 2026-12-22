# Everything that is not a monster

Same kit, same look, same work loop as `BRIEF.md` (read it first; the parts about eyes and legs only matter for people).
Model names must be unique across the whole game, so every name starts with the prefix given here.
All sizes are studs. Models stand on Z = 0 and face +Y. The player is 5 studs tall and seen from a high camera, so
**tops matter most**: put the design on the top faces.

Previews are framed per model, so check real sizes in the numbers, not the picture.

## World kits: script `<set>_env.py`, 14 models per world, prefix = world name (Gardens, Sands, Docks, Neon, Molten, Hollow, Candy, Reef, Diner, Cosmos)
Players jump between these while the floor floods with monsters. Tops must be **flat and level** where players stand,
readable at a glance, brighter than the ground, and never look like a monster.

| Name | Size (X, Y, Z) | Tris | Notes |
|---|---|---|---|
| `<W>Tile` | 32 x 32 x 2, flat top exactly at Z = 2 | 300 | `res=1024`. Ground slab, repeated in a grid and turned by quarter turns, so all 4 edges must look the same. Calm and darker than monsters and platforms. Raise `ts` (4 to 8) so the pattern is not huge. Low raised detail under 0.3 only |
| `<W>Wall` | 16 x 5 x 9 | 500 | Arena border, repeated side by side along X |
| `<W>Cap` | 12 x 12 x 3, flat top at Z = 3 | 500 | Standing top of a pillar. Its underside sits on Column |
| `<W>Column` | 9 x 9 x 8 | 250 | Stacks on itself vertically without a visible break: same outline top and bottom |
| `<W>Tower` | 14 x 14 x 6, flat top at Z = 6 | 800 | Landmark top for the tallest pillar, its rim or corners decorated, middle clear |
| `<W>Bouncer` | 8 x 8 x 3 | 500 | Launch pad. Pieces Body and Extra (the springy pad, joint at its base centre) |
| `<W>Mover` | 12 x 8 x 2, flat top at Z = 2 | 400 | Sliding platform, arrows or wheels hint at movement |
| `<W>Crumble` | 8 x 8 x 2, flat top at Z = 2 | 350 | Looks obviously cracked and about to break |
| `<W>Cannon` | about 7 x 9 x 7 | 800 | Player launcher. Pieces Body (base) and Head (barrel big enough to stand in, joint at its pivot) |
| `<W>Prop...` x 5 | 3 to 12 tall | 500 | Five different decorations, e.g. `GardensPropFlowerpot`. One tall (10+), two medium, two low |

## Gear: `heroes.py`, `arsenal.py`, `loot.py`

**heroes.py**, prefix `Hero`, 10 outfits worn over the player's own avatar, 1400 tris each. Call `m.mannequin()` first: it shows a grey avatar
in previews. Pieces: Head = hat or helmet (joint 0, 0, 4), Body = chest and back item (joint 0, 0, 3), ArmL/ArmR = shoulder pad or glove
(joint -1.5 / 1.5, 0, 3.7), LegL/LegR = boots (joint -0.5 / 0.5, 0, 2). Parts must sit just outside the grey body (0.05 to 0.15 clear, no gaps, no
grey poking through) and leave the face visible from the front. The hat and the back item are what the camera sees: make them big and different.
HeroRookie (orange cadet cap, bubble backpack), HeroSlammer (knight helm with plume, shield on back), HeroVolt (goggles, coil hat, battery pack),
HeroFrostine (fur hood, crystal antlers), HeroKaboom (blast helmet, two rockets on back), HeroShade (ninja hood and long scarf, giant star on back),
HeroDisco (huge headphones, speaker backpack), HeroNova (star crown, small cosmic wings), HeroChomp (chef hat, giant fork and spoon crossed on back),
HeroFang (wears a furry purple monster as a hood with teeth over the brow, tail on back).

**arsenal.py**, 800 tris each. Guns: toy blasters, chunky, no realistic firearms. Muzzle points +Y, lowest point on Z = 0, about 3 to 5 long. Set the Body
joint to the centre of the grip. GunPopper (pistol), GunScatter (wide funnel blaster), GunBuzz (rapid blaster with bee stripes), GunRanger (long lens rifle),
GunBoomtube (rocket launcher), GunZapcoil (coil gun), GunFrostray (ice ray dish), GunStarcannon (gold star cannon, the premium one).
Ability objects, 300 to 700 tris: ArmOrbitSaw (lies flat), ArmTurret (Body and Head), ArmStrikeRocket (nose down), ArmSpikeTrap, ArmBoomerang (lies flat), ArmGooGrenade,
ArmDrone (Body, WingL, WingR), ArmTotem (thunder totem), ArmFrostOrb, ArmBlackHole.

**loot.py**, tiny and very bright, seen in hundreds, so 60 to 200 tris: LootGemSmall (green), LootGemMedium (blue), LootGemLarge (violet), LootGemBoss (red-gold cluster),
LootCoin (lies tilted, readable from above), LootCoinPile, LootHeart, LootMagnet, LootBomb, LootStar, LootPotion, LootKey. Then 600 to 900 tris: LootSkyCrate (parachute crate,
Body and Head = lid), LootChestWood, LootChestGold, LootChestCosmic (all Body and Head = lid, joint at the back hinge), LootGift, LootTrophy.

## Hub: `npcs.py`, `hubbase.py`, `hubshops.py`
The hub is a floating rooftop base high above a sea of monsters. Comic-arcade style: navy, cream, hot orange, with teal and yellow accents.

**npcs.py**, prefix `Npc`, 2600 tris, `res=1024`. Six people built like Roblox avatars (blocky, about 5.5 studs, bigger heads), full outfits, big readable faces, friendly.
Pieces Head, Body, ArmL, ArmR, LegL, LegR, plus Extra or Tail for a hand prop. Relaxed arms.
NpcSarge (weapons master: orange flight jacket, eyepatch goggles, moustache, wrench), NpcMadame (heroes: tall purple mutation scientist, monster-fur collar, wild two-tone hair),
NpcFizz (perks: round lab coat doctor with bubbling flask backpack), NpcPip (guide: small scout with giant map backpack, big hat, pointing arm),
NpcVex (store: showman vendor, striped waistcoat, tall hat with price tags, tray of goods), NpcTally (index: librarian with monster-book, big round glasses, jar with a tiny slime).

**hubbase.py**, prefix `Hub`: HubTile (32 x 32 x 2, same rules as a world tile), HubEdge (16 x 3 x 4 railing), HubDropPad (16 x 16 x 1.5, round launch pad with a big arrow, Body and Extra = glowing ring),
HubDropPod (capsule players dive in, 7 tall), HubGate (arch, 24 wide, 16 tall, room for a sign), HubFountain (monster statue fountain, 14 wide, 12 tall), HubLamp (9 tall), HubBench, HubPlanter,
HubSign (arrow signpost), HubTrampoline (10 x 10 x 3, Body and Extra), HubDummy (training dummy shaped like a silly monster, Body and Head), HubBoard (leaderboard frame, 14 wide, 11 tall, flat blank front face), HubAntenna (16 tall), HubBlimp (30 long, floats, hangs a blank banner).

**hubshops.py**, prefix `Shop`, 2200 tris, `res=1024`, about 16 wide x 10 deep x 13 tall, counter in front, open middle for an NPC to stand in, blank sign panel on top (text is added in the game), and a roof silhouette that says what it is:
ShopWeapons (giant blaster on the roof), ShopHeroes (mutation chambers with coloured liquid), ShopPerks (giant bubbling flask), ShopStore (striped arcade tent with a huge coin), ShopIndex (giant open monster book), ShopRewards (daily chest on a round pedestal under a canopy), ShopPass (track of steps with trophies).

## Holes (added 22 Dec, after the kit fix)

Roblox does not draw the back of a face, so an inside-out or missing face lets players look into the model. Previews now hide back faces too.
After the final bakes run `py -3 run.py check_holes.py <set>` (seconds). Anything it lists above 0.3% from the game view needs a look: rebake first
(the kit fixed most causes), then close the open shape (give tubes, rings and cups a wall thickness or a cap).

## 15 more world kits (22 Dec): one script per world, `<name>_env.py`, same 14 models and the same table as "World kits" above
Each must look like **its own planet**, never a recolour of its older sibling. Platforms (Cap, Tower, Mover, Crumble) must stand out from the Tile at a glance and from the monsters living there.
Start from the helpers of the closest finished `_env.py` (copy what you need into your own file; do not import it, do not edit it). `Tile` main colour is given as ground.
| World | Look | Ground | Monsters there |
|---|---|---|---|
| Shroom | moon of giant glowing mushrooms, spotted caps as platforms, spores | violet 5A3A8C | gardens |
| Honey | honeycomb hexagons, wax, dripping honey, beekeeper wood and jars | amber C07818 | gardens |
| Lagoon | sunny beach, sand and turquoise water, surfboards, palms, tiki | sand E2C07A | reef |
| Bone | canyon of giant fossils, ribs, skulls (friendly dinosaur), red rock | red brown 8C5A44 | sands |
| Glacier | huge blue ice crystals, aurora colours, snow rims | ice blue 4C8CC8 | docks |
| Cocoa | chocolate blocks, wafers, caramel rivers, cocoa beans, foil wrappers | chocolate 6A3A22 | candy |
| Arcade | pinball and arcade parts, pixels, bumpers, joysticks, tokens | navy 2C2C68 | neon |
| Picnic | giant picnic: chequered blanket, basket, jam jars, plates, cutlery, ants' view | grass 4E9A48 | diner |
| Swamp | witch swamp: crooked wood, lily pads, bubbling green brew, lanterns | dark green 34503A | hollow |
| Wreck | shipwreck beach: masts, crates, anchors, treasure, sails | wet sand B89A68 | docks |
| Sundae | ice cream mountains: scoops, waffle cones, sprinkles, wafers, cherries | pink cream C88CB8 | candy |
| Forge | black glass and gold smithy: gears, chains, red molten channels | near black 38283C | molten |
| Sunken | drowned city: marble columns, domes, mosaics, glowing pearls, seaweed | deep blue 285C94 | reef |
| Jungle | alien plants: spiral vines, glowing pods, giant eyeball flowers, teal leaves | teal green 1E6A58 | cosmos |
| Station | space station: white and orange panels, hatches, antennas, solar panels, cables | steel 40486C | cosmos |

## Planet globes: `globes.py`, 25 models `Globe<World>` (all 25 names from src/shared/Worlds.luau), 2200 tris, `res=1024`
Little toy planets like in Super Mario Galaxy: a ball of radius about 34 centred on (0, 0, 40), ground pattern and colour of that world, with 8 to 14 oversized landmarks of the world
standing out all around it (radius up to 40), so its outline alone tells you which world it is. A cloud ring, ice cap, ring of rocks or similar where it fits. Seen from every side, most from the front and a little above.

## Pack show: `packshow.py`, 1 model
`PackCrate`: LootSkyCrate broken into 9 pieces (floor, four torn walls, four posts), same size and place, for the burst in client/PackShow. Without it plain boards fly.
