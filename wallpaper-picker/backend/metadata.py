"""Bounded shared metadata cache; files in the library are only read."""
import json
import threading
from functools import lru_cache
from pathlib import Path

_LOCK = threading.RLock()


def signature(path):
    info = path.stat()
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


@lru_cache(maxsize=1024)
def _project(path, stamp):
    try:
        if stamp[2] > 8 * 1024 * 1024:
            raise ValueError('project.json excede 8 MiB')
        data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
        if not isinstance(data, dict):
            raise ValueError('project.json deve conter um objeto JSON')
        return data, ''
    except (OSError, ValueError) as error:
        return None, str(error)


def read_project(path):
    path = Path(path)
    stamp = signature(path)
    with _LOCK:
        data, error = _project(str(path), stamp)
    if error:
        raise ValueError(error)
    return data
