#!/usr/bin/env python3
"""Load the real visual components offscreen, without starting the controller."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory(prefix='wallpaper-visual-check-') as directory:
    base = Path(directory)
    for name in ('Picker.qml', 'Carousel.qml', 'Theme.qml', 'AssignmentPanel.qml'):
        shutil.copy2(SOURCE / name, base / name)
    background = (SOURCE.parent / 'ii/modules/ii/background/Background.qml').read_text()
    fragment = background.split('        property string wallpaperPath:', 1)[1].split('        property bool wallpaperSafetyTriggered:', 1)[0]
    fragment = fragment.replace('Config.options', 'mock.options')
    (base / 'LockPreview.qml').write_text('import QtQuick\nQtObject { id: mock; property var options: ({background:{thumbnailPath:"/fallback.jpg",wallpaperPath:"/old.jpg"}}); property bool wallpaperIsVideo: false; property var managedWallpaper: ({engine:"linux-wallpaperengine",path:"/windows/project.json",preview:"/real preview.jpg",thumbnail:""}); property string wallpaperPath: ' + fragment + '}')
    (base / 'runtime').mkdir(mode=0o700)
    (base / 'shell.qml').write_text('''import QtQuick
import Quickshell
ShellRoot {
    id: test
    property int received: 0
    function cards(item) {
        let count = item.objectName === "wallpaperCard" ? 1 : 0;
        for (let child of (item.children || [])) count += cards(child);
        return count;
    }
    function check(ok, message) { if (!ok) throw new Error(message); }
    function find(item, name) {
        if (item.objectName === name) return item;
        for (let child of (item.children || [])) {
            const result = find(child, name);
            if (result) return result;
        }
        return null;
    }
    Theme { id: palette }
    LockPreview { id: lockPreview }
    Picker {
        id: picker
        width: 550; height: 320; designWidth: 550; expanded: true; output: "DYNAMIC"
        theme: palette
        snapshot: ({items: Array.from({length:150}, (_, i) => ({path:"/test"+i+".png",name:"Test "+i,type:"image",thumbnail:"",source:"local"})),
            monitors:[{name:"DYNAMIC",activeWorkspace:{id:2,name:"2"}}],
            workspaces:[{id:2,name:"2",monitor:"DYNAMIC",key:"2"},{id:3,name:"3",monitor:"DYNAMIC",key:"3"}],
            state:{mode:"workspace",favorites:[],workspaces:{"2":"/test0.png"},monitors:{},workspace_monitors:{}},applied:{},routes:{"DYNAMIC":"/test0.png"}})
        onAssignmentRequested: command => {
            test.check(command.workspace === 3 && command.scope === "workspace", "wrong workspace command");
            test.received++;
        }
    }
    Timer {
        interval: 300; running: true
        onTriggered: {
            test.check(lockPreview.wallpaperPath === "/real preview.jpg", "lock preview uses project.json");
            lockPreview.managedWallpaper = {engine:"linux-wallpaperengine",path:"/windows/project.json",thumbnail:"file:///tmp/thumb%20image.jpg"};
            test.check(lockPreview.wallpaperPath === "/tmp/thumb image.jpg", "lock thumbnail URL decoding failed");
            test.check(picker.workspaceTarget.id === 2, "wrong current workspace");
            test.check(picker.workspaceAssociation === "/test0.png", "wrong displayed association");
            test.check(test.cards(picker) <= 8 && test.cards(picker) > 0, "unbounded carousel delegates");
            picker.targetWorkspaceKey = "3";
            picker.requestAssignment("workspace");
            test.check(test.received === 1, "missing assignment signal");
            const carousel = test.find(picker, "wallpaperCarousel");
            picker.select(10);
            carousel.scrollBy(0, -30, 0, 0);
            test.check(picker.selected === 11, "small mouse wheel tick did not select next item");
            carousel.scrollBy(0, -30, 0, 0);
            test.check(picker.selected === 12, "second small mouse wheel tick did not select next item");
            carousel.finishScroll();
            picker.select(10);
            pixelScroll.restart();
        }
    }
    Timer {
        id: pixelScroll; interval: 350
        onTriggered: {
            const carousel = test.find(picker, "wallpaperCarousel");
            carousel.scrollBy(0, 0, -85 * carousel.unit, 0);
            test.check(Math.abs(carousel.position - 10.5) < .001, "touchpad did not move continuously");
            test.check(picker.selected === 11, "touchpad did not update selection");
            picker.select(20);
            test.check(!carousel.scrolling, "keyboard/click navigation did not release scroll control");
            carousel.scrollBy(0, -120000, 0, 0);
            test.check(picker.selected === 149, "scroll exceeded last item");
            carousel.scrollBy(0, 120000, 0, 0);
            test.check(picker.selected === 0, "scroll exceeded first item");
            picker.query = "INTENTIONALLY_NO_RESULTS";
            test.check(!carousel.scrolling && !carousel.scrollBy(0, -120, 0, 0), "empty filter did not reset scroll");
            picker.query = "";
            picker.select(149);
            tail.restart();
        }
    }
    Timer {
        id: tail; interval: 500
        onTriggered: {
            test.check(picker.selectedPath === "/test149.png", "wrong global item index");
            test.check(test.cards(picker) <= 8 && test.cards(picker) > 0, "unbounded tail delegates");
            picker.reveal = 0;
            hidden.restart();
        }
    }
    Timer {
        id: hidden; interval: 50
        onTriggered: {
            test.check(test.cards(picker) === 0, "closed picker keeps cards alive");
            console.log("AUDIT_QML_OK: assignments, lock preview, 150 items, max 8 cards, 0 when closed");
            Qt.quit();
        }
    }
}''')
    try:
        result = subprocess.run(['quickshell', '-p', str(base)], capture_output=True, text=True,
                                env={**os.environ, 'QT_QPA_PLATFORM': 'offscreen',
                                     'XDG_RUNTIME_DIR': str(base / 'runtime')}, timeout=6)
        output = result.stdout + result.stderr
        print(output)
        raise SystemExit(0 if result.returncode == 0 and 'AUDIT_QML_OK:' in output else 1)
    except subprocess.TimeoutExpired as error:
        print((error.stdout or b'').decode() + (error.stderr or b'').decode())
        raise SystemExit('QML test timed out')
