-- Iconic Arsenal: pin check (CET mod)
-- Records where V stands, for iconic weapons whose map pin is doubtful.
-- Open the CET overlay to see the window. Each record is appended to positions.jsonl in this mod's folder.
-- Hotkeys (bind them in CET > Bindings): record for the selected weapon, select the next weapon.

local OUT = "positions.jsonl"

-- x, y, z = the page's current pin (CET world metres: x east, y north). how = where to stand.
local TARGETS = {
  { g = "Dogtown", id = "rook", name = "Rook", x = -1737.6, y = -2351.2, z = 31.4,
    how = "Slider's stash cache at the base of The Needle, by the blue Aesculapius Inc. sign (keypad code 941229). Stand at the cache." },
  { g = "Dogtown", id = "taigan", name = "Taigan", job = "Airdrop: Montezuma's Throne", x = -1678.7, y = -2423.3, z = 39.9,
    how = "Airdrop crate on the north (north-east) tower of Montezuma's Throne / Capitan Caliente. Stand by the crate, or at the foot of that tower if you can't get up (say so in the note)." },
  { g = "Dogtown", id = "hercules-3ax", name = "Hercules 3AX", job = "Gig: Roads to Redemption", x = -1394.2, y = -2116.8, z = 68.9,
    how = "Nighthawks Rehabilitation Center inside the EBM Petrochem Stadium: the shooting-range / storage section where the weapon lies. Stand in that room." },
  { g = "Dogtown", id = "alabai", name = "Alabai", x = -1880.9, y = -2464.6, z = 35.6,
    how = "Airdrop cache on a roof across the street from the Brave Atlas bar. Stand at the cache. If you can't find it, record at the Brave Atlas entrance and say so in the note." },
  { g = "Dogtown", id = "borzaya", name = "Borzaya", x = -1880.9, y = -2464.6, z = 35.6,
    how = "One-time airdrop that lands in front of the Brave Atlas bar. Stand in front of the bar's entrance." },
  { g = "Dogtown", id = "laika", name = "Laika", x = -1880.9, y = -2464.6, z = 35.6,
    how = "Airdrop in the swimming pool of the Los Osos Motel. Stand at the pool." },
  { g = "Dogtown", id = "umbra-x-mod2", name = "Umbra X-MOD2", x = -2141.5, y = -2855.5, z = 119.1,
    how = "Wild Blue hotel, behind the Akebono Hotel / just north of Terra Cognita (in through the parking garage). Stand where the weapon lies." },
  { g = "Dogtown", id = "cut-o-matic-x-mod2", name = "Cut-o-Matic X-MOD2", x = -2173.8, y = -3023.9, z = 115.2,
    how = "John Blum's body in a small ravine south of the Terra Cognita entrance, past the rocket statue, between the ESC Explorer and Digimmortal. Stand at the body." },
  { g = "Night City", id = "fenrir", name = "Fenrir", x = -1928.6, y = 2771.0, z = 7.2,
    how = "Northside docks warehouse: the table next to the captive monk (Bhikkhu). Stand at the table and type the Side Job name your journal shows in the note." },
  { g = "Night City", id = "genjiroh", name = "Genjiroh", x = 486.0, y = 1224.2, z = 229.3,
    how = "Arasaka Estate, North Oak: the desk inside. Stand at the desk if you can get in, and note which job you're on (if any)." },
  { g = "Needs an older save", id = "satori", name = "Satori", job = "Main Job: The Heist", x = -2227.5, y = 1767.9, z = 308.0,
    how = "Saburo Arasaka's AV on the Konpeki Plaza landing pad. Only reachable during The Heist: skip it unless you have a save from then." },
  { g = "Needs an older save", id = "pride", name = "Pride", job = "Main Job: Knockin' on Heaven's Door", x = -1441.5, y = 202.9, z = 16.4,
    how = "Arasaka Tower, where you fight Adam Smasher. Only reachable in that ending: skip it unless you have a save from then." },
  { g = "Anything else", id = "other", name = "Other spot",
    how = "Any other weapon or place worth pinning: type the weapon and what's here in the note, then record." },
}

local S = { overlay = false, sel = 1, note = "", tp = false, history = {} }
local atan2 = math.atan2 or math.atan
local DIRS = { "north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west" }

local function hud(msg)
  pcall(function() Game.GetPlayer():SetWarningMessage(msg) end)
end

local function say(msg)          -- message list at the bottom of the window, newest first
  table.insert(S.history, 1, msg)
  while #S.history > 6 do table.remove(S.history) end
end

local function where()
  local p = Game.GetPlayer()
  if not p then return nil end
  local ok, v = pcall(function() return p:GetWorldPosition() end)
  if not ok or not v then return nil end
  local yaw = 0
  pcall(function() yaw = p:GetWorldYaw() end)
  return { x = v.x, y = v.y, z = v.z, yaw = yaw }
end

local function jstr(s)
  s = tostring(s or "")
  s = s:gsub('[%c"\\]', function(c)
    if c == '"' then return '\\"' elseif c == "\\" then return "\\\\" elseif c == "\n" then return "\\n" end
    return string.format("\\u%04x", c:byte())
  end)
  return '"' .. s .. '"'
