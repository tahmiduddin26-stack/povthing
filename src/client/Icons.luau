--!strict
-- Every picture the UI uses, by short name. Icons.id(name) gives the asset id, UI.icon() makes the ImageLabel.

local IDS: { [string]: number } = {
	coin = 133256088395998,
	star = 86023445330439,
	heart = 131807197696436,
	gem = 131808971157373,
	gift = 83457527680696,
	ticket = 127893235439672,
	lock = 133911932430448,
	clock = 131631506679452,
	clover = 83394427117941,
	trophy = 120085878709058,
	gear = 76654524626515,
	crown = 92120450565050,
	gun = 91923503005602,
	shield = 136559378944735,
	book = 103154622914455,
	person = 84207864886847,
	shop = 127691894098111,
	flask = 105176209170560,
	wind = 104132752133061,
	dumbbell = 113352964359869,
	flame = 88315103177652,
	rebirth = 89105565105638,
}

local Icons = {
	-- tileable or full-size textures, white or black with low alpha so they sit on any colour
	Checker = "rbxassetid://109633678419718",
	Stripes = "rbxassetid://101194285864095",
	Sunburst = "rbxassetid://137747806317271",
}

function Icons.has(name: string): boolean
	return IDS[name] ~= nil
end

function Icons.id(name: string): string
	return `rbxassetid://{IDS[name] or IDS.star}`
end

return Icons
