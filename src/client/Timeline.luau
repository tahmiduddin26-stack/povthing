--!strict
-- Runs an effect as a list of timed beats, with cleanup, skip and slow motion. Used by the world effects and the UI.
-- Timeline.speed = 0.25 slows every effect down while reviewing one. Things given to handle:add go away at the end.
-- One connection steps all of them, and it is only there while something plays.

local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")

local Timeline = {}
Timeline.speed = 1

export type Handle = {
	clock: number, -- seconds since the start, in the effect's own time
	finished: boolean,
	rate: number, -- 1 = normal, less = slow motion for this effect only
	add: (self: Handle, thing: any) -> any,
	tween: (self: Handle, inst: Instance, time: number, goal: { [string]: any }, style: Enum.EasingStyle?, dir: Enum.EasingDirection?) -> Tween,
	skip: (self: Handle) -> (),
	cancel: (self: Handle) -> (),
	wait: (self: Handle) -> (),
}

-- keep = true: also runs when the effect is skipped or started late (final states, granting UI, closing).
export type Beat = { at: number, run: (Handle) -> (), keep: boolean? }
-- from: start this far in, because the message came late. Beats before it are dropped unless they say keep.
export type Options = { length: number?, skipTo: number?, onDone: (() -> ())?, from: number?, step: ((Handle, number) -> ())? }

type Entry = { handle: Handle, advance: (number, boolean) -> () }

local playing: { Entry } = {}
local connection: RBXScriptConnection? = nil

local function destroyThing(thing: any)
	if typeof(thing) == "Instance" then
		thing:Destroy()
	elseif typeof(thing) == "RBXScriptConnection" then
		thing:Disconnect()
	elseif type(thing) == "thread" then
		pcall(task.cancel, thing)
	elseif type(thing) == "function" then
		local ok, err = pcall(thing)
		if not ok then
			warn("[Timeline] cleanup failed: " .. tostring(err))
		end
	end
end

local function stepAll(dt: number)
	for i = #playing, 1, -1 do
		local entry = playing[i]
		if entry and not entry.handle.finished then
			entry.advance(entry.handle.clock + dt * Timeline.speed * entry.handle.rate, false)
		end
	end
	for i = #playing, 1, -1 do
		if playing[i].handle.finished then
			table.remove(playing, i)
		end
	end
	if #playing == 0 and connection then
		connection:Disconnect()
		connection = nil
	end
end

-- how many effects are running right now
function Timeline.count(): number
	local n = 0
	for _, entry in playing do
		n += if entry.handle.finished then 0 else 1
	end
	return n
end

function Timeline.play(beats: { Beat }, options: Options?): Handle
	local opts: Options = options or {}
	local queue = table.clone(beats)
	table.sort(queue, function(a, b)
		return a.at < b.at
	end)

	local last = if #queue > 0 then queue[#queue].at else 0
	local length = math.max(opts.length or last, last)
	local owned: { any } = {}
	local nextBeat = 1

	local handle = { clock = 0, finished = false, rate = 1 } :: any

	local function finish(runDone: boolean)
		if handle.finished then
			return
		end
		handle.finished = true
		for i = #owned, 1, -1 do -- newest first, so children go before the layers that hold them
			destroyThing(owned[i])
		end
		table.clear(owned)
		if runDone and opts.onDone then
			opts.onDone()
		end
	end

	local function advance(to: number, skipping: boolean)
		local before = handle.clock
		handle.clock = to
		while not handle.finished and nextBeat <= #queue and queue[nextBeat].at <= to do
			local beat = queue[nextBeat]
			nextBeat += 1
			if not skipping or beat.keep then
				-- one broken beat must not leave the rest stuck on screen
				local ok, err = pcall(beat.run, handle)
				if not ok then
					warn("[Timeline] beat at " .. beat.at .. " failed: " .. tostring(err))
				end
			end
		end
		if opts.step and not skipping and not handle.finished then
			local ok, err = pcall(opts.step, handle, to - before)
			if not ok then
				warn("[Timeline] step failed: " .. tostring(err))
				finish(true)
			end
		end
		if handle.clock >= length then
			finish(true)
		end
	end

	function handle:add(thing: any): any
		if handle.finished then
			destroyThing(thing)
		else
			table.insert(owned, thing)
		end
		return thing
	end

	function handle:tween(inst, time, goal, style, dir)
		local info = TweenInfo.new(time / (Timeline.speed * handle.rate), style or Enum.EasingStyle.Quad, dir or Enum.EasingDirection.Out)
		local tween = TweenService:Create(inst, info, goal)
		tween:Play()
		return tween
	end

	function handle:skip()
		if opts.skipTo and handle.clock < opts.skipTo then
			advance(opts.skipTo, true)
		end
	end

	function handle:cancel()
		finish(false)
	end

	function handle:wait()
		while not handle.finished do
			RunService.Heartbeat:Wait()
		end
	end

	local from = opts.from or 0
	if from > 0 then
		-- beats before `from` are dropped, one exactly there still plays
		handle.clock = from
		while nextBeat <= #queue and queue[nextBeat].at < from do
			local beat = queue[nextBeat]
			nextBeat += 1
			if beat.keep then
				local ok, err = pcall(beat.run, handle)
				if not ok then
					warn("[Timeline] beat at " .. beat.at .. " failed: " .. tostring(err))
				end
			end
		end
	end
	advance(from, false)
	if not handle.finished then
		table.insert(playing, { handle = handle, advance = advance })
		if not connection then
			connection = RunService.Heartbeat:Connect(stepAll)
		end
	end
	return handle
end

return Timeline
