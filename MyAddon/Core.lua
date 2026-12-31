local ADDON_NAME, NS = ...
MyAddon = NS
NS.Name = ADDON_NAME or "MyAddon"

local metaVersion = C_AddOns and C_AddOns.GetAddOnMetadata and C_AddOns.GetAddOnMetadata(NS.Name, "Version")
NS.Version = (type(metaVersion) == "string" and metaVersion ~= "") and metaVersion or "dev"

NS.Errors = {}
local errorSeen = {}

function NS.IsSecret(val)
    return issecretvalue ~= nil and issecretvalue(val)
end

function NS.Print(msg)
    local out = DEFAULT_CHAT_FRAME
    if out and out.AddMessage then
        out:AddMessage("|cff9b5de5" .. NS.Name .. "|r: " .. tostring(msg))
    end
end

function NS.RecordError(context, err)
    local key = tostring(context) .. ":" .. tostring(err)
    if errorSeen[key] then
        return
    end
    errorSeen[key] = true
    tinsert(NS.Errors, key)
    if #NS.Errors <= 5 then
        NS.Print("Error in " .. tostring(context) .. ": " .. tostring(err))
    end
end

function NS.SafeHook(obj, method, fn, label)
    if not obj or type(obj[method]) ~= "function" then
        return
    end
    hooksecurefunc(obj, method, function(...)
        local ok, err = pcall(fn, ...)
        if not ok then
            NS.RecordError(label or method, err)
        end
    end)
end

function NS.FormatBanner(name, version)
    return tostring(name) .. " v" .. tostring(version)
end

function NS.RunSelfTests()
    assert(NS.FormatBanner("MyAddon", "0.1.0") == "MyAddon v0.1.0", "FormatBanner failed")
    assert(type(NS.Version) == "string" and NS.Version ~= "", "Version missing")
    NS.Print("All self-tests passed.")
end

local frame = CreateFrame("Frame")
frame:RegisterEvent("ADDON_LOADED")
frame:RegisterEvent("PLAYER_LOGIN")
frame:SetScript("OnEvent", function(_, event, arg1)
    if event == "ADDON_LOADED" and arg1 == NS.Name then
        if type(MyAddonDB) ~= "table" then
            MyAddonDB = {}
        end
    elseif event == "PLAYER_LOGIN" then
        NS.Print("Loaded " .. NS.FormatBanner(NS.Name, NS.Version) .. " (/myaddon test)")
    end
end)

SLASH_MYADDON1 = "/myaddon"
SlashCmdList.MYADDON = function(msg)
    local cmd = (strtrim and strtrim(msg or "") or ""):lower()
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
