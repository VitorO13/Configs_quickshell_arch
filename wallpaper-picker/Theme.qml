import QtQuick

QtObject {
    property color tint: "#716980"
    readonly property real hue: tint.hslHue < 0 ? .73 : tint.hslHue
    readonly property color surface: Qt.rgba(.065 + tint.r * .18, .06 + tint.g * .18, .08 + tint.b * .18, .78)
    Behavior on tint { ColorAnimation { duration: 600; easing.type: Easing.OutCubic } }
    readonly property color text: Qt.hsla(hue, .13, .84, .9)
    readonly property color muted: Qt.hsla(hue, .12, .62, .7)
    readonly property color outline: Qt.hsla(hue, .20, .73, .95)
    readonly property int duration: 280
    readonly property string family: "sans-serif"
}
