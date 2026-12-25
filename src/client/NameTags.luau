--!strict
-- The names over the other players, in the hub and in runs, instead of Roblox's small grey ones: big, and everybody in a colour of their own.
-- Who is down gets a sign instead: DOWN!, and while somebody helps, how far that is. client/PowerHud points to them when they are out of sight.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local UI = require(script.Parent.UI)

type Tag = { holder: Frame, scale: UIScale, name: TextLabel, sign: Frame, bar: UI.Bar, text: string, down: boolean }

local NameTags = {}

local C = UI.Colors
local COLORS = { "FFD23F", "5CE1FF", "FF8AD0", "8CF25A", "FFA24A", "C9A0FF" }
local SIZE = Vector2.new(420, 104)
local OVER = 3.4 -- studs over the middle of the head, clear of tall hats
local FAR = 220

local player = Players.LocalPlayer
local tags: { [Player]: Tag } = {}

local layer: ScreenGui? = nil

-- on the screen, placed over the heads every frame: nothing in the world can cover them, and they lie under the HUD
local function build(who: Player): Tag
	local gui = layer
	if not gui then
		gui = UI.new("ScreenGui", {
			Name = "NameTags",
			IgnoreGuiInset = true,
			ResetOnSpawn = false,
			DisplayOrder = -5,
			Parent = player:WaitForChild("PlayerGui"),
		})
		layer = gui
	end
	local holder = UI.new("Frame", {
		Name = `Tag_{who.UserId}`,
		AnchorPoint = Vector2.new(0.5, 1),
		Size = UDim2.fromOffset(SIZE.X, SIZE.Y),
		BackgroundTransparency = 1,
		Visible = false,
		Parent = gui,
	})
	local scale = UI.new("UIScale", { Parent = holder })
	local name = UI.label({
		Name = "Who",
		Text = string.upper(who.DisplayName),
		TextSize = 40,
		Role = "title",
		Stroke = 5,
		Color = Color3.fromHex(COLORS[who.UserId % #COLORS + 1]),
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.fromScale(0.5, 1),
		Size = UDim2.new(1, 0, 0, 48),
		Parent = holder,
	})
	local sign = UI.new("Frame", {
		Name = "Sign",
		AnchorPoint = Vector2.new(0.5, 1),
		Position = UDim2.new(0.5, 0, 1, -52),
		Size = UDim2.fromOffset(190, 44),
		BackgroundTransparency = 1,
		Visible = false,
		Parent = holder,
	})
	local bar = UI.bar({ Size = UDim2.fromScale(1, 1), Color = Color3.fromHex("4DF03C"), BackgroundColor3 = C.Orange, TextSize = 30, Value = 0, Parent = sign })
	UI.icon("heart", 54, { AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0, 0.5), ZIndex = 5, Parent = sign })
	return { holder = holder, scale = scale, name = name, sign = sign, bar = bar, text = "", down = false }
end

local function step()
	local mine = player:GetAttribute("RunId")
	local camera = workspace.CurrentCamera
	local size = math.clamp(camera.ViewportSize.Y / 800, 0.6, 1)
	for _, who in Players:GetPlayers() do
		local character = who.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if humanoid and humanoid.DisplayDistanceType ~= Enum.HumanoidDisplayDistanceType.None then
			humanoid.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None
		end
		if who == player then
			continue
		end
		local tag = tags[who]
		if not tag then
			tag = build(who)
			tags[who] = tag
		end
		local head = character and character:FindFirstChild("Head") :: BasePart?
		local at, seen = Vector3.zero, false
		if head and who:GetAttribute("RunId") == mine then
			at, seen = camera:WorldToViewportPoint(head.Position + Vector3.new(0, OVER, 0))
		end
		local on = seen and at.Z < FAR
		tag.holder.Visible = on
		if not on then
			continue
		end
		tag.scale.Scale = size
		tag.holder.Position = UDim2.fromOffset(at.X, at.Y)
		local down = mine ~= nil and who:GetAttribute("Down") == true
		if down ~= tag.down then
			tag.down = down
			tag.sign.Visible = down
			if down then
				UI.popIn(tag.sign, 0.6)
			end
		end
		if down then
			local part = (who:GetAttribute("Reviving") or 0) :: number
			local text = if part > 0 then "HELPING..." else "DOWN! HELP!"
			tag.bar.set(part)
			if tag.text ~= text then
				tag.text = text
				tag.bar.label.Text = text
			end
		end
	end
end

function NameTags.init()
	Players.PlayerRemoving:Connect(function(who)
		local tag = tags[who]
		if tag then
			tags[who] = nil
			tag.holder:Destroy()
		end
	end)
	RunService.RenderStepped:Connect(step)
end

return NameTags
