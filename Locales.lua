local _, addon = ...

-- English strings are their own keys; other locales override them below.
local L = setmetatable({}, {
    __index = function(_, key)
        return key
    end,
})
addon.L = L
addon.isGerman = GetLocale() == "deDE"

local germanDispelTypes = {
    Magic = "Magie",
    Curse = "Fluch",
    Poison = "Gift",
    Disease = "Krankheit",
    Enrage = "Wut",
}

local function germanDecimal(text)
    return (text:gsub("(%d)%.(%d)", "%1,%2"))
end

-- Translates a bundled English detail value ("30 yards ", "1.5 seconds", "Instant", "Magic").
-- inline = true returns the short form used on the ability name line.
function addon.LocalizeDetail(value, inline)
    if not addon.isGerman or type(value) ~= "string" then
        return nil
    end

    local text = value:gsub("^%s+", ""):gsub("%s+$", "")
    if text == "Instant" then
        return "Spontan"
    elseif text == "Channeled" then
        return "Kanalisiert"
    elseif germanDispelTypes[text] then
        return germanDispelTypes[text]
    end

    text = text:gsub("(%d+) milliseconds?", function(ms)
        return tostring(tonumber(ms) / 1000) .. " seconds"
    end)
    local units = inline
        and {yard = "m", second = "Sek.", minute = "Min.", hour = "Std.", day = "Tg."}
        or {yard = "Meter", second = "Sek.", minute = "Min.", hour = "Std.", day = "Tage"}
    text = text:gsub("(%a+)", function(word)
        local unit = string.lower(word):gsub("s$", "")
        return units[unit] or word
    end)
    return germanDecimal(text)
end

if not addon.isGerman then
    return
end

-- Tooltip (Core.lua)
L["Known abilities:"] = "Bekannte Fähigkeiten:"
L["Observed in combat"] = "Im Kampf beobachtet"
L["(%s for details)"] = "(%s für Details)"
L["Range: "] = "Reichweite: "
L["Cast time: "] = "Zauberzeit: "
L["Spell school: "] = "Zauberschule: "
L["Dispel type: "] = "Bannart: "
L[" or "] = " oder "
L["Physical"] = "Körperlich"
L["Holy"] = "Heilig"
L["Fire"] = "Feuer"
L["Nature"] = "Natur"
L["Frost"] = "Frost"
L["Shadow"] = "Schatten"
L["Arcane"] = "Arkan"
L["None"] = "Keiner"
L["Quickslot frame"] = "Aktionsleisten-Rahmen"
L["Aura frame"] = "Aura-Rahmen"
L["Aura icon frame"] = "Aura-Symbolrahmen"

-- Chat (Commands.lua)
L["loaded"] = "geladen"
L["not loaded"] = "nicht geladen"
L["not registered"] = "nicht registriert"
L["registered (tooltip data)"] = "registriert (Tooltip-Daten)"
L["registered (legacy script)"] = "registriert (Legacy-Skript)"
L["unsupported by this client"] = "von diesem Client nicht unterstützt"
L["%d NPCs loaded"] = "%d NPCs geladen"
L["NPC data not loaded"] = "NPC-Daten nicht geladen"
L["not set"] = "nicht festgelegt"
L["on"] = "an"
L["off"] = "aus"
L["enabled"] = "aktiviert"
L["disabled"] = "deaktiviert"
L["Forever NPC Abilities: core %s, tooltip callback %s, %s, description key %s, debug %s, %s."] =
    "Forever NPC Abilities: Kern %s, Tooltip-Callback %s, %s, Beschreibungstaste %s, Debug %s, %s."
L["Forever NPC Abilities enabled."] = "Forever NPC Abilities aktiviert."
L["Forever NPC Abilities disabled."] = "Forever NPC Abilities deaktiviert."
L["Forever NPC Abilities tooltip debug enabled; hover an NPC."] =
    "Forever NPC Abilities: Tooltip-Debug aktiviert; fahre mit der Maus über einen NPC."
