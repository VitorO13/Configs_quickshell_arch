pragma ComponentBehavior: Bound
import QtQuick

Rectangle {
    id: settingsPanel
    required property var picker
    readonly property real unit: picker.unit
    radius: 13 * unit
    color: "#f022202d"
    clip: true

    Row {
        x: 12 * settingsPanel.unit; y: 10 * settingsPanel.unit
        spacing: 14 * settingsPanel.unit
        Repeater {
            model: settingsPanel.picker.monitors
            delegate: Text {
                required property var modelData
                text: modelData.name + " · WS " + modelData.activeWorkspace.id
                color: settingsPanel.picker.output === modelData.name ? settingsPanel.picker.theme.text : settingsPanel.picker.theme.muted
                font.pixelSize: 9 * settingsPanel.unit
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: settingsPanel.picker.outputRequested(parent.modelData.name) }
            }
        }
    }
    Row {
        x: 12 * settingsPanel.unit; y: 32 * settingsPanel.unit
        spacing: 14 * settingsPanel.unit
        Repeater {
            model: [{key: "global", label: "Wallpaper global"}, {key: "monitor", label: "Por monitor"}, {key: "workspace", label: "Por workspace"}]
            delegate: Text {
                required property var modelData
                text: modelData.label + (modelData.key === "workspace" ? " · " + settingsPanel.picker.assignedWorkspaceCount + "/10" : "")
                color: settingsPanel.picker.mode === modelData.key ? settingsPanel.picker.theme.text : settingsPanel.picker.theme.muted
                font.pixelSize: 9 * settingsPanel.unit
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: settingsPanel.picker.modeRequested(parent.modelData.key) }
            }
        }
    }
    Flickable {
        x: 12 * settingsPanel.unit; y: 54 * settingsPanel.unit
        width: parent.width - 24 * settingsPanel.unit; height: 22 * settingsPanel.unit
        contentWidth: workspaceRow.width; contentHeight: height
        clip: true; boundsBehavior: Flickable.StopAtBounds
        Row {
            id: workspaceRow
            spacing: 10 * settingsPanel.unit
            Text {
                text: "Atual"
                color: settingsPanel.picker.targetWorkspaceKey === "" ? settingsPanel.picker.theme.text : settingsPanel.picker.theme.muted
                font.pixelSize: 9 * settingsPanel.unit
                MouseArea { anchors.fill: parent; onClicked: settingsPanel.picker.targetWorkspaceKey = "" }
            }
            Repeater {
                model: settingsPanel.picker.snapshot.workspaces || []
                delegate: Text {
                    required property var modelData
                    text: (settingsPanel.picker.hasWorkspaceWallpaper(modelData.key) ? "● " : "○ ") + (modelData.name || modelData.id)
                    color: settingsPanel.picker.workspaceTarget && settingsPanel.picker.workspaceTarget.key === modelData.key ? settingsPanel.picker.theme.text : settingsPanel.picker.theme.muted
                    font.pixelSize: 10 * settingsPanel.unit
                    MouseArea { anchors.fill: parent; anchors.margins: -3 * settingsPanel.unit; cursorShape: Qt.PointingHandCursor; onClicked: settingsPanel.picker.targetWorkspaceKey = parent.modelData.key }
                }
            }
        }
    }
    Text {
        x: 12 * settingsPanel.unit; y: 78 * settingsPanel.unit
        text: (settingsPanel.picker.monitorSpecific ? "☑" : "☐") + " Preferência deste monitor para o workspace"
        color: settingsPanel.picker.theme.text
        font.pixelSize: 9 * settingsPanel.unit
        MouseArea { anchors.fill: parent; onClicked: settingsPanel.picker.monitorSpecific = !settingsPanel.picker.monitorSpecific }
    }
    Text {
        x: 12 * settingsPanel.unit; y: 100 * settingsPanel.unit
        width: parent.width - 24 * settingsPanel.unit
        text: settingsPanel.picker.workspaceTarget ? "WS " + settingsPanel.picker.workspaceTarget.id + " → " + settingsPanel.picker.wallpaperName(settingsPanel.picker.workspaceAssociation) : "Workspace indisponível"
        color: settingsPanel.picker.theme.muted
        elide: Text.ElideMiddle
        font.pixelSize: 9 * settingsPanel.unit
    }
    Row {
        x: 12 * settingsPanel.unit; y: 126 * settingsPanel.unit
        spacing: 18 * settingsPanel.unit
        Repeater {
            model: [{scope: "workspace", label: "Atribuir ao workspace"}, {scope: "monitor", label: "Atribuir ao monitor"}, {scope: "global", label: "Atribuir global"}]
            delegate: Rectangle {
                id: assignButton
                required property var modelData
                width: buttonLabel.implicitWidth + 12 * settingsPanel.unit
                height: 24 * settingsPanel.unit
                radius: 8 * settingsPanel.unit
                color: "#306f657e"
                opacity: settingsPanel.picker.selectedPath && !settingsPanel.picker.snapshot.busy ? 1 : .4
                Text {
                    id: buttonLabel
                    anchors.centerIn: parent
                    text: assignButton.modelData.label
                    color: settingsPanel.picker.theme.text
                    font.pixelSize: 8 * settingsPanel.unit
                }
                MouseArea {
                    anchors.fill: parent
                    enabled: !!settingsPanel.picker.selectedPath && !settingsPanel.picker.snapshot.busy
                    cursorShape: Qt.PointingHandCursor
                    onClicked: settingsPanel.picker.requestAssignment(assignButton.modelData.scope)
                }
            }
        }
    }
}
