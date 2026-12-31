local ADDON_NAME, NS = ...
MyAddon = NS
NS.Name = ADDON_NAME or "MyAddon"

local metaVersion = C_AddOns and C_AddOns.GetAddOnMetadata and C_AddOns.GetAddOnMetadata(NS.Name, "Version")
NS.Version = (type(metaVersion) == "string" and metaVersion ~= "") and metaVersion or "dev"

NS.Errors = {}
local errorSeen = {}
local MAX_ERRORS = 50

function NS.IsSecret(val)
    return issecretvalue ~= nil and issecretvalue(val)
end

local function SafeText(val)
    if NS.IsSecret(val) then
        return "<secret>"
    end
    return tostring(val)
end

function NS.Print(msg)
    local out = DEFAULT_CHAT_FRAME
    if out and out.AddMessage then
        out:AddMessage("|cff9b5de5" .. NS.Name .. "|r: " .. SafeText(msg))
    end
end

function NS.RecordError(context, err)
    local key = SafeText(context) .. ":" .. SafeText(err)
    if errorSeen[key] or #NS.Errors >= MAX_ERRORS then
        return
    end
    errorSeen[key] = true
    tinsert(NS.Errors, key)
    if #NS.Errors <= 5 then
        NS.Print("Error in " .. SafeText(context) .. ": " .. SafeText(err))
    end
end

-- Supports both SafeHook("GlobalFunc", fn, label) and SafeHook(obj, "Method", fn, label)
function NS.SafeHook(target, methodOrFn, fnOrLabel, label)
    if type(target) == "string" then
        if type(_G[target]) ~= "function" then
            return
        end
        hooksecurefunc(target, function(...)
            local ok, err = pcall(methodOrFn, ...)
            if not ok then
                NS.RecordError(fnOrLabel or target, err)
            end
        end)
        return
    end
    if not target or (target.IsForbidden and target:IsForbidden()) then
        return
    end
    if type(target[methodOrFn]) ~= "function" then
        return
    end
    hooksecurefunc(target, methodOrFn, function(...)
        local ok, err = pcall(fnOrLabel, ...)
        if not ok then
            NS.RecordError(label or methodOrFn, err)
        end
    end)
end

function NS.FormatBanner(name, version)
    return SafeText(name) .. " v" .. SafeText(version)
end

function NS.RunSelfTests()
    assert(NS.FormatBanner("MyAddon", "0.1.0") == "MyAddon v0.1.0", "FormatBanner failed")
    assert(type(NS.Version) == "string" and NS.Version ~= "", "Version missing")
    NS.Print("All self-tests passed.")
end

local frame = CreateFrame("Frame")
frame:RegisterEvent("ADDON_LOADED")
frame:RegisterEvent("PLAYER_LOGIN")
frame:SetScript("OnEvent", function(self, event, arg1)
    if event == "ADDON_LOADED" and arg1 == NS.Name then
        if type(MyAddonDB) ~= "table" then
            MyAddonDB = {}
        end
        self:UnregisterEvent("ADDON_LOADED")
    elseif event == "PLAYER_LOGIN" then
        NS.Print("Loaded " .. NS.FormatBanner(NS.Name, NS.Version) .. " (/myaddon test)")
        self:UnregisterEvent("PLAYER_LOGIN")
    end
end)

SLASH_MYADDON1 = "/myaddon"
SlashCmdList.MYADDON = function(msg)
    local cmd = (SafeText(msg or ""):match("^%s*(.-)%s*$")):lower()
    if cmd == "test" then
        NS.RunSelfTests()
    elseif cmd == "errors" then
        if #NS.Errors == 0 then
            NS.Print("No recorded errors.")
        else
            for _, e in ipairs(NS.Errors) do
                NS.Print(e)
            end
        end
    else
        NS.Print(NS.FormatBanner(NS.Name, NS.Version) .. " — commands: /myaddon test, /myaddon errors")
    end
end
