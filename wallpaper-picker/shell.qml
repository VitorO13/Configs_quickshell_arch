pragma ComponentBehavior: Bound
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

ShellRoot {
    id: root
    property var snapshot: ({items: [], monitors: [], state: {mode: "monitor"}, applied: {}})
    property bool opened: false
    property bool backendReady: false
    property var pendingCommands: []
    property string output: ""
    property var config: ({top_margin: 42})
    readonly property real normalWidth: targetScreen
        ? Math.min(targetScreen.width - 24, 550 * Math.min(targetScreen.width / 1280, targetScreen.height / 720)) : 550
    readonly property string home: Quickshell.env("HOME")
    readonly property var targetScreen: Quickshell.screens.find(s => s.name === output) || Quickshell.screens[0]

    LiveController {
        id: liveFlow
        controller: root
        picker: picker
        pickerWindow: window
    }
    Theme {
        id: pickerTheme
        tint: (root.snapshot.applied[root.output] || {}).tint || "#716980"
    }
    FileView {
        path: root.home + "/.config/wallpaper-picker/config.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: {
            try {
                const value = JSON.parse(text());
                if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("Configuração inválida");
                root.config = value;
                root.command({action: "rescan"});
            } catch (e) { console.warn(e); }
        }
    }
    function command(value) {
        if (backend && backend.running && backendReady) backend.write(JSON.stringify(value) + "\n");
        else if (pendingCommands.length < 32) pendingCommands = pendingCommands.concat([value]);
    }
    function toggle() {
        if (!opened) {
            const focused = snapshot.monitors.find(m => m.focused);
            if (focused) output = focused.name;
            else if (!output && targetScreen) output = targetScreen.name;
            picker.reset();
        }
        opened = !opened;
    }
    Process {
        id: backend
        command: ["python", "-u", Quickshell.shellPath("backend/service.py")]
        running: true
        stdinEnabled: true
        stdout: SplitParser {
            onRead: line => {
                try {
                    const next = JSON.parse(line);
                    // Keep the model identity when only monitor/status fields changed.
                    if (next.items === undefined) next.items = root.snapshot.items;
                    root.snapshot = next;
                    if (root.output && !next.monitors.some(m => m.name === root.output)) {
                        const focused = next.monitors.find(m => m.focused) || next.monitors[0];
                        root.output = focused ? focused.name : "";
                    }
                    root.backendReady = true;
                    const pending = root.pendingCommands;
                    root.pendingCommands = [];
                    for (const value of pending) root.command(value);
                } catch (e) { console.warn(e); }
            }
        }
        stderr: SplitParser { onRead: line => console.warn("wallpaper-picker: " + line) }
        onExited: (code, status) => {
            root.backendReady = false;
            console.warn("wallpaper service exited: " + code);
            restartBackend.restart();
        }
    }
    Timer {
        id: restartBackend
        interval: 2000
        onTriggered: backend.running = true
    }
    IpcHandler {
        target: "picker"
        function toggle(): void { root.toggle(); }
        function close(): void { root.opened = false; }
        function outsideClick(session: string): void { liveFlow.externalClick(session); }
        function apply(path: string): void {
            root.command({action: "external", path: path, output: ""});
        }
    }
    PanelWindow {
        id: window
        screen: root.targetScreen
        visible: root.opened || picker.reveal > .001
        anchors.top: true
        exclusionMode: ExclusionMode.Ignore
        exclusiveZone: 0
        implicitWidth: Math.min(root.normalWidth * 2, root.targetScreen ? root.targetScreen.width - 24 : 1100)
        implicitHeight: picker.height
        margins.top: root.config.avoid_top_bar === false ? 5 : (root.config.top_margin || 42)
        color: "transparent"
        WlrLayershell.namespace: "quickshell:wallpaperPicker"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: root.opened ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        mask: Region { item: picker; radius: picker.radius }
        Picker {
            id: picker
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: parent.top
            designWidth: root.normalWidth
            width: Math.min(window.width, designWidth * (2 - reveal))
            height: designWidth * (65 + (85 + (expanded ? 170 : 0)) * reveal) / 550
            snapshot: root.snapshot
            theme: pickerTheme
            output: root.output
            reveal: root.opened ? 1 : 0
            opacity: Math.min(1, reveal * 5)
            Behavior on reveal { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
            confirming: liveFlow.confirming
            onConfirmRequested: liveFlow.confirm("enter", null)
            onAssignmentRequested: command => liveFlow.confirm("button", command)
            onFavoriteRequested: path => root.command({action: "favorite", path: path})
            onCloseRequested: root.opened = false
            onModeRequested: mode => root.command({action: "mode", mode: mode})
            onOutputRequested: output => { const expanded = picker.expanded; root.output = output; picker.reset(); picker.expanded = expanded; }
        }
        onVisibleChanged: { if (visible) picker.forceActiveFocus(); }
    }
}
