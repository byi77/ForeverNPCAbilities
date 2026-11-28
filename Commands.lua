local _, addon = ...
local L = addon.L
local descriptionKeyBinding = "CLICK ForeverNPCAbilitiesDescriptionKeyButton:LeftButton"

local state = {
    coreLoaded = false,
    tooltipHookRegistered = false,
    tooltipHookMethod = nil,
    debugEnabled = false,
}

addon.State = state

local function getDatabase()
    if type(ForeverNPCAbilitiesDB) ~= "table" then
        ForeverNPCAbilitiesDB = {}
    end
    if type(ForeverNPCAbilitiesDB.enabled) ~= "boolean" then
        ForeverNPCAbilitiesDB.enabled = true
    end
    if type(ForeverNPCAbilitiesDB.learned) ~= "table" then
        ForeverNPCAbilitiesDB.learned = {}
    end
    return ForeverNPCAbilitiesDB
end

local function reportStatus()
    local database = getDatabase()
    local coreStatus = state.coreLoaded and L["loaded"] or L["not loaded"]
    local tooltipStatus = L[state.tooltipHookMethod or "not registered"]
    local npcDataStatus = state.npcDataCount and string.format(L["%d NPCs loaded"], state.npcDataCount) or L["NPC data not loaded"]
    local descriptionKey = database.descriptionModifier or GetBindingKey(descriptionKeyBinding) or L["not set"]
    DEFAULT_CHAT_FRAME:AddMessage(string.format(
        L["Forever NPC Abilities: core %s, tooltip callback %s, %s, description key %s, debug %s, %s."],
        coreStatus,
        tooltipStatus,
        npcDataStatus,
        descriptionKey,
        state.debugEnabled and L["on"] or L["off"],
        database.enabled and L["enabled"] or L["disabled"]
    ))
end

SLASH_FNA1 = "/fna"
SLASH_FNA2 = "/forevernpcabilities"
SlashCmdList.FNA = function(message)
    local command = string.lower((message or ""):match("^%s*(.-)%s*$"))
    local database = getDatabase()

    if command == "on" then
        database.enabled = true
        DEFAULT_CHAT_FRAME:AddMessage(L["Forever NPC Abilities enabled."])
    elseif command == "off" then
        database.enabled = false
        DEFAULT_CHAT_FRAME:AddMessage(L["Forever NPC Abilities disabled."])
    elseif command == "toggle" then
        database.enabled = not database.enabled
        DEFAULT_CHAT_FRAME:AddMessage(database.enabled and L["Forever NPC Abilities enabled."] or L["Forever NPC Abilities disabled."])
    elseif command == "debug" then
        state.debugEnabled = not state.debugEnabled
        DEFAULT_CHAT_FRAME:AddMessage(state.debugEnabled and L["Forever NPC Abilities tooltip debug enabled; hover an NPC."] or L["Forever NPC Abilities tooltip debug disabled."])
    elseif command == "" or command == "status" then
        reportStatus()
    else
        DEFAULT_CHAT_FRAME:AddMessage(L["Forever NPC Abilities: use /fna status, /fna debug, /fna on, /fna off, or /fna toggle. Set the description key in the addon options."])
    end
end
