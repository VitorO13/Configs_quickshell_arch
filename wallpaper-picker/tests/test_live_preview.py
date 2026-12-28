"""Transaction, persistence and race regressions using the real service policy."""
import copy
import json
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import _paths  # Make the local backend importable for discovery and direct runs.
import hypr
import test_workspaces
from service import Service


class LiveTests(unittest.TestCase):
    setUp = test_workspaces.WorkspaceTests.setUp

    def send(self, **command):
        self.service.live.inbox.receive(command, self.service.queue)
        self.drain()

    def drain(self):
        while not self.service.queue.empty():
            self.service.command(self.service.queue.get_nowait())

    def begin(self, scope='workspace', workspace=1, session='test'):
        self.service.refresh()
        self.send(action='live_begin', session=session, output='PANEL', scope=scope,
                  workspace=workspace, workspaceKey=str(workspace))

    def select(self, name, render=True, session='test'):
        self.send(action='live_select', session=session, path=self.paths[name])
        if render:
            self.service.live.due = 0
            self.service.live.tick()

    def test_preview_cancel_preserves_persisted_state_and_second_monitor(self):
        self.begin()
        before = copy.deepcopy(self.service.state)
        self.service.persist = Mock()
        self.service.backend.calls.clear()
        self.select('B/project.json'); self.select('C.png')
        self.assertEqual(self.service.applied['PANEL']['path'], self.paths['C.png'])
        self.assertEqual(self.service.live.status()['confirmedWallpaper'], self.paths['A.png'])
        self.send(action='live_cancel', session='test')
        self.assertEqual(self.service.applied['PANEL']['path'], self.paths['A.png'])
        self.assertEqual(self.service.state, before)
        self.service.persist.assert_not_called()
        self.assertEqual([o for o,p in self.service.backend.calls], ['PANEL'] * 3)

    def test_enter_confirms_inflight_selection_then_persists_without_second_render(self):
        self.begin(); self.select('B/project.json', render=False)
        self.service.backend.calls.clear()
        self.send(action='live_confirm', session='test', reason='enter', path=self.paths['B/project.json'])
        self.assertEqual(self.service.backend.calls, [('PANEL', self.paths['B/project.json'])])
        self.assertEqual(self.service.state['workspaces']['1'], self.paths['B/project.json'])
        self.assertEqual(self.service.live.result['status'], 'confirmed')
        self.assertIsNone(self.service.live.session)
        saved = json.loads((self.base/'state/state.json').read_text())
        self.assertEqual(saved['workspaces']['1'], self.paths['B/project.json'])

    def test_outside_confirms_displayed_preview_instead_of_queued_selection(self):
        self.begin(); self.select('B/project.json'); self.select('C.png', render=False)
        self.service.backend.calls.clear()
        self.send(action='live_confirm', session='test', reason='outside', path=self.paths['B/project.json'])
        self.assertEqual(self.service.backend.calls, [])
        self.assertEqual(self.service.state['workspaces']['1'], self.paths['B/project.json'])
        self.service.live.tick()
        self.assertEqual(self.service.applied['PANEL']['path'], self.paths['B/project.json'])

    def test_stale_outside_snapshot_is_rejected_without_persisting(self):
        self.begin(); self.select('B/project.json')
        before = copy.deepcopy(self.service.state)
        with self.assertRaises(RuntimeError):
            self.send(action='live_confirm', session='test', reason='outside', path=self.paths['C.png'])
        self.assertEqual(self.service.state, before)
        self.assertEqual(self.service.live.result['status'], 'error')

    def test_rapid_input_is_coalesced_and_only_latest_is_rendered(self):
        self.begin(); self.service.backend.calls.clear()
        for n in range(100):
            name = 'B/project.json' if n < 99 else 'C.png'
            self.service.live.inbox.receive(dict(action='live_select', session='test', path=self.paths[name]), self.service.queue)
        self.assertEqual(self.service.queue.qsize(), 1)
        self.drain(); self.service.live.due = 0; self.service.live.tick()
        self.assertEqual(self.service.backend.calls, [('PANEL', self.paths['C.png'])])

    def test_new_selection_invalidates_preparing_renderer_before_desktop_is_touched(self):
        self.begin(); self.service.backend.calls.clear()
        def newer(path, output):
            if path == self.paths['B/project.json']:
                self.service.live.inbox.receive(dict(action='live_select', session='test', path=self.paths['C.png']), self.service.queue)
        self.service.backend.before_apply = newer
        self.select('B/project.json')
        self.assertEqual(self.service.backend.calls, [])
        self.drain(); self.service.live.due=0; self.service.live.tick()
        self.assertEqual(self.service.backend.calls, [('PANEL', self.paths['C.png'])])

    def test_escape_invalidates_preparing_renderer_and_restores_confirmed(self):
        self.begin()
        def cancel(path, output):
            if path == self.paths['B/project.json']:
                self.service.live.inbox.receive(dict(action='live_cancel',session='test'), self.service.queue)
        self.service.backend.before_apply = cancel
        self.select('B/project.json'); self.drain()
        self.assertIsNone(self.service.live.session)
        self.assertEqual(self.service.applied['PANEL']['path'], self.paths['A.png'])

    def test_removed_file_restores_confirmed_without_destroying_associations(self):
        self.begin(); self.select('B/project.json')
        Path(self.paths['B/project.json']).unlink()
        self.service.refresh()
        self.assertEqual(self.service.applied['PANEL']['path'], self.paths['A.png'])
        self.assertEqual(self.service.state['workspaces']['1'], self.paths['A.png'])
        self.assertTrue(self.service.live.error)

    def test_failed_preview_uses_original_route(self):
        self.begin()
        def fail(path,output):
            if path == self.paths['B/project.json']: raise RuntimeError('render failed')
        self.service.backend.before_apply=fail
        self.select('B/project.json')
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['A.png'])
        self.assertEqual(self.service.live.error,'render failed')

    def test_frontend_lease_expiry_restores_original(self):
        self.begin(); self.select('B/project.json')
        self.service.live.session['until']=time.monotonic()-1
        self.service.refresh()
        self.assertIsNone(self.service.live.session)
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['A.png'])
        self.assertEqual(self.service.live.result['status'],'expired')

    def test_heartbeat_renews_without_changing_selection_or_revision(self):
        self.begin(); self.select('B/project.json')
        revision=self.service.live.inbox.revision
        self.service.live.session['until']=time.monotonic()-1
        self.send(action='live_heartbeat',session='test')
        self.service.refresh()
        self.assertIsNotNone(self.service.live.session)
        self.assertEqual(self.service.live.inbox.revision,revision)

    def test_hidden_workspace_is_not_rendered_over_another_workspace(self):
        self.begin(workspace=2); self.service.backend.calls.clear()
        self.select('C.png')
        self.assertEqual(self.service.backend.calls,[])
        self.assertTrue(self.service.live.status()['waitingForWorkspace'])
        self.assertEqual(self.service.live.status()['confirmedWallpaper'],self.paths['B/project.json'])
        self.topology[0]['activeWorkspace']={'id':2,'name':'2'}
        self.service.refresh()
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['C.png'])
        self.send(action='live_cancel',session='test')
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['B/project.json'])

    def test_hidden_workspace_confirmation_keeps_visible_workspace_unchanged(self):
        self.begin(workspace=2); self.select('C.png')
        self.send(action='live_confirm',session='test',reason='enter',path=self.paths['C.png'])
        self.assertEqual(self.service.state['workspaces']['2'],self.paths['C.png'])
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['A.png'])

    def test_workspace_change_restores_route_without_confirming(self):
        self.begin(); self.select('C.png')
        before=copy.deepcopy(self.service.state)
        self.topology[0]['activeWorkspace']={'id':2,'name':'2'}
        self.service.refresh()
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['B/project.json'])
        self.assertEqual(self.service.state,before)

    def test_disconnect_cleans_only_target_and_reconnect_restores_saved_route(self):
        self.begin(); self.select('B/project.json')
        mon=self.topology.pop(0);self.service.refresh()
        self.assertIsNone(self.service.live.session)
        self.assertNotIn('PANEL',self.service.applied)
        self.topology.append(mon); self.service.refresh()
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['A.png'])

    def test_cancel_then_reopen_before_old_selection_marker_is_drained(self):
        self.begin()
        for command in [dict(action='live_select',session='test',path=self.paths['B/project.json']),
                        dict(action='live_cancel',session='test'),
                        dict(action='live_begin',session='next',output='PANEL',scope='monitor'),
                        dict(action='live_select',session='next',path=self.paths['C.png'])]:
            self.service.live.inbox.receive(command,self.service.queue)
        self.drain();self.service.live.due=0;self.service.live.tick()
        self.assertEqual(self.service.applied['PANEL']['path'],self.paths['C.png'])
        self.assertEqual(self.service.live.session['session'],'next')

    def test_failed_persistence_does_not_report_confirmed(self):
        self.begin();self.select('B/project.json')
        before=copy.deepcopy(self.service.state)
        self.service.persist=Mock(side_effect=OSError('disk full'))
        with self.assertRaises(OSError):
            self.send(action='live_confirm',session='test',reason='enter',path=self.paths['B/project.json'])
        self.assertEqual(self.service.state,before)
        self.assertEqual(self.service.live.result['status'],'error')
        self.assertIsNotNone(self.service.live.session)

    def test_cancellation_during_confirmation_prevents_commit(self):
        self.begin();self.select('B/project.json')
        before=copy.deepcopy(self.service.state)
        original=self.service.update_topology
        def cancel_during_commit():
            original()
            self.service.live.inbox.receive(dict(action='live_cancel',session='test'),self.service.queue)
        with patch.object(self.service,'update_topology',side_effect=cancel_during_commit):
            with self.assertRaises(hypr.StaleTarget):
                self.send(action='live_confirm',session='test',reason='enter',path=self.paths['B/project.json'])
        self.assertEqual(self.service.state,before)
        self.drain()

    def test_restart_uses_confirmed_state_not_transient_applied_json(self):
        self.begin()
        self.service.persist()
        self.select('B/project.json')
        restarted=Service();restarted.backend=test_workspaces.FakeBackend();restarted.emit=Mock()
        restarted.config=self.service.config
        restarted.refresh()
        self.assertEqual(restarted.applied['PANEL']['path'],self.paths['A.png'])
        self.assertIsNone(restarted.live.session)

    def test_invalidated_refresh_does_not_retry_obsolete_generation(self):
        self.begin(); self.select('B/project.json')
        self.service.backend.output_healthy=Mock(return_value=False)
        self.service.backend.calls.clear()
        self.service.live.inbox.receive(dict(action='live_select',session='test',path=self.paths['C.png']),self.service.queue)
        self.service.refresh()
        self.assertNotIn(('PANEL',self.paths['B/project.json']),self.service.backend.calls)

    def test_retry_after_persistence_error_clears_old_error_result_before_render(self):
        self.begin();self.select('B/project.json')
        original=self.service.persist
        self.service.persist=Mock(side_effect=OSError('full'))
        with self.assertRaises(OSError):
            self.send(action='live_confirm',session='test',reason='enter',path=self.paths['B/project.json'])
        self.service.persist=original
        observed=[]
        def inspect(path,output):observed.append(self.service.live.result)
        self.service.backend.before_apply=inspect
        self.send(action='live_confirm',session='test',reason='enter',path=self.paths['C.png'])
        self.assertEqual(observed,[None])
        self.assertEqual(self.service.live.result['status'],'confirmed')

    def test_global_preview_renders_both_outputs_before_confirm(self):
        self.begin(scope='global'); self.service.backend.calls.clear()
        self.select('C.png')
        self.assertEqual(self.service.backend.calls,[(output,self.paths['C.png']) for output in ('PANEL','EXTERNAL')])
        self.send(action='live_confirm',session='test',reason='enter',path=self.paths['C.png'])
        self.assertEqual(self.service.state['global'],self.paths['C.png'])
        self.assertEqual(self.service.applied['EXTERNAL']['path'],self.paths['C.png'])


    def test_global_preview_cancel_restores_each_output_without_persisting(self):
        self.begin(scope='global')
        before = copy.deepcopy(self.service.state)
        self.service.persist = Mock()
        self.select('C.png')
        self.topology[1]['activeWorkspace'] = {'id': 5, 'name': '5'}
        self.service.refresh()
        self.assertEqual(self.service.applied['EXTERNAL']['path'], self.paths['C.png'])
        self.send(action='live_cancel', session='test')
        self.assertEqual(self.service.applied['PANEL']['path'], self.paths['A.png'])
        self.assertEqual(self.service.applied['EXTERNAL']['path'], self.paths['E.png'])
        self.assertEqual(self.service.state, before)
        self.service.persist.assert_not_called()

    def test_monitor_preview_only_renders_selected_output(self):
        self.begin(scope='monitor')
        self.service.backend.calls.clear()
        self.select('C.png')
        self.assertEqual(self.service.backend.calls, [('PANEL', self.paths['C.png'])])

    def test_topology_failure_after_commit_is_reported_as_saved(self):
        self.begin(); self.select('B/project.json')
        command=dict(action='live_confirm',session='test',reason='enter',path=self.paths['B/project.json'])
        self.service.live.inbox.receive(command,self.service.queue)
        with patch.object(self.service,'refresh',side_effect=RuntimeError('hyprctl unavailable')):
            self.service.command(self.service.queue.get_nowait())
        self.assertEqual(self.service.live.result['status'],'confirmed')
        self.assertEqual(self.service.state['workspaces']['1'],self.paths['B/project.json'])
        self.assertIn('Escolha salva',self.service.error)
        self.assertEqual(self.service.queue.get_nowait(),{'action':'refresh'})

    def test_dead_static_daemon_is_not_skipped_when_confirming_cached_image(self):
        self.begin(); self.select('C.png')
        self.service.backend.calls.clear()
        self.service.backend.healthy=Mock(return_value=False)
        self.send(action='live_confirm',session='test',reason='enter',path=self.paths['C.png'])
        self.assertIn(('PANEL',self.paths['C.png']),self.service.backend.calls)
        self.assertEqual(self.service.live.result['status'],'confirmed')


