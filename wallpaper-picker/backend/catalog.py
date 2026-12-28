"""Incremental media catalog and persistent FFmpeg thumbnail cache."""
import os
import hashlib
import subprocess
import threading
from metadata import read_project, signature
from pathlib import Path
from storage import CACHE

IMAGES = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp', '.avif', '.tif', '.tiff'}
VIDEOS = {'.mp4', '.webm'}
INVALID = {}
THUMB_LOCKS = [threading.Lock() for _ in range(16)]

def fingerprint(path):
    return hashlib.sha256(f'{path}:{signature(path)}'.encode()).hexdigest()

def ffmpeg(args, timeout=30):
    p = subprocess.run(['ffmpeg', '-nostdin', '-hide_banner', '-loglevel', 'error', '-threads', '2', *args],
                       capture_output=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors='replace')[-1000:])

def thumbnail(path):
    key = fingerprint(path)
    with THUMB_LOCKS[int(key[:2], 16) % len(THUMB_LOCKS)]:
        return _thumbnail(path, key)


def _thumbnail(path, key):
    output = CACHE / 'thumbnails' / (key + '.jpg')
    output.parent.mkdir(parents=True, exist_ok=True)
    if not output.exists():
        temp = output.with_suffix('.tmp.jpg')
        try:
            ffmpeg(['-i', str(path), '-frames:v', '1', '-vf',
                    'scale=384:216:force_original_aspect_ratio=increase,crop=384:216',
                    '-q:v', '3', '-y', str(temp)])
            temp.replace(output)
        finally:
            temp.unlink(missing_ok=True)
    return output

def scan(config, previous=None):
    found, errors = [], []
    for directory in config.get('directories', []):
        base = Path(directory).expanduser()
        if not base.is_dir():
            errors.append(f'Pasta indisponível: {base}')
            continue
        def walk_error(error):
            errors.append(f'Pasta ilegível: {error}')
        candidates = (Path(folder) / name for folder, _, names in os.walk(base, onerror=walk_error) for name in names)
        for path in candidates:
            if not path.is_file() or path.suffix.lower() not in IMAGES | VIDEOS:
                continue
            try:
                key = fingerprint(path)
                if INVALID.get(str(path), (None,))[0] == key:
                    errors.append(INVALID[str(path)][1])
                    continue
                thumb = thumbnail(path)
                found.append({'path': str(path.resolve()), 'name': path.stem,
                              'thumbnail': thumb.as_uri(),
                              'animated': path.suffix.lower() in VIDEOS | {'.gif'},
                              'source': 'local', 'type': 'video' if path.suffix.lower() in VIDEOS else 'image'})
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                message = f'{path.name}: {error}'
                errors.append(message)
                try:
                    INVALID[str(path)] = (fingerprint(path), message)
                except OSError:
                    pass
    projects, project_errors = scan_workshop(config, previous)
    found.extend(projects)
    errors.extend(project_errors)
    if len(INVALID) > 1024:
        INVALID.clear()
    unique = {item['path']: item for item in found}
    return sorted(unique.values(), key=lambda item: item['name'].casefold()), errors

def scan_workshop(config, index=None):
    from engine import LIBRARY, member
    found, errors = [], []
    index = index if index is not None else {}
    seen = set()
    for directory in config.get('workshop_directories', [LIBRARY]):
        base = Path(directory).expanduser()
        if not base.is_dir():
            errors.append(f'Biblioteca Wallpaper Engine indisponível: {base}')
            continue
        try:
            with os.scandir(base) as entries:
                projects = sorted(Path(entry.path) / 'project.json' for entry in entries if entry.is_dir() and (Path(entry.path) / 'project.json').is_file())
        except OSError as error:
            errors.append(f'Biblioteca Wallpaper Engine ilegível: {base}: {error}')
            continue
        for project in projects:
            try:
                metadata = read_project(project)
                folder = project.parent
                main = member(folder, metadata.get('file'))
                kind = str(metadata.get('type', '')).lower()
                if not kind:
                    kind = 'preset' if metadata.get('dependency') and 'preset' in metadata else 'video' if main and main.suffix.lower() in VIDEOS else 'scene' if (folder / 'scene.pkg').exists() else 'unknown'
                if kind in ('image', 'static') or main and main.suffix.lower() in IMAGES and kind not in ('scene', 'web'):
                    kind = 'image'
                preview = member(folder, metadata.get('preview'))
                preview_stamp = signature(preview) if preview and preview.is_file() else None
                stamp = (signature(project), preview_stamp, kind)
                seen.add(str(project))
                cached = index.get(str(project))
                if cached and cached[0] == stamp:
                    thumb_path = cached[2]
                    if not thumb_path or thumb_path.exists():
                        found.append(cached[1])
                        continue
                thumb = ''
                thumb_path = None
                if preview and preview.is_file():
                    try:
                        thumb_path = thumbnail(preview)
                        thumb = thumb_path.as_uri()
                    except (OSError, RuntimeError, subprocess.TimeoutExpired):
                        thumb = preview.as_uri()
                item = {'path': str(project.resolve()), 'id': folder.name,
                              'name': str(metadata.get('title') or folder.name),
                              'source': 'workshop', 'type': kind, 'animated': kind != 'image',
                              'file': str(main) if main else '', 'preview': str(preview) if preview else '',
                              'thumbnail': thumb, 'metadata': metadata,
                              'supported': kind in ('scene', 'video', 'web', 'image'),
                              'limitation': 'Preset dependente de outro projeto; reprodução ainda não integrada.' if kind == 'preset' else ''}
                index[str(project)] = (stamp, item, thumb_path)
                found.append(item)
            except (OSError, ValueError, TypeError, AttributeError) as error:
                errors.append(f'{project}: {error}')
    for key in set(index) - seen:
        index.pop(key, None)
    return found, errors
