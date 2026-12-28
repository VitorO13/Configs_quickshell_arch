import QtQuick
// Same tint-derived palette as wallpaper-picker/Theme.qml, kept local because
// Quickshell's config scanner isolates components outside the config directory.
QtObject {
    property color tint: "#716980"
    readonly property real hue: tint.hslHue < 0 ? .73 : tint.hslHue
    readonly property color surface: Qt.rgba(.065 + tint.r * .18, .06 + tint.g * .18, .08 + tint.b * .18, .78)
    readonly property color text: Qt.hsla(hue, .13, .84, .9)
    readonly property color muted: Qt.hsla(hue, .12, .62, .7)
    readonly property color outline: Qt.hsla(hue, .20, .73, .65)
    readonly property int duration: 280
    readonly property string family: "sans-serif"
    readonly property color accent: "#cf9bf4"
    readonly property color editor: "#900c0b16"
    readonly property color selected: "#60453d50"
    readonly property int radius: 26
    readonly property int headerHeight: 62
    readonly property int inset: 8
}