class ExistingMediaRendererTests(unittest.TestCase):
    def test_local_video_preview_reuses_original_wrapper_backend(self):
        import tempfile
        from apply import Backend
        with tempfile.TemporaryDirectory(prefix='preview-video-') as temp:
            root=Path(temp);video=root/'Vídeo original.mp4';video.write_bytes(b'original media')
            backend=Backend();backend.animate=Mock(return_value={'path':str(video)})
            with patch('apply.CACHE',root/'cache'):
                result=backend.apply(str(video),'PANEL',{})
            folder=backend.animate.call_args.args[1]
            self.assertFalse((folder/'video.mp4').is_symlink())
            self.assertEqual((folder/'video.mp4').read_bytes(),video.read_bytes())
            from engine import member
            self.assertEqual(member(folder, 'video.mp4'), folder/'video.mp4')
            self.assertEqual(json.loads((folder/'project.json').read_text())['type'],'video')
            self.assertEqual(result['path'],str(video))
            self.assertEqual(video.read_bytes(),b'original media')
            # A changed source must not keep playing stale cached bytes.
            video.write_bytes(b'replacement media')
            with patch('apply.CACHE',root/'cache'):
                backend.apply(str(video),'PANEL',{})
            updated=backend.animate.call_args.args[1]
            self.assertNotEqual(updated,folder)
            self.assertEqual((updated/'video.mp4').read_bytes(),b'replacement media')

    def test_scene_video_and_web_projects_use_existing_engine_path(self):
        import tempfile
        from apply import Backend
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            binary=root/'linux-wallpaperengine';binary.touch()
            (root/'linux-wallpaperengine-web-helper').touch()
            for kind in ('scene','video','web'):
                folder=root/kind;folder.mkdir()
                project=folder/'project.json'
                project.write_text(json.dumps({'type':kind,'file':'main.dat'}))
                backend=Backend();backend.animate=Mock(return_value={'path':str(project)})
                with patch('apply.capabilities',return_value=(str(binary),'--screen-root')):
                    backend.apply(str(project),'EXTERNAL',{})
                self.assertEqual(backend.animate.call_args.args[1],folder)
                self.assertEqual(backend.animate.call_args.args[2],'EXTERNAL')
