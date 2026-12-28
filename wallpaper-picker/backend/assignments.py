"""Validated routing policy, independent of rendering and the compositor socket."""
MODES = ('global', 'monitor', 'workspace')


def path_value(value):
    return isinstance(value, str) and value.startswith('/') and '\x00' not in value


def valid_key(key):
    if not isinstance(key, str):
        return False
    if key.startswith('name:'):
        return len(key) > 5
    try:
        return int(key) != 0 and str(int(key)) == key
    except ValueError:
        return False


def paths(value, workspace=False):
    if not isinstance(value, dict):
        return {}
    return {k: v for k, v in value.items() if isinstance(k, str) and k and path_value(v)
            and (not workspace or valid_key(k))}


def normalize(saved):
    saved = saved if isinstance(saved, dict) else {}
    favorites = saved.get('favorites', [])
    overrides = saved.get('workspace_monitors', {})
    return {'version': 2,
            'mode': saved.get('mode') if saved.get('mode') in MODES else 'monitor',
            'global': saved.get('global') if path_value(saved.get('global')) else '',
            'monitors': paths(saved.get('monitors')),
            'monitor_ids': {k:v for k,v in saved.get('monitor_ids', {}).items() if isinstance(k,str) and isinstance(v,str)} if isinstance(saved.get('monitor_ids'),dict) else {},
            'workspaces': paths(saved.get('workspaces'), workspace=True),
            'workspace_monitors': {k: paths(v, workspace=True) for k, v in overrides.items()
                                   if isinstance(k, str) and k and isinstance(v, dict)} if isinstance(overrides, dict) else {},
            'favorites': list(dict.fromkeys(v for v in favorites if path_value(v))) if isinstance(favorites, list) else []}


def workspace_key(workspace):
    number = workspace.get('id')
    if type(number) is not int or number == 0 or str(workspace.get('name', '')).startswith('special:'):
        raise ValueError('Workspace normal inválido')
    # Numeric IDs are global to Hyprland. Named IDs are session-dependent.
    if number < 0 and workspace.get('name'):
        return 'name:' + workspace['name']
    return str(number)


def workspace_path(state, workspace, output):
    key = workspace_key(workspace)
    return (state.get('workspace_monitors', {}).get(output, {}).get(key)
            or state.get('workspaces', {}).get(key)
            or state.get('workspaces', {}).get(str(workspace['id']), ''))


def expected(state, monitor, config):
    default = state.get('global') or config.get('initial_wallpaper') or config.get('fallback_wallpaper', '')
    if state['mode'] == 'global':
        return default
    if state['mode'] == 'workspace':
        assigned = workspace_path(state, monitor['activeWorkspace'], monitor['name'])
        if assigned:
            return assigned
    return state['monitors'].get(monitor['name']) or default


def assign_workspace(state, workspace, output, path, specific=False):
    key = workspace_key(workspace)
    if specific:
        # Portable default follows the workspace when no destination override exists.
        state['workspaces'].setdefault(key, path)
        state['workspace_monitors'].setdefault(output, {})[key] = path
    else:
        state['workspaces'][key] = path
        state['workspace_monitors'].get(output, {}).pop(key, None)


def reconcile_monitors(state, monitors):
    """Copy preferences on connector rename only with an unambiguous hardware serial."""
    identities = state.setdefault('monitor_ids', {})
    changed = False
    names = {m['name'] for m in monitors}
    serials = [str(m.get('serial', '')).strip() for m in monitors]
    for monitor in monitors:
        serial = str(monitor.get('serial', '')).strip()
        if not serial or serial.lower() in ('0', 'unknown', 'none') or serials.count(serial) != 1:
            continue
        identity = '|'.join(str(monitor.get(k, '')) for k in ('make', 'model', 'serial'))
        name = monitor['name']
        old = [n for n, ident in identities.items() if ident == identity and n != name and n not in names]
        if len(old) == 1:
            previous = old[0]
            if name not in state['monitors'] and previous in state['monitors']:
                state['monitors'][name] = state['monitors'][previous]
                changed = True
            if name not in state['workspace_monitors'] and previous in state['workspace_monitors']:
                state['workspace_monitors'][name] = dict(state['workspace_monitors'][previous])
                changed = True
            identities.pop(previous, None)
            changed = True
        if identities.get(name) != identity:
            identities[name] = identity
            changed = True
    return changed
