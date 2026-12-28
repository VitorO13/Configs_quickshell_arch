-- Transient, non-consuming mouse observers. A lease removes them even if the
-- controller crashes. Coordinates include both the frame and dedicated Kitty.
local token, rect, terminal_pid, operation = __TOKEN__, __RECT__, __PID__, __OPERATION__
local old = _G._quick_notes_outside
local function clear(state)
    for _, binding in ipairs(state.binds) do binding:remove() end
    state.binds = {}
    state.timer:set_enabled(false)
    state.remaining = 0
end
if operation == "stop" then
    if old and old.token == token then clear(old) end
    return
end
if old and old.token == token and old.remaining > 0 then
    old.rect, old.pid, old.remaining = rect, terminal_pid, 12
    return
end
if old then clear(old) end
local state = { token = token, rect = rect, pid = terminal_pid, remaining = 12, binds = {} }
_G._quick_notes_outside = state
state.timer = hl.timer(function()
    state.remaining = state.remaining - 1
    if state.remaining <= 0 then clear(state) end
end, {timeout = 1000, type = "repeat"})
local function contains(point, r)
    return point.x >= r.x and point.x < r.x + r.width
        and point.y >= r.y and point.y < r.y + r.height
end
local function clicked()
    local point = hl.get_cursor_pos()
    if not point or contains(point, state.rect) then return end
    if state.pid > 0 then
        for _, w in ipairs(hl.get_windows()) do
            if w.pid == state.pid and w.class == "quick-notes.kitty" and w.visible then
                local at, size = w.at, w.size
                if contains(point, {x=at.x, y=at.y, width=size.x, height=size.y}) then return end
            end
        end
    end
    clear(state)
    hl.exec_cmd("qs -c quick-notes ipc call panel outside " .. token)
end
for button = 272, 279 do
    table.insert(state.binds, hl.bind("mouse:" .. button, clicked, {
        non_consuming = true, transparent = true, ignore_mods = true,
        submap_universal = true, description = "quick-notes temporary outside click"
    }))
end
