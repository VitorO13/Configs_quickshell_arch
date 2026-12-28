"""Ephemeral selection transactions; all rendering stays on the existing controller."""
import threading
import time
import hypr
from assignments import workspace_key


class LatestInput:
    """Input-thread invalidation also works while the renderer is preparing media."""
    def __init__(self):
        self.lock = threading.Lock()
        self.revision = 0
        self.latest = None
        self.queued = False

    def receive(self, command, queue):
        action = command.get('action')
        if action in ('live_begin', 'live_select', 'live_cancel', 'live_confirm', 'assign', 'apply', 'external', 'mode'):
            with self.lock:
                self.revision += 1
                command = {**command, '_revision': self.revision}
                if action == 'live_begin':
                    self.latest = None
                    self.queued = False
                if action == 'live_select':
                    self.latest = command
                    if not self.queued:
                        self.queued = True
                        queue.put({'action': 'live_selection', 'session': command.get('session')})
                    return
        queue.put(command)

    def take(self, session):
        with self.lock:
            if not self.latest or self.latest.get('session') != session:
                return None
            command = self.latest
            self.latest = None
            self.queued = False
            return command

    def current(self, revision):
        with self.lock:
            return revision == self.revision


class LivePreview:
    def __init__(self, service):
        self.service = service
        self.inbox = LatestInput()
        self.session = None
        self.pending = None
        self.due = 0
        self.desired = ''
        self.selected = ''
        self.displayed = ''
        self.revision = None
        self.result = None
        self.error = ''

    def status(self):
        if not self.session:
            return None
        return {**{key: self.session[key] for key in ('session', 'output', 'scope', 'workspace', 'workspaceKey', 'confirmedWallpaper')},
                'selectedWallpaper': self.selected, 'previewWallpaper': self.displayed,
                'waitingForWorkspace': not self.visible()}

    def matches(self, command):
        return bool(self.session and command.get('session') == self.session['session'])

    def visible(self, monitor=None):
        if not self.session:
            return False
        monitor = monitor or next((m for m in self.service.monitors if m['name'] == self.session['output']), None)
        if self.session['scope'] == 'global':
            return monitor is not None
        return bool(monitor and monitor['name'] == self.session['output']
                    and workspace_key(monitor['activeWorkspace']) == self.session['workspaceKey'])

    def item(self, path):
        item = next((i for i in self.service.items if i['path'] == path), None)
        if item is None:
            raise RuntimeError('Wallpaper não está mais no catálogo.')
        if item.get('supported') is False:
            raise RuntimeError(item.get('limitation') or 'Tipo não suportado pelo reprodutor existente.')
        return item

    def begin(self, command):
        if self.service.state_error:
            raise RuntimeError(self.service.state_error)
        self.end()
        self.service.refresh()
        output = command.get('output')
        monitor = next((m for m in self.service.monitors if m['name'] == output), None)
        if not monitor:
            raise RuntimeError('Monitor desconectado.')
        scope = command.get('scope', self.service.state['mode'])
        if scope not in ('monitor', 'workspace', 'global'):
            raise ValueError('Escopo inválido.')
        target = monitor['activeWorkspace']
        if scope == 'workspace':
            target = next((w for w in self.service.workspaces if w['id'] == command.get('workspace')
                           and workspace_key(w) == command.get('workspaceKey')), None)
            if target is None:
                raise RuntimeError('Workspace mudou; selecione novamente.')
        self.session = dict(session=command['session'], output=output, scope=scope,
                            workspace=target['id'], workspaceKey=workspace_key(target),
                            confirmedWallpaper=self.service.expected({**monitor, 'activeWorkspace': target}),
                            until=time.monotonic() + 15)
        self.displayed = self.service.applied.get(output, {}).get('path', '') if self.visible(monitor) else ''
        self.result = None
        self.error = ''

    def end(self, status=None):
        if self.session and status:
            self.result = {'session': self.session['session'], 'status': status}
        self.service.close_outside()
        self.session = None
        self.pending = None
        self.desired = ''
        self.selected = ''
        self.displayed = ''
        self.revision = None

    def renew(self, command):
        if self.matches(command):
            self.session['until'] = time.monotonic() + 15

    def expire(self):
        if not self.session:
            return
        if not any(m['name'] == self.session['output'] for m in self.service.monitors):
            self.end('cancelled')
        elif time.monotonic() >= self.session['until']:
            self.end('expired')
        elif self.session['scope'] == 'workspace' and not any(
                workspace_key(w) == self.session['workspaceKey'] for w in self.service.workspaces):
            self.end('cancelled')

    def preview_workspace(self):
        return None if self.session['scope'] == 'global' else self.session['workspace']

    def path_for(self, monitor, confirmed):
        if self.visible(monitor) and self.desired:
            return self.desired
        return confirmed

    def select(self, command):
        if self.matches(command) and self.inbox.current(command['_revision']):
            self.selected = command.get('path', '')
            self.pending = command
            self.due = time.monotonic() + .09

    def render(self, command):
        if not self.matches(command) or not self.inbox.current(command['_revision']):
            raise hypr.StaleTarget('Prévia substituída por uma seleção mais recente.')
        path = command.get('path')
        self.selected = path
        self.item(path)
        self.error = ''
        self.desired = path
        self.revision = command['_revision']
        self.service.update_topology()
        self.expire()
        if not self.session:
            raise hypr.StaleTarget('Destino da prévia indisponível.')
        if not self.visible():
            self.displayed = ''
            self.service.refresh()
            return
        for monitor in self.service.monitors:
            if not self.visible(monitor):
                continue
            output = monitor['name']
            if (self.service.applied.get(output, {}).get('path') != path
                    or not self.service.backend.output_healthy(output)):
                self.service.apply(path, output, self.preview_workspace(), preview_revision=self.revision)
        self.displayed = path

    def tick(self):
        if not self.pending or time.monotonic() < self.due:
            return
        command, self.pending = self.pending, None
        try:
            self.render(command)
        except hypr.StaleTarget:
            # A newer request already invalidated this renderer through validate_target.
            pass
        except Exception as error:
            self.fail(error)

    def fail(self, error):
        self.desired = ''
        self.displayed = ''
        self.error = str(error)
        self.service.refresh()
        if self.session and self.visible():
            self.displayed = self.service.applied.get(self.session['output'], {}).get('path', '')

    def confirm(self, command):
        if not self.matches(command):
            raise RuntimeError('Sessão de prévia encerrada; abra o seletor novamente.')
        if not self.inbox.current(command['_revision']):
            return
        self.result = None
        session = dict(self.session)
        if command.get('reason') == 'outside':
            # Confirm only the preview actually reported to the UI, never queued input.
            path = command.get('path')
            if not path or path != self.displayed or not self.visible():
                raise RuntimeError('A prévia mudou durante o clique; confirme novamente.')
        else:
            path = command.get('path')
        self.pending = None
        current = self.service.applied.get(session['output'], {})
        if current.get('engine') != 'linux-wallpaperengine' and not self.service.backend.healthy():
            # The cached path alone must not authorize a commit after awww died.
            self.service.applied.pop(session['output'], None)
        try:
            self.render({**command, 'path': path})
        except hypr.StaleTarget:
            raise
        except Exception as error:
            self.fail(error)
            raise
        self.confirming_revision = command['_revision']
        try:
            assignment = command.get('assignment') or {
                'path': path, 'output': session['output'], 'scope': session['scope'],
                'workspace': session['workspace'], 'workspaceKey': session['workspaceKey'],
                'monitorSpecific': bool(command.get('monitorSpecific', False))}
            self.service.assign({**assignment, 'path': path, 'output': session['output']})
        finally:
            self.confirming_revision = None
        self.result = {'session': session['session'], 'status': 'confirmed', 'path': path}
