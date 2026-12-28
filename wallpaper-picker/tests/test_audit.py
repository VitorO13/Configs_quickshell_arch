"""Audit regressions: caching, invalid data, process ownership and IPC volume."""
import copy
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch
from _paths import CONFIG_ROOT
import assignments
import catalog
import engine
import metadata
import processes
import storage
from service import Service
from apply import Backend


class CacheTests(unittest.TestCase):
    def test_project_cache_incremental_with_spaces_and_unicode(self):
        with tempfile.TemporaryDirectory(prefix='library with spaces ') as d:
            base = Path(d)
            for name in ('1', '2'):
                folder = base / name; folder.mkdir()
                (folder / 'project.json').write_text(json.dumps({'type':'Scene','title':'Título A','file':'scene.json'}))
            config={'workshop_directories':[d]}; index={}; calls=[]
            original=Path.read_text
            def tracked(path, *args, **kwargs):
                if path.name=='project.json':calls.append(str(path))
                return original(path,*args,**kwargs)
            with patch.object(Path,'read_text',tracked):
                first,_=catalog.scan_workshop(config,index)
                self.assertEqual(len(calls),2)
                again,_=catalog.scan_workshop(config,index)
                self.assertEqual(len(calls),2)
                self.assertIs(first[0],again[0])
                project=base/'1/project.json'; project.write_text(json.dumps({'type':'Scene','title':'Título B','file':'scene.json'}))
                changed,_=catalog.scan_workshop(config,index)
                self.assertEqual(len(calls),3)
                self.assertEqual(changed[0]['name'],'Título B')
                self.assertIs(first[1],changed[1])

    def test_thumbnail_concurrent_generation_only_once(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/'original image.png'; source.write_bytes(b'untouched')
            count=[]
            def ffmpeg(args):
                count.append(1);time.sleep(.02);Path(args[-1]).write_bytes(b'thumbnail')
            with patch('catalog.CACHE',Path(d)/'cache'),patch('catalog.ffmpeg',side_effect=ffmpeg):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    results=list(pool.map(catalog.thumbnail,[source,source]))
            self.assertEqual(len(count),1)
            self.assertEqual(results[0],results[1])
            self.assertEqual(source.read_bytes(),b'untouched')

    def test_negative_metadata_cache_and_non_object_json(self):
        with tempfile.TemporaryDirectory() as d:
            project=Path(d)/'project.json';project.write_text('[]')
            original=Path.read_text; calls=[]
            def tracked(path,*args,**kwargs):calls.append(1);return original(path,*args,**kwargs)
            with patch.object(Path,'read_text',tracked):
                for _ in range(2):
                    with self.assertRaises(ValueError):metadata.read_project(project)
                self.assertEqual(len(calls),1)
            project.write_text('{"title":"fixed"}')
            self.assertEqual(metadata.read_project(project)['title'],'fixed')

    def test_engine_help_cached_and_invalidated_on_update(self):
        with tempfile.TemporaryDirectory() as d:
            binary=Path(d)/'linux-wallpaperengine';binary.touch(mode=0o700)
            result=Mock(returncode=0,stdout='--screen-root --bg --layer',stderr='')
            with patch('engine.subprocess.run',return_value=result) as run:
                engine.capabilities({'engine_path':str(binary)})
                engine.capabilities({'engine_path':str(binary)})
                self.assertEqual(run.call_count,1)
                binary.write_text('updated')
                engine.capabilities({'engine_path':str(binary)})
                self.assertEqual(run.call_count,2)


class DataTests(unittest.TestCase):
    def test_invalid_settings_are_rejected_and_not_rewritten(self):
        with tempfile.TemporaryDirectory() as d,patch('storage.CONFIG',Path(d)/'config.json'):
            for value in ('[]','{"directories":"not-list"}','{"engine_fps":null}','{"catalog_interval":0}'):
                storage.CONFIG.write_text(value)
                with self.assertRaises(RuntimeError):storage.settings(strict=True)
                self.assertEqual(storage.CONFIG.read_text(),value)
            storage.CONFIG.write_text('{"engine_fps":24,"directories":["/path with spaces"]}')
            self.assertEqual(storage.settings(strict=True)['engine_fps'],24)

    def test_invalid_state_survives_initialization_and_commands(self):
        with tempfile.TemporaryDirectory() as d,patch('storage.STATE',Path(d)):
            path=Path(d)/'state.json';path.write_text('{broken')
            service=Service()
            self.assertTrue(service.state_error)
            with self.assertRaises(RuntimeError):service.command({'action':'mode','mode':'global'})
            with self.assertRaises(RuntimeError):service.persist()
            self.assertEqual(path.read_text(),'{broken')

    def test_unreadable_state_is_not_treated_as_missing(self):
        with patch.object(Path,'read_text',side_effect=PermissionError('denied')):
            with self.assertRaises(RuntimeError):storage.load_state()

    def test_connector_rename_copies_unique_serial_and_preserves_old_bindings(self):
        state=assignments.normalize({'monitors':{'OLD':'/image.png'},'workspace_monitors':{'OLD':{'2':'/scene/project.json'}}})
        monitor={'name':'OLD','make':'Vendor','model':'Panel','serial':'1234'}
        self.assertTrue(assignments.reconcile_monitors(state,[monitor]))
        self.assertTrue(assignments.reconcile_monitors(state,[{**monitor,'name':'NEW'}]))
        self.assertEqual(state['monitors']['NEW'],'/image.png')
        self.assertEqual(state['workspace_monitors']['NEW'],{'2':'/scene/project.json'})
        self.assertIn('OLD',state['monitors'])
        self.assertFalse(assignments.reconcile_monitors(state,[{**monitor,'name':'NEW'}]))

    def test_repeated_connector_renames_follow_latest_preferences(self):
        state=assignments.normalize({'monitors':{'FIRST':'/old.png'}})
        monitor={'name':'FIRST','make':'Vendor','model':'Panel','serial':'1234'}
        assignments.reconcile_monitors(state,[monitor])
        assignments.reconcile_monitors(state,[{**monitor,'name':'SECOND'}])
        state['monitors']['SECOND']='/latest.png'
        assignments.reconcile_monitors(state,[{**monitor,'name':'THIRD'}])
        self.assertEqual(state['monitors']['THIRD'],'/latest.png')
        self.assertEqual(list(state['monitor_ids']),['THIRD'])
        self.assertIn('FIRST',state['monitors'])

    def test_no_guessed_connector_mapping_without_serial(self):
        state=assignments.normalize({'monitors':{'OLD':'/image.png'}})
        self.assertFalse(assignments.reconcile_monitors(state,[{'name':'NEW','make':'Vendor','model':'Panel'}]))
        self.assertNotIn('NEW',state['monitors'])

    def test_unchanged_status_is_not_written_and_items_sent_only_on_revision(self):
        service=Service();service.items=[{'path':'/a','name':'A','metadata':{'huge':'not for UI'}}]
        out=io.StringIO()
        with patch('service.write') as write,redirect_stdout(out):
            service.emit();service.emit()
            self.assertEqual(write.call_count,1)
            service.error='changed';service.emit()
        packets=[json.loads(line) for line in out.getvalue().splitlines()]
        self.assertEqual(len(packets),2)
        self.assertNotIn('metadata',packets[0]['items'][0])
        self.assertNotIn('items',packets[1])
        self.assertNotIn('items',write.call_args.args[1])

    def test_failed_state_commit_rolls_back_memory(self):
        service=Service(); before=copy.deepcopy(service.state)
        candidate=copy.deepcopy(before); candidate['mode']='global'
        with patch.object(service,'persist',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):service.commit_state(candidate)
        self.assertEqual(service.state,before)

    def test_unreadable_workshop_is_reported(self):
        with tempfile.TemporaryDirectory() as d,patch('catalog.os.scandir',side_effect=PermissionError('denied')):
            items,errors=catalog.scan_workshop({'workshop_directories':[d]})
            self.assertFalse(items);self.assertIn('ilegível',errors[0])

    def test_legacy_cli_preserves_literal_path_without_shell_expansion(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d); target=base/"image $(touch BAD) '雪.png"; target.touch()
            log=base/'argv.json'; executable=base/'quickshell'
            executable.write_text('#!'+sys.executable+'\nimport json,os,sys\nopen(os.environ["ARG_LOG"],"w").write(json.dumps(sys.argv[1:]))\n')
            executable.chmod(0o700)
            launcher=CONFIG_ROOT/'scripts/wallpaper-picker'
            result=subprocess.run(['bash',str(launcher),'apply',str(target)],env={**os.environ,'PATH':d+':'+os.environ['PATH'],'ARG_LOG':str(log)},capture_output=True,text=True,cwd=d)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(log.read_text())[-1],str(target))
            self.assertFalse((base/'BAD').exists())

    def test_legacy_entry_point_resolves_focused_monitor_in_controller(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'image with spaces.png';path.touch()
            service=Service();service.items=[{'path':str(path)}]
            service.assign=Mock()
            with patch('service.hypr.monitors',return_value=[{'name':'REAL-OUTPUT','focused':True,'activeWorkspace':{'id':1}}]),patch('service.hypr.workspaces',return_value=[]):
                service.command({'action':'external','path':str(path),'output':''})
            self.assertEqual(service.assign.call_args.args[0]['output'],'REAL-OUTPUT')
            self.assertEqual(service.assign.call_args.args[0]['path'],str(path))

    def test_status_disk_failure_does_not_break_ui_stream(self):
        service=Service();out=io.StringIO()
        with patch('service.write',side_effect=OSError('disk full')),redirect_stdout(out),patch('sys.stderr',io.StringIO()):
            service.emit()
        self.assertIn('state',json.loads(out.getvalue()))

    def test_no_second_awww_daemon_while_owned_daemon_is_alive(self):
        backend=Backend();backend.last_conflict_check=time.monotonic();backend.daemon=Mock();backend.daemon.poll.return_value=None
        backend.run=Mock(side_effect=RuntimeError('socket unavailable'))
        with patch('hypr.monitors',return_value=[]),patch('apply.time.sleep'),patch('apply.subprocess.Popen') as spawn:
            with self.assertRaises(RuntimeError):backend.ready()
            spawn.assert_not_called()


class OwnershipTests(unittest.TestCase):
    def test_exited_child_does_not_authorize_signalling_reused_pid(self):
        backend=Backend(); process=Mock(pid=12345); process.poll.return_value=0
        backend.players['TEST']=process
        with patch('apply.os.killpg') as signal_group:
            backend.stop_output('TEST')
            signal_group.assert_not_called()
        self.assertNotIn('TEST',backend.players)

    def test_real_child_can_be_recovered_but_forged_token_is_not_signalled(self):
        with tempfile.TemporaryDirectory() as d,patch('processes.STATE',Path(d)):
            owner=processes.OwnedProcesses()
            child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(10)'],start_new_session=True,env=owner.environment())
            try:
                owner.remember('TEST',child)
                record=owner.records['TEST']
                self.assertTrue(owner.verified(record))
                forged={**record,'token':'incorrect'}
                storage.write(owner.path,{'TEST':forged})
                owner.recover()
                self.assertIsNone(child.poll())
                storage.write(owner.path,{'TEST':record})
                owner.recover()
                self.assertLess(child.wait(timeout=2),0)
                self.assertEqual(storage.read(owner.path,None),{})
            finally:
                if child.poll() is None:child.kill();child.wait(timeout=2)

if __name__=='__main__':unittest.main()
