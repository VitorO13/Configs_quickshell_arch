"""Workspace routing and lifecycle tests using simulated Hyprland topology."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import _paths  # Make the local backend importable for discovery and direct runs.
import assignments
import hypr
import storage
from service import Service


class FakeBackend:
    def __init__(self):
        self.players = {}
        self.calls = []
        self.stopped = []
        self.validate = None
        self.before_apply = None

    def apply(self, path, output, config):
        if self.before_apply:
            self.before_apply(path, output)
        if self.validate:
            self.validate()
        self.calls.append((output, path))
        self.stop_output(output)
        if path.endswith('project.json'):
            self.players[output] = path
        return {'path': path, 'engine': 'linux-wallpaperengine' if output in self.players else 'awww'}

    def healthy(self): return True
    def output_healthy(self, output): return True
    def stop_output(self, output):
        if output in self.players:
            self.stopped.append(output)
            self.players.pop(output)


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.paths = {}
        for name in ('A.png', 'B/project.json', 'C.png', 'D/project.json', 'E.png', 'F/project.json', 'fallback.png'):
            path = self.base / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('{}')
            self.paths[name] = str(path)
        self.topology = [{'name': 'PANEL', 'focused': True, 'activeWorkspace': {'id': 1, 'name': '1'}},
                         {'name': 'EXTERNAL', 'focused': False, 'activeWorkspace': {'id': 4, 'name': '4'}}]
        self.available = [{'id': n, 'name': str(n), 'monitor': 'PANEL' if n < 4 else 'EXTERNAL'} for n in range(1, 7)]
        self.addCleanup(patch.stopall)
        patch('service.hypr.monitors', side_effect=lambda: copy.deepcopy(self.topology)).start()
        patch('service.hypr.workspaces', side_effect=lambda: copy.deepcopy(self.available)).start()
        patch('service.STATE', self.base / 'state').start()
        patch('storage.STATE', self.base / 'state').start()
        self.service = Service()
        self.service.config = {'fallback_wallpaper': self.paths['fallback.png']}
        self.service.state = assignments.normalize({'mode':'workspace','workspaces':{
            str(n): self.paths[name] for n, name in enumerate(('A.png','B/project.json','C.png','D/project.json','E.png','F/project.json'), 1)}})
        self.service.backend = FakeBackend()
        self.service.emit = Mock()
        self.service.items = [{'path': p, 'supported': True} for p in self.paths.values()]

    def switch(self, output, workspace):
        next(m for m in self.topology if m['name'] == output)['activeWorkspace'] = {'id': workspace, 'name': str(workspace)}
        self.service.command({'event': True})

    def test_1_2_3_return_does_not_touch_other_monitor(self):
        self.service.refresh()
        baseline = list(self.service.backend.calls)
        self.switch('PANEL', 2)
        self.assertEqual(set(self.service.backend.players), {'PANEL', 'EXTERNAL'})
        self.switch('PANEL', 3)
        self.assertEqual(set(self.service.backend.players), {'EXTERNAL'})
        self.switch('PANEL', 1)
        self.assertEqual(self.service.backend.calls[len(baseline):], [('PANEL', self.paths[n]) for n in ('B/project.json','C.png','A.png')])
        self.assertNotIn('EXTERNAL', self.service.backend.stopped)

    def test_workspace_changes_on_secondary_output_only(self):
        self.service.refresh(); self.service.backend.calls.clear()
        self.switch('EXTERNAL', 5); self.switch('EXTERNAL', 6); self.switch('EXTERNAL', 4)
        self.assertEqual([output for output, _ in self.service.backend.calls], ['EXTERNAL'] * 3)

    def test_no_restart_on_focus_and_duplicate_events(self):
        self.service.refresh(); self.service.backend.calls.clear()
        self.topology[0]['focused'] = False; self.topology[1]['focused'] = True
        for _ in range(3): self.service.command({'event': True})
        self.assertFalse(self.service.backend.calls)

    def test_rapid_changes_skip_superseded_workspace(self):
        self.service.refresh(); self.service.backend.calls.clear()
        def change_during_preparation(path, output):
            if path == self.paths['B/project.json']:
                self.topology[0]['activeWorkspace'] = {'id':3,'name':'3'}
        self.service.backend.before_apply = change_during_preparation
        self.switch('PANEL', 2)
        # Reconciliation is queued without fallback or cooldown for obsolete work.
        self.assertEqual(self.service.queue.get_nowait(), {'action':'refresh'})
        self.service.refresh()
        self.assertEqual(self.service.backend.calls, [('PANEL',self.paths['C.png'])])
        self.assertFalse(self.service.last_try)

    def test_rapid_return_before_rendering_does_not_restart_active_wallpaper(self):
        self.service.refresh(); self.service.backend.calls.clear()
        def return_to_previous(path, output):
            if path == self.paths['B/project.json']:
                self.topology[0]['activeWorkspace']={'id':1,'name':'1'}
        self.service.backend.before_apply=return_to_previous
        self.switch('PANEL',2)
        self.service.refresh()
        self.assertFalse(self.service.backend.calls)
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['A.png'])

    def test_workspace_moves_between_monitors_and_preferences(self):
        assignments.assign_workspace(self.service.state, {'id':2}, 'PANEL', self.paths['E.png'], specific=True)
        self.service.refresh()
        self.switch('PANEL',2)
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['E.png'])
        self.topology[0]['activeWorkspace']={'id':1,'name':'1'}
        self.topology[1]['activeWorkspace']={'id':2,'name':'2'}
        self.available[1]['monitor']='EXTERNAL'
        self.service.refresh()
        self.assertEqual(self.service.applied['EXTERNAL']['path'],self.paths['B/project.json'])
        self.assertEqual(self.service.state['workspace_monitors']['PANEL']['2'],self.paths['E.png'])
        self.assertEqual(self.service.state['workspaces']['2'],self.paths['B/project.json'])

    def test_destination_monitor_preference_takes_priority_after_move(self):
        assignments.assign_workspace(self.service.state,{'id':2},'EXTERNAL',self.paths['F/project.json'],specific=True)
        self.service.refresh()
        self.topology[1]['activeWorkspace']={'id':2,'name':'2'}
        self.available[1]['monitor']='EXTERNAL'
        self.service.refresh()
        self.assertEqual(self.service.applied['EXTERNAL']['path'],self.paths['F/project.json'])
        self.assertEqual(self.service.state['workspaces']['2'],self.paths['B/project.json'])

    def test_rapid_return_after_surface_changed_restores_previous_wallpaper(self):
        self.service.refresh(); self.service.backend.calls.clear()
        def supersede_after_change(path,output):
            if path == self.paths['B/project.json']:
                self.topology[0]['activeWorkspace']={'id':1,'name':'1'}
                error=hypr.StaleTarget('surface already changed'); error.changed=True
                raise error
        self.service.backend.before_apply=supersede_after_change
        self.switch('PANEL',2)
        self.assertNotIn('PANEL',self.service.applied)
        self.service.refresh()
        self.assertEqual(self.service.backend.calls,[('PANEL',self.paths['A.png'])])

    def test_unmount_and_remount_preserve_assignments(self):
        self.service.refresh(); self.switch('PANEL',2)
        before=copy.deepcopy(self.service.state)
        Path(self.paths['B/project.json']).unlink()
        self.service.refresh()
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['fallback.png'])
        self.assertEqual(self.service.state,before)
        self.assertIn('indisponível',self.service.error)
        Path(self.paths['B/project.json']).write_text('{}')
        self.service.refresh()
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['B/project.json'])
        self.assertFalse(self.service.error)

    def test_assignment_inactive_workspace_and_restart_persistence(self):
        self.service.refresh(); self.service.backend.calls.clear()
        self.service.command({'action':'assign','scope':'workspace','output':'PANEL','workspace':3,'path':self.paths['E.png']})
        self.assertFalse(self.service.backend.calls)
        saved=storage.load_state()
        self.assertEqual(saved,self.service.state)
        restarted=Service(); restarted.emit=Mock(); restarted.backend=FakeBackend(); restarted.config=self.service.config
        restarted.refresh()
        self.assertEqual(restarted.applied['PANEL']['path'],self.paths['A.png'])
        self.switch('PANEL',3)
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['E.png'])

    def test_ten_workspace_slots_can_be_assigned_before_creation(self):
        self.available = self.available[:1]
        self.service.refresh()
        self.assertTrue(set(range(1, 11)).issubset({w['id'] for w in self.service.workspaces}))
        self.service.backend.calls.clear()
        for number in range(1, 11):
            self.service.command({'action': 'assign', 'scope': 'workspace', 'output': 'PANEL',
                                  'workspace': number, 'workspaceKey': str(number),
                                  'path': self.paths['E.png']})
        self.assertEqual(len(storage.load_state()['workspaces']), 10)
        self.assertEqual(self.service.state['mode'], 'workspace')
        self.service.backend.calls.clear()
        self.switch('PANEL', 10)
        self.assertEqual(self.service.applied['PANEL']['path'], self.paths['E.png'])
        restarted = Service()
        self.assertEqual(restarted.state['workspaces']['10'], self.paths['E.png'])

    def test_monitor_default_and_global_mode(self):
        self.service.state['workspaces'].pop('1')
        self.service.state['monitors']['PANEL']=self.paths['C.png']
        self.service.state['global']=self.paths['E.png']
        self.service.refresh()
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['C.png'])
        self.service.command({'action':'mode','mode':'global'})
        self.assertTrue(all(v['path']==self.paths['E.png'] for v in self.service.applied.values()))
        self.service.backend.calls.clear()
        self.switch('PANEL',2)
        self.assertFalse(self.service.backend.calls)

    def test_disconnect_and_reconnect_stops_only_disconnected_player(self):
        self.service.refresh()
        secondary=self.topology.pop()
        self.service.refresh()
        self.assertNotIn('EXTERNAL',self.service.backend.players)
        self.assertEqual(self.service.backend.stopped,['EXTERNAL'])
        self.topology.append(secondary)
        self.service.refresh()
        self.assertIn('EXTERNAL',self.service.backend.players)

    def test_assignment_validates_stale_workspace_and_invalid_data(self):
        before=copy.deepcopy(self.service.state)
        for invalid in ({'workspace':999}, {'workspace':True}, {'workspace':1,'workspaceKey':'name:other'}, {'workspace':1,'monitorSpecific':'yes'}):
            with self.assertRaises((ValueError,RuntimeError)):
                self.service.command({'action':'assign','scope':'workspace','output':'PANEL','path':self.paths['A.png'], **invalid})
        self.assertEqual(before,self.service.state)

    def test_monitor_assignment_sets_default_without_disabling_workspaces(self):
        self.service.refresh(); self.service.backend.calls.clear()
        self.service.command({'action':'assign','scope':'monitor','output':'PANEL','path':self.paths['E.png']})
        self.assertEqual(self.service.state['mode'],'workspace')
        self.assertEqual(self.service.state['monitors']['PANEL'],self.paths['E.png'])
        self.assertFalse(self.service.backend.calls)

    def test_failed_playback_preserves_new_assignment_and_uses_fallback(self):
        self.service.refresh()
        def fail(path, output):
            if path == self.paths['F/project.json']:
                raise RuntimeError('simulated renderer failure')
        self.service.backend.before_apply=fail
        self.service.command({'action':'assign','scope':'workspace','output':'PANEL','workspace':1,'path':self.paths['F/project.json']})
        self.assertEqual(storage.load_state()['workspaces']['1'],self.paths['F/project.json'])
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['fallback.png'])
        self.assertIn('simulated renderer failure',self.service.error)

    def test_unexpected_engine_exit_restarts_only_its_output(self):
        self.service.refresh(); self.switch('PANEL',2); self.service.backend.calls.clear()
        self.service.backend.output_healthy=lambda output: output != 'PANEL'
        self.service.refresh()
        self.assertEqual(self.service.backend.calls,[('PANEL',self.paths['B/project.json'])])
        self.assertIn('EXTERNAL',self.service.backend.players)

    def test_named_workspace_stable_name_with_real_id(self):
        workspace={'id':-1337,'name':'code'}
        assignments.assign_workspace(self.service.state,workspace,'PANEL',self.paths['C.png'])
        self.assertEqual(assignments.workspace_path(self.service.state,{'id':-1338,'name':'code'},'EXTERNAL'),self.paths['C.png'])


class EventTests(unittest.TestCase):
    def test_socket2_fragments_unknown_events_and_coalescing(self):
        import queue
        import threading
        messages=queue.Queue(); stop=threading.Event(); pending=threading.Event()
        class Socket:
            def __init__(self): self.frame=0
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def settimeout(self,value):pass
            def connect(self,path):self.path=path
            def recv(self,size):
                self.frame+=1
                if self.frame==1:
                    messages.get_nowait(); pending.clear()
                    return b'activewindow>>ignored\nworkspacev'
                stop.set()
                return b'2>>2,2\nmoveworkspacev2>>2,2,EXTERNAL\nmonitorremoved>>PANEL\n'
        with patch('hypr.socket.socket',return_value=Socket()), patch.dict('os.environ',{'XDG_RUNTIME_DIR':'/tmp','HYPRLAND_INSTANCE_SIGNATURE':'test'}):
            hypr.events(messages,stop,pending)
        self.assertEqual(messages.qsize(),1)
        self.assertTrue(pending.is_set())
        self.assertEqual(messages.get_nowait(),{'event':True})


class StorageTests(unittest.TestCase):
    def test_validation_and_version_one_migration(self):
        normalized=assignments.normalize({'version':1,'mode':'workspace','favorites':None,'workspaces':{'1':'/a','0':'/bad','bad':'/bad','2':42},'monitors':{'PANEL':'/b'},'workspace_monitors':None})
        self.assertEqual(normalized['version'],2)
        self.assertEqual(normalized['workspaces'],{'1':'/a'})
        self.assertEqual(normalized['monitors'],{'PANEL':'/b'})
        self.assertEqual(normalized['favorites'],[])

    def test_atomic_replace_failure_preserves_previous_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'state.json'; storage.write(path,{'old':1})
            with patch('storage.os.replace',side_effect=OSError('simulated')):
                with self.assertRaises(OSError):storage.write(path,{'new':2})
            self.assertEqual(json.loads(path.read_text()),{'old':1})
            self.assertEqual(list(Path(directory).glob('*.tmp')),[])


if __name__=='__main__':unittest.main()
