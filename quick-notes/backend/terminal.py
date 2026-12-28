#!/usr/bin/env python3
"""Session controller. JSON accepts panel commands only, never note content."""
import json
import ctypes
import os
import selectors
import secrets
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

from geometry import Rect, clamp, drag, initial, terminal_rect, workarea

APP_CLASS = "quick-notes.kitty"
PARK = "special:quick-notes-hidden"


def parent_guard(parent):
    # Kitty must not outlive a crashed/reloaded controller (Linux PR_SET_PDEATHSIG).
    ctypes.CDLL(None).prctl(1, signal.SIGTERM)
    if os.getppid() != parent:
        os.kill(os.getpid(), signal.SIGTERM)


def hypr(*args):
    result = subprocess.run(["hyprctl", *args], text=True, capture_output=True, timeout=2)
    if result.returncode or result.stdout.startswith("error:"):
        raise RuntimeError((result.stderr or result.stdout).strip()[:200])
    return result.stdout


def query(name):
    return json.loads(hypr("-j", name))


def lua(code):
    return hypr("eval", "do\n" + code + "\nend")


def owned(client, process):
    return bool(process and process.poll() is None and client.get("class") == APP_CLASS
                and client.get("pid") == process.pid)


class Controller:
    def __init__(self):
        self.opened = False
        self.tab = "notes"
        self.output = ""
        self.rect = None
        self.monitors = []
        self.process = None
        self.client = None
        self.ready = False
        self.previous = ""
        self.restore_requested = False
        self.error = ""
        self.dragging = None
        self.last_state = None
        self.last_sync = None
        self.launched = False
        self.spawned_at = 0
        self.workspace = ""
        self.token = secrets.token_hex(16)
        self.outside_at = 0
        self.outside_installed = False
        self.refresh()

    def refresh(self):
        self.monitors = query("monitors")
        if not self.monitors:
            raise RuntimeError("Nenhum monitor ativo")
        removed = bool(self.output and not any(m["name"] == self.output for m in self.monitors))
        if not any(m["name"] == self.output for m in self.monitors):
            self.output = self.focused()["name"]
        self.rect = clamp(self.rect, self.area()) if self.rect else initial(self.area())
        workspace = self.monitor()["activeWorkspace"]["name"]
        if self.opened and not removed and self.workspace and workspace != self.workspace:
            self.close(restore=False)
        self.workspace = workspace
        clients = query("clients")
        self.client = next((c for c in clients if owned(c, self.process)), None)
        if self.client and self.opened and self.tab == "terminal":
            rect = terminal_rect(self.rect)
            if (self.client["at"] != [rect.x, rect.y]
                    or self.client["size"] != [rect.width, rect.height]
                    or self.client["workspace"]["name"] != workspace):
                self.last_sync = None
        if self.process and not self.client and time.monotonic() - self.spawned_at > 8:
            if self.process.poll() is None:
                self.error = "O Kitty não apresentou uma janela. Tente abrir novamente."
        self.sync()

    def focused(self):
        return next((m for m in self.monitors if m.get("focused")), self.monitors[0])

    def monitor(self):
        return next(m for m in self.monitors if m["name"] == self.output)

    def area(self):
        return workarea(self.monitor())

    def for_client(self, code):
        if not self.client or not owned(self.client, self.process):
            return
        # Resolve again inside the compositor to reject closed/reused addresses.
        lua("local w=hl.get_window(" + json.dumps("address:" + self.client["address"]) + "); "
            + f'if w and w.class == "{APP_CLASS}" and w.pid == {self.process.pid} then '
            + code + " end")

    def spawn(self):
        if self.process and self.process.poll() is None:
            return
        self.error = ""
        self.last_sync = None
        self.launched = True
        self.spawned_at = time.monotonic()
        # Rules affect only this app id. Default kitty.conf, shell and mappings are loaded.
        lua('if _G._quick_notes_rule then _G._quick_notes_rule:set_enabled(false) end; '
            '_G._quick_notes_rule=hl.window_rule({match={class="^quick-notes\\\\.kitty$"},'
            'float=true,no_initial_focus=true,no_anim=true,no_blur=false,'
            'border_size=0,rounding=18,no_shadow=true,workspace="special:quick-notes-hidden silent"})')
        parent = os.getpid()
        self.process = subprocess.Popen(["kitty", "--class", APP_CLASS, "--title", "Terminal · Notas"],
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, preexec_fn=lambda: parent_guard(parent))

    def outside(self, stop=False):
        if stop and not self.outside_installed:
            return
        if not stop and not self.opened:
            return
        source = Path(__file__).with_name("outside.lua").read_text()
        rect = self.rect
        rect_lua = f'{{x={rect.x},y={rect.y},width={rect.width},height={rect.height}}}'
        pid = self.process.pid if self.ready else 0
        lua(source.replace("__TOKEN__", json.dumps(self.token)).replace("__RECT__", rect_lua)
            .replace("__PID__", str(pid)).replace("__OPERATION__", json.dumps("stop" if stop else "renew")))
        self.outside_installed = not stop
        self.outside_at = time.monotonic() + 4

    def sync(self):
        visible = self.opened and self.tab == "terminal"
        self.ready = bool(visible and self.client)
        if not self.client:
            self.last_sync = None
            return
        monitor = self.monitor()
        workspace = monitor["activeWorkspace"]["name"] if visible else PARK
        rect = terminal_rect(self.rect)
        key = (workspace, rect, self.client["address"])
        if key == self.last_sync:
            return
        code = 'hl.dispatch(hl.dsp.window.move({window=w,workspace=' + json.dumps(workspace) + ',follow=false})); '
        if visible:
            code += (f'hl.dispatch(hl.dsp.window.resize({{window=w,x={rect.width},y={rect.height},relative=false}})); '
                     f'hl.dispatch(hl.dsp.window.move({{window=w,x={rect.x},y={rect.y},relative=false}})); ')
        self.for_client(code)
        self.last_sync = key
        self.error = ""

    def focus_terminal(self):
        if self.ready:
            self.for_client('hl.dispatch(hl.dsp.focus({window=w}));')

    def close(self, restore=True):
        self.opened = False
        self.restore_requested = restore
        self.dragging = None
        self.sync()
        self.outside(stop=True)
        self.restore_focus()

    def restore_focus(self):
        if self.restore_requested and not self.opened and self.previous:
            # Never switch workspace to restore a window on another workspace.
            lua('local w=hl.get_window(' + json.dumps("address:" + self.previous) + '); '
                'local m=hl.get_active_monitor(); '
                'if w and w.visible and m and m.name == ' + json.dumps(self.output)
                + ' then hl.dispatch(hl.dsp.focus({window=w})) end')

    def command(self, value):
        action = value.get("action")
        if action in ("toggle", "open"):
            if self.opened and action == "toggle":
                self.close()
            else:
                self.refresh()
                active = query("activewindow")
                self.previous = active.get("address", "")
                old = self.monitor()
                new = self.focused()
                self.output = new["name"]
                self.rect = clamp(Rect(self.rect.x - old["x"] + new["x"],
                                       self.rect.y - old["y"] + new["y"],
                                       self.rect.width, self.rect.height), self.area())
                self.opened = True
                self.restore_requested = False
                self.workspace = new["activeWorkspace"]["name"]
                if self.tab == "terminal" and not self.launched:
                    self.spawn()
                self.sync()
                self.focus_terminal()
                self.outside()
        elif action == "close":
            self.close()
        elif action == "outside" and value.get("token") == self.token:
            self.close(restore=False)
        elif action == "tab" and value.get("tab") in ("notes", "terminal"):
            self.tab = value["tab"]
            if self.tab == "terminal" and not self.launched:
                self.spawn()
            self.sync()
            self.focus_terminal()
            self.outside()
        elif action == "launch":
            if self.process and not self.client and time.monotonic() - self.spawned_at > 8:
                self.process.terminate()
                self.process.wait(timeout=2)
            self.spawn()
        elif action == "focus":
            self.focus_terminal()
        elif action == "restore":
            self.restore_focus()
            self.restore_requested = False
        elif action == "drag" and value.get("edge") in ("move", "n", "s", "e", "w", "ne", "nw", "se", "sw"):
            cursor = query("cursorpos")
            self.dragging = (value["edge"], self.rect, cursor)
        elif action == "release":
            self.tick_drag()
            self.dragging = None
            self.focus_terminal()
            self.outside()
        elif action == "geometry":
            # Geometry-only IPC supports diagnostics without exposing editor contents.
            self.rect = clamp(Rect(*(int(value[k]) for k in ("x", "y", "width", "height"))), self.area())
            self.sync()
            self.outside()

    def tick_drag(self):
        if self.dragging:
            edge, rect, start = self.dragging
            cursor = query("cursorpos")
            self.rect = drag(rect, self.area(), edge, cursor["x"] - start["x"], cursor["y"] - start["y"])
            self.sync()

    def emit(self):
        m = self.monitor()
        state = dict(opened=self.opened, tab=self.tab, output=self.output,
                     geometry=self.rect.data(), origin=dict(x=m["x"], y=m["y"]),
                     terminalAlive=bool(self.client), terminalReady=self.ready,
                     restoreFocus=self.restore_requested,
                     terminalStarting=bool(self.process and self.process.poll() is None
                                           and not self.client and time.monotonic() - self.spawned_at < 8),
                     error=self.error)
        if state != self.last_state:
            print(json.dumps(state), flush=True)
            self.last_state = state

    def shutdown(self):
        # Only the child created here; never kill by name or class.
        if self.process and self.process.poll() is None:
            self.process.terminate()
        try:
            self.outside(stop=True)
            lua('if _G._quick_notes_rule then _G._quick_notes_rule:set_enabled(false) end')
        except (RuntimeError, OSError, subprocess.TimeoutExpired):
            pass


