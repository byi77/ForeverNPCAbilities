local addonName, addon = ...
local L = addon.L
local descriptionKeyBinding = "CLICK ForeverNPCAbilitiesDescriptionKeyButton:LeftButton"
local defaultSpellIconSize = 16
local minimumSpellIconSize = 8
local maximumSpellIconSize = 32
local defaultAbilityIconBorderStyle = "MATCH_DISPEL_FRAME"

local dispelBorderAtlases = {
    curse = {
        noIcon = "ui-debuff-border-curse-noicon",
        withIcon = "ui-debuff-border-curse-icon",
    },
    disease = {
        noIcon = "ui-debuff-border-disease-noicon",
        withIcon = "ui-debuff-border-disease-icon",
    },
    magic = {
        noIcon = "ui-debuff-border-magic-noicon",
        withIcon = "ui-debuff-border-magic-icon",
    },
    physical = {
        noIcon = "ui-debuff-border-bleed-noicon",
        withIcon = "ui-debuff-border-bleed-icon",
    },
    poison = {
        noIcon = "ui-debuff-border-poison-noicon",
        withIcon = "ui-debuff-border-poison-icon",
    },
}

local abilityIconBorderStyles = {
    NONE = {
        label = L["None"],
    },
    QUICKSLOT = {
        label = L["Quickslot frame"],
        texture = "Interface\\Buttons\\UI-Quickslot2",
        scale = 64 / 37,
    },
    AURA_ICON_FRAME = {
        label = L["Aura frame"],
        atlas = "ui-debuff-border-default-noicon",
        previewAtlas = "ui-debuff-border-default-noicon",
        dispelAtlases = {
            curse = dispelBorderAtlases.curse.noIcon,
            disease = dispelBorderAtlases.disease.noIcon,
            magic = dispelBorderAtlases.magic.noIcon,
            physical = dispelBorderAtlases.physical.noIcon,
            poison = dispelBorderAtlases.poison.noIcon,
        },
        scale = 4 / 3,
        tint = false,
    },
    MATCH_DISPEL_FRAME = {
        label = L["Aura icon frame"],
        atlas = "ui-debuff-border-default-noicon",
        previewAtlas = dispelBorderAtlases.curse.withIcon,
        dispelAtlases = {
            curse = dispelBorderAtlases.curse.withIcon,
            disease = dispelBorderAtlases.disease.withIcon,
            magic = dispelBorderAtlases.magic.withIcon,
            physical = dispelBorderAtlases.physical.withIcon,
            poison = dispelBorderAtlases.poison.withIcon,
        },
        scale = 4 / 3,
        tint = false,
    },
}

local abilityIconBorderStyleOrder = {
    "NONE",
    "QUICKSLOT",
    "AURA_ICON_FRAME",
    "MATCH_DISPEL_FRAME",
}

addon.AbilityIconBorderStyles = abilityIconBorderStyles
addon.AbilityIconBorderStyleOrder = abilityIconBorderStyleOrder

local defaultAbilityColors = {
    name = {r = 1, g = 0.82, b = 0},
    description = {r = 1, g = 1, b = 1},
    details = {r = 0.85, g = 0.85, b = 0.85},
    poison = {r = 0.596078, g = 0.870588, b = 0},
    curse = {r = 0.690196, g = 0.196078, b = 0.909804},
    disease = {r = 0.913725, g = 0.447059, b = 0.090196},
    magic = {r = 0, g = 0.482353, b = 0.956863},
    physical = {r = 0.898039, g = 0.011765, b = 0.086275},
}

local previousDefaultAbilityColors = {
    poison = {{r = 0, g = 1, b = 0}},
    curse = {{r = 0.65, g = 0.35, b = 1}},
    disease = {{r = 0.75, g = 0.48, b = 0.24}},
    magic = {
        {r = 0.35, g = 0.65, b = 1},
        {r = 0, g = 0.462745, b = 0.921569},
    },
    physical = {{r = 1, g = 0.25, b = 0.25}},
}

