#!/usr/bin/env python3
"""Temporarily observe Hyprland clicks without consuming them."""
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

LUA = r'''
do
local pid, session, operation = __PID__, __SESSION__, __OPERATION__
local key = "_login_picker_outside_clicks"
local old = _G[key]
if operation == "stop" then
    if old and old.session == session then
        for _, binding in ipairs(old.binds) do binding:remove() end
        old.binds = {}
        old.session = nil
        old.timer:set_enabled(false)
    end
    return
end
if old and old.session == session then old.remaining = 15; return end
if old then
    for _, binding in ipairs(old.binds) do binding:remove() end
    old.timer:set_enabled(false)
end
local state = old or { binds = {} }
state.binds, state.session, state.remaining, state.sent = {}, session, 15, false
_G[key] = state
local function stop()
    for _, binding in ipairs(state.binds) do binding:remove() end
    state.binds = {}
    state.session = nil
    state.timer:set_enabled(false)
end
if not state.timer then
    state.timer = hl.timer(function()
        state.remaining = state.remaining - 1
        if state.remaining <= 0 then stop() end
    end, {timeout = 1000, type = "repeat"})
else state.timer:set_enabled(true) end
local function clicked()
    if state.sent or state.session ~= session then return end
    local cursor = hl.get_cursor_pos()
    if not cursor then return end
    for _, layer in ipairs(hl.get_layers({namespace = "quickshell:loginPicker"})) do
        if layer.mapped and layer.pid == pid then
            if cursor.x >= layer.x and cursor.x < layer.x + layer.w
                and cursor.y >= layer.y and cursor.y < layer.y + layer.h then return end
            state.sent = true
            hl.exec_cmd("quickshell -c login-picker ipc call picker outsideClick " .. session)
            return
        end
    end
end
for button = 272, 279 do
    table.insert(state.binds, hl.bind("mouse:" .. button, clicked, {
        non_consuming = true, transparent = true, ignore_mods = true,
        submap_universal = true, description = "login-picker temporary outside click"
    }))
end
end
'''

def main():
    if len(sys.argv) != 3 or not sys.argv[1].isdigit() or not re.fullmatch(r"[A-Za-z0-9_]{1,100}", sys.argv[2]):
        raise ValueError("Sessão inválida")
    pid, session = sys.argv[1:]
    env = os.environ.copy()
    hypr_dir = Path(env.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "hypr"
    current = env.get("HYPRLAND_INSTANCE_SIGNATURE", "")
    if not current or not (hypr_dir / current / ".socket.sock").exists():
        instances = [path.parent.name for path in hypr_dir.glob("*/.socket.sock")]
        if len(instances) != 1:
            raise RuntimeError("Não foi possível identificar a sessão ativa do Hyprland.")
        env["HYPRLAND_INSTANCE_SIGNATURE"] = instances[0]

    def evaluate(operation):
        source = LUA.replace("__PID__", pid).replace("__SESSION__", json.dumps(session)).replace("__OPERATION__", json.dumps(operation))
        result = subprocess.run(["hyprctl", "eval", source], capture_output=True, text=True, timeout=4, env=env)
        if result.returncode or result.stdout.strip().lower() not in ("", "ok"):
            raise RuntimeError((result.stderr or result.stdout).strip())

    stopped = False
    def stop(signum, frame):
        nonlocal stopped
        stopped = True
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        while not stopped:
            evaluate("renew")
            for _ in range(30):
                if stopped:
                    break
                time.sleep(.1)
    finally:
        evaluate("stop")

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        print("Clique fora indisponível: " + str(error), file=sys.stderr)
        sys.exit(1)
