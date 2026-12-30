#!/usr/bin/env python3
"""Exercise the actual QML/storage worker across isolated Quickshell processes."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent

QML = '''pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
ShellRoot {
    id: test
    property string phase: "PHASE"
    property bool edited: false
    property bool finished: false
    readonly property alias notesStore: store
    function command(value) {}
    function findSession(item) {
        if (typeof item.createNote === "function") return item;
        for (const child of item.children || []) {
            const found = findSession(child);
            if (found) return found;
        }
        return null;
    }
    Theme { id: palette }
    NotesStore { id: store }
    QuickNotesPanel {
        id: panel
        theme: palette; controller: test; width: 900; height: 600
        snapshot: ({tab: "notes", terminalReady: false})
    }
    function check(ok, message) { if (!ok) throw new Error(message); }
    Timer {
        interval: 30; running: true; repeat: true
        onTriggered: {
            const session = test.findSession(panel);
            test.check(session !== null, "panel has no notes session");
            if (!session.initialized) return;
            test.check(!store.error, "storage reported an error: " + store.error);
            if (!test.edited) {
                test.edited = true;
                if (test.phase === "write") {
                    session.current.title = "Ideias ☕";
                    session.current.content = "ação, café\\nlinha 2";
                    session.createNote();
                    session.current.title = "Segunda";
                    session.current.content = "Estado final";
                    session.createNote();
                    session.removeNote(session.current.noteId);
                    session.selectNote(session.notes[0].noteId);
                } else {
                    test.check(session.notes.length === 2, "wrong document count after restart");
                    test.check(session.current === session.notes[0], "selection not restored");
                    test.check(session.current.title === "Ideias ☕", "title not restored");
                    test.check(session.current.content === "ação, café\\nlinha 2", "text not restored");
                    test.check(session.notes[1].content === "Estado final", "latest edit lost");
                    test.check(session.nextId === 4, "next id not restored");
                }
            }
            if (store.savedRevision !== store.revision || store.error) return;
            // Delete after the previous save is acknowledged, so an invalid
            // intermediate empty/selected state cannot hide behind coalescing.
            if (test.phase === "read" && !test.finished) {
                test.finished = true;
                session.removeNote(session.notes[1].noteId);
                session.removeNote(session.current.noteId);
                test.check(session.notes.length === 1 && session.current.content === "", "last deletion failed");
                return;
            }
            console.log("PERSISTENCE_OK_" + test.phase);
            Qt.quit();
        }
    }
}
'''


def main():
    with tempfile.TemporaryDirectory(prefix="quick-notes-integration-") as temporary:
        base = Path(temporary)
        config = base / "config"
        config.mkdir()
        (config / "backend").mkdir()
        for name in ("NotesStore.qml", "NotesSession.qml", "NotesEditor.qml", "PanelButton.qml", "Theme.qml",
                     "QuickNotesPanel.qml", "PanelGeometry.qml"):
            shutil.copy2(SOURCE / name, config / name)
        shutil.copy2(SOURCE / "backend/notes.py", config / "backend/notes.py")
        runtime = base / "runtime"
        runtime.mkdir(mode=0o700)
        environment = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software",
                       "QML_DISABLE_DISK_CACHE": "1", "XDG_RUNTIME_DIR": str(runtime),
                       "XDG_STATE_HOME": str(base / "state"), "XDG_CONFIG_HOME": str(base / "xdg-config")}
        environment.pop("WAYLAND_DISPLAY", None)
        for phase in ("write", "read"):
            (config / "shell.qml").write_text(QML.replace("PHASE", phase), encoding="utf-8")
            try:
                result = subprocess.run(["qs", "-p", str(config)], env=environment,
                                        text=True, capture_output=True, timeout=12)
            except subprocess.TimeoutExpired as error:
                raise SystemExit("Quickshell persistence test timed out") from error
            output = result.stdout + result.stderr
            print(output)
            if result.returncode or "PERSISTENCE_OK_" + phase not in output:
                raise SystemExit("Quickshell persistence test failed")
        state = json.loads((base / "state/quick-notes/notes.json").read_text())
        assert len(state["notes"]) == 1 and state["notes"][0]["content"] == ""
        assert state["selectedId"] == 4 and state["nextId"] == 5
        print("PERSISTENCE_OK: QML and Python restored notes between two Quickshell processes")


if __name__ == "__main__":
    main()
