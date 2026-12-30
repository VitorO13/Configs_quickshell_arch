pragma ComponentBehavior: Bound
import QtQuick
import QtTest
import ".." as Panel

TestCase {
    id: test
    name: "NotesSession"
    width: 800; height: 500
    when: windowShown
    Panel.Theme { id: testTheme }
    Component {
        id: sessionComponent
        Panel.NotesSession { width: 800; height: 500; theme: testTheme }
    }
    Component {
        id: storageComponent
        QtObject {
            property bool loaded: false
            property var initialState: ({version: 1, notes: [], selectedId: -1, nextId: 1})
            property var lastSaved: null
            function save(state) { lastSaved = JSON.parse(JSON.stringify(state)); }
        }
    }
    function makeSession() { return createTemporaryObject(sessionComponent, test); }
    function findEditor(item) {
        if (typeof item.undo === "function" && typeof item.insert === "function" && item.textFormat !== undefined) return item;
        for (let child of item.children || []) {
            const result = findEditor(child);
            if (result) return result;
        }
        return null;
    }
    function test_documents_keep_undo_selection_and_scroll() {
        const session = makeSession();
        compare(session.notes.length, 1);
        const first = session.current;
        const editor = findEditor(first);
        verify(editor !== null);
        const text = "Acentuação: ação, café, João.\n".repeat(800);
        editor.insert(0, text);
        editor.insert(editor.length, "Fim.");
        verify(editor.canUndo);
        editor.select(2, 12);
        const start = editor.selectionStart, end = editor.selectionEnd, cursor = editor.cursorPosition;
        const flick = editor.parent;
        // The ScrollView content owns the Flickable on Qt Quick Controls.
        let scrolling = flick;
        while (scrolling && scrolling.contentY === undefined) scrolling = scrolling.parent;
        verify(scrolling !== null);
        scrolling.contentY = 120;
        const y = scrolling.contentY;
        const id = first.noteId;
        session.createNote();
        compare(session.notes.length, 2);
        compare(session.current.content, "");
        session.current.content = "Outra nota";
        session.selectNote(id);
        session.visible = false;
        session.visible = true;
        wait(30);
        compare(session.current, first);
        compare(first.content, text + "Fim.");
        compare(editor.selectionStart, start);
        compare(editor.selectionEnd, end);
        compare(editor.cursorPosition, cursor);
        compare(scrolling.contentY, y);
        editor.undo();
        verify(first.content !== text + "Fim.");
        editor.redo();
        compare(first.content, text + "Fim.");
    }
    function test_delete_and_new_process_model() {
        const session = makeSession();
        session.current.content = "Conteúdo sintético de teste";
        session.removeNote(session.selectedId);
        compare(session.notes.length, 1);
        compare(session.current.content, "");
        const independent = makeSession();
        compare(independent.notes.length, 1);
        compare(independent.current.content, "");
    }
    function test_persistent_notebook_restores_without_overwriting_on_load() {
        const storage = createTemporaryObject(storageComponent, test);
        const session = createTemporaryObject(sessionComponent, test, {storage});
        compare(session.notes.length, 0);
        verify(!session.initialized);
        session.createNote();
        compare(session.notes.length, 0);
        storage.initialState = {version: 1, notes: [
            {noteId: 3, title: "Primeira", content: "ação ☕\nlinha 2"},
            {noteId: 7, title: "Segunda", content: "outra"}
        ], selectedId: 7, nextId: 10};
        storage.loaded = true;
        verify(session.initialized);
        compare(session.notes.length, 2);
        compare(session.current.noteId, 7);
        compare(session.notes[0].content, "ação ☕\nlinha 2");
        compare(storage.lastSaved, null);
        session.current.title = "Novo título";
        session.current.content = "Editado";
        compare(storage.lastSaved.notes[1].title, "Novo título");
        compare(storage.lastSaved.notes[1].content, "Editado");
        session.selectNote(3);
        compare(storage.lastSaved.selectedId, 3);
        session.removeNote(7);
        compare(storage.lastSaved.notes.length, 1);
        session.createNote();
        compare(session.selectedId, 10);
        compare(storage.lastSaved.nextId, 11);
        const restoredStorage = createTemporaryObject(storageComponent, test, {
            loaded: true, initialState: storage.lastSaved
        });
        const restored = createTemporaryObject(sessionComponent, test, {storage: restoredStorage});
        compare(restored.notes.length, 2);
        compare(restored.selectedId, 10);
        compare(restored.notes[0].content, "ação ☕\nlinha 2");
        session.removeNote(3);
        session.removeNote(10);
        compare(storage.lastSaved.notes.length, 1);
        compare(storage.lastSaved.notes[0].content, "");
        compare(storage.lastSaved.selectedId, session.current.noteId);
    }
}
