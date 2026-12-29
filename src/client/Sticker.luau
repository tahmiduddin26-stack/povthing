--!strict
-- The bouncing sticker that says why the hub is worth a visit: a free reward is waiting, or they can pay for something that
-- makes them stronger. It only ever says what is true. On the HUB button of the results, and over the right stand in the hub.
--   news(profile?) -> News?                 what to say and which stand has it
--   stick(parent, props) -> show(News?)     the sticker itself

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Menus = require(script.Parent.Menus)
local State = require(script.Parent.State)
local UI = require(script.Parent.UI)
local Economy = require(ReplicatedStorage.Shared.Economy)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

export type News = { text: string, menu: string }

local SIZE, HEIGHT = 26, 40
local BEAT = 0.45 -- seconds up, and as long down

local Sticker = {}

-- the first menu with something they can pay for that makes them stronger
function Sticker.upgrade(profile: any): string?
	local level = profile.guns[profile.gun] or 1
	if level < Weapons.GUN_LEVELS and profile.coins >= Weapons.gunUpgradeCost(Weapons.gunById[profile.gun], level) then
		return "Weapons"
	end
	for _, perk in Weapons.perks do
		local has = profile.perks[perk.id] or 0
		if has < perk.max and profile.coins >= Economy.perkCost(perk, has) then
			return "Perks"
		end
	end
	return nil
end

-- a gun or a hero for coins that they do not have yet
local function newThing(profile: any): News?
	for _, gun in Weapons.guns do
		if gun.coins > 0 and not profile.guns[gun.id] and profile.coins >= gun.coins then
			return { text = "NEW GUN!", menu = "Weapons" }
		end
	end
	for _, hero in Weapons.heroes do
		if hero.coins > 0 and not profile.heroes[hero.id] and profile.coins >= hero.coins then
			return { text = "NEW HERO!", menu = "Heroes" }
		end
	end
	return nil
end

function Sticker.news(profile: any?): News?
	if not profile then
		return nil
	end
	local waiting = Menus.ready("Rewards")
	if waiting > 0 then
		local streak = Economy.nextStreak(profile.daily.streak, profile.daily.last, Menus.today())
		local gun = streak ~= nil and Economy.dailyReward(math.max(streak, 1), profile.guns).gun ~= nil
		return { text = if gun and waiting == 1 then "FREE GUN!" else "FREE COINS!", menu = "Rewards" }
	end
	local menu = Sticker.upgrade(profile)
	return if menu then { text = "UPGRADE!", menu = menu } else newThing(profile)
end

function Sticker.stick(parent: Instance, props: { [string]: any }?): (News?) -> ()
	local C = UI.Colors
	local holder = UI.new("Frame", {
		Name = "Sticker",
		AnchorPoint = Vector2.new(0.5, 0.5),
		BackgroundTransparency = 1,
		Rotation = -5,
		Visible = false,
		ZIndex = 12,
	})
	for key, value in props or {} do
		(holder :: any)[key] = value
	end
	UI.new("Frame", {
		Name = "Box",
		Size = UDim2.fromScale(1, 1),
		BackgroundColor3 = C.Pink,
		Parent = holder,
	}, { UI.cut(12), UI.stroke(4, C.Line) })
	local label =
		UI.label({ TextSize = SIZE, Role = "title", Stroke = 3, Color = C.White, Fit = false, Size = UDim2.fromScale(1, 1), ZIndex = 2, Parent = holder })
	local scale = UI.new("UIScale", { Parent = holder })
	holder.Parent = parent
	local bounce: Tween? = nil
	return function(news: News?)
		holder.Visible = news ~= nil
		if not news then
			if bounce then
				bounce:Cancel()
				bounce = nil
			end
			return
		end
		if label.Text ~= news.text then
			label.Text = news.text
			holder.Size = UDim2.fromOffset(UI.textWidth(news.text, SIZE, "title") + 30, HEIGHT)
		end
		if not bounce and not UI.still() then
			local info = TweenInfo.new(BEAT, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut, -1, true)
			local tween = TweenService:Create(scale, info, { Scale = 1.14 })
			tween:Play()
			bounce = tween
		end
	end
end

-- keeps a sticker true for as long as `holds` says so: rewards get ready while they look
function Sticker.keep(show: (News?) -> (), holds: () -> boolean)
	task.spawn(function()
		while holds() do
			show(Sticker.news(State.profile))
			task.wait(0.5)
		end
	end)
end

return Sticker
