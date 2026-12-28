-- Installed at runtime with hyprctl eval. No saved config, focus grab or input device.
local spec = __SPEC__
local key = "_wallpaper_picker_live_clicks"
local old = _G[key]
if old and old.ready and old.session == spec.session and spec.operation == "renew" then
    old.remaining = 15
    old.box = spec.box or old.box
    old.sent = false
    return
end
if spec.operation == "stop" and (not old or old.session ~= spec.session) then return end
if old then
    for _, bind in ipairs(old.binds) do bind:remove() end
    old.timer:set_enabled(false)
    old.binds = {}
    old.session = nil
    old.ready = false
end
if spec.operation == "stop" then return end
-- Reuse one dormant timer: hl.timer objects live until the config is unloaded.
local state = old or {binds = {}}
state.session, state.box, state.remaining, state.sent = spec.session, spec.box, 15, false
state.ready = false
_G[key] = state
local function stop()
    if _G[key] ~= state then return end
    for _, bind in ipairs(state.binds) do bind:remove() end
    state.binds = {}
    state.session = nil
    state.ready = false
    state.timer:set_enabled(false)
end
if not state.timer then
    state.timer = hl.timer(function()
        state.remaining = state.remaining - 1
        if state.remaining <= 0 then stop() end
    end, {timeout = 1000, type = "repeat"})
else
    state.timer:set_enabled(true)
end
local function inside(px, py, x, y, w, h, r)
    if px < x or py < y or px >= x+w or py >= y+h then return false end
    r = math.min(r, w/2, h/2)
    local cx = math.max(x+r, math.min(px, x+w-r))
    local cy = math.max(y+r, math.min(py, y+h-r))
    return (px-cx)^2 + (py-cy)^2 <= r*r
end
local function clicked()
    if state.sent or _G[key] ~= state then return end
    local cursor = hl.get_cursor_pos()
    if not cursor then return end
    local box = state.box
    for _, layer in ipairs(hl.get_layers({namespace = "quickshell:wallpaperPicker"})) do
        if layer.mapped and layer.pid == spec.pid then
            -- Layer and cursor coordinates are compositor logical coordinates.
            -- The compositor already knows a newly expanded/collapsed height;
            -- do not misclassify an internal click while geometry IPC catches up.
            if inside(cursor.x, cursor.y, layer.x+box.x, layer.y+box.y, box.w, layer.h, box.r) then return end
            state.sent = true
            hl.exec_cmd(spec.command)
            return
        end
    end
end
for button = 272, 279 do
    table.insert(state.binds, hl.bind("mouse:" .. button, clicked, {
        non_consuming = true, transparent = true, ignore_mods = true,
        submap_universal = true, description = "wallpaper-picker temporary outside click"
    }))
end
state.ready = true
