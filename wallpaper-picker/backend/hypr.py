"""Hyprland commands and reconnecting event stream."""
import json
import os
import socket
import subprocess
import threading
import time

class StaleTarget(RuntimeError):
    """The output no longer shows the workspace prepared by the controller."""


EVENTS = {b'workspace', b'workspacev2', b'focusedmon', b'focusedmonv2',
          b'moveworkspace', b'moveworkspacev2', b'monitoradded', b'monitoraddedv2',
          b'monitorremoved', b'createworkspace', b'createworkspacev2',
          b'destroyworkspace', b'destroyworkspacev2', b'renameworkspace', b'configreloaded'}


def query(subject):
    p = subprocess.run(['hyprctl', '-j', subject], capture_output=True, text=True, timeout=4)
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or p.stdout.strip() or 'Hyprland inacessível')
    result = json.loads(p.stdout)
    if not isinstance(result, list):
        raise RuntimeError(f'Resposta inválida do Hyprland: {subject}')
    return result


def monitors():
    return query('monitors')


def workspaces():
    return [w for w in query('workspaces') if not str(w.get('name', '')).startswith('special:')]

def events(queue, stop, event_pending=None):
    def notify():
        if event_pending is None or not event_pending.is_set():
            if event_pending is not None:
                event_pending.set()
            queue.put({'event': True})
    while not stop.is_set():
        try:
            path = f"{os.environ['XDG_RUNTIME_DIR']}/hypr/{os.environ['HYPRLAND_INSTANCE_SIGNATURE']}/.socket2.sock"
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(2)
                sock.connect(path)
                notify()
                pending = b''
                while not stop.is_set():
                    try:
                        data = sock.recv(65536)
                    except socket.timeout:
                        continue
                    if not data:
                        break
                    pending += data
                    while b'\n' in pending:
                        line, pending = pending.split(b'\n', 1)
                        if line.split(b'>>', 1)[0] in EVENTS:
                            notify()
        except (OSError, KeyError):
            pass
        stop.wait(5)
