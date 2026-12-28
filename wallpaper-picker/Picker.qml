pragma ComponentBehavior: Bound
import QtQuick

Rectangle {
    id: panel
    required property var snapshot
    required property var theme
    property int selected: 0
    property string selectedPath: ""
    property real reveal: 1
    property real designWidth: width
    property string output: ""
    property bool expanded: false
    property string targetWorkspaceKey: ""
    property bool monitorSpecific: false
    readonly property var outputMonitor: monitors.find(m => m.name === output) || null
    readonly property var workspaceTarget: targetWorkspaceKey
        ? (snapshot.workspaces || []).find(w => w.key === targetWorkspaceKey) || null
        : outputMonitor ? (snapshot.workspaces || []).find(w => w.id === outputMonitor.activeWorkspace.id) || null : null
    readonly property string workspaceAssociation: workspaceTarget ? association(workspaceTarget) : ""
    signal assignmentRequested(var command)
    signal confirmRequested()
    property bool confirming: false
    onConfirmingChanged: { if (confirming) forceActiveFocus(); }

    function association(workspace) {
        const state = snapshot.state || {};
        const key = workspace.key;
        return (((state.workspace_monitors || {})[output] || {})[key])
            || (state.workspaces || {})[key] || (state.workspaces || {})[String(workspace.id)]
            || (state.monitors || {})[output] || snapshot.defaultWallpaper || "";
    }
    readonly property int assignedWorkspaceCount: {
        const state = snapshot.state || {};
        return Array.from({length: 10}, (_, i) => String(i + 1)).filter(key =>
            !!(state.workspaces || {})[key]
            || Object.values(state.workspace_monitors || {}).some(values => !!values[key])).length;
    }
    function hasWorkspaceWallpaper(key) {
        const state = snapshot.state || {};
        return !!(state.workspaces || {})[key]
            || !!((state.workspace_monitors || {})[output] || {})[key];
    }
    function wallpaperName(path) {
        const item = (snapshot.items || []).find(i => i.path === path);
        return item ? item.name : path ? path.split("/").pop() : "padrão do monitor";
    }
    function requestAssignment(scope) {
        if (!selectedPath || snapshot.busy || (scope === "workspace" && !workspaceTarget)) return false;
        assignmentRequested({action: "assign", scope: scope, path: selectedPath, output: output,
            workspace: workspaceTarget ? workspaceTarget.id : 0,
            workspaceKey: workspaceTarget ? workspaceTarget.key : "", monitorSpecific: monitorSpecific});
        return true;
    }
    readonly property real unit: designWidth / 550
    property string category: "Todos"
    property string query: ""
    property bool favoritesOnly: false
    readonly property var favorites: snapshot.state ? (snapshot.state.favorites || []) : []
    readonly property var items: (snapshot.items || []).filter(item =>
        (category === "Todos" || (category === "Estáticos" ? item.type === "image" : item.source === "workshop"))
        && (!favoritesOnly || favorites.indexOf(item.path) >= 0)
        && item.name.toLocaleLowerCase().indexOf(query.toLocaleLowerCase()) >= 0)
    signal favoriteRequested(string path)
    readonly property var monitors: snapshot.monitors || []
    readonly property string mode: snapshot.state ? snapshot.state.mode : "monitor"
    signal closeRequested()
    signal modeRequested(string mode)
    signal outputRequested(string output)
    radius: (28 + 8 * reveal) * unit
    color: theme.surface
    focus: true
    clip: true

    function select(index) {
        selected = Math.max(0, Math.min(items.length - 1, index));
    }
    function reset() {
        expanded = false;
        targetWorkspaceKey = "";
        const confirmedPath = (snapshot.routes || {})[output] || "";
        if (!items.some(item => item.path === confirmedPath)
                && (snapshot.items || []).some(item => item.path === confirmedPath)) {
            category = "Todos";
            favoritesOnly = false;
            searchField.text = "";
            query = "";
        }
        const index = items.findIndex(item => item.path === confirmedPath);
        selected = Math.max(0, index);
        selectedPath = items[selected] ? items[selected].path : "";
        forceActiveFocus();
    }
    onSelectedChanged: selectedPath = (items || [])[selected] ? items[selected].path : ""
    onItemsChanged: {
        const applied = (snapshot.applied || {})[output];
        const wanted = selectedPath || (applied ? applied.path : "");
        const index = items.findIndex(item => item.path === wanted);
        selected = index >= 0 ? index : Math.max(0, Math.min(selected, items.length - 1));
        selectedPath = items[selected] ? items[selected].path : "";
    }
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Escape) panel.closeRequested();
        else if (panel.confirming) { event.accepted = true; return; }
        else if (event.key === Qt.Key_Left || event.key === Qt.Key_A) select(selected - 1);
        else if (event.key === Qt.Key_Right || event.key === Qt.Key_D) select(selected + 1);
        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            if (!event.isAutoRepeat && items.length) panel.confirmRequested();
        } else if (event.key === Qt.Key_Tab) {
            if (monitors.length) {
                const index = monitors.findIndex(m => m.name === output);
                panel.outputRequested(monitors[(index + 1) % monitors.length].name);
            }
        } else if (event.key === Qt.Key_M) expanded = !expanded;
        else { event.accepted = false; return; }
        event.accepted = true;
    }

    WheelHandler {
        target: null
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        enabled: panel.reveal >= .999 && !panel.confirming
        onWheel: event => {
            // The workspace/settings area keeps its own scrolling behavior.
            if (panel.expanded && event.y >= 150 * panel.unit) {
                event.accepted = false;
                return;
            }
            event.accepted = carousel.scrollBy(event.angleDelta.x, event.angleDelta.y,
                event.pixelDelta.x, event.pixelDelta.y);
        }
    }

    Item {
        id: contents
        enabled: !panel.confirming
        width: panel.designWidth
        height: (panel.expanded ? 320 : 150) * panel.unit
        anchors.horizontalCenter: parent.horizontalCenter
        opacity: Math.max(0, Math.min(1, (panel.reveal - .4) / .6))
    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 13 * panel.unit
        text: panel.items[panel.selected] ? panel.items[panel.selected].name : "select wallpaper"
        width: parent.width * .65
        elide: Text.ElideRight
        horizontalAlignment: Text.AlignHCenter
        color: panel.theme.text
        font { family: panel.theme.family; pixelSize: 14 * panel.unit; weight: Font.Light; letterSpacing: .3 }
    }
    Text {
        id: controls
        anchors { right: parent.right; top: parent.top; rightMargin: 24 * panel.unit; topMargin: 16 * panel.unit }
        text: "···"
        color: panel.theme.muted
        font.pixelSize: 12 * panel.unit
        MouseArea {
            anchors.fill: parent
            anchors.margins: -8
            cursorShape: Qt.PointingHandCursor
            onClicked: panel.expanded = !panel.expanded
        }
    }
    Row {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 34 * panel.unit
        spacing: 12 * panel.unit
        Repeater {
            model: ["Todos", "Estáticos", "Wallpaper Engine"]
            delegate: Text {
                required property string modelData
                text: modelData
                color: panel.category === modelData ? panel.theme.text : panel.theme.muted
                font.pixelSize: 8 * panel.unit
                MouseArea { anchors.fill: parent; anchors.margins: -3; onClicked: panel.category = parent.modelData }
            }
        }
        Text {
            text: panel.favoritesOnly ? "★" : "☆"
            color: panel.theme.text
            font.pixelSize: 10 * panel.unit
            MouseArea { anchors.fill: parent; onClicked: panel.favoritesOnly = !panel.favoritesOnly }
        }
    }
    Row {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 120 * panel.unit
        spacing: 8 * panel.unit
        TextInput {
            id: searchField
            objectName: "wallpaperSearch"
            width: 180 * panel.unit
            height: 12 * panel.unit
            color: panel.theme.text
            font.pixelSize: 9 * panel.unit
            clip: true
            selectByMouse: true
            onTextChanged: panel.query = text
            Text { text: "Pesquisar por nome…"; color: panel.theme.muted; font: parent.font; visible: !parent.text && !parent.activeFocus }
            Keys.onPressed: event => {
                if (event.key === Qt.Key_Escape) { panel.closeRequested(); event.accepted = true; }
                else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                    panel.forceActiveFocus();
                    if (!event.isAutoRepeat && panel.items.length) panel.confirmRequested();
                    event.accepted = true;
                }
                else event.accepted = false;
            }
        }
        Text {
            text: panel.favorites.indexOf(panel.selectedPath) >= 0 ? "★" : "☆"
            color: panel.theme.text
            font.pixelSize: 10 * panel.unit
            MouseArea { anchors.fill: parent; onClicked: panel.favoriteRequested(panel.selectedPath) }
        }
    }
    Carousel {
        id: carousel
        x: 8 * panel.unit
        y: 49 * panel.unit
        width: parent.width - 16 * panel.unit
        height: 70 * panel.unit
        unit: panel.unit
        active: panel.reveal > .001
        items: panel.items
        selected: panel.selected
        theme: panel.theme
        onSelect: index => panel.select(index)
    }
    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 134 * panel.unit
        text: panel.snapshot.busy ? "preparando wallpaper…"
            : panel.snapshot.live && panel.snapshot.live.waitingForWorkspace
            ? "WS alvo oculto · prévia ao exibi-lo · Enter atribui · Esc cancela"
            : panel.snapshot.live && panel.snapshot.live.previewWallpaper !== panel.snapshot.live.confirmedWallpaper
            ? panel.output + " · prévia · Enter/clique fora confirma · Esc restaura"
            : panel.output + " · WS "
            + (panel.outputMonitor ? panel.outputMonitor.activeWorkspace.id : "—") + " → "
            + panel.wallpaperName((panel.snapshot.routes || {})[panel.output] || "")
        width: parent.width - 50 * panel.unit
        elide: Text.ElideMiddle
        horizontalAlignment: Text.AlignHCenter
        color: panel.theme.muted
        font { family: panel.theme.family; pixelSize: 6 * panel.unit; weight: Font.Light }
    }
    Text {
        anchors.centerIn: parent
        visible: panel.items.length === 0
        text: "no wallpapers found"
        color: panel.theme.muted
        font.pixelSize: 11 * panel.unit
    }
    AssignmentPanel {
        visible: panel.expanded
        x: 20 * panel.unit
        y: 150 * panel.unit
        width: parent.width - 40 * panel.unit
        height: 160 * panel.unit
        picker: panel
    }
    Text {
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 1 }
        objectName: "wallpaperMessage"
        width: parent.width - 40 * panel.unit
        height: 10 * panel.unit
        readonly property string message: panel.snapshot.liveError || panel.snapshot.outsideClickError || panel.snapshot.error || (panel.snapshot.catalogErrors || []).find(e => e.indexOf("Biblioteca") >= 0) || ""
        text: message.replace(/\s+/g, " ").trim()
        textFormat: Text.PlainText
        wrapMode: Text.NoWrap
        maximumLineCount: 1
        clip: true
        visible: text.length > 0
        elide: Text.ElideRight
        horizontalAlignment: Text.AlignHCenter
        color: "#e3a8b5"
        font.pixelSize: 8 * panel.unit
    }
}
}
