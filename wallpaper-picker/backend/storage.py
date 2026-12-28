"""Atomic, user-owned JSON persistence."""
import json
import os
import tempfile
from assignments import normalize
from pathlib import Path

HOME = Path.home()
CONFIG = Path(os.getenv('XDG_CONFIG_HOME', HOME / '.config')) / 'wallpaper-picker/config.json'
STATE = Path(os.getenv('XDG_STATE_HOME', HOME / '.local/state')) / 'wallpaper-picker'
CACHE = Path(os.getenv('XDG_CACHE_HOME', HOME / '.cache')) / 'wallpaper-picker'

def read(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default

def write(path, value, durable=True):
    encoded = json.dumps(value, ensure_ascii=False, indent=2)
    try:
        if path.read_text() == encoded:
            return
    except (OSError, UnicodeError):
        pass
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix=path.name + '.', suffix='.tmp', delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(encoded)
            stream.flush()
            if durable:
                os.fsync(stream.fileno())
        os.replace(temporary, path)
        if durable:
            descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

def settings(strict=False):
    from engine import LIBRARY
    try:
        try:
            raw = json.loads(CONFIG.read_text())
        except FileNotFoundError:
            raw = {}
        if not isinstance(raw, dict):
            raise ValueError('config.json deve conter um objeto JSON')
        result = dict(raw)
        properties = raw.get('engine_properties', {})
        if not isinstance(properties, dict):
            raise ValueError('engine_properties deve mapear wallpapers para propriedades')
        for source, values in properties.items():
            if not isinstance(source, str) or not isinstance(values, dict):
                raise ValueError('engine_properties deve mapear caminhos para objetos')
            for name, value in values.items():
                if (not isinstance(name, str) or not name or '=' in name or '\x00' in name
                        or not isinstance(value, str) or '\x00' in value):
                    raise ValueError('Propriedades do engine devem conter nomes e valores de texto válidos')
        result['engine_properties'] = properties
        disabled = raw.get('engine_disabled_objects', {})
        if not isinstance(disabled, dict):
            raise ValueError('engine_disabled_objects deve mapear wallpapers para listas de objetos')
        for source, objects in disabled.items():
            if (not isinstance(source, str) or not isinstance(objects, list)
                    or not all(isinstance(value, str) and value and '\x00' not in value for value in objects)):
                raise ValueError('engine_disabled_objects deve conter caminhos e listas de nomes ou IDs de objetos')
        result['engine_disabled_objects'] = disabled
        for key, default in (('directories', []), ('workshop_directories', [LIBRARY])):
            value = raw.get(key, default)
            if not isinstance(value, list) or not all(isinstance(v, str) and v and '\x00' not in v for v in value):
                raise ValueError(f'{key} deve conter uma lista de caminhos')
            result[key] = [str(Path(v).expanduser().absolute()) for v in value]
        for key in ('initial_wallpaper', 'fallback_wallpaper', 'engine_path', 'engine_assets'):
            if key in raw and (not isinstance(raw[key], str) or '\x00' in raw[key]):
                raise ValueError(f'{key} deve ser um caminho')
        result.setdefault('fallback_wallpaper', str(HOME / '.config/quickshell/ii/assets/images/default_wallpaper.png'))
        for key, default, low, high in (('engine_fps', 30, 1, 60), ('catalog_interval', 15, 5, 300)):
            value = raw.get(key, default)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
                raise ValueError(f'{key} deve estar entre {low} e {high}')
            result[key] = int(value)
        return result
    except (OSError, ValueError) as error:
        if strict:
            raise RuntimeError(f'Configuração inválida ({CONFIG}): {error}') from error
        return {'directories': [], 'workshop_directories': [LIBRARY], 'engine_fps': 30, 'catalog_interval': 15,
                'fallback_wallpaper': str(HOME / '.config/quickshell/ii/assets/images/default_wallpaper.png')}


def load_state():
    path = STATE / 'state.json'
    try:
        try:
            saved = json.loads(path.read_text())
        except FileNotFoundError:
            saved = {}
        if not isinstance(saved, dict):
            raise ValueError('state.json deve conter um objeto JSON')
        if saved.get('version', 1) not in (1, 2):
            raise ValueError('Versão de estado não suportada')
        return normalize(saved)
    except (OSError, ValueError) as error:
        raise RuntimeError(f'Estado inválido; arquivo preservado ({path}): {error}') from error
