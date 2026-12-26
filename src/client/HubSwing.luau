--!strict
-- The hook anchors on the rooftop hub: free for everybody, no HOOK skill needed. The server only tells the others whose rope hangs where (server/MoveRelay).
-- Hangs them up once, switches Swinger over to them whenever the player is in the hub, and shows a button for thumbs while one is in reach.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local Shared = ReplicatedStorage.Shared
local HubLayout = require(Shared.HubLayout)
local Models = require(Shared.Models)
local Remotes = require(Shared.Remotes)
local Swings = require(Shared.Swings)
local Anchors = require(script.Parent.Game.Anchors)
local Bus = require(script.Parent.Bus)
local Input = require(script.Parent.Input)
local Movement = require(script.Parent.Game.Movement)
local Ropes = require(script.Parent.Game.Ropes)
local State = require(script.Parent.State)
local Swinger = require(script.Parent.Game.Swinger)
local UI = require(script.Parent.UI)

local HubSwing = {}

local player = Players.LocalPlayer
local AWAY = 3 -- seconds the anchors stay in sight after take-off, like the rest of the roof
local SIZE = 122

local site: Swinger.Site? = nil
local folder: Folder? = nil
local button: TextButton
local word: TextLabel
local box: Frame
local GREEN = Color3.fromHex("5FCB3A")
local beckon: (boolean) -> ()
local reading = false -- a menu is open
local chain, last, before = 0, 0, 0
local used = 0 -- when the last anchor was let go
local clock = 0

local function buildButton()
	button = UI.new("TextButton", {
		Name = "Swing",
		Text = "",
		AutoButtonColor = false,
		Selectable = false,
		BackgroundTransparency = 1,
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.new(1, -240, 1, -96), -- left of Roblox's jump button
		Size = UDim2.fromOffset(SIZE, SIZE),
		Visible = false,
		Parent = UI.root("HubSwing", 9),
	})
	local full = UI.new("UICorner", { CornerRadius = UDim.new(1, 0) })
	box = UI.new("Frame", {
		Name = "Box",
		AnchorPoint = Vector2.new(0.5, 0.5),
		Position = UDim2.fromScale(0.5, 0.5),
		Size = UDim2.fromOffset(100, 100),
		BackgroundColor3 = GREEN,
		ZIndex = 2,
		Parent = button,
	}, { full, UI.stroke(5), UI.shadow(6, 5) })
	beckon = UI.beckon(box)
	word = UI.label({ TextSize = 32, Role = "title", Stroke = 4, Fit = false, ZIndex = 4, Parent = button })
	Input.bindButton("Grab", button)
	Input.chip(button, "Grab", { Position = UDim2.new(0.5, 0, 1, -4) })
end

-- the same count as in a run, just for fun: no coins up here
local function count(id: number)
	Remotes.event("HubSwing"):FireServer(id)
	if id ~= last and id ~= before then
		before, last = last, id
		chain += 1
		Swinger.chain(chain, 0)
	end
end

local function build()
	local home = Instance.new("Folder")
	home.Name = "HubSwings"
	folder = home
	local origin = Vector3.new(0, HubLayout.FLOOR, 0)
	local half = HubLayout.HALF
	site = {
		action = "Grab",
		anchors = HubLayout.swings,
		origin = origin,
		limit = half - Vector2.new(10, 10),
		solid = workspace:WaitForChild("Hub"),
		view = Anchors.build(HubLayout.swings, origin, home),
		range = HubLayout.SWING_RANGE,
		zoom = Swings.HubCamera,
		early = true,
		grabbed = count,
		released = function()
			used = clock
			Remotes.event("HubSwing"):FireServer(0)
		end,
	}
end

local function here(): boolean
	return player:GetAttribute("RunId") == nil and State.run == nil
end

-- somebody else throws a rope, or lets go
local function other(who: Player, id: number)
	local a = HubLayout.swings[id]
	if not here() then
		return
	elseif not a then
		Ropes.free(who)
		return
	end
	local at = Vector3.new(a.x, HubLayout.FLOOR + a.y, a.z)
	Ropes.throw(who, function()
		return at
	end, Swings.Swing.Time + 1) -- lets go by itself, should the word get lost
end

-- on a phone it stands over Roblox's own jump button, where a run has its buttons too: the lower middle belongs to PLAY
local function place()
	local at = UDim2.new(1, -240, 1, -96)
	local gui = if Input.mode() == "Touch" then player.PlayerGui:FindFirstChild("TouchGui") else nil
	local jump = gui and gui:FindFirstChild("JumpButton", true)
	local parent = button.Parent :: ScreenGui
	if jump and jump:IsA("GuiObject") and jump.AbsoluteSize.X > 0 then
		local s = UI.scale()
		local far = parent.AbsolutePosition + parent.AbsoluteSize
		local mid = (far - jump.AbsolutePosition - jump.AbsoluteSize / 2) / s
		local high = jump.AbsoluteSize.Y / 2 / s + 14 + SIZE / 2
		at = UDim2.new(1, -math.max(mid.X, SIZE / 2 + 8), 1, -(mid.Y + high))
	end
	if button.Position ~= at then
		button.Position = at
	end
end

local function step(dt: number)
	local s, home = site, folder
	if not s or not home or not here() then
		button.Visible = false
		return
	end
	if not Swinger.isAt(s) then
		home.Parent = workspace
		Swinger.open(s)
		Input.setContext("Roof", true)
	end
	clock += dt
	dt = math.max(dt, 0.001)
	Movement.stroll(dt, HubLayout.FLOOR)
	Swinger.step(dt, not reading)
	Ropes.step(dt)
	if chain > 0 and not Swinger.busy() and ((not Movement.flying() and clock - used > 0.3) or clock - used > Swings.Chain.Keep) then
		chain, last, before = 0, 0, 0
		Swinger.chain(0, 0)
	end
	local wait = Swinger.wait
	local text = if reading then nil elseif wait then tostring(math.max(math.ceil(wait), 1)) else Swinger.word()
	box.BackgroundColor3 = if wait then UI.Colors.Line else GREEN
	button.Visible = text ~= nil
	if text then
		place()
	end
	beckon(text ~= nil and not wait and not Swinger.busy())
	if text and word.Text ~= text then
		word.Text = text
	end
end

local function leave()
	if here() then
		return
	end
	button.Visible = false
	Input.setContext("Roof", false)
	local s = site
	Remotes.event("HubSwing"):FireServer(0)
	if s and Swinger.isAt(s) then
		Swinger.close()
		Ropes.clear()
	end
	task.delay(AWAY, function()
		if folder and not here() then
			folder.Parent = nil
		end
	end)
end

function HubSwing.init()
	buildButton()
	Input.on("Grab", function()
		if site and here() and not reading then
			Swinger.press()
		end
	end)
	Remotes.event("HubSwing").OnClientEvent:Connect(other)
	Bus.on("MenuShown", function(open)
		reading = open == true
	end)
	player:GetAttributeChangedSignal("RunId"):Connect(leave)
	task.spawn(function()
		Models.waitReady()
		build()
	end)
	RunService.PreRender:Connect(step)
end

return HubSwing
