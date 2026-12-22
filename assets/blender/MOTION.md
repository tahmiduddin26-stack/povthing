# How the models move (for the animation code)

Pieces swing around `joint` and ride on `parent` (see `src/shared/Rigs.luau`). Only exceptions and special cases are listed.
Angles about X are the same in Blender and Roblox: positive swings an arm or leg forward and closes a Jaw, negative opens it.
Walking: swing legs 20 to 25 degrees (bosses at most 15) and lift the body so the lower foot stays on the floor. At 35 degrees
feet sink 0.2 to 0.6 studs on regulars and 1.15 on Chompzilla. The toe or heel tips down while the leg lifts,
so lift the body by reach * sin(angle) - length * (1 - cos(angle)), reach = joint to toe or heel along Z, length = joint to sole. This is an upper bound from the bounding box.
Default: LegL/LegR walk, WingL/WingR flap, Jaw opens downwards and rides on Head, no legs = hop.

## docks
- FrostWrecker: Extra is trunk and wrecking ball, rides on Head.
- Skidder: slides on its belly. Tail is both feet.
- Icicler: hops. Barnaclunk: LegL/R are tentacles.
- CaptainBrrr: beard is part of Jaw, hat and tusks part of Head, Tail is the coat tails.

## molten
- Magmaw: ArmL/ArmR are the side jaws, ride on Head. No arm slam. The lava pool is part of Body, so do not tilt or bob Body.
- Candlewick: hops. EmberBat: flies.

## reef
- Krakhan: WingL/WingR are side tentacles, not wings. Not a flyer. All arms and legs are tentacles, wave them.
- Clampjaw: Jaw is the UPPER shell, hinged at the back, modelled wide open (80 degrees). Snaps by rotating forward and down. Hops.
- Jellyzap: floats, ArmL/R and LegL/R are tentacles. Add hover height.
- Kelpie: floats, ArmL/R are fins. Eelectric: slithers, ArmL/R are lightning bolts.
- Turtank: Extra is a cannon that can swivel.

## cosmos
- Blorbit, Gravitron, Nebulord: Extra is a tilted ring or planet that can spin.
- Moonmunch: Extra is the nightcap. Meteormite: Tail is flames.
- Voidling: floats. Squidoid: LegL/R are three tentacles each. Astrobug: legs per side share pieces, scuttles.

## neon
- Dumpstron: Head is the lid with the eyes. It opens like a mouth, a nod reads as a bite.
- Scootron: one wheel, no legs. Leans and rolls. Dronee: flies, WingL/R are rotor arms (tilt, do not flap).
- Cablecoil: slithers, Tail is the coil end. Forkliftor: LegL/R and LegBL/BR are wheels (spin, do not swing), fork tusks are on Jaw and lift with it.
- Vendzilla: Tail is the power cord.

## hollow
- Spookle: floats, Jaw is the tongue. Grimgrave: floats, no legs. Crowbones, Batbrat: fly.
- Pumpkrawl: two vine legs per piece, scuttles.
- CountGourdula: WingL/WingR are the cape halves, not a flyer. Sway them slowly.

## sands
- Sandworm: Head is the neck and maw, sways and lunges out of the mound. No legs, the mound stays on the floor.
- Urnaconda: hops in its urn. Scarab: LegL/R are three legs each, scuttles. Vulch: flies.
- PharaohPinch: ArmL/R are pincers, Tail is the stinger, legs scuttle. About 19 wide and 25 long, needs a generous hitbox.

## diner
- Grillgantua: mouth is modelled open, no Jaw. To bite, swing Head about X so the front of the lid drops (up to about 35 degrees, untested). LegL/R and LegBL/BR are wheels.
- Burgrrr: Jaw is the lower bun, open it 15 degrees at most. Eggsplode: Head is only the loose shell cap. Pizzaptor: flies.

## gardens
- Gloopling, Snailrod, MamaGloop: no legs. Gloopling hops and squashes, the other two glide.
- MamaGloop: Extra is the baby in the flower crown, small bob or turn only.
- Buzzer: flies, Tail is abdomen and stinger. HedgeHulk: fists rest on the ground, lift them with the arms.
- Chompzilla: Jaw is modelled 61 degrees open. Bite by closing 35 degrees (45 is the hard limit, the tongue cuts the lid at 50). Never open more than 5 degrees wider, leaves show through the mouth. Head: turn at most 10 with the jaw at rest, 20 once it is 25 closed. Tip the head down only with the jaw about 30 closed.
- Buzzer: wings 35 up, at most 30 down. Thornback: diagonal leg pairs, bites with a lunge (no jaw piece).

## candy
- KingCavity: Extra is the middle cake tier with the mouth, everything above rides on it. Wobble Extra and Head by a few degrees only. Candy cane belongs to ArmR, so the hitbox should be smaller than the 16.5 wide bounds.
- KingCavity, Jawbreaker: Jaw is modelled at rest. Only swing it open, about 15 degrees, never past rest the other way.
- GummyGrub: hops, Tail swings sideways. Licorash: two legs per piece, scuttles.
- Popsicrush: no Head piece, club belongs to ArmR.
- Licorash: turn the leg pieces about the UP axis, 12 degrees at most, plus 10 of lift on the pair moving forward (LegL + LegBR, then LegR + LegBL). Never swing them forward and back.
- Cottonfang: trots with the same pairs, 20 degrees at most. Donutty, Cupquake: legs to 25. KingCavity: jaw 12, legs 15.
- Gingerbrute, Popsicrush, ChocoChunk: arms can go up to 130 for a slam. KingCavity too, but his cane turns upside down past 90.

