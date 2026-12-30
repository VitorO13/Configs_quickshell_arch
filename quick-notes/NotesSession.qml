pragma ComponentBehavior: Bound
import QtQuick

Item {
    id: root
    required property var theme
    property var storage: null
    property bool initialized: false
    property bool restoring: false
    property var notes: []
    property double selectedId: -1
    property double nextId: 1
    readonly property var current: notes.find(n => n.noteId === selectedId) || null
    signal closeRequested()
    signal selected()

    // Keep each editor alive, including its in-session undo/selection/scroll.
    // Only document data is serialized; the terminal controller never sees it.
    function persist() {
        if (!storage || !initialized || restoring) return;
        storage.save({version: 1, selectedId, nextId,
            notes: notes.map(n => ({noteId: n.noteId, title: n.title, content: n.content}))});
    }
    function initialize() {
        if (initialized || (storage && !storage.loaded)) return;
        restoring = true;
        if (storage) {
            const state = storage.initialState;
            nextId = state.nextId;
            notes = state.notes.map(n => document.createObject(root, {
                theme: root.theme, noteId: n.noteId, title: n.title, content: n.content
            }));
            selectedId = state.selectedId;
        }
        if (!notes.length) createNote();
        restoring = false;
        initialized = true;
        if (storage && !storage.initialState.notes.length) persist();
        Qt.callLater(focusEditor);
    }
    function createNote() {
        if (storage && !initialized && !restoring) return;
        const wasRestoring = restoring;
        restoring = true;
        const id = nextId++;
        const note = document.createObject(root, {theme: root.theme, noteId: id, title: "Nota " + id});
        notes = notes.concat([note]);
        selectNote(id);
        restoring = wasRestoring;
        persist();
    }
    function selectNote(id) {
        selectedId = id;
        selected();
        Qt.callLater(focusEditor);
        persist();
    }
    function removeNote(id) {
        const note = notes.find(n => n.noteId === id);
        if (!note) return;
        const wasRestoring = restoring;
        restoring = true;
        const index = notes.indexOf(note);
        notes = notes.filter(n => n !== note);
        note.destroy();
        if (!notes.length) createNote();
        else if (selectedId === id) selectNote(notes[Math.min(index, notes.length - 1)].noteId);
        restoring = wasRestoring;
        persist();
    }
    function focusEditor() { if (current && visible) current.focusEditor(); }
    enabled: initialized
    Component.onCompleted: initialize()
    Connections {
        target: root.storage
        function onLoadedChanged() { root.initialize(); }
    }

    Component {
        id: document
        NotesEditor {
            visible: root.selectedId === noteId
            onRemoveRequested: root.removeNote(noteId)
            onCloseRequested: root.closeRequested()
            onTitleChanged: root.persist()
            onContentChanged: root.persist()
        }
    }
}
