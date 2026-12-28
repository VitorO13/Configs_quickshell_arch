"""A single wallpaper backend for all formats and all outputs."""
import json
import os
import signal
import sys
import hashlib
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from catalog import thumbnail, fingerprint, VIDEOS, IMAGES
from storage import CACHE, STATE, HOME
from engine import capabilities, member
from hypr import StaleTarget
from metadata import read_project
from processes import OwnedProcesses
from compat import prepare_project

class Backend:
    def __init__(self):
        self.daemon = None
        self.validate = None
        self.players = {}
        self.owner = OwnedProcesses()
        self.touched = False
        self.last_conflict_check = -60

    def check_target(self, changed=False):
        if self.validate:
            try:
                self.validate()
            except StaleTarget as error:
                error.changed = changed or getattr(error, 'changed', False)
                raise

    def run(self, args, timeout=15):
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or result.stdout.strip() or str(args))
        return result.stdout

    def stop_output(self, output):
        process = self.players.get(output)
        if process is not None:
            # Only signal a child session created by this controller.
            record = self.owner.records.get(output)
            # A live, unreaped Popen child is still ours. After it exits, only an
            # inherited ownership token permits signalling its remaining group.
            # This also prevents a recycled PID from authorizing a foreign group.
            can_signal = process.poll() is None or self.owner.verified(record)
            if can_signal:
                try:
                    os.killpg(process.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            try:
                process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=2)
            self.players.pop(output, None)
            self.owner.forget(output, process.pid)

    def recover(self):
        self.owner.recover()

    def close(self):
        for output in list(self.players):
            try:
                self.stop_output(output)
            except (OSError, subprocess.TimeoutExpired) as error:
                print(f'Falha ao encerrar engine próprio de {output}: {error}', file=sys.stderr)

    def output_healthy(self, output):
        process = self.players.get(output)
        return process is None or process.poll() is None

    def healthy(self):
        try:
            self.run(['awww', 'query'], 3)
            return True
        except (OSError, RuntimeError, subprocess.TimeoutExpired):
            return False

    def ready(self):
        if time.monotonic() - self.last_conflict_check >= 2:
            owned = {p.pid for p in self.players.values()}
            for entry in Path('/proc').iterdir():
                if not entry.name.isdigit() or int(entry.name) in owned:
                    continue
                try:
                    if entry.stat().st_uid != os.getuid():
                        continue
                    executable = entry.joinpath('exe').resolve().name
                    arguments = entry.joinpath('cmdline').read_bytes().split(b'\0')
                    scripts = {Path(os.fsdecode(a)).name for a in arguments if a}
                    if executable in ('linux-wallpaperengine', 'linux-wallpaperengine.bin', 'hyprpaper', 'swww-daemon', 'mpvpaper'):
                        raise RuntimeError(f'Backend externo ativo: {executable}; encerre sua reprodução antes de aplicar.')
                    if scripts & {'workspace-wallpaper.sh', 'wallpaper.sh'}:
                        raise RuntimeError('Script antigo de wallpaper ativo; use somente wallpaper-picker.')
                except (OSError, ProcessLookupError):
                    pass
            self.last_conflict_check = time.monotonic()
        try:
            self.run(['awww', 'query'], 3)
            return
        except RuntimeError:
            # Never launch a second instance when the compositor/socket itself is inaccessible.
            from hypr import monitors
            monitors()
        if self.daemon is None or self.daemon.poll() is not None:
            self.daemon = subprocess.Popen(['awww-daemon'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(20):
            time.sleep(.1)
            try:
                self.run(['awww', 'query'], 2)
                return
            except RuntimeError:
                if self.daemon.poll() is not None:
                    break
        raise RuntimeError('awww-daemon não iniciou; consulte o diagnóstico.')

    def apply(self, source, output, config):
        self.touched = False
        path = Path(source)
        if not path.is_file():
            raise RuntimeError(f'Arquivo removido ou indisponível: {source}')
        if path.name == 'project.json':
            metadata = read_project(path)
            main = member(path.parent, metadata.get('file'))
            kind = str(metadata.get('type', '')).lower()
            if main and main.suffix.lower() in IMAGES and kind not in ('scene', 'web'):
                path = main
            else:
                if kind not in ('scene', 'video', 'web', ''):
                    raise RuntimeError(f'Tipo não suportado: {kind}')
                if kind == 'web' and not Path(capabilities(config)[0]).with_name('linux-wallpaperengine-web-helper').exists():
                    raise RuntimeError('Wallpaper web exige linux-wallpaperengine-web-helper junto ao engine.')
                return self.animate(source, path.parent, output, config, member(path.parent, metadata.get('preview')))
        elif path.suffix.lower() in VIDEOS:
            # The engine rejects symlinks outside the project mount. Cache a real
            # file, keyed by source signature so replacements are picked up too.
            folder = CACHE / 'video-projects' / fingerprint(path)
            folder.mkdir(parents=True, exist_ok=True)
            link = folder / ('video' + path.suffix.lower())
            if link.is_symlink() or not link.is_file():
                with tempfile.NamedTemporaryFile(dir=folder, delete=False) as stream:
                    temporary = Path(stream.name)
                try:
                    shutil.copy2(path, temporary)
                    temporary.replace(link)
                finally:
                    temporary.unlink(missing_ok=True)
            from storage import write
            write(folder / 'project.json', {'type': 'video', 'file': link.name}, durable=False)
            return self.animate(source, folder, output, config, path)
        media = path
        thumb = thumbnail(path)
        color_cache = thumb.with_suffix('.tint')
        tint = color_cache.read_text().strip() if color_cache.exists() else ''
        if len(tint) != 7 or not tint.startswith('#'):
            sample = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(thumb),
                                     '-vf', 'scale=1:1', '-frames:v', '1', '-f', 'rawvideo',
                                     '-pix_fmt', 'rgb24', '-'], capture_output=True, timeout=10)
            tint = '#' + sample.stdout[:3].hex() if sample.returncode == 0 and len(sample.stdout) >= 3 else '#716980'
            color_cache.write_text(tint)
        # All fallible media preparation happens before touching the desktop.
        self.ready()
        self.check_target()
        self.touched = True
        self.run(['awww', 'img', str(media), '--outputs', output,
                  '--transition-type', 'fade', '--transition-duration', '0.6'], 30)
        self.stop_output(output)
        self.check_target(changed=True)
        return {'path': source, 'media': str(media), 'thumbnail': thumb.as_uri(), 'tint': tint}


    def animate(self, source, folder, output, config, preview):
        binary, help_text = capabilities(config)
        folder = prepare_project(folder)
        args = [binary, '--screen-root', output, '--bg', str(folder),
                '--layer', 'background', '--fps', str(max(1, min(60, int(config.get('engine_fps', 30))))), '--silent']
        properties = config.get('engine_properties', {}).get(source, {})
        if properties and '--set-property' not in help_text:
            raise RuntimeError('Engine sem suporte a --set-property para este wallpaper')
        for name, value in properties.items():
            args += ['--set-property', f'{name}={value}']
        disabled = config.get('engine_disabled_objects', {}).get(source, [])
        if disabled and '--disable-object' not in help_text:
            raise RuntimeError('Engine sem suporte a --disable-object para este wallpaper')
        for object_id in disabled:
            args += ['--disable-object', object_id]
        assets = Path(config.get('engine_assets', '/mnt/windows/Program Files (x86)/Steam/steamapps/common/wallpaper_engine/assets'))
        if assets.is_dir():
            args += ['--assets-dir', str(assets)]
        control = STATE / ('control-' + hashlib.sha256(output.encode()).hexdigest()[:16])
        if '--control-file' in help_text:
            args += ['--control-file', str(control)]
        thumb = ''
        if preview and preview.is_file():
            try:
                thumb = thumbnail(preview).as_uri()
            except (OSError, RuntimeError, subprocess.TimeoutExpired):
                pass
        self.ready()
        self.check_target()
        self.touched = True
        self.stop_output(output)
        self.check_target(changed=True)
        # Release the previous image on this output; other outputs are untouched.
        self.run(['awww', 'clear', '--outputs', output, '00000000'])
        STATE.mkdir(parents=True, exist_ok=True)
        log_path = STATE / ('engine-' + hashlib.sha256(output.encode()).hexdigest()[:16] + '.log')
        with log_path.open('w') as log:
            process = subprocess.Popen(args, cwd=str(Path(binary).parent), stdout=log, stderr=log,
                                       start_new_session=True, env=self.owner.environment())
        self.players[output] = process
        self.owner.remember(output, process)
        # Brief startup check; later crashes are detected by reconciliation.
        time.sleep(.1)
        if process.poll() is not None:
            self.stop_output(output)
            raise RuntimeError('Engine falhou: ' + log_path.read_text(errors='replace')[-1200:])
        try:
            self.check_target(changed=True)
        except Exception:
            self.stop_output(output)
            raise
        return {'path': source, 'media': str(folder), 'thumbnail': thumb,
                'tint': '#716980', 'engine': 'linux-wallpaperengine', 'log': str(log_path),
                'preview': str(preview) if preview and preview.suffix.lower() in IMAGES else ''}