## neon and hollow, after review
- All jaws in both sets: swing from rest to open only, never past closed.
- Forkliftor: fork (Jaw) lift 15 at most, lower 25. Wheels spin freely. Dronee: tilt rotor arms 15 at most. Scootron: Head turn 20 reads as steering.
- Dumpstron: Head hinges at the back only, 30 down is a bite, 20 up is wide open. Turn the whole model to look around.
- ArcadeAce: legs 25. Zapcan: shake the bolt arms. Vendzilla: legs and arms up to 35, sway the Tail 25.
- Spookle: flick the Jaw (tongue) up and out, never down. Arms about 20.
- Pumpkrawl, Cauldrab: turn leg pieces about the UP axis with a small lift. Cauldrab goes sideways, claws raise and snap.
- Hexhat: feet are hidden, needs body bob and side tilt. Grimgrave: ArmR slashes the scythe, ArmL only sways the lantern.
- CountGourdula: cape halves 10 to 15 outwards, jaw 25 at most.

## reef, after review
- Clampjaw: Jaw is the upper shell, snap it shut 30 degrees at most (touches the eyelid at 35).
- Krakhan: arms slam 35 forward, 15 back at most. Sweep the other tentacles sideways about the UP axis (up and down 10 at most). Head 10. Do not lift LegL while the jaw is wide open.
- Jellyzap: legs 20 at most, waved out of step. Anglerfright: jaw opens 25 more, never closes past 10.
- Eelectric: jaw only opens, arms (bolts) small flicks. Kelpie, Pufferpop: flutter the side fins.
- Krabkrush: scuttles sideways, ArmR slams 35. Turtank: cannon (Extra) swivel is untested, coral towers stand close.

## diner, after review (negative X opens a jaw or nods the head down, positive lifts)
- Grillgantua: Head X -35 bites shut, +10 opens, turns 8 at most. Do not spin the wheel legs, swing 10 to 15. Arms raise 60 for a slam, Tail sways 15.
- Burgrrr, Nachomp: mouth is modelled open, bite with Jaw +20. Open 15 (Burgrrr, legs still) or 10 (Nachomp) at most.
- Ramenace: legs turn about UP by 18 or swing 12, Head +12 opens the mouth, -12 bites. Tacosaur: Jaw closes at +12, opens 20 at most.
- Pizzaptor: flap from 45 down to 20 up, Jaw closes at +20. Eggsplode: Head (shell cap) tilts 20 any way or pops up.
- Fizzler: short quick steps. Hotdoggo: diagonal trot, rock the body.

## gardens, after review
- Gloopling, MamaGloop, Snailrod: hollow underside and no legs, so keep hops low. MamaGloop Extra is the baby in the crown.
- Chompzilla: jaws modelled about 61 degrees open, a full snap shut is untested. Jaw follows Head.

## candy, after review
- KingCavity, Jawbreaker: jaws open 15 at most. The club (Popsicrush) and cane (KingCavity) move with ArmR.

## sands, after review
- DuneDog, Scarab, PharaohPinch: diagonal pairs or quick scuttle. Scarab legs 20 to 25. DuneDog attacks with a full body lunge.
- Headstone: legs 25 at most, slams with the arms. Bonelet: fast scamper, tail wags about UP. Wrapshot: shuffle, arms out.
- Sandworm: no legs, no hop. Head turns 20, leans 20, lunges 25 forward. Urnaconda: hops in its urn, Head 15 forward at most.
- GoldenGuardian: slow stomp, Jaw opens 25, Head turns under 20.
- PharaohPinch: Tail 15 forward at most (hits its own face at 20). Wind up backwards or sweep 25 sideways.
- Cactoid: alternate punches, small bounce. Vulch: flaps 35 both ways.

## docks, cosmos, molten, after review (Jaw X negative opens, never close past rest)
- Everyone: small back swing, larger forward lift, raise the body mid-step (toes dip into the floor otherwise).
- docks: Skidder Tail is both feet (paddle 20). Snowbrute back swing 15. Crabberg legs turn about UP 12 to 15, claws only lift. Barnaclunk legs 15. Sharkle Jaw 18, 25 for a bite.
- docks: FrostWrecker paces (same side legs together), Extra is the wrecking ball: 35 forward, 10 back; tusks reach y = 8. Anchorfin ArmR never swings back (0 to 10 walking, lift and slam). CaptainBrrr legs 15, ArmR back 15, Jaw 25.
- cosmos: legs pitch 15 at most on Nebulord, Brainbeast, Astrobug, Squidoid, Crystalisk. Astrobug pairs LegL with LegBR. Meteormite Tail is a flame crest (10, size pulse).
- cosmos spin axes for Extra: Blorbit (0.15, 0.96, -0.24), Gravitron (0.27, 0.84, -0.47), Nebulord (0.10, 0.96, -0.28, slow or rocking). Moonmunch Extra stays fixed. Nebulord walks, wings 25 up and 20 down.
- molten: Magmaw side jaws ArmL/ArmR open about Y (+25 / -25) with Jaw X -25, bite -15 / +15 with Jaw +15. Slide only, never hop or tilt.
- molten: LavaLobber hops, both legs kick 0 to -35. Scorchpup paces. ObsidianKnight chops with ArmR 35. MagmaGolem Head 10. Anvilhead Jaw 15. CinderImp Tail -15 to +25. EmberBat flaps 35, not 45.
