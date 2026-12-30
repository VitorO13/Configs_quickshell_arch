#!/usr/bin/env python3
"""Private, atomic note storage; separate from the Hyprland/Kitty controller."""
import json
import os
import sys
import tempfile
from pathlib import Path

MAX_ID = 2**53 - 1  # QML/JavaScript's largest exact integer.


def empty_state():
    return {"version": 1, "notes": [], "selectedId": -1, "nextId": 1}


def validate(state):
    if not isinstance(state, dict) or type(state.get("version")) is not int or state["version"] != 1:
        raise ValueError("Formato de notas desconhecido")
    notes = state.get("notes")
    if not isinstance(notes, list):
        raise ValueError("Lista de notas inválida")
    ids = set()
    for note in notes:
        if not isinstance(note, dict):
            raise ValueError("Nota inválida")
        ident = note.get("noteId")
        if type(ident) is not int or not 1 <= ident < MAX_ID or ident in ids:
            raise ValueError("Identificador de nota inválido")
        if not isinstance(note.get("title"), str) or not isinstance(note.get("content"), str):
            raise ValueError("Texto de nota inválido")
        ids.add(ident)
    selected, next_id = state.get("selectedId"), state.get("nextId")
    if type(selected) is not int or (selected not in ids if ids else selected != -1):
        raise ValueError("Seleção de nota inválida")
    if type(next_id) is not int or not max(ids, default=0) < next_id <= MAX_ID:
        raise ValueError("Próximo identificador inválido")
    return state


def state_path():
    base = os.environ.get("XDG_STATE_HOME", "")
    # XDG paths must be absolute; ignore relative or empty overrides.
    directory = Path(base) if os.path.isabs(base) else Path.home() / ".local/state"
    return directory / "quick-notes/notes.json"


class NotesStore:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else state_path()
        self.loaded = False

    def load(self):
        # Only a missing file means a new notebook. Errors never authorize writes.
        self.loaded = False
        try:
            state = validate(json.loads(self.path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            state = empty_state()
        self.loaded = True
        return state

    def save(self, state):
        if not self.loaded:
            raise ValueError("As notas existentes não foram carregadas")
        payload = json.dumps(validate(state), ensure_ascii=False) + "\n"
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path.parent.chmod(0o700)
        temporary = None
        try:
            fd, temporary = tempfile.mkstemp(prefix=".notes-", dir=self.path.parent)
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            temporary = None
            directory = os.open(self.path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            if temporary is not None:
                os.unlink(temporary)


def emit(value):
    print(json.dumps(value, ensure_ascii=False), flush=True)


def serve(store, source):
    try:
        emit({"event": "loaded", "state": store.load()})
    except (OSError, ValueError):
        # Do not log note contents, JSON decoder context or exception paths.
        emit({"event": "error", "message": "Não foi possível carregar as notas. O arquivo original foi preservado."})
        return 1
    for line in source:
        try:
            request = json.loads(line)
            store.save(request["state"])
            emit({"event": "saved", "revision": request["revision"]})
        except (OSError, ValueError, KeyError, TypeError):
            emit({"event": "error", "message": "Não foi possível salvar as notas. Verifique o espaço e as permissões."})
    return 0


if __name__ == "__main__":
    sys.exit(serve(NotesStore(), sys.stdin))
