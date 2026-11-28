-- Offline check of the German tooltip: lua tools/test_tooltip_dede.lua (from the addon folder)
local frames = {}
local hooks = {}
local lines = {}
local currentNpcID

GameTooltip = {
    HasScript = function(_, name) return name == "OnTooltipSetUnit" end,
    HookScript = function(_, name, callback) hooks[name] = callback end,
    GetUnit = function() return "Test NPC", "target" end,
    AddLine = function(_, text) lines[#lines + 1] = text end,
    Show = function() end,
    IsShown = function() return false end,
}

function CreateFrame()
    local frame = {scripts = {}, events = {}}
    function frame:SetScript(name, callback) self.scripts[name] = callback end
    function frame:RegisterEvent(name) self.events[name] = true end
    function frame:SetSize() end
    function frame:SetPoint() end
    function frame:SetAlpha() end
    function frame:RegisterForClicks() end
    function frame:Show() end
    frames[#frames + 1] = frame
    return frame
end

function GetLocale() return "deDE" end
function UnitExists() return true end
function UnitCanAttack() return true end
function UnitReaction() return 1 end
function UnitIsFriend() return false end
function UnitGUID() return "Creature-0-0-0-0-" .. currentNpcID .. "-00000000" end
function GetBindingKey() return nil end
C_Spell = {
    GetSpellDescription = function(id)
        if id == 999001 then return "Beschreibung vom Client" end
    end,
}

ForeverNPCAbilitiesDB = {
    enabled = true,
    learned = {},
    alwaysShowDescriptions = true,
    abilityIconBorderStyle = "NONE",
    detailDisplayMode = "ALWAYS",
    detailLayout = "UNDER",
    details = {range = true, castTime = true, spellSchool = true, dispelType = true},
}

local addon = {State = {}}
local function load(path)
    assert(loadfile(path))("ForeverNPCAbilities", addon)
end
load("Locales.lua")
load("Abilities.lua")
load("Database/wowheadAbilities.lua")
load("Database/abilities.lua")
load("Database/Abilities/enUS.lua")
load("Database/Abilities/deDE.lua")
load("Database/spellSchools.lua")
load("Database/npcs.lua")
load("Core.lua")
for _, frame in ipairs(frames) do
    if frame.events.ADDON_LOADED then
        frame.scripts.OnEvent(frame, "ADDON_LOADED", "ForeverNPCAbilities")
    end
end

local function hover(npcID)
    currentNpcID = npcID
    lines = {}
    hooks.OnTooltipSetUnit(GameTooltip)
    return lines
end
local function hasLine(expected)
    for _, line in ipairs(lines) do
        if line == expected then return true end
    end
    return false
end
local function hasPrefix(prefix)
    for _, line in ipairs(lines) do
        if line:sub(1, #prefix) == prefix then return true end
    end
    return false
end

-- NPC 48 (classic catalog: 7165 Defensive Stance? / 9080 Hamstring)
hover(48)
assert(hasLine("Bekannte Fähigkeiten:"), "heading")
assert(hasLine("Kniesehne"), "German name for 9080")
assert(hasPrefix("Reichweite: 5 Meter"), "range")
assert(hasLine("Zauberzeit: Spontan"), "cast time")
assert(hasLine("Zauberschule: Körperlich"), "school")
for _, line in ipairs(lines) do print("  48: " .. line) end

-- Wowhead catalog entry with English names (14990) -> German names, deduplicated
hover(14990)
local count = 0
for _, line in ipairs(lines) do
    if line == "Blitzschlagschild" then count = count + 1 end
end
assert(count == 1, "Lightning Shield localized once, got " .. count)

-- Inline layout
ForeverNPCAbilitiesDB.detailLayout = "INLINE"
hover(48)
for _, line in ipairs(lines) do print("  48 inline: " .. line) end
assert(hasPrefix("Kniesehne |cFF"), "inline details")

-- Spell without bundled German text uses the client's German description
addon.Abilities[1] = {{name = "Test", spellID = 999001, description = "English text"}}
hover(1)
assert(hasLine("Beschreibung vom Client"), "client description preferred")

print("German tooltip tests passed.")
