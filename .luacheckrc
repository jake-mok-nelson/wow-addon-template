-- Luacheck config for Lua 5.1 / WoW Forever (## Interface: 16001)
std = "lua51"
max_line_length = false

ignore = {
    "212", -- unused argument (common in WoW event/hook callbacks)
}

globals = {
    "MyAddon",
    "MyAddonDB",
    "SLASH_MYADDON1",
    "SlashCmdList",
}

read_globals = {
    "BackdropTemplateMixin",
    "C_AddOns",
    "C_Timer",
    "CreateFrame",
    "DEFAULT_CHAT_FRAME",
    "EnumerateFrames",
    "EventUtil",
    "GameTooltip",
    "GetMinimapShape",
    "GetMouseFoci",
    "GetMouseFocus",
    "InCombatLockdown",
    "IsAddOnLoaded",
    "ReloadUI",
    "UIParent",
    "UISpecialFrames",
    "hooksecurefunc",
    "issecretvalue",
    "strsplit",
    "strtrim",
    "tinsert",
}