local function migrateDefaultAbilityColors(colors)
    for key, previousColors in pairs(previousDefaultAbilityColors) do
        local color = colors[key]
        if type(color) == "table" then
            for _, previousColor in ipairs(previousColors) do
                if color.r == previousColor.r
                    and color.g == previousColor.g
                    and color.b == previousColor.b
                then
                    local defaultColor = defaultAbilityColors[key]
                    color.r = defaultColor.r
                    color.g = defaultColor.g
                    color.b = defaultColor.b
                    break
                end
            end
        end
    end
end

local function isSecretValue(value)
    return type(issecretvalue) == "function" and issecretvalue(value)
end

local abilityNameColorByDispelType = {
    poison = "poison",
    curse = "curse",
    disease = "disease",
    magic = "magic",
}

local database
local state = addon.State
local abilityIconBorders = {}

local function hideAbilityIconBorders()
    for _, border in pairs(abilityIconBorders) do
        border:Hide()
    end
end

local function addAbilityIconBorder(tooltip, lineIndex, iconSize, r, g, b, dispelColorKey)
    local tooltipName = tooltip:GetName()
    local line = tooltipName and _G[tooltipName .. "TextLeft" .. lineIndex]
    if not line then
        return
    end

    local border = abilityIconBorders[lineIndex]
    if not border then
        border = CreateFrame("Frame", nil, tooltip)
        border:SetFrameLevel(tooltip:GetFrameLevel() + 1)
        border:SetSize(iconSize, iconSize)

        border.texture = border:CreateTexture(nil, "OVERLAY")
        border.texture:SetPoint("CENTER")
        abilityIconBorders[lineIndex] = border
    end

    local style = abilityIconBorderStyles[database.abilityIconBorderStyle]
    if style.atlas then
        local atlas = style.dispelAtlases and style.dispelAtlases[dispelColorKey] or style.atlas
        border.texture:SetAtlas(atlas)
    else
        border.texture:SetTexture(style.texture)
    end
    border.texture:SetBlendMode(style.blendMode or "BLEND")
    border:SetSize(iconSize, iconSize)
    border.texture:SetSize(iconSize * style.scale, iconSize * style.scale)
    border.texture:SetVertexColor(r, g, b)
    if style.tint == false then
        border.texture:SetVertexColor(1, 1, 1)
    end
    border:ClearAllPoints()
    border:SetPoint("TOPLEFT", line, "TOPLEFT")
    border:Show()
end

if GameTooltip:HasScript("OnHide") then
    GameTooltip:HookScript("OnHide", hideAbilityIconBorders)
end
if GameTooltip:HasScript("OnTooltipCleared") then
    GameTooltip:HookScript("OnTooltipCleared", hideAbilityIconBorders)
end

local function getAbilityColor(colorKey)
    if type(database) ~= "table" then
        local defaultColor = defaultAbilityColors[colorKey] or defaultAbilityColors.name
        return defaultColor.r, defaultColor.g, defaultColor.b
    end

    if type(database.colors) ~= "table" then
        database.colors = {}
    end
    migrateDefaultAbilityColors(database.colors)
    local previousNameColor = database.colors.name
    if type(previousNameColor) == "table"
        and previousNameColor.r == 1
        and previousNameColor.g == 1
        and previousNameColor.b == 1
    then
        previousNameColor.r = defaultAbilityColors.name.r
        previousNameColor.g = defaultAbilityColors.name.g
        previousNameColor.b = defaultAbilityColors.name.b
    end
    local previousDescriptionColor = database.colors.description
    if type(previousDescriptionColor) == "table"
        and previousDescriptionColor.r == 1
        and previousDescriptionColor.g == 0.82
        and previousDescriptionColor.b == 0
    then
        previousDescriptionColor.r = defaultAbilityColors.description.r
        previousDescriptionColor.g = defaultAbilityColors.description.g
        previousDescriptionColor.b = defaultAbilityColors.description.b
    end

    for key, defaultColor in pairs(defaultAbilityColors) do
        if type(database.colors[key]) ~= "table" then
            database.colors[key] = {r = defaultColor.r, g = defaultColor.g, b = defaultColor.b}
        else
            if type(database.colors[key].r) ~= "number" then
                database.colors[key].r = defaultColor.r
            end
            if type(database.colors[key].g) ~= "number" then
                database.colors[key].g = defaultColor.g
            end
            if type(database.colors[key].b) ~= "number" then
                database.colors[key].b = defaultColor.b
            end
        end
    end

    local color = database.colors[colorKey] or defaultAbilityColors[colorKey]
    return color.r, color.g, color.b
