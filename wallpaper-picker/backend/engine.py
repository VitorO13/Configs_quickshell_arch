"""Installed engine discovery and read-only Workshop metadata."""
import os
import shutil
import subprocess
from pathlib import Path
from storage import HOME
from metadata import signature
from functools import lru_cache

LIBRARY = '/mnt/windows/Program Files (x86)/Steam/steamapps/workshop/content/431960'

def discover(config):
    candidates = [config.get('engine_path'), shutil.which('linux-wallpaperengine'),
                  str(HOME / '.local/share/linux-wallpaperengine-kde/linux-wallpaperengine')]
    return next((p for p in candidates if p and Path(p).is_file() and os.access(p, os.X_OK)), None)

def capabilities(config):
    binary = discover(config)
    if not binary:
        raise RuntimeError('linux-wallpaperengine não encontrado')
    return _capabilities(binary, signature(Path(binary)), signature(Path(binary).with_name('linux-wallpaperengine.bin')) if Path(binary).with_name('linux-wallpaperengine.bin').exists() else ())


@lru_cache(maxsize=8)
def _capabilities(binary, stamp, executable_stamp):
    p = subprocess.run([binary, '--help'], capture_output=True, text=True, timeout=10)
    help_text = p.stdout + p.stderr
    if p.returncode or not all(flag in help_text for flag in ('--screen-root', '--bg', '--layer')):
        raise RuntimeError('Versão do engine sem as opções necessárias; consulte --help')
    return binary, help_text

def member(directory, name):
    # Metadata is untrusted; never follow a project reference outside its directory.
    if not isinstance(name, str) or not name:
        return None
    base = directory.resolve()
    path = (base / name.replace('\\', '/')).resolve()
    return path if path.is_relative_to(base) else None
