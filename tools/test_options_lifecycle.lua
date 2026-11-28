local frames = {}
local methods = {}
local frameMeta = {__index = methods}

local function newFrame(parent, name, template)
    local frame = setmetatable({
        parent = parent,
        children = {},
        scripts = {},
        shown = true,
        name = name,
        template = template,
    }, frameMeta)
    if parent then
        parent.children[#parent.children + 1] = frame
    end
    frames[#frames + 1] = frame
    return frame
end

local function isVisible(frame)
    return frame.shown and (not frame.parent or isVisible(frame.parent))
end

local function notifyShown(frame)
    if not isVisible(frame) then
        return
    end
    if frame.scripts.OnShow then
        frame.scripts.OnShow(frame)
    end
    for _, child in ipairs(frame.children) do
        notifyShown(child)
    end
end

function methods:SetScript(event, callback) self.scripts[event] = callback end
function methods:HookScript(event, callback)
    local original = self.scripts[event]
    self.scripts[event] = function(...)
        if original then original(...) end
        callback(...)
    end
end
function methods:Hide()
    local wasVisible = isVisible(self)
    self.shown = false
    if wasVisible and self.scripts.OnHide then
        self.scripts.OnHide(self)
    end
end
function methods:Show()
    local wasVisible = isVisible(self)
    self.shown = true
    if not wasVisible then
        notifyShown(self)
    end
end
function methods:SetScrollChild(child)
    assert(child.parent == self, "scroll child must be parented to the scroll frame")
    self.scrollChild = child
end
function methods:CreateFontString() return newFrame(self) end
function methods:CreateTexture(_, layer)
    local texture = newFrame(self)
    texture.drawLayer = layer
    return texture
end
function methods:SetText(text) self.text = text end
function methods:SetChecked(value) self.checked = value end
function methods:SetVertexColor(...) self.vertexColor = {...} end
function methods:SetColorTexture(...) self.color = {...} end
function methods:SetTextColor(...) self.textColor = {...} end
function methods:SetTexture(texture) self.texture = texture end
function methods:SetAtlas(atlas) self.atlas = atlas end
function methods:SetSize(width, height) self.width, self.height = width, height end
function methods:SetPoint(...) self.point = {...} end
function methods:SetNormalTexture(texture)
    self.normalTexture = texture
    self.normalTextureObject = newFrame(self)
    self.normalTextureObject.drawLayer = "ARTWORK"
end
function methods:GetNormalTexture() return self.normalTextureObject end
function methods:SetDrawLayer(layer) self.drawLayer = layer end
function methods:SetWidth(width) self.width = width end
function methods:SetHeight(height) self.height = height end
function methods:GetWidth() return self.width or 600 end
function methods:EnableKeyboard(enabled) self.keyboardEnabled = enabled end
function methods:SetPropagateKeyboardInput(propagate) self.propagateKeyboard = propagate end
function methods:SetValue(value)
    self.value = value
    if self.scripts.OnValueChanged then
        self.scripts.OnValueChanged(self, value)
    end
end

function methods:SetupMenu(generator)
    self.menuGenerator = generator
    self:GenerateMenu()
end
function methods:GenerateMenu()
    local menu = {entries = {}}
    function menu:CreateRadio(text, isSelected, setSelected, value)
        self.entries[#self.entries + 1] = {
            text = text, isSelected = isSelected, setSelected = setSelected, value = value,
        }
    end
    self.menuGenerator(self, menu)
    self.entries = menu.entries
    for _, entry in ipairs(self.entries) do
        if entry.isSelected(entry.value) then
            self.text = entry.text
            return
        end
    end
    self.text = nil
end
function methods:Pick(value)
    for _, entry in ipairs(self.entries) do
        if entry.value == value then
            entry.setSelected(value)
            self:GenerateMenu()
            return
        end
    end
    error("menu entry not found: " .. value)
end

for _, method in ipairs({
    "SetAllPoints", "EnableMouseWheel", "SetJustifyH",
    "RegisterForClicks", "SetTexCoord", "SetBlendMode",
    "SetHighlightTexture", "SetMinMaxValues", "SetValueStep",
    "SetObeyStepOnDrag",
}) do
    methods[method] = function() end
end

function CreateFrame(_, name, parent, template)
    local frame = newFrame(parent, name, template)
    if template == "InterfaceOptionsCheckButtonTemplate" then
        frame.Text = newFrame(frame)
    elseif template == "OptionsSliderTemplate" then
        frame.Low = newFrame(frame)
        frame.High = newFrame(frame)
        frame.Text = newFrame(frame)
    elseif template == "WowStyle1DropdownTemplate" then
        frame.scripts.OnShow = function(self) self:GenerateMenu() end
        frame.scripts.OnEnter = function(self) self.nativeHover = true end
        frame.scripts.OnLeave = function(self) self.nativeHover = false end
    elseif template == "UIMenuButtonStretchTemplate" then
        frame.scripts.OnShow = function(self) self.nativeShow = true end
        frame.scripts.OnEnter = function(self) self.nativeHover = true end
        frame.scripts.OnLeave = function(self) self.nativeHover = false end
    end
    if name then
        _G[name] = frame
    end
    return frame
end

local boundKey
function GetBindingKey() return boundKey end
function SetBinding(key, action)
    if action then boundKey = key else boundKey = nil end
    return true
end
function SaveBindings() end
function GetCurrentBindingSet() return 1 end
function IsControlKeyDown() return false end
function IsAltKeyDown() return false end
function IsShiftKeyDown() return false end
DEFAULT_CHAT_FRAME = {AddMessage = function() end}
GameTooltip = {
    IsShown = function() return false end,
    SetOwner = function() end,
    SetText = function(self, ...) self.heading = {...} end,
    AddLine = function(self, ...) self.description = {...} end,
    Show = function() end,
    Hide = function() end,
}
Settings = {
    RegisterCanvasLayoutCategory = function(frame) return {frame = frame} end,
    RegisterAddOnCategory = function() end,
}

local addonHotkeyMode
local addon = {
    AbilityIconBorderStyles = {
        NONE = {label = "None"},
        QUICKSLOT = {label = "Quickslot frame", texture = "test", scale = 1},
    },
    AbilityIconBorderStyleOrder = {"NONE", "QUICKSLOT"},
    SetHotkeyMode = function(mode) addonHotkeyMode = mode end,
}
ForeverNPCAbilitiesDB = {
    enabled = true,
    showEnemyUnits = true,
    showFriendlyUnits = false,
    hotkeyMode = "TOGGLE",
    detailDisplayMode = "ALWAYS",
    detailLayout = "INLINE",
    abilityIconBorderStyle = "NONE",
    spellIconSize = 23,
    details = {range = true},
    colors = {name = {r = 0.3, g = 0.4, b = 0.5}},
}

function GetLocale() return "enUS" end
assert(loadfile("Locales.lua"))("ForeverNPCAbilities", addon)
assert(loadfile("Options.lua"))("ForeverNPCAbilities", addon)

local function findByText(text)
    for _, frame in ipairs(frames) do
        if frame.Text and frame.Text.text == text then
            return frame
        end
    end
    error("frame not found: " .. text)
end

local enabled = findByText("Enable NPC ability tooltips")
local enemy = findByText("Enemy units")
local friendly = findByText("Friendly units")
local range = findByText("Show Range")
local slider = ForeverNPCAbilitiesIconSizeSlider
local resetIconSizeButton
for _, frame in ipairs(frames) do
    if frame.text == "Reset icon size to default" then
        resetIconSizeButton = frame
        break
    end
end
assert(resetIconSizeButton and resetIconSizeButton.point[1] == "TOPLEFT")
assert(resetIconSizeButton.point[2] == slider and resetIconSizeButton.point[3] == "BOTTOMLEFT")
assert(resetIconSizeButton.point[5] < 0)
local title, titleUnderline
for _, frame in ipairs(frames) do
    if frame.text == "Forever NPC Abilities" then
        title = frame
        break
    end
end
for _, frame in ipairs(frames) do
    if frame.point and frame.point[2] == title and frame.atlas == "Options_HorizontalDivider" then
        titleUnderline = frame
        break
    end
end
assert(title and titleUnderline)
local borderLabel, previewLabel
for _, frame in ipairs(frames) do
    if frame.text == "Ability icon border texture" then
        borderLabel = frame
    elseif frame.text == "Preview (click to select)" then
        previewLabel = frame
    end
end
local borderDropdown = ForeverNPCAbilitiesBorderStyleDropdown
local bindingButton
for _, frame in ipairs(frames) do
    if frame.template == "UIMenuButtonStretchTemplate" then
        bindingButton = frame
        break
    end
end
assert(bindingButton)
assert(bindingButton.width == ForeverNPCAbilitiesHotkeyModeDropdown.width + 16)
bindingButton.scripts.OnEnter(bindingButton)
assert(bindingButton.nativeHover)
bindingButton.scripts.OnLeave(bindingButton)
assert(not bindingButton.nativeHover)
assert(borderLabel and previewLabel)
assert(previewLabel.textColor[1] == 1 and previewLabel.textColor[2] == 1 and previewLabel.textColor[3] == 1)
assert(borderDropdown.point[2] == borderLabel and previewLabel.point[2] == borderDropdown)
assert(borderDropdown.point[4] + previewLabel.point[4] == 0)
local previewIcons, previewGlows = {}, {}
for _, frame in ipairs(frames) do
    if frame.texture == "Interface\\Icons\\INV_Misc_QuestionMark" then
        previewIcons[#previewIcons + 1] = frame
    elseif frame.texture == "Interface\\AddOns\\ForeverNPCAbilities\\SelectionGlow" then
        previewGlows[#previewGlows + 1] = frame
    end
end
assert(#previewIcons == 2 and #previewGlows == 2)
local firstIcon = previewIcons[1]
local firstButton = firstIcon.parent
local previewContainer = firstButton.parent
assert(previewContainer.point[2] == previewLabel and previewContainer.point[4] == 0)
assert(firstButton.point[2] == previewContainer and firstButton.point[4] == 0)
assert(firstIcon.point[1] == "TOPLEFT" and firstIcon.point[2] == firstButton and firstIcon.point[4] == 0)
for _, glow in ipairs(previewGlows) do
    assert(glow.vertexColor[1] == 1 and glow.vertexColor[2] == 0.82)
    assert(glow.vertexColor[3] == 0 and glow.vertexColor[4] == 0.65)
end
local sectionLabels = {
    ["Show abilities for"] = true,
    ["Hotkey mode"] = true,
    ["Ability details"] = true,
    ["Ability icon border texture"] = true,
    ["Tooltip colors"] = true,
    ["Spell icon size"] = true,
}
local sectionCount = 0
for _, frame in ipairs(frames) do
    if sectionLabels[frame.text] then
        assert(frame.point[5] < friendly.point[5], frame.text .. " needs more space than an option row")
        sectionLabels[frame.text] = nil
        sectionCount = sectionCount + 1
    end
end
assert(sectionCount == 6)
for _, dropdown in ipairs({
    ForeverNPCAbilitiesHotkeyModeDropdown,
    ForeverNPCAbilitiesDetailDisplayDropdown,
    ForeverNPCAbilitiesDetailLayoutDropdown,
    borderDropdown,
}) do
    assert(dropdown.template == "WowStyle1DropdownTemplate")
    assert(dropdown.width == ForeverNPCAbilitiesDetailDisplayDropdown.width)
    dropdown.scripts.OnEnter(dropdown)
    assert(dropdown.nativeHover)
    dropdown.scripts.OnLeave(dropdown)
    assert(not dropdown.nativeHover)
end
local swatches = {}
for _, frame in ipairs(frames) do
    if frame.normalTexture == "Interface\\ChatFrame\\ChatFrameColorSwatch" then
        swatches[#swatches + 1] = frame
        assert(frame.point[1] == "RIGHT" and frame.point[3] == "LEFT")
        assert(frame.point[2].text and frame.point[4] < 0)
        assert(frame:GetNormalTexture().drawLayer == "BORDER")
        assert(frame.colorTexture.drawLayer == "ARTWORK")
    end
end
assert(#swatches == 8)
local nameSwatch = swatches[1]
local poisonSwatch = swatches[4]

enabled.scripts.OnEnter(enabled)
assert(GameTooltip.heading[1] == "Enable NPC ability tooltips")
assert(GameTooltip.heading[2] == 1 and GameTooltip.heading[3] == 0.82 and GameTooltip.heading[4] == 0)
assert(GameTooltip.description[2] == 1 and GameTooltip.description[3] == 1 and GameTooltip.description[4] == 1)
assert(GameTooltip.description[5] == true)

assert(not isVisible(addon.OptionsPanel), "options must start hidden")
ForeverNPCAbilitiesDB.colors.name = {r = 0.6, g = 0.7, b = 0.8}
addon.OptionsPanel:Show()
assert(bindingButton.nativeShow and bindingButton.text == "Description key: Not set")
bindingButton.scripts.OnClick(bindingButton, "LeftButton")
assert(bindingButton.keyboardEnabled and bindingButton.text == "Press a key (Esc to cancel)")
bindingButton.scripts.OnKeyDown(bindingButton, "ESCAPE")
assert(not bindingButton.keyboardEnabled and bindingButton.text == "Description key: Not set")
bindingButton.scripts.OnClick(bindingButton, "LeftButton")
bindingButton.scripts.OnKeyDown(bindingButton, "LSHIFT")
assert(not bindingButton.keyboardEnabled and bindingButton.text == "Description key: SHIFT")
bindingButton.scripts.OnClick(bindingButton, "RightButton")
assert(bindingButton.text == "Description key: Not set")
bindingButton.scripts.OnClick(bindingButton, "LeftButton")
bindingButton.scripts.OnKeyDown(bindingButton, "K")
assert(boundKey == "K" and bindingButton.text == "Description key: K")
bindingButton.scripts.OnClick(bindingButton, "RightButton")
assert(not boundKey and bindingButton.text == "Description key: Not set")
local initialUnderlineWidth = titleUnderline.width
local scrollFrame = titleUnderline.parent.parent
scrollFrame.scripts.OnSizeChanged(scrollFrame, scrollFrame:GetWidth() + 100)
assert(titleUnderline.width == initialUnderlineWidth + 100)
assert(enabled.checked == true and enemy.checked == true and friendly.checked == false)
assert(range.checked == true)
assert(ForeverNPCAbilitiesHotkeyModeDropdown.text == "Toggle")
assert(ForeverNPCAbilitiesDetailDisplayDropdown.text == "Always")
assert(#ForeverNPCAbilitiesDetailDisplayDropdown.entries == 2)
assert(ForeverNPCAbilitiesDetailLayoutDropdown.text == "Inline")
assert(ForeverNPCAbilitiesBorderStyleDropdown.text == "None")
assert(slider.value == 23)
resetIconSizeButton.scripts.OnClick()
assert(slider.value == 16 and ForeverNPCAbilitiesDB.spellIconSize == 16)
assert(nameSwatch.colorTexture.vertexColor[1] == 0.6)
assert(poisonSwatch.colorTexture.vertexColor[2] == ForeverNPCAbilitiesDB.colors.poison.g)
assert(previewGlows[1].shown and not previewGlows[2].shown)
ForeverNPCAbilitiesHotkeyModeDropdown:Pick("HOLD")
assert(ForeverNPCAbilitiesDB.hotkeyMode == "HOLD" and addonHotkeyMode == "HOLD")
assert(ForeverNPCAbilitiesHotkeyModeDropdown.text == "Hold")
ForeverNPCAbilitiesDetailDisplayDropdown:Pick("KEY")
assert(ForeverNPCAbilitiesDB.detailDisplayMode == "KEY")
assert(ForeverNPCAbilitiesDetailDisplayDropdown.text == "While key is active")
ForeverNPCAbilitiesDetailLayoutDropdown:Pick("UNDER")
assert(ForeverNPCAbilitiesDB.detailLayout == "UNDER" and ForeverNPCAbilitiesDetailLayoutDropdown.text == "Under name")
borderDropdown:Pick("QUICKSLOT")
assert(ForeverNPCAbilitiesDB.abilityIconBorderStyle == "QUICKSLOT" and borderDropdown.text == "Quickslot frame")
assert(not previewGlows[1].shown and previewGlows[2].shown)
borderDropdown:Pick("NONE")
assert(previewGlows[1].shown and not previewGlows[2].shown)
previewIcons[2].parent.scripts.OnClick()
assert(not previewGlows[1].shown and previewGlows[2].shown)
assert(borderDropdown.text == "Quickslot frame")
previewIcons[1].parent.scripts.OnClick()

addon.OptionsPanel:Hide()
ForeverNPCAbilitiesDB.enabled = false
ForeverNPCAbilitiesDB.hotkeyMode = "HOLD"
ForeverNPCAbilitiesDB.details.range = false
ForeverNPCAbilitiesDB.spellIconSize = 18
ForeverNPCAbilitiesDB.colors.name = {r = 0.2, g = 0.3, b = 0.4}
addon.OptionsPanel:Show()
assert(enabled.checked == false and range.checked == false)
assert(ForeverNPCAbilitiesHotkeyModeDropdown.text == "Hold")
assert(slider.value == 18)
assert(nameSwatch.colorTexture.vertexColor[1] == 0.2)

ColorPickerFrame = {
    SetupColorPickerAndShow = function(self, info) self.info = info end,
    GetColorRGB = function() return 0.9, 0.1, 0.2 end,
}
nameSwatch.scripts.OnClick(nameSwatch)
ColorPickerFrame.info.swatchFunc()
assert(nameSwatch.colorTexture.vertexColor[1] == 0.9)
assert(ForeverNPCAbilitiesDB.colors.name.r == 0.9)
ColorPickerFrame.info.cancelFunc({r = 0.2, g = 0.3, b = 0.4})
assert(nameSwatch.colorTexture.vertexColor[1] == 0.2)
assert(ForeverNPCAbilitiesDB.colors.name.r == 0.2)

print("Options lifecycle tests passed")
