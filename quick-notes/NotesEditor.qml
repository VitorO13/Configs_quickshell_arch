pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    required property var theme
    required property double noteId
    property alias title: titleField.text
    property alias content: editor.text
    readonly property bool edited: editor.length > 0
    signal removeRequested()
    signal closeRequested()
    function focusEditor() { editor.forceActiveFocus(); }
    anchors.fill: parent

    ColumnLayout {
        anchors.fill: parent
        spacing: 4
        RowLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 14
            Layout.rightMargin: 10
            spacing: 2
            TextField {
                id: titleField
                Layout.fillWidth: true
                Layout.minimumWidth: 60
                placeholderText: "Sem título"
                color: root.theme.text
                placeholderTextColor: root.theme.muted
                font.family: root.theme.family
                font.pixelSize: 16
                font.weight: Font.Medium
                selectByMouse: true
                maximumLength: 120
                background: null
                Keys.onEscapePressed: root.closeRequested()
            }
            PanelButton {
                theme: root.theme; text: "↶"; enabled: editor.canUndo
                ToolTip.text: "Desfazer · Ctrl+Z"
                onClicked: { editor.undo(); root.focusEditor(); }
            }
            PanelButton {
                theme: root.theme; text: "↷"; enabled: editor.canRedo
                ToolTip.text: "Refazer · Ctrl+Shift+Z"
                onClicked: { editor.redo(); root.focusEditor(); }
            }
            PanelButton {
                theme: root.theme; text: "−"
                ToolTip.text: "Excluir esta nota permanentemente"
                onClicked: root.removeRequested()
            }
        }
        ScrollView {
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded
            TextArea {
                id: editor
                width: scroll.availableWidth
                wrapMode: TextEdit.Wrap
                textFormat: TextEdit.PlainText
                selectByMouse: true
                persistentSelection: true
                color: root.theme.text
                selectionColor: "#80643781"
                selectedTextColor: "#ffffff"
                placeholderTextColor: root.theme.muted
                placeholderText: "Escreva uma ideia…"
                font.family: root.theme.family
                font.pixelSize: 15
                topPadding: 12; bottomPadding: 24; leftPadding: 24; rightPadding: 24
                background: null
                Keys.onEscapePressed: root.closeRequested()
            }
        }
    }
}
