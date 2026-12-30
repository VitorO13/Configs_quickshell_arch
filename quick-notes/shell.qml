pragma ComponentBehavior: Bound
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

ShellRoot {
    id: root
    property var snapshot: ({opened: false, tab: "notes", geometry: {x: 8, y: 50, width: 900, height: 600}, origin: {x: 0, y: 0}})
    property bool ready: false
    property var pending: []
    readonly property var targetScreen: Quickshell.screens.find(s => s.name === snapshot.output) || Quickshell.screens[0]
    function command(value) {
        if (ready) backend.write(JSON.stringify(value) + "\n");
        else pending = pending.concat([value]);
    }
    Component.onCompleted: Quickshell.watchFiles = false
    Theme { id: panelTheme }
    readonly property alias notesStore: notesStorage
    NotesStore { id: notesStorage }
    Process {
        id: backend
        command: ["python", "-B", "-u", Quickshell.shellPath("backend/terminal.py")]
        running: true
        stdinEnabled: true
        stdout: SplitParser {
            onRead: line => {
                const next = JSON.parse(line);
                const opening = next.opened && !root.snapshot.opened;
                const focusTerminal = next.opened && next.terminalReady && (!root.snapshot.terminalReady || opening);
                const restoreFocus = !next.opened && root.snapshot.opened && next.restoreFocus;
                root.snapshot = next;
                if (opening && next.tab === "notes") Qt.callLater(panel.focusNotes);
                if (focusTerminal) terminalFocus.restart();
                if (restoreFocus) previousFocus.restart();
                if (!root.ready) {
                    root.ready = true;
                    const values = root.pending; root.pending = [];
                    for (const value of values) root.command(value);
                }
            }
        }
        onExited: { root.ready = false; root.snapshot = Object.assign({}, root.snapshot, {opened: false}); restartBackend.restart(); }
    }
    Timer { id: restartBackend; interval: 2000; onTriggered: backend.running = true }
    Timer { id: terminalFocus; interval: 120; onTriggered: root.command({action: "focus"}) }
    Timer { id: previousFocus; interval: 120; onTriggered: root.command({action: "restore"}) }
    IpcHandler {
        target: "panel"
        function toggle(): void { root.command({action: "toggle"}); }
        function close(): void { root.command({action: "close"}); }
        function tab(value: string): void { root.command({action: "tab", tab: value}); }
        function geometry(x: int, y: int, width: int, height: int): void { root.command({action: "geometry", x, y, width, height}); }
        function outside(token: string): void { root.command({action: "outside", token: token}); }
        function status(): string { return JSON.stringify(root.snapshot); }
    }
    PanelWindow {
        id: window
        screen: root.targetScreen
        visible: root.snapshot.opened
        anchors.top: true
        anchors.left: true
        margins.left: root.snapshot.geometry.x - root.snapshot.origin.x
        margins.top: root.snapshot.geometry.y - root.snapshot.origin.y
        implicitWidth: root.snapshot.geometry.width
        implicitHeight: root.snapshot.geometry.height
        exclusionMode: ExclusionMode.Ignore
        exclusiveZone: 0
        color: "transparent"
        WlrLayershell.namespace: "quickshell:quickNotes"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: root.snapshot.tab === "notes" ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        mask: Region {
            item: panel
            radius: panelTheme.radius
            Region {
                x: 8; y: 62
                width: panel.width - 16
                height: root.snapshot.terminalReady ? panel.height - 70 : 0
                radius: 18
                intersection: Intersection.Subtract
            }
        }
        QuickNotesPanel {
            id: panel
            anchors.fill: parent
            theme: panelTheme
            controller: root
            snapshot: root.snapshot
        }
        onVisibleChanged: if (visible) Qt.callLater(panel.focusNotes)
    }
}
