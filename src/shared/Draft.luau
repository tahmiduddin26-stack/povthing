--!strict
-- Which cards a player is offered at a level-up.

local GameConfig = require(script.Parent.GameConfig)
local Weapons = require(script.Parent.Weapons)

export type Card = { id: string, kind: string, level: number, title: string, blurb: string, legendary: boolean?, model: string? }

local Draft = {}
local R = GameConfig.Run

local function owned(cards: { [string]: number }, list: { any }): number
	local n = 0
	for _, item in list do
		if (cards[item.id] or 0) > 0 then
			n += 1
		end
	end
	return n
end

-- the chance of a legendary card. `opened` = card breaks so far, `dry` = how many of them since the last one
function Draft.legendaryChance(cards: { [string]: number }, opened: number, dry: number): number
	local L = GameConfig.Legendary
	local have = owned(cards, Weapons.legendaries)
	if opened < L.From or have >= L.Most then
		return 0
	end
	return if dry >= L.Sure then 1 else L.Chance + L.Pity * dry
end

function Draft.legendary(cards: { [string]: number }, rng: Random): Card?
	local left = {}
	for _, l in Weapons.legendaries do
		if not cards[l.id] then
			table.insert(left, l)
		end
	end
	if #left == 0 then
		return nil
	end
	local l = left[rng:NextInteger(1, #left)]
	return { id = l.id, kind = "legendary", level = 1, title = l.title, blurb = l.blurb, legendary = true }
end

-- `rare` = a legendary card that takes one of the places. `gun` = the gun in the player's hands
function Draft.offer(cards: { [string]: number }, places: number, rng: Random, gun: string, rare: Card?): { Card }
	local count = if rare then places - 1 else places
	local evolves: { Card } = {}
	local pool: { { card: Card, weight: number } } = {}
	local abilities, passives = owned(cards, Weapons.abilities), owned(cards, Weapons.passives)

	for _, a in Weapons.abilities do
		local level = cards[a.id] or 0
		if level >= R.MaxCardLevel then
			if (cards[a.partner] or 0) > 0 and not cards[a.id .. "!"] then
				table.insert(evolves, { id = a.id .. "!", kind = "evolve", level = 1, title = a.evolved, blurb = a.evolvedBlurb })
			end
		elseif level > 0 or abilities < R.MaxAbilities then
			local weight = if level > 0 then 1.7 elseif abilities < 2 then 2.4 else 1
			table.insert(pool, { card = { id = a.id, kind = "ability", level = level + 1, title = a.title, blurb = a.blurb }, weight = weight })
		end
	end
	for _, p in Weapons.passives do
		local level = cards[p.id] or 0
		if level < R.MaxCardLevel and (level > 0 or passives < R.MaxPassives) then
			local weight = if abilities == 0 then 0.35 else 1
			for _, a in Weapons.abilities do
				if a.partner == p.id and level == 0 and (cards[a.id] or 0) >= 3 then
					weight = 2 -- the missing half of an evolution
				end
			end
			table.insert(pool, { card = { id = p.id, kind = "passive", level = level + 1, title = p.title, blurb = p.blurb }, weight = weight })
		end
	end
	local guns, ripe = owned(cards, Weapons.gunCards), false
	local kind = Weapons.gunById[gun].kind
	for _, g in Weapons.gunCards do
		local level = cards[g.id] or 0
		ripe = ripe or level >= R.MaxCardLevel
		if level < R.MaxCardLevel and (level > 0 or guns < R.MaxGunCards) then
			local weight = if level > 0 then 1.4 elseif guns == 0 then 1.3 else 0.8
			local blurb = g.blurbs and g.blurbs[kind] or g.blurb
			table.insert(pool, { card = { id = g.id, kind = "gun", level = level + 1, title = g.title, blurb = blurb }, weight = weight })
		end
	end
	local best = Weapons.gunEvolutions[gun]
	if best and ripe and guns >= 2 and not cards[Weapons.GUN_EVOLVED] then
		table.insert(evolves, { id = Weapons.GUN_EVOLVED, kind = "evolve", level = 1, title = best.title, blurb = best.blurb, model = gun })
	end

	local out: { Card } = {}
	for _, e in evolves do
		if #out < count then
			table.insert(out, e)
		end
	end
	while #out < count and #pool > 0 do
		local total = 0
		for _, item in pool do
			total += item.weight
		end
		local roll = rng:NextNumber() * total
		for i, item in pool do
			roll -= item.weight
			if roll <= 0 or i == #pool then
				table.insert(out, item.card)
				table.remove(pool, i)
				break
			end
		end
	end
	if #out == 0 then
		table.insert(out, { id = "Heal", kind = "heal", level = 1, title = "PIZZA PARTY", blurb = "HEALS HALF YOUR HEALTH" })
	end
	if rare then
		table.insert(out, math.min(2, #out + 1), rare)
	end
	return out
end

return Draft