end

local function getNpcIDFromGUID(guid)
    if type(guid) ~= "string" or isSecretValue(guid) then
        return nil
    end

    local npcID = guid:match("^Creature%-%d+%-%d+%-%d+%-%d+%-(%d+)%-")
        or guid:match("^Vehicle%-%d+%-%d+%-%d+%-%d+%-(%d+)%-")
    if npcID then
        return tonumber(npcID)
    end

    local legacyID = guid:match("^0xF130(%x%x%x%x)")
    if legacyID then
        return tonumber(legacyID, 16)
    end
end

local function getNpcID(unit)
    return getNpcIDFromGUID(UnitGUID(unit))
end

local function isDazedAbility(name, spellID)
    return tonumber(spellID) == 1604
        or (type(name) == "string" and string.lower(name) == "dazed")
end

local function getSpellTexture(spellID)
    if not spellID then
        return nil
    end

    if C_Spell and type(C_Spell.GetSpellTexture) == "function" then
        local texture = C_Spell.GetSpellTexture(spellID)
        if texture then
            return texture
        end
    end

    if type(GetSpellTexture) == "function" then
        return GetSpellTexture(spellID)
    end
end

local function getSpellDescription(spellID)
    if not spellID then
        return nil
    end

    if C_Spell and type(C_Spell.GetSpellDescription) == "function" then
        local description = C_Spell.GetSpellDescription(spellID)
        if type(description) == "string" and description ~= "" then
            return description
        end
    end

    if type(GetSpellDescription) == "function" then
        local description = GetSpellDescription(spellID)
        if type(description) == "string" and description ~= "" then
            return description
        end
    end
end

