pragma ComponentBehavior: Bound
import QtQuick

Item {
    id: root
    required property var theme
    property var notes: []
    property int selectedId: -1
    property int nextId: 1
    readonly property var current: notes.find(n => n.noteId === selectedId) || null
    signal closeRequested()
    signal selected()

    // Every document owns a live TextArea, ScrollView and undo stack. Switching
    // only changes visibility: no serialization, Files, logs, Settings or IPC.
    function createNote() {
        const id = nextId++;
        const note = document.createObject(root, {theme: root.theme, noteId: id, title: "Nota " + id});
        notes = notes.concat([note]);
        selectNote(id);
    }
    function selectNote(id) {
        selectedId = id;
        selected();
        Qt.callLater(focusEditor);
    }
    function removeNote(id) {
        const note = notes.find(n => n.noteId === id);
        if (!note) return;
        const index = notes.indexOf(note);
        notes = notes.filter(n => n !== note);
        note.destroy();
        if (!notes.length) createNote();
        else if (selectedId === id) selectNote(notes[Math.min(index, notes.length - 1)].noteId);
    }
    function focusEditor() { if (current && visible) current.focusEditor(); }
    Component.onCompleted: createNote()

    Component {
        id: document
        NotesEditor {
            visible: root.selectedId === noteId
            onRemoveRequested: root.removeNote(noteId)
            onCloseRequested: root.closeRequested()
        }
    }
}
