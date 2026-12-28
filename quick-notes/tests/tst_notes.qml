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
}
