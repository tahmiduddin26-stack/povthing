--!strict
-- INVITE FRIENDS: the hero that waits, a place for every friend, what a friend has to do, and one button: invite, or take the hero.
-- The rules stand in GameConfig.Invite, server/InviteService counts. On a phone held upright the hero stands on top.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local PlayPage = require(script.Parent.Play)
local UI = require(script.Parent.Parent.UI)
local GameConfig = require(ReplicatedStorage.Shared.GameConfig)
local Weapons = require(ReplicatedStorage.Shared.Weapons)

local C = UI.Colors
local CENTER = Vector2.new(0.5, 0.5)
local I = GameConfig.Invite
local HERO = Weapons.heroById[I.Hero]
local STAGE, GAP = 350, 20 -- lying: the hero on the left
local STAGE_TALL = 420
local LOOK_EVERY = 15

local Page = { title = "FRIENDS" }

function Page.ready(_: any, profile: any): number
	return if not profile.friends.claimed and profile.friends.count >= I.Friends then 1 else 0
end

local function buildStage(menu: any, area: Frame, size: Vector2): TextLabel
	local stage = UI.panel({
		Name = "Stage",
		Color = UI.tint(HERO.color),
		Size = UDim2.fromOffset(size.X, size.Y),
		Parent = area,
	})
	UI.rays(stage, C.White, math.min(size.X, size.Y) * 0.72, { Position = UDim2.fromScale(0.5, 0.5), ImageTransparency = 0.3 })
	UI.label({
		Text = HERO.title,
		TextSize = 48,
		Role = "title",
		Tone = "strong",
		Position = UDim2.fromOffset(10, 10),
		Size = UDim2.new(1, -20, 0, 52),
		ZIndex = 4,
		Parent = stage,
	})
	local _, set = menu.model({
		AnchorPoint = CENTER,
		Position = UDim2.new(0.5, 0, 0.5, 4),
		Size = UDim2.fromOffset(280, size.Y - 130),
		Parent = stage,
	})
	set(HERO.id)
	return UI.label({
		TextSize = 34,
		Role = "title",
		Tone = "good",
		AnchorPoint = Vector2.new(0, 1),
		Position = UDim2.new(0, 10, 1, -10),
		Size = UDim2.new(1, -20, 0, 42),
		ZIndex = 4,
		Parent = stage,
	})
end

-- one place per friend, returns what fills them
local function buildPlaces(parent: Frame, wide: number, high: number): (number) -> ()
	local gap = 12
	local width = (wide - gap * (I.Friends - 1)) / I.Friends
	local places: { { panel: Frame, icon: ImageLabel, word: TextLabel } } = {}
	for i = 1, I.Friends do
		local panel = UI.panel({
			Name = `Friend{i}`,
			Position = UDim2.fromOffset((i - 1) * (width + gap), 0),
			Size = UDim2.fromOffset(width, high),
			Cut = 16,
			Parent = parent,
		})
		places[i] = {
			panel = panel,
			icon = UI.icon("person", 66, { AnchorPoint = CENTER, Position = UDim2.new(0.5, 0, 0, 44), Parent = panel }),
			word = UI.label({
				TextSize = 26,
				Role = "title",
				Position = UDim2.new(0, 4, 1, -36),
				Size = UDim2.new(1, -8, 0, 30),
				Parent = panel,
			}),
		}
	end
	return function(n: number)
		local theme = UI.themeOf(parent) :: UI.Theme
		for i, place in places do
			local there = i <= n
			place.panel.BackgroundColor3 = if there then UI.tint(C.Green) else theme.card
			place.icon.ImageTransparency = if there then 0 else 0.65
			place.word.Text = if there then "DONE!" else tostring(i)
		end
	end
end

function Page.build(menu: any, area: Frame): any
	local profile: any = nil
	local upright: boolean = menu.upright()
	local width, height = area.Size.X.Offset, area.Size.Y.Offset
	local bonus = buildStage(menu, area, if upright then Vector2.new(width, STAGE_TALL) else Vector2.new(STAGE, height))

	local wide = if upright then width else width - STAGE - GAP
	local side = UI.new("Frame", {
		Name = "Side",
		Position = if upright then UDim2.fromOffset(0, STAGE_TALL + GAP) else UDim2.fromOffset(STAGE + GAP, 0),
		Size = UDim2.fromOffset(wide, if upright then height - STAGE_TALL - GAP else height),
		BackgroundTransparency = 1,
		Parent = area,
	})
	local head = UI.label({ TextSize = 46, Role = "title", Tone = "strong", Size = UDim2.fromOffset(wide, 56), Parent = side })
	local row = UI.new("Frame", {
		Name = "Places",
		Position = UDim2.fromOffset(0, 70),
		Size = UDim2.fromOffset(wide, 124),
		BackgroundTransparency = 1,
		Parent = side,
	})
	local fill = buildPlaces(row, wide, 124)
	for i, words in
		{
			"INVITE FRIENDS WHO NEVER PLAYED BEFORE",
			`EACH FRIEND PLAYS FOR {I.Minutes} MINUTES`,
		}
	do
		UI.label({
			Text = `{i}.  {words}`,
			TextSize = 28,
			Role = "title",
			Align = "Left",
			Position = UDim2.fromOffset(8, 206 + (i - 1) * 40),
			Size = UDim2.fromOffset(wide - 16, 36),
			Parent = side,
		})
	end

	local ready = false
	local main, label
	main, label = UI.button({
		Name = "Main",
		TextSize = 46,
		Variant = "green",
		Position = UDim2.fromOffset(4, if upright then 304 else height - 98),
		Size = UDim2.fromOffset(wide - 8, 92),
		OnClick = function()
			if ready then
				menu.act({
					button = main,
					label = label,
					name = "ClaimInvite",
					sound = "Coins",
					quiet = not profile.heroes[I.Hero], -- the hero gets a show of its own (client/Reveal)
				})
			else
				task.spawn(PlayPage.invite)
			end
		end,
		Parent = side,
	})

	local function look()
		if profile and not profile.friends.claimed then
			task.spawn(menu.invoke, "InviteLook")
		end
	end
	menu.every(LOOK_EVERY, look)

	return {
		first = main,
		refresh = function(new: any)
			local opening = profile == nil
			profile = new
			local friends = new.friends
			local owned = new.heroes[I.Hero] == true
			ready = Page.ready(menu, new) > 0
			fill(if friends.claimed then I.Friends else friends.count)
			head.Text = if friends.claimed
				then "THANKS FOR BRINGING FRIENDS!"
				elseif ready then "YOU DID IT!"
				elseif owned then `BRING {I.Friends} FRIENDS, GET {UI.number(HERO.coins)} COINS!`
				else `BRING {I.Friends} FRIENDS, GET A FREE HERO!`
			bonus.Text = if owned then "YOURS" else HERO.bonus
			if label.Text ~= "..." then
				label.Text = if not ready then "INVITE FRIENDS" elseif owned then `GET {UI.number(HERO.coins)} COINS!` else `GET {HERO.title}!`
			end
			UI.setVariant(main, if ready then "yellow" else "green")
			if opening then
				look()
			end
		end,
	}
end

return Page
