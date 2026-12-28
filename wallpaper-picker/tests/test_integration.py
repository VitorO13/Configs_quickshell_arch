"""Run with python -B -m unittest discover -s tests -v (no compositor needed)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import _paths  # Make the local backend importable for discovery and direct runs.
import catalog
from apply import Backend
from service import Service
from engine import member

class IntegrationTests(unittest.TestCase):
    def test_metadata_case_types_and_no_writes_to_workshop(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            for i, kind in enumerate(('Scene', 'video', 'web', 'image')):
                folder = base / str(i); folder.mkdir()
                (folder / 'project.json').write_text(json.dumps({'type':kind, 'title':'Título', 'file':'main.png' if kind == 'image' else 'main', 'general':{'x':1}}))
            before = {str(p): p.read_bytes() for p in base.rglob('*') if p.is_file()}
            items, errors = catalog.scan_workshop({'workshop_directories':[directory]})
            self.assertFalse(errors)
            self.assertEqual([x['type'] for x in items], ['scene','video','web','image'])
            self.assertEqual(items[0]['metadata']['general'], {'x':1})
            self.assertEqual(before, {str(p):p.read_bytes() for p in base.rglob('*') if p.is_file()})

    def test_unavailable_library_and_bad_project(self):
        items, errors = catalog.scan_workshop({'workshop_directories':['/nonexistent/workshop']})
        self.assertEqual(items, [])
        self.assertIn('indisponível', errors[0])
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'1'; f.mkdir(); (f/'project.json').write_text('{')
            items, errors=catalog.scan_workshop({'workshop_directories':[d]})
            self.assertFalse(items); self.assertTrue(errors)

    def test_metadata_cannot_escape_folder(self):
        self.assertIsNone(member(Path('/tmp/project'), '../secret'))
        self.assertIsNone(member(Path('/tmp/project'), '/etc/passwd'))

    def test_stops_only_own_output_group(self):
        backend=Backend(); first=Mock(pid=12345); second=Mock(pid=67890)
        first.poll.return_value=None; second.poll.return_value=None
        backend.players={'ONE': first, 'TWO': second}
        with patch('apply.os.killpg') as kill:
            backend.stop_output('ONE')
            kill.assert_called_once()
            self.assertEqual(kill.call_args.args[0],12345)
        self.assertIn('TWO', backend.players)
        second.wait.assert_not_called()

    def test_static_uses_transition_then_stops_own_engine(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.png'; path.touch()
            thumb=Path(d)/'thumb.jpg'; thumb.touch(); thumb.with_suffix('.tint').write_text('#123456')
            backend=Backend(); actions=[]
            backend.ready=Mock(); backend.run=lambda args, *rest: actions.append(args)
            backend.stop_output=lambda output: actions.append(['stop',output])
            with patch('apply.thumbnail',return_value=thumb):
                backend.apply(str(path),'TEST-OUTPUT',{})
            self.assertEqual(actions[0][:2],['awww','img'])
            self.assertIn('--outputs',actions[0]); self.assertIn('TEST-OUTPUT',actions[0])
            self.assertEqual(actions[1],['stop','TEST-OUTPUT'])

    def test_engine_output_arguments_and_transparent_release(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            backend=Backend(); backend.ready=Mock(); backend.stop_output=Mock(); backend.run=Mock()
            process=Mock(pid=34567); process.poll.return_value=None
            with patch('apply.capabilities',return_value=('/opt/engine/linux-wallpaperengine','--control-file')), patch('apply.STATE',folder), patch('apply.subprocess.Popen',return_value=process) as launch, patch('apply.time.sleep'):
                result=backend.animate('/original/project.json',folder,'DYNAMIC-OUTPUT',{},None)
            args=launch.call_args.args[0]
            self.assertEqual(args[args.index('--screen-root')+1],'DYNAMIC-OUTPUT')
            self.assertEqual(args[args.index('--bg')+1],str(folder))
            self.assertEqual(args[args.index('--layer')+1],'background')
            self.assertTrue(launch.call_args.kwargs['start_new_session'])
            backend.run.assert_called_once_with(['awww','clear','--outputs','DYNAMIC-OUTPUT','00000000'])
            self.assertEqual(result['engine'],'linux-wallpaperengine')
            self.assertIs(backend.players['DYNAMIC-OUTPUT'],process)

    def test_engine_properties_apply_only_to_selected_wallpaper(self):
        config = {'engine_properties': {'/frieren/project.json': {'ui': '0'}}}
        with tempfile.TemporaryDirectory() as directory:
            backend = Backend()
            backend.ready = Mock(); backend.run = Mock(); backend.stop_output = Mock()
            process = Mock(pid=34567); process.poll.return_value = None
            with patch('apply.capabilities', return_value=('/opt/engine', '--set-property')), patch('apply.STATE', Path(directory)), patch('apply.subprocess.Popen', return_value=process) as launch, patch('apply.time.sleep'):
                backend.animate('/frieren/project.json', Path(directory), 'HDMI', config, None)
                args = launch.call_args.args[0]
                self.assertEqual(args[args.index('--set-property') + 1], 'ui=0')
                self.assertNotIn('clock=0', args)
                backend.animate('/other/project.json', Path(directory), 'HDMI', config, None)
                self.assertNotIn('--set-property', launch.call_args.args[0])

    def test_obsolete_engine_is_stopped_during_startup(self):
        from hypr import StaleTarget
        with tempfile.TemporaryDirectory() as directory:
            backend=Backend(); backend.ready=Mock(); backend.run=Mock()
            backend.validate=Mock(side_effect=[None,None,StaleTarget('workspace changed')])
            backend.stop_output=Mock(); process=Mock(pid=34567); process.poll.return_value=None
            with patch('apply.capabilities',return_value=('/opt/engine/linux-wallpaperengine','')), patch('apply.STATE',Path(directory)), patch('apply.subprocess.Popen',return_value=process), patch('apply.time.sleep'):
                with self.assertRaises(StaleTarget): backend.animate('/original/project.json',Path(directory),'DYNAMIC',{},None)
            self.assertEqual(backend.stop_output.call_args.args,('DYNAMIC',))
            self.assertEqual(backend.stop_output.call_count,2)

    def test_unmount_fallback_preserves_saved_choice(self):
        service=Service(); service.state={'mode':'monitor','monitors':{'TEST':'/missing/project.json'},'workspaces':{}}
        service.config={'fallback_wallpaper':'/fallback.png'}
        service.apply=Mock(); service.backend.healthy=Mock(return_value=True)
        with patch('service.hypr.monitors',return_value=[{'name':'TEST','activeWorkspace':{'id':1}}]), patch('service.hypr.workspaces',return_value=[]), patch('service.write'):
            service.refresh()
        service.apply.assert_called_once_with('/fallback.png','TEST',None)
        self.assertEqual(service.state['monitors']['TEST'],'/missing/project.json')

    def test_favorites_persist_without_changing_assignments(self):
        service=Service(); service.items=[{'path':'/a'}]; service.state['favorites']=[]; service.persist=Mock()
        service.command({'action':'favorite','path':'/a'})
        self.assertEqual(service.state['favorites'],['/a'])
        service.command({'action':'favorite','path':'/a'})
        self.assertEqual(service.state['favorites'],[])

if __name__=='__main__': unittest.main()