end

local function guide(t, p)
  if not t.x then return "" end
  local dx, dy, dz = t.x - p.x, t.y - p.y, t.z - p.z
  local d = math.sqrt(dx * dx + dy * dy)
  local ang = (math.deg(atan2(dx, dy)) + 360) % 360
  local dir = DIRS[math.floor((ang + 22.5) / 45) % 8 + 1]
  if d < 3 then return string.format("You're on the current pin (%.0f m height difference).", dz) end
  return string.format("Current pin: %.0f m %s of you, %.0f m %s.", d, dir, math.abs(dz), dz >= 0 and "higher" or "lower")
end

local function record(t)
  local p = where()
  if not p then say("No player yet: load a save first."); return end
  local when = ""
  pcall(function() when = os.date("%Y-%m-%d %H:%M:%S") end)
  local line = string.format('{"time":%s,"id":%s,"name":%s,"x":%.2f,"y":%.2f,"z":%.2f,"yaw":%.1f,"note":%s}',
    jstr(when), jstr(t.id), jstr(t.name), p.x, p.y, p.z, p.yaw, jstr(S.note))
  local ok, err = pcall(function()
    local f = assert(io.open(OUT, "a"))
    f:write(line, "\n")
    f:close()
  end)
  print("[IconicPinCheck] " .. line)
  if ok then
    t.done = (t.done or 0) + 1
    say(string.format("Saved %s at x %.1f, y %.1f, z %.1f%s", t.name, p.x, p.y, p.z, S.note ~= "" and (" (" .. S.note .. ")") or ""))
    S.note = ""
    hud("Pin check: saved " .. t.name)
  else
    say("Could not write " .. OUT .. ": " .. tostring(err))
    hud("Pin check: could not save, see the CET window")
  end
end

local function teleport(t)
  local ok, err = pcall(function()
    Game.GetTeleportationFacility():Teleport(Game.GetPlayer(), Vector4.new(t.x, t.y, t.z + 1.5, 1), EulerAngles.new(0, 0, 0))
  end)
  say(ok and ("Teleported to the current pin for " .. t.name .. ". Walk to the real spot, then record.") or ("Teleport failed: " .. tostring(err)))
end

local function nextTarget()
  S.sel = S.sel % #TARGETS + 1
  hud("Pin check: " .. TARGETS[S.sel].name)
end

registerForEvent("onInit", function()
  -- Count records already saved in earlier sessions.
  local ok = pcall(function()
    local f = io.open(OUT, "r")
    if not f then return end
    for line in f:lines() do
      local id = line:match('"id":"([^"]+)"')
      for _, t in ipairs(TARGETS) do if t.id == id then t.done = (t.done or 0) + 1 end end
    end
    f:close()
  end)
  print("[IconicPinCheck] loaded" .. (ok and "" or " (could not read earlier records)"))
end)

registerForEvent("onOverlayOpen", function() S.overlay = true end)
registerForEvent("onOverlayClose", function() S.overlay = false end)

registerHotkey("iconic_pin_record", "Record position for the selected weapon", function() record(TARGETS[S.sel]) end)
registerHotkey("iconic_pin_next", "Select the next weapon", nextTarget)

registerForEvent("onDraw", function()
  if not S.overlay then return end
  ImGui.SetNextWindowSize(480, 640, ImGuiCond.FirstUseEver)
  if ImGui.Begin("Iconic Arsenal: pin check") then
    local p = where()
    if p then
      ImGui.Text(string.format("You: x %.1f   y %.1f   z %.1f", p.x, p.y, p.z))
    else
      ImGui.Text("Load a save to start.")
    end
    ImGui.Separator()

    local group
    for i, t in ipairs(TARGETS) do
      if t.g ~= group then
        group = t.g
        ImGui.TextColored(0.33, 0.88, 0.9, 1, group)
      end
      local label = "   " .. t.name .. ((t.done or 0) > 0 and ("   [saved " .. t.done .. "]") or "") .. "##" .. i
      if ImGui.Selectable(label, S.sel == i) then S.sel = i end
    end
    ImGui.Separator()

    local t = TARGETS[S.sel]
    ImGui.TextColored(0.94, 0.76, 0.35, 1, t.name .. (t.job and ("   " .. t.job) or ""))
    ImGui.TextWrapped(t.how)
    if p and t.x then ImGui.TextWrapped(guide(t, p)) end

    S.note = ImGui.InputText("Note", S.note, 200)
    if ImGui.Button("Record here for " .. t.name) then record(t) end
    ImGui.SameLine()
    if ImGui.Button("Next weapon") then nextTarget() end

    if t.x then
      S.tp = ImGui.Checkbox("I saved my game: allow teleport to the current pin", S.tp)
      if S.tp and ImGui.Button("Teleport to the current pin") then teleport(t) end
    end

    if #S.history > 0 then
      ImGui.Separator()
      for _, h in ipairs(S.history) do ImGui.TextWrapped(h) end
    end
  end
  ImGui.End()
end)
