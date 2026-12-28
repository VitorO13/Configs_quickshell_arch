pragma ComponentBehavior: Bound
import QtQuick
import Quickshell

Item {
    id: flow
    required property var controller
    required property var picker
    required property var pickerWindow
    property string session: ""
    property bool confirming: false
    property bool closeAfterConfirm: true
    readonly property string contextKey: controller.output + "|" + picker.mode + "|"
        + (picker.mode === "workspace" ? (picker.workspaceTarget ? picker.workspaceTarget.key : "")
           : (picker.outputMonitor ? String(picker.outputMonitor.activeWorkspace.id) : ""))
    visible: false

    function begin() {
        if (!controller.opened || confirming) return;
        session = "p" + Date.now() + "_" + Math.random().toString(36).slice(2);
        controller.command({action: "live_begin", session: session, output: controller.output,
            scope: picker.mode, workspace: picker.workspaceTarget ? picker.workspaceTarget.id : 0,
            workspaceKey: picker.workspaceTarget ? picker.workspaceTarget.key : ""});
        sendSelection();
        geometryUpdate.restart();
    }
    function sendSelection() {
        if (controller.opened && session && !confirming && picker.selectedPath)
            controller.command({action: "live_select", session: session, path: picker.selectedPath});
    }
    function cancel() {
        if (session) controller.command({action: "live_cancel", session: session});
        session = "";
        confirming = false;
        geometryUpdate.stop();
    }
    function confirm(reason, assignment) {
        if (!controller.opened || confirming || !session) return;
        const preview = controller.snapshot.live;
        const path = reason === "outside" ? (preview && preview.session === session ? preview.previewWallpaper : "") : picker.selectedPath;
        if (!path) return;
        confirming = true;
        closeAfterConfirm = !assignment;
        controller.command({action: "live_confirm", session: session, reason: reason, path: path,
            monitorSpecific: picker.monitorSpecific, assignment: assignment || null});
    }
    function externalClick(token) {
        if (token === session) confirm("outside", null);
    }
    function publishGeometry() {
        if (controller.opened && session && !confirming && picker.reveal >= .999)
            controller.command({action: "live_geometry", session: session, pid: Quickshell.processId,
                box: {x: picker.x, y: picker.y, w: picker.width, h: picker.height, r: picker.radius}});
    }
    onContextKeyChanged: { if (controller.opened && !confirming) begin(); }
    Connections {
        target: flow.controller
        function onOpenedChanged() {
            if (flow.controller.opened) flow.begin();
            else flow.cancel();
        }
        function onBackendReadyChanged() {
            if (!flow.controller.backendReady) {
                flow.session = "";
                flow.confirming = false;
                flow.controller.opened = false;
            }
            else if (flow.controller.opened && !flow.session) flow.begin();
        }
        function onSnapshotChanged() {
            const result = flow.controller.snapshot.liveResult;
            if (!result || result.session !== flow.session) return;
            if (result.status === "confirmed") {
                const close = flow.closeAfterConfirm;
                flow.session = "";
                flow.confirming = false;
                if (close) flow.controller.opened = false;
                else flow.begin();
            } else if (result.status === "error") {
                flow.confirming = false;
            } else if (result.status === "cancelled" || result.status === "expired") {
                flow.session = "";
                flow.confirming = false;
                flow.controller.opened = false;
            }
        }
    }
    Connections {
        target: flow.pickerWindow
        function onVisibleChanged() {
            if (!flow.pickerWindow.visible && flow.controller.opened) flow.controller.opened = false;
        }
    }
    Connections {
        target: flow.picker
        function onSelectedPathChanged() { flow.sendSelection(); }
        function onRevealChanged() { if (flow.picker.reveal >= .999) geometryUpdate.restart(); }
        function onHeightChanged() { geometryUpdate.restart(); }
        function onWidthChanged() { geometryUpdate.restart(); }
    }
    Timer {
        id: geometryUpdate
        interval: 20
        onTriggered: flow.publishGeometry()
    }
    Timer {
        interval: 3000
        repeat: true
        running: flow.controller.opened && flow.session.length > 0
        onTriggered: {
            flow.controller.command({action: "live_heartbeat", session: flow.session});
            flow.publishGeometry();
        }
    }
}
