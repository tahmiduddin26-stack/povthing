--!strict
-- The golden VIP tag in front of a name in the chat. The server sets the attribute VIP on whoever owns the pass.

local Players = game:GetService("Players")
local TextChatService = game:GetService("TextChatService")

local TAG = `<font color="#FFD23F"><b>[VIP]</b></font> `

local ChatTag = {}

function ChatTag.init()
	TextChatService.OnIncomingMessage = function(message: TextChatMessage): TextChatMessageProperties?
		local source = message.TextSource
		local sender = source and Players:GetPlayerByUserId(source.UserId)
		if not sender or sender:GetAttribute("VIP") ~= true then
			return nil
		end
		local properties = Instance.new("TextChatMessageProperties")
		properties.PrefixText = TAG .. message.PrefixText
		return properties
	end
end

return ChatTag
