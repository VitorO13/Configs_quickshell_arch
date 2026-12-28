#!/usr/bin/env python3
import json
import shutil
import subprocess
from engine import discover, LIBRARY
from pathlib import Path
from storage import STATE, CACHE, settings, load_state, read

def check(label, args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=8)
        return {'check': label, 'ok': p.returncode == 0, 'output': (p.stdout + p.stderr).strip()}
    except (OSError, subprocess.TimeoutExpired) as error:
        return {'check': label, 'ok': False, 'output': str(error)}

def safe_state():
    try:
        return load_state()
    except RuntimeError as error:
        return {'error': str(error)}


def config_error():
    try:
        settings(strict=True)
        return ''
    except RuntimeError as error:
        return str(error)


report = {
    'dependencies': {name: shutil.which(name) for name in ('quickshell','hyprctl','awww','awww-daemon','ffmpeg','ffprobe','python')},
    'checks': [check('monitors', ['hyprctl','-j','monitors']),
               check('workspaces', ['hyprctl','-j','workspaces']),
               check('awww', ['awww','query']),
               check('quickshell', ['quickshell','-c','wallpaper-picker','list']),
               check('hyprland-errors', ['hyprctl','configerrors'])],
    'engine': discover(settings()),
    'workshop': {p: Path(p).is_dir() for p in settings().get('workshop_directories', [LIBRARY])},
    'config': settings(), 'config_error': config_error(), 'state': safe_state(),
    'owned_players': {name: {'pid': value.get('pid'), 'start': value.get('start')} for name, value in read(STATE/'players.json', {}).items() if isinstance(value, dict)},
    'applied': read(STATE/'applied.json', {}),
    'service_status': read(STATE/'status.json', {}),
    'catalog': read(CACHE/'catalog.json', {}),
    'conflicts': {name: check(name, ['pgrep','-a','-x',name]) for name in ('hyprpaper','mpvpaper','swww-daemon')}
}
print(json.dumps(report, ensure_ascii=False, indent=2))