L["Forever NPC Abilities tooltip debug disabled."] = "Forever NPC Abilities: Tooltip-Debug deaktiviert."
L["Forever NPC Abilities: use /fna status, /fna debug, /fna on, /fna off, or /fna toggle. Set the description key in the addon options."] =
    "Forever NPC Abilities: /fna status, /fna debug, /fna on, /fna off oder /fna toggle. Die Beschreibungstaste legst du in den Addon-Optionen fest."

-- Options (Options.lua)
L["Not set"] = "Nicht festgelegt"
L["Description key: "] = "Beschreibungstaste: "
L["Forever NPC Abilities: could not assign that key."] = "Forever NPC Abilities: Diese Taste konnte nicht zugewiesen werden."
L["Enable NPC ability tooltips"] = "NPC-Fähigkeiten im Tooltip anzeigen"
L["Show known NPC abilities in unit tooltips."] = "Zeigt bekannte NPC-Fähigkeiten im Einheiten-Tooltip."
L["Always show ability descriptions"] = "Fähigkeitsbeschreibungen immer anzeigen"
L["Show available ability descriptions without holding the description key."] =
    "Zeigt vorhandene Fähigkeitsbeschreibungen, ohne dass die Beschreibungstaste gedrückt werden muss."
L["Show abilities for"] = "Fähigkeiten anzeigen für"
L["Enemy units"] = "Feindliche Einheiten"
L["Show known abilities for hostile NPCs."] = "Zeigt bekannte Fähigkeiten feindlicher NPCs."
L["Friendly units"] = "Freundliche Einheiten"
L["Show known abilities for friendly NPCs."] = "Zeigt bekannte Fähigkeiten freundlicher NPCs."
L["Neutral units"] = "Neutrale Einheiten"
L["Show known abilities for neutral NPCs."] = "Zeigt bekannte Fähigkeiten neutraler NPCs."
L["Hotkey mode"] = "Tastenmodus"
L["Hold mode shows descriptions only while the key is held. Toggle mode switches descriptions on or off each time the key is pressed."] =
    "Halten zeigt die Beschreibungen nur, solange die Taste gedrückt ist. Umschalten blendet sie bei jedem Tastendruck ein oder aus."
L["Toggle"] = "Umschalten"
L["Hold"] = "Halten"
L["Description key"] = "Beschreibungstaste"
L["Choose the key used to show descriptions, or right-click to clear the binding."] =
    "Wähle die Taste, mit der die Beschreibungen angezeigt werden. Rechtsklick entfernt die Belegung."
L["Press a key (Esc to cancel)"] = "Taste drücken (Esc bricht ab)"
L["Forever NPC Abilities description key set to %s."] = "Forever NPC Abilities: Beschreibungstaste auf %s gesetzt."
L["Click to assign a key, key combination, or modifier by itself. Right-click to clear it."] =
    "Klicke, um eine Taste, eine Tastenkombination oder eine einzelne Zusatztaste (Strg, Alt, Umschalt) zuzuweisen. Rechtsklick entfernt sie."
L["Ability details"] = "Fähigkeitsdetails"
L["Ability detail display"] = "Anzeige der Fähigkeitsdetails"
L["Choose whether enabled ability details are always shown or shown while the description key is active. Uncheck all details to hide them."] =
    "Lege fest, ob die aktivierten Details immer oder nur bei aktiver Beschreibungstaste angezeigt werden. Um sie auszublenden, deaktiviere alle Details."
L["Always"] = "Immer"
L["While key is active"] = "Bei aktiver Taste"
L["Ability detail layout"] = "Anordnung der Fähigkeitsdetails"
L["Choose whether range, cast time, and spell school appear on the ability name line or underneath it."] =
    "Lege fest, ob Reichweite, Zauberzeit und Zauberschule in der Zeile des Fähigkeitsnamens oder darunter stehen."
