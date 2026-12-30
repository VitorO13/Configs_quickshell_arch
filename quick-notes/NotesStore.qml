pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Io

Item {
    id: root
    property bool loaded: false
    property bool ready: false
    property var initialState: null
    property var pendingState: null
    property int revision: 0
    property int savedRevision: 0
    property int inFlight: -1
    property string error: ""
    readonly property string status: error ? error : !loaded ? "Carregando notas…"
        : savedRevision < revision ? "Salvando…" : "Notas salvas"

    function save(state) {
        pendingState = state;
        revision++;
        send();
    }
    function send() {
        if (!ready || inFlight !== -1 || !pendingState || savedRevision === revision) return;
        inFlight = revision;
        worker.write(JSON.stringify({state: pendingState, revision: inFlight}) + "\n");
    }
    Process {
        id: worker
        command: ["python", "-B", "-u", Quickshell.shellPath("backend/notes.py")]
        running: true
        stdinEnabled: true
        stdout: SplitParser {
            onRead: line => {
                const reply = JSON.parse(line);
                if (reply.event === "loaded") {
                    root.ready = true;
                    root.error = "";
                    if (!root.loaded) {
                        root.initialState = reply.state;
                        root.loaded = true;
                    }
                    root.send();
                } else if (reply.event === "saved") {
                    root.savedRevision = reply.revision;
                    root.inFlight = -1;
                    root.error = "";
                    root.send();
                } else if (reply.event === "error") {
                    root.inFlight = -1;
                    root.error = reply.message;
                    retry.restart();
                }
            }
        }
        onExited: {
            root.ready = false;
            root.inFlight = -1;
            if (!root.error) root.error = "Salvamento indisponível. Tentando reconectar…";
            retry.restart();
        }
    }
    Timer {
        id: retry
        interval: 3000
        onTriggered: {
            if (!worker.running) worker.running = true;
            else root.send();
        }
    }
}
