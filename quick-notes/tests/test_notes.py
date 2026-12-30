"""Persistence checks using synthetic documents and temporary XDG storage."""
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from notes import NotesStore, empty_state, serve, state_path

BACKEND = Path(__file__).resolve().parents[1] / "backend/notes.py"


def notebook():
    return {"version": 1, "notes": [
        {"noteId": 4, "title": "Ideias — ação", "content": "café ☕\nlinha 2\t\"texto\""},
        {"noteId": 9, "title": "", "content": ""},
    ], "selectedId": 9, "nextId": 12}


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="quick-notes-test-")
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "quick-notes/notes.json"
        self.store = NotesStore(self.path)
        self.assertEqual(self.store.load(), empty_state())

    def test_round_trip_preserves_order_text_selection_and_next_id(self):
        state = notebook()
        self.store.save(state)
        self.assertEqual(NotesStore(self.path).load(), state)
        self.assertIn("café", self.path.read_text())

    def test_private_permissions_and_no_leftover_temporary_files(self):
        self.store.save(notebook())
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o700)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_deleted_documents_do_not_reappear(self):
        state = notebook()
        self.store.save(state)
        state["notes"].pop()
        state["selectedId"] = 4
        self.store.save(state)
        self.assertEqual(NotesStore(self.path).load(), state)

    def test_failed_replace_keeps_previous_file_and_cleans_temporary(self):
        self.store.save(notebook())
        original = self.path.read_bytes()
        with patch("notes.os.replace", side_effect=OSError("synthetic disk failure")):
            with self.assertRaises(OSError):
                self.store.save(empty_state())
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_invalid_json_and_schema_are_preserved_and_block_writes(self):
        self.path.parent.mkdir()
        for invalid in (b'{"private text":', b'[]', b'{"version":2}', b'\xff'):
            with self.subTest(invalid=invalid):
                self.path.write_bytes(invalid)
                store = NotesStore(self.path)
                with self.assertRaises(ValueError):
                    store.load()
                with self.assertRaises(ValueError):
                    store.save(notebook())
                self.assertEqual(self.path.read_bytes(), invalid)

    def test_invalid_snapshots_cannot_replace_valid_notes(self):
        self.store.save(notebook())
        original = self.path.read_bytes()
        cases = []
        for key, value in (("selectedId", 999), ("nextId", 9), ("nextId", True), ("notes", None)):
            state = notebook()
            state[key] = value
            cases.append(state)
        state = notebook()
        state["notes"][1]["noteId"] = 4
        cases.append(state)
        state = notebook()
        state["notes"][0]["content"] = 42
        cases.append(state)
        for state in cases:
            with self.subTest(state=state), self.assertRaises(ValueError):
                self.store.save(state)
        self.assertEqual(self.path.read_bytes(), original)

    def test_failed_write_reports_error_then_accepts_retry(self):
        state = notebook()
        lines = [json.dumps({"state": state, "revision": 1}) + "\n"] * 2
        output = io.StringIO()
        save = self.store.save
        attempts = 0

        def fail_once(value):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise OSError("private/path/content")
            save(value)

        with patch.object(self.store, "save", side_effect=fail_once), redirect_stdout(output):
            self.assertEqual(serve(self.store, lines), 0)
        replies = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual([r["event"] for r in replies], ["loaded", "error", "saved"])
        self.assertNotIn("private/path/content", output.getvalue())
        self.assertNotIn("café", output.getvalue())
        self.assertEqual(NotesStore(self.path).load(), state)

    def test_separate_linux_processes_restore_the_same_notebook(self):
        env = {**os.environ, "XDG_STATE_HOME": self.directory.name}
        state = notebook()
        first = subprocess.run([sys.executable, "-B", str(BACKEND)],
                               input=json.dumps({"state": state, "revision": 7}) + "\n",
                               text=True, capture_output=True, env=env, timeout=5, check=True)
        self.assertEqual(json.loads(first.stdout.splitlines()[-1]), {"event": "saved", "revision": 7})
        second = subprocess.run([sys.executable, "-B", str(BACKEND)], input="",
                                text=True, capture_output=True, env=env, timeout=5, check=True)
        self.assertEqual(json.loads(second.stdout), {"event": "loaded", "state": state})

    def test_xdg_absolute_override_and_empty_or_relative_fallback(self):
        with patch.dict(os.environ, {"XDG_STATE_HOME": self.directory.name}):
            self.assertEqual(state_path(), self.path)
        for value in ("", "relative"):
            with patch.dict(os.environ, {"XDG_STATE_HOME": value}):
                self.assertEqual(state_path(), Path.home() / ".local/state/quick-notes/notes.json")


if __name__ == "__main__":
    unittest.main()