def main():
    controller = Controller()
    stopped = False

    def stop(*_):
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    selector = selectors.DefaultSelector()
    selector.register(sys.stdin, selectors.EVENT_READ)
    events = None
    try:
        signature = os.environ["HYPRLAND_INSTANCE_SIGNATURE"]
        path = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "hypr" / signature / ".socket2.sock"
        events = socket.socket(socket.AF_UNIX)
        events.connect(str(path))
        events.setblocking(False)
        selector.register(events, selectors.EVENT_READ)
    except (KeyError, OSError):
        if events:
            events.close()
        events = None  # Periodic reconciliation also covers reconnection.
    buffer = b""
    refresh_at = 0
    try:
        while not stopped:
            try:
                for key, _ in selector.select(.025 if controller.dragging else .15):
                    chunk = os.read(key.fd, 65536)
                    if key.fileobj is events:
                        if not chunk:
                            selector.unregister(events)
                            events.close()
                            events = None
                        if any(name in chunk for name in (b"workspace", b"monitor", b"openwindow", b"closewindow")):
                            refresh_at = 0
                        continue
                    if not chunk:
                        stopped = True
                        break
                    buffer += chunk
                    if len(buffer) > 65536:
                        raise ValueError("Comando excede o limite")
                    while b"\n" in buffer:
                        line, buffer = buffer.split(b"\n", 1)
                        try:
                            controller.command(json.loads(line))
                        except (ValueError, KeyError, TypeError, AttributeError):
                            controller.error = "Comando inválido"
                if time.monotonic() >= refresh_at:
                    was_ready = controller.ready
                    controller.refresh()
                    if controller.ready and not was_ready:
                        controller.focus_terminal()
                        controller.outside()
                    refresh_at = time.monotonic() + (1 if controller.opened else 3)
                controller.tick_drag()
                if controller.opened and time.monotonic() >= controller.outside_at:
                    controller.outside()
                controller.emit()
            except (RuntimeError, OSError, subprocess.TimeoutExpired):
                controller.error = "Conexão com Hyprland indisponível"
                controller.ready = False
                controller.emit()
    finally:
        controller.shutdown()
        selector.close()
        if events:
            events.close()


if __name__ == "__main__":
    main()
