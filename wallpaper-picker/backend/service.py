#!/usr/bin/env python3
"""JSON-lines interface; serialized actions, background index and Hyprland events."""
import copy
import fcntl
import json
import os
import queue
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from storage import STATE, CACHE, read, write, settings, load_state
from catalog import scan
from apply import Backend
from live_preview import LivePreview
from outside_clicks import OutsideClicks
import hypr
from assignments import MODES, expected, workspace_key, assign_workspace, reconcile_monitors, normalize

class Service:
    def __init__(self):
        self.config_error = ''
        self.state_error = ''
        try:
            self.config = settings(strict=True)
        except RuntimeError as error:
            self.config = settings()
            self.config_error = str(error)
        try:
            self.state = load_state()
        except RuntimeError as error:
            self.state = normalize({})
            self.state_error = str(error)
        self.items, self.monitors, self.errors = [], [], []
        self.workspaces = []
        self.applied = {}
        self.error = ''
        self.busy = False
        self.queue = queue.Queue()
        self.stop = threading.Event()
        self.event_pending = threading.Event()
        self.backend = Backend()
        self.live = LivePreview(self)
        self.outside = OutsideClicks()
        self.restoring_on_shutdown = False
        self.last_try = {}
        self.failures = {}
        self.last_refresh = 0
        self.last_healthcheck = 0
        self.catalog_wakeup = threading.Event()
        self.catalog_revision = 0
        self.sent_revision = -1
        self.last_snapshot = None
        self.last_applied = None

    def emit(self):
        snapshot = {'itemCount': len(self.items), 'catalogRevision': self.catalog_revision, 'monitors': self.monitors, 'state': self.state,
                          'applied': self.applied, 'error': '; '.join(e for e in (self.state_error, self.config_error, self.error) if e), 'workspaces': self.workspaces,
                          'defaultWallpaper': self.state.get('global') or self.config.get('initial_wallpaper', ''),
                          'routes': {m['name']: self.expected(m) for m in self.monitors},
                          'catalogErrors': self.errors, 'busy': self.busy,
                          'live': self.live.status(), 'liveResult': self.live.result,
                          'liveError': self.live.error, 'outsideClickError': self.outside.error}
        encoded = json.dumps(snapshot, ensure_ascii=False)
        if encoded == self.last_snapshot:
            return
        self.last_snapshot = encoded
        try:
            write(STATE / 'status.json', snapshot, durable=False)
        except OSError as error:
            print(f'Telemetria indisponível: {error}', file=sys.stderr, flush=True)
        if self.sent_revision != self.catalog_revision:
            snapshot['items'] = [{k:v for k,v in item.items() if k != 'metadata'} for item in self.items]
            self.sent_revision = self.catalog_revision
        print(json.dumps(snapshot, ensure_ascii=False), flush=True)

    def persist(self):
        if self.state_error:
            raise RuntimeError(self.state_error)
        write(STATE / 'state.json', self.state)

    def commit_state(self, candidate):
        previous = self.state
        self.state = candidate
        try:
            self.persist()
        except Exception:
            self.state = previous
            raise

    def flush_applied(self):
        encoded = json.dumps(self.applied, sort_keys=True)
        if encoded != self.last_applied:
            write(STATE / 'applied.json', self.applied, durable=False)
            self.last_applied = encoded

    def expected(self, monitor):
        return expected(self.state, monitor, self.config)

    def close_outside(self):
        try:
            self.outside.close()
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
            self.outside.error = str(error)

    def apply(self, path, output, workspace=None, preview_revision=None):
        def validate_target():
            if preview_revision is not None and not self.live.inbox.current(preview_revision):
                raise hypr.StaleTarget('Prévia obsoleta; usando a seleção mais recente.')
            if self.stop.is_set() and not self.restoring_on_shutdown:
                raise hypr.StaleTarget('Serviço encerrado; aplicação cancelada.')
            monitor = next((m for m in hypr.monitors() if m['name'] == output), None)
            if not monitor:
                raise hypr.StaleTarget('Monitor desconectado durante a preparação.')
            if workspace is not None and monitor['activeWorkspace']['id'] != workspace:
                raise hypr.StaleTarget('Workspace mudou durante a preparação.')
        self.backend.validate = validate_target
        self.busy = True
        self.emit()
        try:
            value = self.backend.apply(path, output, self.config)
            self.applied[output] = value
            self.flush_applied()
            self.failures.pop(output, None)
            self.error = '; '.join(f'{name}: {error}' for name, error in self.failures.items())
        except hypr.StaleTarget as error:
            if getattr(error, 'changed', False) or getattr(self.backend, 'touched', False):
                self.applied.pop(output, None)
            raise
        except Exception:
            if getattr(self.backend, 'touched', False):
                self.applied.pop(output, None)
            raise
        finally:
            self.busy = False
            self.backend.validate = None

    def config_workspace(self, monitor):
        return monitor['activeWorkspace']['id'] if self.state['mode'] == 'workspace' else None

    def update_topology(self):
        self.monitors = hypr.monitors()
        if not self.state_error:
            candidate = copy.deepcopy(self.state)
            if reconcile_monitors(candidate, self.monitors):
                self.commit_state(candidate)
        self.workspaces = []
        for workspace in hypr.workspaces():
            try:
                self.workspaces.append({**workspace, 'key': workspace_key(workspace)})
            except ValueError:
                continue
        # Visible workspaces remain selectable even during a transient IPC mismatch.
        known = {w['id'] for w in self.workspaces}
        for monitor in self.monitors:
            workspace = monitor['activeWorkspace']
            if workspace['id'] not in known:
                self.workspaces.append({**workspace, 'monitor': monitor['name'], 'key': workspace_key(workspace)})
        # Keep all ten desktop slots configurable before Hyprland creates them.
        known = {w['id'] for w in self.workspaces}
        for number in range(1, 11):
            if number not in known:
                self.workspaces.append({'id': number, 'name': str(number),
                                        'monitor': '', 'key': str(number)})
        self.workspaces.sort(key=lambda w: (w['id'], w.get('name', '')))

    def refresh(self, force=False):
        self.update_topology()
        self.live.expire()
        self.last_refresh = time.monotonic()
        daemon_failed = False
        if self.applied and self.last_refresh - self.last_healthcheck >= 8:
            self.last_healthcheck = self.last_refresh
            daemon_failed = not self.backend.healthy()
        names = {m['name'] for m in self.monitors}
        for name in (set(self.applied) | set(self.backend.players)) - names:
            self.backend.stop_output(name)
            self.applied.pop(name, None)
            self.last_try.pop(name, None)
            self.failures.pop(name, None)
        for monitor in self.monitors:
            output = monitor['name']
            confirmed = self.expected(monitor)
            requested = self.live.path_for(monitor, confirmed)
            previewing = bool(self.live.session and self.live.visible(monitor) and self.live.desired)
            if previewing and not self.live.inbox.current(self.live.revision):
                # Input has already superseded this transaction. Its queued command
                # will render or restore; do not retry an invalidated generation.
                continue
            if previewing and not Path(requested).is_file():
                self.live.desired = ''
                self.live.displayed = ''
                self.live.error = 'Arquivo da prévia removido; restaurando wallpaper confirmado.'
                requested = confirmed
                previewing = False
            missing = bool(requested) and not Path(requested).is_file()
            path = self.config.get('fallback_wallpaper', str(Path.home() / '.config/quickshell/ii/assets/images/default_wallpaper.png')) if missing else requested
            previous = self.applied.get(output, {})
            now = time.monotonic()
            failed_path, failed_at = self.last_try.get(output, (None, -60))
            needs_apply = (force or path != previous.get('path') or not self.backend.output_healthy(output)
                           or daemon_failed and previous.get('engine') != 'linux-wallpaperengine')
            if path and needs_apply and (force or failed_path != requested or now - failed_at > 10):
                try:
                    if previewing:
                        self.apply(path, output, self.live.preview_workspace(), preview_revision=self.live.revision)
                        self.live.displayed = path
                    else:
                        self.apply(path, output, self.config_workspace(monitor))
                    self.last_try.pop(output, None)
                except hypr.StaleTarget:
                    # Skip obsolete work without fallback or failure cooldown. The latest
                    # compositor state is read again, rather than replaying old events.
                    self.queue.put({'action': 'refresh'})
                    continue
                except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
                    if previewing:
                        self.live.desired = ''
                        self.live.displayed = ''
                        self.live.error = str(error)
                        self.queue.put({'action': 'refresh'})
                        continue
                    message = str(error)
                    self.last_try[output] = (requested, now)
                    fallback = self.config.get('fallback_wallpaper', '')
                    if fallback and path != fallback:
                        try:
                            self.apply(fallback, output, self.config_workspace(monitor))
                        except hypr.StaleTarget:
                            self.queue.put({'action': 'refresh'})
                            continue
                        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
                            pass
                    self.failures[output] = message
            if missing:
                self.failures[output] = f'Origem indisponível; fallback ativo: {requested}'
        self.error = '; '.join(f'{name}: {error}' for name, error in self.failures.items())
        self.flush_applied()

    def assign(self, cmd):
        self.update_topology()
        path, output = cmd.get('path'), cmd.get('output')
        item = next((i for i in self.items if i['path'] == path), None)
        if item is None:
            raise RuntimeError('Wallpaper não está mais no catálogo.')
        if item.get('supported') is False:
            raise RuntimeError(item.get('limitation') or 'Wallpaper não suportado.')
        scope = cmd.get('scope', self.state['mode'])
        if scope not in MODES:
            raise ValueError('Escopo inválido')
        monitor = next((m for m in self.monitors if m['name'] == output), None)
        if not monitor:
            raise RuntimeError('Monitor desconectado; escolha outro monitor.')
        candidate = copy.deepcopy(self.state)
        if scope == 'workspace':
            number = cmd.get('workspace', monitor['activeWorkspace']['id'])
            if type(number) is not int:
                raise ValueError('ID de workspace inválido')
            workspace = next((w for w in self.workspaces if w['id'] == number), None)
            if workspace is None:
                raise RuntimeError('Workspace não está mais disponível; selecione novamente.')
            # If the UI captured an ID before a topology change, do not assign a
            # different named workspace that reused it.
            if cmd.get('workspaceKey') and cmd['workspaceKey'] != workspace['key']:
                raise RuntimeError('Workspace mudou; selecione novamente.')
            specific = cmd.get('monitorSpecific', False)
            if type(specific) is not bool:
                raise ValueError('Preferência de monitor inválida')
            assign_workspace(candidate, workspace, output, path, specific)
        elif scope == 'monitor':
            candidate['monitors'][output] = path
        else:
            candidate['global'] = path
        # Save intent before playback: errors and unmounts never erase associations.
        # Setting a monitor fallback must not disable workspace routing.
        if scope != 'monitor' or candidate['mode'] != 'workspace':
            candidate['mode'] = scope
        revision = getattr(self.live, 'confirming_revision', None)
        if revision is not None and not self.live.inbox.current(revision):
            raise hypr.StaleTarget('Confirmação cancelada antes de persistir.')
        self.commit_state(candidate)
        self.live.end()
        self.last_try.clear()
        try:
            self.refresh()
        except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
            if revision is None:
                raise
            # Persistence already committed. A topology failure after that point
            # must not falsely report an unconfirmed transaction to the UI.
            self.error = 'Escolha salva; atualização do desktop pendente: ' + str(error)
            self.queue.put({'action': 'refresh'})

    def command(self, cmd):
        action = cmd.get('action')
        if self.state_error and action in ('apply', 'assign', 'favorite', 'mode', 'external'):
            raise RuntimeError(self.state_error)
        if action == 'live_begin':
            try:
                self.live.begin(cmd)
            except Exception as error:
                self.live.error = str(error)
                self.live.result = {'session': cmd.get('session'), 'status': 'error'}
                raise
        elif action == 'live_selection':
            latest = self.live.inbox.take(cmd.get('session'))
            if latest:
                self.live.select(latest)
        elif action == 'live_select':
            self.live.select(cmd)
        elif action == 'live_cancel':
            if self.live.matches(cmd):
                self.live.end('cancelled')
                self.refresh()
        elif action == 'live_confirm':
            try:
                self.live.confirm(cmd)
            except Exception as error:
                self.live.error = str(error)
                self.live.result = {'session': cmd.get('session'), 'status': 'error'}
                raise
        elif action == 'live_heartbeat':
            self.live.renew(cmd)
        elif action == 'live_geometry':
            if self.live.matches(cmd):
                try:
                    self.outside.update(cmd)
                except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as error:
                    self.outside.error = str(error)
        elif action == 'external':
            from catalog import IMAGES, VIDEOS, thumbnail
            path = Path(cmd.get('path', '')).expanduser().absolute()
            if not path.is_file() or (path.suffix.lower() not in IMAGES | VIDEOS and path.name != 'project.json'):
                raise RuntimeError('Formato de wallpaper externo inválido ou arquivo indisponível.')
            if path.name == 'project.json':
                # Workshop projects must be indexed first so type/limitations are checked.
                if str(path) not in {i['path'] for i in self.items}:
                    raise RuntimeError('Projeto não está no catálogo; abra o seletor e aguarde a indexação.')
            elif str(path) not in {i['path'] for i in self.items}:
                thumb = thumbnail(path)
                self.items.append({'path': str(path), 'name': path.stem, 'type': 'video' if path.suffix.lower() in VIDEOS else 'image',
                                   'source': 'local', 'thumbnail': thumb.as_uri(), 'animated': path.suffix.lower() in VIDEOS})
                self.catalog_revision += 1
            if not cmd.get('output'):
                self.update_topology()
                focused = next((m for m in self.monitors if m.get('focused')), self.monitors[0] if self.monitors else None)
                cmd = {**cmd, 'output': focused['name'] if focused else ''}
            self.assign({**cmd, 'path': str(path)})
        elif action in ('apply', 'assign'):
            self.assign(cmd)
        elif action == 'favorite':
            path = cmd.get('path')
            candidate = copy.deepcopy(self.state)
            favorites = candidate['favorites']
            if path in favorites:
                favorites.remove(path)
            elif path in {item['path'] for item in self.items}:
                favorites.append(path)
            self.commit_state(candidate)
        elif action == 'mode':
            if cmd.get('mode') not in MODES:
                raise ValueError('Modo inválido')
            candidate = copy.deepcopy(self.state)
            self.live.end()
            candidate['mode'] = cmd['mode']
            self.commit_state(candidate)
            self.last_try.clear()
            self.refresh()
        elif action == 'refresh' or cmd.get('event'):
            self.refresh()
        elif action == 'rescan':
            self.catalog_wakeup.set()
        elif action == 'catalog':
            self.config = cmd.get('config', self.config)
            self.items, self.errors = list(cmd['items']), cmd['errors']
            self.catalog_revision += 1
            self.config_error = cmd.get('configError', '')
            write(CACHE / 'catalog.json', {'items': [{k:v for k,v in i.items() if k != 'metadata'} for i in self.items], 'errors': self.errors}, durable=False)

    def index(self):
        previous = None
        project_index = {}
        config = dict(self.config)
        while not self.stop.is_set():
            self.catalog_wakeup.clear()
            config_error = ''
            try:
                try:
                    config = settings(strict=True)
                except RuntimeError as error:
                    config_error = str(error)
                items, errors = scan(config, project_index)
                result = (items, errors, config, config_error)
                if previous != result:
                    self.queue.put({'action': 'catalog', 'items': items, 'errors': errors,
                                    'config': config, 'configError': config_error})
                    previous = result
            except Exception as error:
                self.queue.put({'action': 'catalog', 'items': self.items, 'errors': [f'Indexação: {error}'],
                                'config': config, 'configError': config_error})
            self.catalog_wakeup.wait(config.get('catalog_interval', 15))

    def input(self):
        for line in sys.stdin:
            try:
                command = json.loads(line)
                if isinstance(command, dict):
                    self.live.inbox.receive(command, self.queue)
            except ValueError:
                print('Invalid JSON command', file=sys.stderr)
        self.stop.set()
        self.catalog_wakeup.set()
        self.queue.put({'action': 'stop'})

    def run(self):
        STATE.mkdir(parents=True, exist_ok=True)
        lock = (STATE / 'service.lock').open('w')
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('wallpaper-picker já está em execução')
        self.backend.recover()
        if not self.state_error:
            self.state = load_state()
            self.persist()
        for target in (self.input, self.index, lambda: hypr.events(self.queue, self.stop, self.event_pending)):
            threading.Thread(target=target, daemon=True).start()
        self.emit()
        while not self.stop.is_set():
            try:
                try:
                    cmd = self.queue.get(timeout=.03 if self.live.pending else 2)
                except queue.Empty:
                    cmd = {'action': 'live_tick' if self.live.pending else 'refresh'}
                if self.stop.is_set():
                    break
                if cmd.get('event'):
                    self.event_pending.clear()
                self.command(cmd)
                self.live.tick()
                # A busy catalog/event queue must not starve monitor reconciliation.
                if time.monotonic() - self.last_refresh >= 2:
                    self.refresh()
            except Exception as error:
                self.error = str(error)
                print(self.error, file=sys.stderr, flush=True)
            self.emit()

if __name__ == '__main__':
    service = Service()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: (service.stop.set(), service.queue.put({'action': 'stop'})))
    try:
        service.run()
    finally:
        try:
            service.close_outside()
            if service.live.session:
                service.live.end()
                service.restoring_on_shutdown = True
                service.refresh()
        finally:
            service.backend.close()
