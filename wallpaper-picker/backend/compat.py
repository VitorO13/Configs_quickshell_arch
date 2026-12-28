"""Local compatibility copies for legacy Workshop shaders; originals stay intact."""
import hashlib
import os
import shutil
import struct
import tempfile
from pathlib import Path

from storage import CACHE


def repair_package(data):
    # PKGV0008 stores a file table followed by uncompressed file contents.
    if data[:12] != b'\x08\x00\x00\x00PKGV0008':
        return None
    try:
        count = struct.unpack_from('<I', data, 12)[0]
        if count > 100000:
            return None
        pos, entries = 16, []
        for _ in range(count):
            length = struct.unpack_from('<I', data, pos)[0]
            pos += 4
            if length > 4096 or pos + length + 8 > len(data):
                return None
            name = data[pos:pos + length]
            pos += length
            offset, size = struct.unpack_from('<II', data, pos)
            pos += 8
            entries.append((name, offset, size))
        contents = []
        changed = False
        for name, offset, size in entries:
            if pos + offset + size > len(data):
                return None
            content = data[pos + offset:pos + offset + size]
            if (name == b'shaders/effects/foliagesway.frag'
                    and b'v_Bounds.x' in content
                    and b'varying vec2 v_Bounds;' not in content
                    and b'varying vec2 v_TexCoordNoise;' in content):
                content = content.replace(b'varying vec2 v_TexCoordNoise;',
                    b'varying vec2 v_TexCoordNoise;\nvarying vec2 v_Bounds;', 1)
                changed = True
            contents.append((name, content))
        if not changed:
            return None
        table, payload, offset = [], [], 0
        for name, content in contents:
            table.append(struct.pack('<I', len(name)) + name
                         + struct.pack('<II', offset, len(content)))
            payload.append(content)
            offset += len(content)
        return data[:16] + b''.join(table) + b''.join(payload)
    except struct.error:
        return None


def prepare_project(folder):
    folder = Path(folder)
    package = folder / 'scene.pkg'
    if not package.is_file():
        return folder
    stamp = package.stat()
    key = hashlib.sha256(f'foliage-v1:{folder}:{stamp.st_mtime_ns}:{stamp.st_size}'.encode()).hexdigest()
    target = CACHE / 'compat-projects' / key / folder.name
    if (target / 'scene.pkg').is_file() and not (target / 'project.json').is_symlink():
        return target
    repaired = repair_package(package.read_bytes())
    if repaired is None:
        return folder
    target.mkdir(parents=True, exist_ok=True)
    for entry in folder.iterdir():
        if entry.name != 'scene.pkg':
            destination = target / entry.name
            if destination.is_symlink():
                destination.unlink()
            if entry.is_dir():
                shutil.copytree(entry, destination, dirs_exist_ok=True)
            else:
                shutil.copy2(entry, destination)
    with tempfile.NamedTemporaryFile(dir=target, delete=False) as stream:
        temporary = stream.name
        stream.write(repaired)
    os.replace(temporary, target / 'scene.pkg')
    return target
