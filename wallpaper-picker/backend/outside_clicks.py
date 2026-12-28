"""Runtime-only compositor callbacks, scoped to one picker transaction."""
import json
import re
import shutil
import shlex
import subprocess
from pathlib import Path


def lua_value(value):
    if isinstance(value, dict):
        return '{' + ','.join('[' + lua_value(k) + ']=' + lua_value(v) for k, v in value.items()) + '}'
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if type(value) in (int, float):
        import math
        if not math.isfinite(value):
            raise ValueError('Geometria inválida')
        return str(value)
    raise ValueError('Valor Lua inválido')


class OutsideClicks:
    def __init__(self):
        self.session = None
        self.spec = None
        self.error = ''

    def update(self, command):
        session = command.get('session', '')
        if not re.fullmatch('[a-zA-Z0-9_]{1,100}', session):
            raise ValueError('Identificador de sessão inválido')
        box = command.get('box')
        if not isinstance(box, dict) or any(type(box.get(k)) not in (int, float) for k in ('x','y','w','h','r')):
            raise ValueError('Geometria da janela inválida')
        pid = command.get('pid')
        if type(pid) is not int or pid <= 1:
            raise ValueError('Processo da janela inválido')
        spec = dict(session=session, pid=pid, box=box,
                    command=shlex.join([shutil.which('quickshell') or 'quickshell', '-c', 'wallpaper-picker',
                                        'ipc', 'call', 'picker', 'outsideClick', session]))
        self.evaluate({**spec, 'operation': 'renew'})
        self.session, self.spec, self.error = session, spec, ''

    def evaluate(self, spec):
        source = Path(__file__).with_suffix('.lua').read_text().replace('__SPEC__', lua_value(spec))
        # hyprctl parses an argument beginning with '--' as a CLI option, even
        # when it is Lua's opening comment. Start with a Lua block instead.
        source = 'do\n' + source + '\nend'
        result = subprocess.run(['hyprctl', 'eval', source], capture_output=True, text=True, timeout=4)
        if result.returncode or result.stdout.strip().lower() not in ('', 'ok'):
            raise RuntimeError('Clique externo indisponível: ' + (result.stderr or result.stdout).strip()[-300:])

    def close(self):
        if self.session:
            try:
                self.evaluate({'session': self.session, 'operation': 'stop'})
            finally:
                self.session = None
                self.spec = None