L["Inline"] = "In der Zeile"
L["Under name"] = "Unter dem Namen"
L["Show Range"] = "Reichweite anzeigen"
L["Show Cast time"] = "Zauberzeit anzeigen"
L["Show Spell school"] = "Zauberschule anzeigen"
L["Show Dispel type"] = "Bannart anzeigen"
L["Include the ability's range in its tooltip when range details are enabled."] =
    "Zeigt die Reichweite der Fähigkeit im Tooltip, wenn Reichweitendetails aktiviert sind."
L["Include the ability's cast time in its tooltip when cast-time details are enabled."] =
    "Zeigt die Zauberzeit der Fähigkeit im Tooltip, wenn Zauberzeitdetails aktiviert sind."
L["Include the ability's spell school in its tooltip when spell-school details are enabled."] =
    "Zeigt die Zauberschule der Fähigkeit im Tooltip, wenn Zauberschuldetails aktiviert sind."
L["Include the ability's dispel type, such as Magic, Poison, Curse, or Disease."] =
    "Zeigt die Bannart der Fähigkeit, z. B. Magie, Gift, Fluch oder Krankheit."
L["Hide the \"Known abilities\" line"] = "Zeile „Bekannte Fähigkeiten“ ausblenden"
L["Hide the heading above cataloged abilities in unit tooltips."] =
    "Blendet die Überschrift über den bekannten Fähigkeiten im Einheiten-Tooltip aus."
L["Color ability names by dispel type"] = "Fähigkeitsnamen nach Bannart einfärben"
L["Use the poison, curse, disease, magic, and bleed colors for ability names."] =
    "Färbt Fähigkeitsnamen in den Farben für Gift, Fluch, Krankheit, Magie und Blutung."
L["Ability icon border texture"] = "Rahmen der Fähigkeitssymbole"
L["Choose the game texture used for ability icon borders, or select None to hide them."] =
    "Wähle die Spieltextur für den Rahmen der Fähigkeitssymbole oder „Keiner“, um ihn auszublenden."
L["Preview (click to select)"] = "Vorschau (zum Auswählen anklicken)"
L["Click to hide ability icon borders."] = "Klicken, um die Symbolrahmen auszublenden."
L["Click to use this border texture."] = "Klicken, um diesen Rahmen zu verwenden."
L[" In NPC tooltips, it uses the matching dispel frame, or the regular aura frame when no dispel type is known."] =
    " Im NPC-Tooltip wird der passende Bannart-Rahmen verwendet, oder der normale Aura-Rahmen, wenn keine Bannart bekannt ist."
L["Tooltip colors"] = "Tooltip-Farben"
L["Ability name"] = "Fähigkeitsname"
L["Ability description"] = "Fähigkeitsbeschreibung"
L["Poison names"] = "Giftnamen"
L["Curse names"] = "Fluchnamen"
L["Disease names"] = "Krankheitsnamen"
L["Magic names"] = "Magienamen"
L["Bleed names"] = "Blutungsnamen"
L["Forever NPC Abilities: this client does not provide a supported color picker."] =
    "Forever NPC Abilities: Dieser Client bietet keine unterstützte Farbauswahl."
L["Choose the color used for %s text in NPC tooltips."] = "Wähle die Farbe für „%s“ im NPC-Tooltip."
L["Reset colors to default"] = "Farben zurücksetzen"
L["Restore the default tooltip text colors."] = "Stellt die Standardfarben der Tooltip-Texte wieder her."
L["Spell icon size"] = "Größe der Zaubersymbole"
L["Choose the size of spell icons shown beside abilities in NPC tooltips."] =
    "Wähle die Größe der Zaubersymbole neben den Fähigkeiten im NPC-Tooltip."
L["Reset icon size to default"] = "Symbolgröße zurücksetzen"
L["Reset spell icon size"] = "Symbolgröße zurücksetzen"
L["Restore the default spell icon size of 16 pixels."] = "Stellt die Standardgröße von 16 Pixeln wieder her."
