import QtQuick
import QtQuick.Controls

Button {
    id: control
    required property var theme
    implicitWidth: Math.max(34, label.implicitWidth + 22)
    implicitHeight: 34
    hoverEnabled: true
    focusPolicy: Qt.NoFocus
    contentItem: Text {
        id: label
        text: control.text
        color: control.enabled ? control.theme.text : control.theme.muted
        font.family: control.theme.family
        font.pixelSize: 13
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    background: Rectangle {
        radius: 11
        color: control.down || control.checked ? control.theme.selected : control.hovered ? "#30453d50" : "transparent"
        Behavior on color { ColorAnimation { duration: 120 } }
    }
    ToolTip.visible: hovered && ToolTip.text.length > 0
    ToolTip.delay: 650
}
