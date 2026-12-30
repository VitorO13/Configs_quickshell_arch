pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    required property var theme
    required property var controller
    required property var snapshot
    property bool listOpen: false
    readonly property bool compact: width < 720
    readonly property bool terminal: snapshot.tab === "terminal"
    readonly property bool cutout: terminal && snapshot.terminalReady

    function focusNotes() { if (!terminal) notes.focusEditor(); }
    onTerminalChanged: if (!terminal) Qt.callLater(focusNotes)
    PanelGeometry { id: geometry; controller: root.controller }

    Rectangle {
        anchors.fill: parent
        radius: root.theme.radius
        color: root.cutout ? "transparent" : root.theme.surface
    }
    Rectangle {
        visible: root.cutout
        y: 54; width: parent.width; height: parent.height - 54
        radius: root.theme.radius
        color: "transparent"
        border.width: 8; border.color: root.theme.surface
    }
    Rectangle {
        width: parent.width; height: 62
        radius: root.theme.radius
        color: root.theme.surface
        Rectangle { y: 26; width: parent.width; height: 36; color: parent.color }
    }
    Rectangle { anchors.fill: parent; radius: root.theme.radius; color: "transparent"; border.color: root.theme.outline }
    MouseArea {
        x: 248; y: 8; width: Math.max(0, root.width - 302); height: 46
        cursorShape: Qt.SizeAllCursor
        onPressed: geometry.begin("move")
        onReleased: geometry.end()
        onCanceled: geometry.end()
    }
    Row {
        x: 18; y: 14; spacing: 8
        PanelButton {
            theme: root.theme; text: "Notas"; width: 100; checked: !root.terminal
            onClicked: root.controller.command({action: "tab", tab: "notes"})
        }
        PanelButton {
            theme: root.theme; text: "Terminal"; width: 100; checked: root.terminal
            onClicked: root.controller.command({action: "tab", tab: "terminal"})
        }
    }
    Text {
        visible: root.width >= 850
        x: 265; y: 25
        text: root.terminal ? "" : ""
        color: root.theme.muted; font.family: root.theme.family; font.pixelSize: 11
    }
    PanelButton {
        anchors.right: parent.right; anchors.rightMargin: 14; y: 14
        theme: root.theme; text: "×"; ToolTip.text: "Ocultar · Super+Alt+N"
        onClicked: root.controller.command({action: "close"})
    }

    Item {
        x: 8; y: 62; width: parent.width - 16; height: parent.height - 70
        visible: !root.terminal
        RowLayout {
            id: toolbarn
            x: 10; y: 4; width: parent.width - 20; height: 36; spacing: 6
            PanelButton {
                visible: root.compact
                theme: root.theme; text: "☰"; ToolTip.text: "Lista de notas"
                onClicked: root.listOpen = !root.listOpen
            }
            PanelButton {
                theme: root.theme; text: "+ Nova nota"
                enabled: notes.initialized
                onClicked: notes.createNote()
            }
            Item { Layout.fillWidth: true }
            Text {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignRight
                elide: Text.ElideRight
                text: root.controller.notesStore.status
                color: root.theme.muted; font.family: root.theme.family; font.pixelSize: 11
                ToolTip.visible: statusHover.hovered
                ToolTip.text: text
                HoverHandler { id: statusHover }
            }
        }
        Rectangle {
            x: 8; y: 46; width: parent.width - 16; height: parent.height - 54
            radius: 17; color: root.theme.editor
            NotesSession {
                id: notes
                x: root.compact ? 0 : 188; y: 0
                width: parent.width - x; height: parent.height
                theme: root.theme
                storage: root.controller.notesStore
                onSelected: root.listOpen = false
                onCloseRequested: root.controller.command({action: "close"})
            }
            Rectangle {
                visible: !root.compact || root.listOpen
                z: 1
                width: Math.min(188, parent.width); height: parent.height
                radius: 17
                color: root.compact ? "#fc26212f" : "#302e2638"
                ListView {
                    anchors.fill: parent; anchors.margins: 8
                    spacing: 5; clip: true
                    model: notes.notes
                    delegate: PanelButton {
                        required property var modelData
                        width: ListView.view.width
                        height: 42
                        theme: root.theme
                        text: modelData.title || "Sem título"
                        checked: modelData.noteId === notes.selectedId
                        onClicked: notes.selectNote(modelData.noteId)
                    }
                    ScrollBar.vertical: ScrollBar {}
                }
            }
        }
    }
    Column {
        anchors.centerIn: parent; spacing: 16
        visible: root.terminal && !root.cutout
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.snapshot.error || (root.snapshot.terminalStarting ? "Abrindo Kitty…" : "Terminal encerrado")
            color: root.theme.text; font.family: root.theme.family; font.pixelSize: 14
        }
        PanelButton {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: !root.snapshot.terminalStarting
            theme: root.theme; text: "Abrir terminal"
            onClicked: root.controller.command({action: "launch"})
        }
    }
    Repeater {
        model: ["n", "s", "e", "w", "nw", "ne", "sw", "se"]
        delegate: MouseArea {
            required property string modelData
            readonly property int grip: modelData.length === 2 ? 20 : 8
            x: modelData.includes("w") ? 0 : modelData.includes("e") ? root.width - grip : 8
            y: modelData.includes("n") ? 0 : modelData.includes("s") ? root.height - grip : 8
            width: modelData === "n" || modelData === "s" ? root.width - 16 : grip
            height: modelData === "e" || modelData === "w" ? root.height - 16 : grip
            cursorShape: modelData.length === 2 ? (modelData === "nw" || modelData === "se" ? Qt.SizeFDiagCursor : Qt.SizeBDiagCursor) : (modelData === "n" || modelData === "s" ? Qt.SizeVerCursor : Qt.SizeHorCursor)
            onPressed: geometry.begin(modelData)
            onReleased: geometry.end()
            onCanceled: geometry.end()
        }
    }
}
