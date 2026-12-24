--!strict
-- Long building work in small slices, so no frame hangs: call rest() between two pieces of it.

local Slices = {}

local SLICE = 0.005 -- seconds of work in one frame

local since = 0

-- waits for the next frame when this one is used up. True when it waited: the world may have changed meanwhile
function Slices.rest(): boolean
	if os.clock() - since < SLICE then
		return false
	end
	task.wait()
	since = os.clock()
	return true
end

return Slices
