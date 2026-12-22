--!strict
-- A tiny message board between client modules, so the HUD, sounds and effects never need to know each other.
-- Message names and their data are listed in ARCHITECTURE.md.

local Bus = {}
local listeners: { [string]: { (...any) -> () } } = {}

function Bus.on(name: string, fn: (...any) -> ()): () -> ()
	local list = listeners[name]
	if not list then
		list = {}
		listeners[name] = list
	end
	table.insert(list, fn)
	return function()
		local i = table.find(list, fn)
		if i then
			table.remove(list, i)
		end
	end
end

function Bus.fire(name: string, ...: any)
	local list = listeners[name]
	if list then
		for _, fn in table.clone(list) do
			task.spawn(fn, ...)
		end
	end
end

return Bus