local function schoolNameFromMask(mask)
    if type(mask) ~= "number" or mask == 0 then
        return nil
    end

    local schools = {
        {mask = 1, name = L["Physical"]},
        {mask = 2, name = L["Holy"]},
        {mask = 4, name = L["Fire"]},
        {mask = 8, name = L["Nature"]},
        {mask = 16, name = L["Frost"]},
        {mask = 32, name = L["Shadow"]},
        {mask = 64, name = L["Arcane"]},
    }
    local names = {}
    for _, school in ipairs(schools) do
        if mask % (school.mask * 2) >= school.mask then
            names[#names + 1] = school.name
        end
    end
    return #names > 0 and table.concat(names, "/") or nil
end

local function getSpellSchool(spellID)
    if not spellID then
        return nil
    end

    local schoolMasks = ForeverNPCAbilitiesSpellSchools
    local mask = schoolMasks and schoolMasks[spellID]
    if not mask and database and database.spellSchools then
        mask = database.spellSchools[spellID]
    end
    return schoolNameFromMask(mask)
end

local function getSpellEffectData(spellID)
    local englishSpells = ForeverNPCAbilitiesSpellData and ForeverNPCAbilitiesSpellData.en
    return englishSpells and englishSpells[spellID]
end

local function getGermanSpell(spellID)
    local germanSpells = addon.isGerman and ForeverNPCAbilitiesSpellData and ForeverNPCAbilitiesSpellData.de
    return germanSpells and spellID and germanSpells[tonumber(spellID)]
end

local function getAbilityNameColorKey(ability)
    local mechanic = type(ability.mechanic) == "string" and string.lower(ability.mechanic) or ""
    local description = type(ability.description) == "string" and string.lower(ability.description) or ""
    if mechanic == "bleeding"
        or description:find("bleed", 1, true)
        or description:find("blutung", 1, true)
        or description:find("blutet", 1, true)
    then
        return "physical"
    end

    local dispelType = type(ability.dispelType) == "string" and string.lower(ability.dispelType) or ""
    local colorKey = abilityNameColorByDispelType[dispelType]
    if colorKey then
        return colorKey
    end

    return "name"
end

local function formatBinding(binding)
    local parts = {}
    local labels = {
        CTRL = "CTRL",
        ALT = "ALT",
        SHIFT = "SHIFT",
    }
    for part in binding:gmatch("[^-]+") do
        parts[#parts + 1] = labels[part] or part
    end
    return table.concat(parts, "+")
end

local function getDescriptionKeyLabel()
    if database and database.descriptionModifier then
        return formatBinding(database.descriptionModifier)
    end

    local key1, key2 = GetBindingKey(descriptionKeyBinding)
    if key1 and key2 then
        return formatBinding(key1) .. L[" or "] .. formatBinding(key2)
    end
    local key = key1 or key2
    return key and formatBinding(key) or nil
end

local function formatInlineDetail(value)
    local localized = addon.LocalizeDetail(value, true)
    if localized then
        return localized
    end
    return tostring(value):gsub("%a+", function(word)
        local unit = string.lower(word)
        if unit == "yard" or unit == "yards" then
            return "yd"
        elseif unit == "second" or unit == "seconds" then
            return "s"
        end
        return word
    end):gsub("%s+$", "")
end

local function localizeDetail(value)
    return addon.LocalizeDetail(value) or value
end

local function addAbilityLine(tooltip, ability)
    local iconSize = database.spellIconSize or defaultSpellIconSize
    iconSize = math.max(minimumSpellIconSize, math.min(maximumSpellIconSize, iconSize))
    local icon = ability.texture and ("|T" .. tostring(ability.texture) .. ":" .. iconSize .. ":" .. iconSize .. ":0:0:64:64:4:60:4:60|t ") or ""
    local details = database.details
    local showDetails = database.detailDisplayMode == "ALWAYS"
        or (database.detailDisplayMode == "KEY" and state.descriptionKeyDown)
    local detailR, detailG, detailB = getAbilityColor("details")
    local inlineDetails = {}
    local underneathDetails = {}
    if details and showDetails then
        if details.range and ability.range and ability.range ~= "" then
            if database.detailLayout == "INLINE" then
                inlineDetails[#inlineDetails + 1] = formatInlineDetail(ability.range)
            else
                underneathDetails[#underneathDetails + 1] = L["Range: "] .. localizeDetail(ability.range)
            end
        end
        if details.castTime and ability.castTime and ability.castTime ~= "" then
            if database.detailLayout == "INLINE" then
                inlineDetails[#inlineDetails + 1] = formatInlineDetail(ability.castTime)
            else
                underneathDetails[#underneathDetails + 1] = L["Cast time: "] .. localizeDetail(ability.castTime)
            end
        end
        if details.spellSchool and ability.spellSchool and ability.spellSchool ~= "" then
            if database.detailLayout == "INLINE" then
                inlineDetails[#inlineDetails + 1] = ability.spellSchool
            else
                underneathDetails[#underneathDetails + 1] = L["Spell school: "] .. ability.spellSchool
            end
        end
        if details.dispelType and ability.dispelType and ability.dispelType ~= "" then
            if database.detailLayout == "INLINE" then
                inlineDetails[#inlineDetails + 1] = localizeDetail(ability.dispelType)
            else
                underneathDetails[#underneathDetails + 1] = L["Dispel type: "] .. localizeDetail(ability.dispelType)
            end
        end
    end
    local nameColorKey = database.colorAbilityNames and getAbilityNameColorKey(ability) or "name"
    local nameR, nameG, nameB = getAbilityColor(nameColorKey)
    local nameText = icon .. ability.name
    if #inlineDetails > 0 then
        nameText = nameText
            .. string.format(
                " |cFF%02X%02X%02X(%s)|r",
                math.floor(detailR * 255 + 0.5),
                math.floor(detailG * 255 + 0.5),
                math.floor(detailB * 255 + 0.5),
                table.concat(inlineDetails, ", ")
            )
    end
    tooltip:AddLine(nameText, nameR, nameG, nameB, true)
    if icon ~= "" and database.abilityIconBorderStyle ~= "NONE" then
        addAbilityIconBorder(
            tooltip,
            tooltip:NumLines(),
            iconSize,
            nameR,
            nameG,
            nameB,
            getAbilityNameColorKey(ability)
        )
    end
    for _, detail in ipairs(underneathDetails) do
        tooltip:AddLine(detail, detailR, detailG, detailB, true)
    end
    local descriptionR, descriptionG, descriptionB = getAbilityColor("description")
    if (database.alwaysShowDescriptions or state.descriptionKeyDown)
        and ability.description
        and ability.description ~= ""
    then
        tooltip:AddLine(ability.description, descriptionR, descriptionG, descriptionB, true)
    end
end

local function refreshGameTooltip()
    if not GameTooltip:IsShown() then
        return
    end

    local _, unit = GameTooltip:GetUnit()
    if unit and not isSecretValue(unit) and UnitExists(unit) then
        GameTooltip:SetUnit(unit)
    end
end

local function appendAbilities(tooltip, tooltipData)
    if tooltip ~= GameTooltip then
        return
    end

    hideAbilityIconBorders()

    if not database or not database.enabled then
        return
    end

    local _, unit = tooltip:GetUnit()
    if isSecretValue(unit) then
        unit = nil
    end
    if unit and not UnitExists(unit) then
        unit = nil
    end

    if unit then
        local isEnemy = UnitCanAttack("player", unit)
        local isNeutral = not isEnemy and UnitReaction("player", unit) == 4
        local isFriendly = not isNeutral and UnitIsFriend("player", unit)
        if (isEnemy and not database.showEnemyUnits)
            or (isFriendly and not database.showFriendlyUnits)
            or (isNeutral and not database.showNeutralUnits)
            or (not isEnemy and not isFriendly and not isNeutral)
        then
            return
        end
    elseif not database.showEnemyUnits
        or not database.showFriendlyUnits
        or not database.showNeutralUnits
    then
        if state.debugEnabled then
            tooltip:AddLine("FNA debug: cannot apply unit visibility filters", 0.5, 0.8, 1, true)
            tooltip:Show()
        end
        return
    end

    local tooltipGUID = tooltipData and tooltipData.guid
    local npcID = getNpcIDFromGUID(tooltipGUID)
    if not npcID and unit then
        npcID = getNpcID(unit)
    end
    if not npcID then
        if state.debugEnabled then
            local reason = isSecretValue(tooltipGUID)
                and "NPC identity is restricted"
                or "unable to resolve NPC ID"
            tooltip:AddLine("FNA debug: " .. reason, 0.5, 0.8, 1, true)
            tooltip:Show()
        end
        return
    end

    local knownAbilities = {}
    local knownNames = {}
    local function addKnownAbility(name, spellID, description, metadata)
        if type(name) ~= "string" or name == "" or isDazedAbility(name, spellID) then
            return
        end
        local normalizedName = string.lower(name)
        local existing = knownNames[normalizedName]
        metadata = metadata or {}
        local effectData = getSpellEffectData(spellID)
        local germanSpell = getGermanSpell(spellID)
        if germanSpell then
            -- English name/description stay the fallback; prefer the client's
            -- own German text over bundled English when no German one is bundled.
            local englishName = name
            name = germanSpell.name or name
            normalizedName = string.lower(name)
            existing = knownNames[normalizedName] or knownNames[string.lower(englishName)]
            description = germanSpell.description or getSpellDescription(spellID) or description
        elseif addon.isGerman and spellID then
            local clientDescription = getSpellDescription(spellID)
            if clientDescription then
                description = clientDescription
            end
        end
        if type(description) ~= "string" or description == "" then
            description = effectData and effectData.description
            if type(description) ~= "string" or description == "" then
                description = getSpellDescription(spellID)
            end
        end
        if type(description) ~= "string" or description == "" then
            description = metadata.fallbackDescription
        end
        local texture = getSpellTexture(spellID)
        if not texture and type(metadata.iconName) == "string" and metadata.iconName ~= "" then
            texture = "Interface\\Icons\\" .. metadata.iconName
        end
        local spellSchool = metadata.spellSchool or getSpellSchool(spellID)
            or schoolNameFromMask(metadata.schoolMask)
        if not existing then
            existing = {
                name = name,
                spellID = spellID,
                description = description,
                texture = texture,
                range = metadata.range,
                castTime = metadata.castTime,
                spellSchool = spellSchool,
                dispelType = metadata.dispelType or (effectData and effectData.dispel_type),
                mechanic = metadata.mechanic or (effectData and effectData.mechanic),
            }
            knownNames[normalizedName] = existing
            knownAbilities[#knownAbilities + 1] = existing
        else
            existing.description = existing.description or description
            existing.spellID = existing.spellID or spellID
            existing.texture = existing.texture or texture
            existing.range = existing.range or metadata.range
            existing.castTime = existing.castTime or metadata.castTime
            existing.spellSchool = existing.spellSchool or spellSchool
            existing.dispelType = existing.dispelType or metadata.dispelType or (effectData and effectData.dispel_type)
            existing.mechanic = existing.mechanic or metadata.mechanic or (effectData and effectData.mechanic)
        end
    end

    local manualAbilities = addon.Abilities[npcID]
    if type(manualAbilities) == "table" then
        for _, ability in ipairs(manualAbilities) do
            if type(ability) == "table" then
                addKnownAbility(ability.name, ability.spellID, ability.description, ability)
            else
                addKnownAbility(ability)
            end
        end
    end

    local npcData = ForeverNPCAbilitiesNpcData and ForeverNPCAbilitiesNpcData[npcID]
    local englishSpells = ForeverNPCAbilitiesSpellData and ForeverNPCAbilitiesSpellData.en
    if npcData and type(npcData.classic_spell_ids) == "table" and type(englishSpells) == "table" then
        for _, spellID in ipairs(npcData.classic_spell_ids) do
            local spell = englishSpells[spellID]
            local spellName = spell and spell.name
            if not spellName and C_Spell and type(C_Spell.GetSpellName) == "function" then
                spellName = C_Spell.GetSpellName(spellID)
            end
            if not spellName and type(GetSpellInfo) == "function" then
                spellName = GetSpellInfo(spellID)
            end
            addKnownAbility(
                spellName,
                spellID,
                (spell and spell.description) or getSpellDescription(spellID),
                {
                    range = spell and spell.range,
                    castTime = spell and spell.cast_time,
                    spellSchool = getSpellSchool(spellID),
                    dispelType = spell and spell.dispel_type,
                    mechanic = spell and spell.mechanic,
                }
            )
        end
    end

    local observedSpells = database.learned[npcID]
    local shownNames = {}
    local hasKnownAbilities = #knownAbilities > 0

    if hasKnownAbilities then
        if not database.hideKnownAbilitiesLine then
            local detailsR, detailsG, detailsB = getAbilityColor("details")
            tooltip:AddLine(L["Known abilities:"], detailsR, detailsG, detailsB, true)
        end
        for _, ability in ipairs(knownAbilities) do
            addAbilityLine(tooltip, ability)
            shownNames[string.lower(ability.name)] = true
        end
    end

    local newObservedSpells = {}
    if type(observedSpells) == "table" then
        for spellID, spellName in pairs(observedSpells) do
            local normalizedName = type(spellName) == "string" and string.lower(spellName)
            if normalizedName and spellName ~= ""
                and not isDazedAbility(spellName, spellID)
                and not shownNames[normalizedName]
            then
                local numericSpellID = tonumber(spellID)
                local effectData = getSpellEffectData(numericSpellID)
                newObservedSpells[#newObservedSpells + 1] = {
                    name = spellName,
                    spellID = numericSpellID,
                    description = getSpellDescription(numericSpellID),
                    texture = getSpellTexture(numericSpellID),
                    spellSchool = getSpellSchool(numericSpellID),
                    dispelType = effectData and effectData.dispel_type,
                    mechanic = effectData and effectData.mechanic,
                }
                shownNames[normalizedName] = true
            end
        end
    end

    if state.debugEnabled then
        local learnedCount = 0
        if type(observedSpells) == "table" then
            for _ in pairs(observedSpells) do
                learnedCount = learnedCount + 1
            end
        end
        tooltip:AddLine(
            string.format(
                "FNA debug: NPC %d, %d cataloged, %d observed",
                npcID,
                #knownAbilities,
                learnedCount
            ),
            0.5,
            0.8,
            1,
            true
        )
        tooltip:Show()
    end

    if #newObservedSpells > 0 then
        table.sort(newObservedSpells, function(left, right)
            return left.name < right.name
        end)
        tooltip:AddLine(L["Observed in combat"], 1, 0.82, 0)
        for _, ability in ipairs(newObservedSpells) do
            addAbilityLine(tooltip, ability)
        end
    end

    local hasAbilities = hasKnownAbilities or #newObservedSpells > 0
    local detailsNeedKey = database.detailDisplayMode == "KEY"
        and (
            database.details.range
            or database.details.castTime
            or database.details.spellSchool
            or database.details.dispelType
        )
    local descriptionKey = (not database.alwaysShowDescriptions or detailsNeedKey)
        and not state.descriptionKeyDown
        and getDescriptionKeyLabel()
    if hasAbilities and descriptionKey then
        tooltip:AddLine(string.format(L["(%s for details)"], descriptionKey), 0.8, 0.8, 0.8, true)
    end

    if hasAbilities then
        tooltip:Show()
    end
end

if type(GameTooltip.GetPrimaryTooltipData) == "function"
    and TooltipDataProcessor
    and type(TooltipDataProcessor.AddTooltipPostCall) == "function"
    and Enum
    and Enum.TooltipDataType
    and Enum.TooltipDataType.Unit
then
    TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Unit, appendAbilities)
    state.tooltipHookRegistered = true
    state.tooltipHookMethod = "registered (tooltip data)"
elseif GameTooltip:HasScript("OnTooltipSetUnit") then
    GameTooltip:HookScript("OnTooltipSetUnit", appendAbilities)
    state.tooltipHookRegistered = true
    state.tooltipHookMethod = "registered (legacy script)"
else
    state.tooltipHookMethod = "unsupported by this client"
end

local descriptionKeyFrame = CreateFrame("Frame")
local descriptionInputLatched = false
local modifierKeys = {
    CTRL = {LCTRL = true, RCTRL = true},
    ALT = {LALT = true, RALT = true},
    SHIFT = {LSHIFT = true, RSHIFT = true},
}

local function isDescriptionKeyDown()
    if database and database.descriptionModifier == "CTRL" then
        return IsControlKeyDown()
    elseif database and database.descriptionModifier == "ALT" then
        return IsAltKeyDown()
    elseif database and database.descriptionModifier == "SHIFT" then
        return IsShiftKeyDown()
    end

    local key1, key2 = GetBindingKey(descriptionKeyBinding)
    for _, binding in ipairs({key1, key2}) do
        if binding then
            local key = binding
            local needsControl = key:match("^CTRL%-") ~= nil
            local needsAlt = key:match("^ALT%-") ~= nil
            local needsShift = key:match("^SHIFT%-") ~= nil
            key = key:gsub("^CTRL%-", ""):gsub("^ALT%-", ""):gsub("^SHIFT%-", "")

            if IsKeyDown(key)
                and (not needsControl or IsControlKeyDown())
                and (not needsAlt or IsAltKeyDown())
                and (not needsShift or IsShiftKeyDown())
            then
                return true
            end
        end
    end
    return false
end

local function updateDescriptionKeyState()
    local isDown = isDescriptionKeyDown()
    if isDown then
        return
    end

    descriptionKeyFrame:SetScript("OnUpdate", nil)
    descriptionInputLatched = false
    if database.hotkeyMode ~= "TOGGLE" and state.descriptionKeyDown then
        state.descriptionKeyDown = false
        refreshGameTooltip()
    end
end

local function activateDescriptionKey()
    if not descriptionInputLatched then
        descriptionInputLatched = true
        if database.hotkeyMode == "TOGGLE" then
            state.descriptionKeyDown = not state.descriptionKeyDown
        else
            state.descriptionKeyDown = true
        end
        refreshGameTooltip()
    end
    descriptionKeyFrame:SetScript("OnUpdate", updateDescriptionKeyState)
end

local descriptionKeyButton = CreateFrame("Button", "ForeverNPCAbilitiesDescriptionKeyButton", UIParent)
descriptionKeyButton:SetSize(1, 1)
descriptionKeyButton:SetPoint("TOPLEFT", UIParent, "TOPLEFT", 0, 0)
descriptionKeyButton:SetAlpha(0)
descriptionKeyButton:RegisterForClicks("AnyDown")
descriptionKeyButton:SetScript("OnClick", activateDescriptionKey)
descriptionKeyButton:Show()

descriptionKeyFrame:RegisterEvent("MODIFIER_STATE_CHANGED")
descriptionKeyFrame:SetScript("OnEvent", function(_, _, key, keyState)
    if not database or not database.descriptionModifier then
        return
    end

    local configuredModifierKeys = modifierKeys[database.descriptionModifier]
    if not configuredModifierKeys or not configuredModifierKeys[key] then
        return
    end

    if keyState == 1 and isDescriptionKeyDown() then
        activateDescriptionKey()
    elseif keyState == 0 then
        updateDescriptionKeyState()
    end
end)

function addon.SetHotkeyMode(mode)
    if not database then
        return
    end
    database.hotkeyMode = mode == "TOGGLE" and "TOGGLE" or "HOLD"
    descriptionInputLatched = false
    state.descriptionKeyDown = false
    descriptionKeyFrame:SetScript("OnUpdate", nil)
    refreshGameTooltip()
end

local eventFrame = CreateFrame("Frame")
eventFrame:RegisterEvent("ADDON_LOADED")
eventFrame:SetScript("OnEvent", function(_, _, loadedAddon)
    if loadedAddon ~= addonName then
        return
    end

    database = ForeverNPCAbilitiesDB
    if type(database.showEnemyUnits) ~= "boolean" then
        database.showEnemyUnits = true
    end
    if type(database.showFriendlyUnits) ~= "boolean" then
        database.showFriendlyUnits = true
    end
    if type(database.showNeutralUnits) ~= "boolean" then
        database.showNeutralUnits = true
    end
    if type(database.hideKnownAbilitiesLine) ~= "boolean" then
        database.hideKnownAbilitiesLine = false
    end
    if type(database.colorAbilityNames) ~= "boolean" then
        database.colorAbilityNames = true
    end
    if database.showAbilityIconBorders == false then
        database.abilityIconBorderStyle = "NONE"
    end
    database.showAbilityIconBorders = nil
    if not abilityIconBorderStyles[database.abilityIconBorderStyle] then
        database.abilityIconBorderStyle = defaultAbilityIconBorderStyle
    end
    if type(database.spellIconSize) ~= "number" then
        database.spellIconSize = defaultSpellIconSize
    else
        database.spellIconSize = math.max(
            minimumSpellIconSize,
            math.min(maximumSpellIconSize, math.floor(database.spellIconSize + 0.5))
        )
    end
    if type(database.details) ~= "table" then
        database.details = {}
    end
    if type(database.colors) ~= "table" then
        database.colors = {}
    end
    migrateDefaultAbilityColors(database.colors)
    if database.detailDisplayMode == "NEVER" then
        for _, key in ipairs({"range", "castTime", "spellSchool", "dispelType"}) do
            database.details[key] = false
        end
        database.detailDisplayMode = "ALWAYS"
    elseif database.detailDisplayMode ~= "KEY" then
        database.detailDisplayMode = "ALWAYS"
    end
    if database.detailLayout ~= "INLINE" and database.detailLayout ~= "UNDER" then
        database.detailLayout = "UNDER"
    end
    for _, key in ipairs({"range", "castTime", "spellSchool", "dispelType"}) do
        if type(database.details[key]) ~= "boolean" then
            database.details[key] = false
        end
    end
    for key, defaultColor in pairs(defaultAbilityColors) do
        if type(database.colors[key]) ~= "table" then
            database.colors[key] = {r = defaultColor.r, g = defaultColor.g, b = defaultColor.b}
        else
            if type(database.colors[key].r) ~= "number" then
                database.colors[key].r = defaultColor.r
            end
            if type(database.colors[key].g) ~= "number" then
                database.colors[key].g = defaultColor.g
            end
            if type(database.colors[key].b) ~= "number" then
                database.colors[key].b = defaultColor.b
            end
        end
    end
    if type(database.spellSchools) ~= "table" then
        database.spellSchools = {}
    end
    local legacyKey1, legacyKey2 = GetBindingKey("FNA_SHOW_DESCRIPTIONS")
    local migratedBinding = false
    if legacyKey1 and SetBinding(legacyKey1, descriptionKeyBinding) then
        migratedBinding = true
    end
    if legacyKey2 and legacyKey2 ~= legacyKey1 and SetBinding(legacyKey2, descriptionKeyBinding) then
        migratedBinding = true
    end
    if migratedBinding then
        SaveBindings(GetCurrentBindingSet())
    end
end)

local npcDataCount = 0
for _ in pairs(ForeverNPCAbilitiesNpcData or {}) do
    npcDataCount = npcDataCount + 1
end
state.npcDataCount = npcDataCount
state.coreLoaded = true
