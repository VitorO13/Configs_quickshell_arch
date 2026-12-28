pragma ComponentBehavior: Bound
import QtQuick
import Quickshell.Widgets

Item {
    id: carousel
    objectName: "wallpaperCarousel"
    required property var items
    required property int selected
    required property var theme
    signal select(int index)
    property real unit: width / 550
    property real position: scrolling ? scrollPosition : selected
    property bool active: true
    property bool scrolling: false
    property bool pixelScrolling: false
    property real scrollPosition: selected
    property int scrollSelection: -1
    readonly property string scrollCatalog: JSON.stringify((items || []).map(item => item.path))
    readonly property int windowStart: Math.max(0, Math.floor(position) - 3)
    Behavior on position {
        enabled: !carousel.pixelScrolling
        NumberAnimation { duration: carousel.theme.duration; easing.type: Easing.OutCubic }
    }
    onSelectedChanged: { if (scrolling && selected !== scrollSelection) finishScroll(); }
    onActiveChanged: { if (!active) finishScroll(); }
    onScrollCatalogChanged: finishScroll()
    clip: true

    function finishScroll() {
        if (scrollIdle) scrollIdle.stop();
        pixelScrolling = false;
        scrolling = false;
    }
    function scrollBy(angleX, angleY, pixelX, pixelY) {
        if (!active || !items.length) return false;
        const usePixels = pixelX !== 0 || pixelY !== 0;
        const delta = usePixels
            ? (Math.abs(pixelX) > Math.abs(pixelY) ? pixelX : pixelY)
            : (Math.abs(angleX) > Math.abs(angleY) ? angleX : angleY);
        if (!delta) return false;
        if (!scrolling || usePixels !== pixelScrolling)
            scrollPosition = usePixels ? position : selected;
        pixelScrolling = usePixels;
        scrolling = true;
        // Mouse: even a small wheel tick selects the adjacent item.
        // Touchpad: follow actual finger movement.
        const movement = usePixels
            ? delta / Math.max(1, 170 * unit)
            : Math.sign(delta) * Math.max(1, Math.abs(delta) / 120);
        scrollPosition = Math.max(0, Math.min(items.length - 1,
            scrollPosition - movement));
        scrollSelection = Math.round(scrollPosition);
        if (scrollSelection !== selected) select(scrollSelection);
        scrollIdle.restart();
        return true;
    }
    Timer {
        id: scrollIdle
        interval: 180
        onTriggered: carousel.finishScroll()
    }

    Repeater {
        model: carousel.active ? carousel.items.slice(carousel.windowStart, carousel.windowStart + 8) : []
        delegate: Item {
            id: card
            objectName: "wallpaperCard"
            required property int index
            required property var modelData
            readonly property int itemIndex: carousel.windowStart + index
            readonly property real distance: itemIndex - carousel.position
            readonly property real emphasis: Math.max(0, 1 - Math.abs(distance))
            readonly property bool chosen: itemIndex === carousel.selected
            width: (108 + 40 * emphasis) * carousel.unit
            height: width * 9 / 16
            x: carousel.width / 2 + distance * 170 * carousel.unit - width / 2
            y: (carousel.height - height) / 2
            z: chosen ? 2 : 1
            opacity: Math.abs(distance) > 2 ? 0 : .63 + .37 * emphasis
            visible: x + width > -200 && x < carousel.width + 200

            ClippingRectangle {
                visible: GraphicsInfo.api !== GraphicsInfo.Software
                anchors.centerIn: parent
                width: card.width - 4 * carousel.unit * card.emphasis
                height: width * 9 / 16
                radius: 9 * carousel.unit
                color: "#302c39"
                Image {
                    anchors.fill: parent
                    source: Math.abs(card.distance) < 3 && GraphicsInfo.api !== GraphicsInfo.Software ? card.modelData.thumbnail : ""
                    sourceSize.width: 384
                    sourceSize.height: 216
                    asynchronous: true
                    fillMode: Image.PreserveAspectCrop
                    Text {
                        anchors.centerIn: parent
                        visible: parent.status === Image.Error
                        text: "×"
                        color: carousel.theme.muted
                    }
                }
            }
            // Qt's offscreen/software renderer cannot run the clipping shader.
            Image {
                anchors.centerIn: parent
                width: card.width - 4 * carousel.unit * card.emphasis
                height: width * 9 / 16
                visible: GraphicsInfo.api === GraphicsInfo.Software
                source: Math.abs(card.distance) < 3 && GraphicsInfo.api === GraphicsInfo.Software ? card.modelData.thumbnail : ""
                sourceSize.width: 384
                sourceSize.height: 216
                asynchronous: true
                fillMode: Image.PreserveAspectCrop
            }
            Rectangle {
                anchors.fill: parent
                radius: 12 * carousel.unit
                color: "transparent"
                border.color: carousel.theme.outline
                border.width: 1.1 * carousel.unit
                opacity: card.emphasis * .95
            }
            Text {
                anchors { right: parent.right; top: parent.top; margins: 9 * carousel.unit }
                text: card.modelData.type || "image"
                visible: true
                color: "#e7dfed"
                font.pixelSize: 8 * carousel.unit
            }
            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: carousel.select(card.itemIndex)

            }
        }
    }
}
