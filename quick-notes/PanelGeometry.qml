import QtQuick

// Pointer coordinates are sampled by Hyprland, avoiding Wayland-local coordinate
// jumps when the layer surface itself moves underneath a drag.
QtObject {
    required property var controller
    function begin(edge) { controller.command({action: "drag", edge: edge}); }
    function end() { controller.command({action: "release"}); }
}
