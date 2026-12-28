pragma ComponentBehavior: Bound
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import QtQuick
import QtQuick.Controls
import QtQuick.Effects
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

ShellRoot {
    id: root
    property bool opened: false
    property bool previewOpen: false
    property string avatar: ""
    property string background: ""
    property string choosing: ""
    property string status: "Escolha uma imagem para alterar o login."
    property string applying: ""
    property var pending: []
    property string outsideSession: ""
    property int backgroundOpacity: 50
    property int savedOpacity: 50
    readonly property bool opacityChanged: backgroundOpacity !== savedOpacity

    function applyNext() {
        if (!pending.length) return;
        applying = pending[0];
        pending = pending.slice(1);
        applyProcess.errorText = "";
        status = "Aguardando autenticação...";
        applyProcess.running = true;
    }
    function confirmOutside(token) {
        if (!opened || token !== outsideSession || chooser.running || applyProcess.running) return;
        const changes = [];
        if (avatar) changes.push("avatar");
        if (background) changes.push("background");
        if (opacityChanged) changes.push("opacity");
        opened = false;
        pending = changes;
        applyNext();
    }
    onOpenedChanged: {
        if (opened) {
            if (status.startsWith("Clique fora indisponível:")) status = "Escolha uma imagem para alterar o login.";
            outsideSession = "p" + Date.now() + "_" + Math.random().toString(36).slice(2);
        } else previewOpen = false;
    }

    IpcHandler {
        target: "picker"
        function toggle(): void { root.opened = !root.opened }
        function close(): void { root.opened = false }
        function outsideClick(session: string): void { root.confirmOutside(session) }
    }
    FileView {
        path: "/usr/share/sddm/themes/hyprlock-glass/Main.qml"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: {
            const match = text().match(/opacity: \(1 - (0\.\d{2}|1\.00)\) \* screen\.introProgress \/\/ login-picker-opacity/);
            const value = match ? Math.round(Number(match[1]) * 100) : 50;
            if (!root.opacityChanged) root.backgroundOpacity = value;
            root.savedOpacity = value;
        }
    }
    Process {
        id: outsideWatcher
        command: ["python", Quickshell.shellPath("backend/outside.py"), String(Quickshell.processId), root.outsideSession]
        running: root.opened && root.choosing === "" && root.applying === "" && !chooser.running && !applyProcess.running && root.outsideSession !== ""
        stderr: SplitParser { onRead: line => { root.status = line } }
    }
    Process {
        id: chooser
        command: ["zenity", "--file-selection", "--title=Escolher imagem", "--file-filter=Imagens | *.png *.jpg *.jpeg *.webp *.bmp *.PNG *.JPG *.JPEG *.WEBP"]
        stdout: SplitParser { onRead: line => {
            if (root.choosing === "avatar") root.avatar = line;
            else if (root.choosing === "background") root.background = line;
        } }
        onExited: (code, status) => {
            if (root.opened) root.outsideSession = "p" + Date.now() + "_" + Math.random().toString(36).slice(2);
            root.choosing = "";
        }
    }
    Process {
        id: applyProcess
        property string errorText: ""
        command: ["python", Quickshell.shellPath("backend/apply.py"), root.applying, root.applying === "avatar" ? root.avatar : root.applying === "opacity" ? String(root.backgroundOpacity) : root.background]
        stderr: SplitParser { onRead: line => { applyProcess.errorText += line + " " } }
        onExited: (code, status) => {
            if (code === 0) {
                if (root.applying === "avatar") root.avatar = "";
                else if (root.applying === "background") root.background = "";
                else if (root.applying === "opacity") root.savedOpacity = root.backgroundOpacity;
                root.status = "Imagem aplicada. Ela aparecerá no próximo login.";
            } else {
                root.pending = [];
                root.status = errorText.trim() || "Não foi possível aplicar a imagem.";
                root.opened = true;
            }
            if (root.opened) root.outsideSession = "p" + Date.now() + "_" + Math.random().toString(36).slice(2);
            root.applying = "";
            if (code === 0 && root.pending.length) nextApply.start();
        }
    }
    Timer { id: nextApply; interval: 1; onTriggered: root.applyNext() }
    PanelWindow {
        id: window
        visible: root.opened && root.choosing === ""
        anchors.top: true
        margins.top: 42
        implicitWidth: Math.min(root.previewOpen ? 850 : 620, screen ? screen.width - 24 : 850)
        implicitHeight: Math.min(root.previewOpen ? 600 : 450, screen ? screen.height - 60 : 600)
        color: "transparent"
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.namespace: "quickshell:loginPicker"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: root.opened ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
        Rectangle {
            anchors.fill: parent
            radius: 32
            color: "#dc211e2a"
            border.color: "#706e637c"
            focus: true
            Keys.onEscapePressed: { if (root.previewOpen) root.previewOpen = false; else root.opened = false }
            Text { x: 28; y: 22; text: "Personalizar tela de login"; color: "#ece7f0"; font.pixelSize: 20; font.weight: Font.Medium }
            Text {
                anchors.right: parent.right; anchors.rightMargin: 27; y: 20
                text: "×"; color: "#c5bbcc"; font.pixelSize: 27
                MouseArea { anchors.fill: parent; anchors.margins: -8; onClicked: root.opened = false; cursorShape: Qt.PointingHandCursor }
            }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter; y: 66; spacing: 18
                Repeater {
                    model: ["avatar", "background"]
                    delegate: Rectangle {
                        id: card
                        required property string modelData
                        readonly property bool isAvatar: modelData === "avatar"
                        readonly property string selectedPath: isAvatar ? root.avatar : root.background
                        width: (window.width - 74) / 2; height: 255; radius: 18; color: "#70453d50"
                        Text { x: 14; y: 12; text: card.isAvatar ? "Foto de perfil" : "Fundo do login"; color: "#eee8f2"; font.pixelSize: 15 }
                        Rectangle {
                            x: 14; y: 42; width: parent.width - 28; height: 106; radius: 10; color: "#302a37"; clip: true
                            Image {
                                anchors.fill: parent
                                source: card.selectedPath ? "file://" + card.selectedPath.split("/").map(encodeURIComponent).join("/") : "file:///usr/share/sddm/themes/hyprlock-glass/assets/" + card.modelData + ".png"
                                cache: false; asynchronous: true; fillMode: Image.PreserveAspectCrop
                            }
                            Rectangle { anchors.fill: parent; color: "black"; opacity: card.isAvatar ? 0 : 1 - root.backgroundOpacity / 100 }
                        }
                        Text {
                            x: 15; y: 153; width: parent.width - 30
                            text: card.selectedPath ? card.selectedPath.split("/").pop() : "Imagem atual"
                            elide: Text.ElideMiddle; color: "#c6bccc"; font.pixelSize: 11
                        }
                        Text {
                            visible: !card.isAvatar; x: 15; y: 174
                            text: "Opacidade: " + root.backgroundOpacity + "%"; color: "#c6bccc"; font.pixelSize: 11
                        }
                        Slider {
                            visible: !card.isAvatar; x: 12; y: 190; width: card.width - 24; height: 20
                            from: 0; to: 100; stepSize: 1; value: root.backgroundOpacity
                            enabled: !applyProcess.running
                            onMoved: root.backgroundOpacity = Math.round(value)
                            background: Rectangle {
                                x: parent.leftPadding; y: parent.height / 2 - height / 2
                                width: parent.availableWidth; height: 4; radius: 2; color: "#625b69"
                                Rectangle { width: parent.width * parent.parent.visualPosition; height: parent.height; radius: 2; color: "#aa8dba" }
                            }
                            handle: Rectangle {
                                x: parent.leftPadding + parent.visualPosition * (parent.availableWidth - width)
                                y: parent.height / 2 - height / 2; width: 14; height: 14; radius: 7; color: "#e1d5e9"
                            }
                        }
                        Row {
                            anchors.horizontalCenter: parent.horizontalCenter; y: 215; spacing: 10
                            Repeater {
                                model: ["Escolher", "Aplicar"]
                                delegate: Rectangle {
                                    required property string modelData
                                    readonly property bool enabledButton: !chooser.running && !applyProcess.running && (modelData === "Escolher" || card.selectedPath !== "" || (!card.isAvatar && root.opacityChanged))
                                    width: 100; height: 31; radius: 10
                                    color: !enabledButton ? "#554f5965" : modelData === "Aplicar" ? "#aa8d77aa" : "#71667780"
                                    Text { anchors.centerIn: parent; text: parent.modelData; color: "#f1edf3"; font.pixelSize: 12 }
                                    MouseArea {
                                        anchors.fill: parent; enabled: parent.enabledButton; cursorShape: Qt.PointingHandCursor
                                        onClicked: {
                                            if (parent.modelData === "Escolher") { root.choosing = card.modelData; chooser.running = true; }
                                            else {
                                                const changes = [];
                                                if (card.selectedPath) changes.push(card.modelData);
                                                if (!card.isAvatar && root.opacityChanged) changes.push("opacity");
                                                root.pending = changes;
                                                root.applyNext();
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            Text { x: 28; y: 340; width: parent.width - 56; text: root.status; wrapMode: Text.Wrap; color: "#c9c0d0"; font.pixelSize: 12 }
            Rectangle {
                x: 28; y: 372; width: 142; height: 33; radius: 10; color: "#71667780"
                Text { anchors.centerIn: parent; text: "Ver prévia"; color: "#f1edf3"; font.pixelSize: 12 }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.previewOpen = true }
            }
            Text { x: 28; y: 424; text: "Clique fora para aplicar · Esc para fechar"; color: "#978da0"; font.pixelSize: 11 }
            Rectangle {
                id: preview
                anchors.fill: parent
                visible: root.previewOpen
                z: 10; radius: 32; color: "#f0211e2a"; clip: true
                MouseArea { anchors.fill: parent }
                Text { x: 28; y: 20; text: "Prévia da tela de login"; color: "#ece7f0"; font.pixelSize: 20; font.weight: Font.Medium }
                Rectangle {
                    anchors.right: parent.right; anchors.rightMargin: 24; y: 17
                    width: 76; height: 32; radius: 10; color: "#71667780"
                    Text { anchors.centerIn: parent; text: "Voltar"; color: "#f1edf3"; font.pixelSize: 12 }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.previewOpen = false }
                }
                Rectangle {
                    id: scene
                    anchors { left: parent.left; right: parent.right; top: parent.top; bottom: caption.top; margins: 22; topMargin: 62; bottomMargin: 10 }
                    radius: 14; color: "black"; clip: true
                    Image {
                        anchors.fill: parent
                        source: root.background ? "file://" + root.background.split("/").map(encodeURIComponent).join("/") : "file:///usr/share/sddm/themes/hyprlock-glass/assets/background.png"
                        fillMode: Image.PreserveAspectCrop; asynchronous: true; cache: false
                        layer.enabled: true
                        layer.effect: MultiEffect { blurEnabled: true; blurMax: 32; blur: 0.5; autoPaddingEnabled: false }
                    }
                    Rectangle { anchors.fill: parent; color: "black"; opacity: 1 - root.backgroundOpacity / 100 }
                    Item {
                        width: 330; height: 365; anchors.centerIn: parent
                        scale: Math.min(1, (scene.width - 32) / width, (scene.height - 32) / height)
                        Rectangle { anchors.fill: parent; color: "#800c1014"; radius: 12; border.width: 1; border.color: "#18ffffff" }
                        Image {
                            id: previewAvatar; visible: false
                            source: root.avatar ? "file://" + root.avatar.split("/").map(encodeURIComponent).join("/") : "file:///usr/share/sddm/themes/hyprlock-glass/assets/avatar.png"
                        }
                        Canvas {
                            width: 210; height: 210; anchors.horizontalCenter: parent.horizontalCenter; y: 15
                            property url imageUrl: previewAvatar.source
                            Component.onCompleted: loadImage(imageUrl)
                            onImageUrlChanged: { loadImage(imageUrl); requestPaint() }
                            onImageLoaded: requestPaint()
                            onPaint: {
                                if (!isImageLoaded(imageUrl)) return;
                                const ctx = getContext("2d"); ctx.reset(); ctx.beginPath(); ctx.arc(105, 105, 105, 0, 2 * Math.PI); ctx.clip();
                                const size = previewAvatar.sourceSize; const side = Math.min(size.width, size.height);
                                if (side > 0) ctx.drawImage(imageUrl, (size.width-side)/2, (size.height-side)/2, side, side, 0, 0, 210, 210);
                            }
                        }
                        Text { y: 239; width: parent.width - 20; anchors.horizontalCenter: parent.horizontalCenter; text: Quickshell.env("USER"); color: "white"; font.pixelSize: 19; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight }
                        Rectangle {
                            y: 302; width: 255; height: 46; anchors.horizontalCenter: parent.horizontalCenter
                            radius: 8; color: "#800c1014"; border.width: 1; border.color: "#30ffffff"
                            Text { anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter } text: "Digite sua senha…"; color: "#dddddd"; font.pixelSize: 14 }
                        }
                    }
                }
                Text { id: caption; anchors { left: parent.left; bottom: parent.bottom; leftMargin: 28; bottomMargin: 13 } text: "Prévia ilustrativa · Nenhuma senha é solicitada"; color: "#bcb2c3"; font.pixelSize: 11 }
            }
        }
    }
}
