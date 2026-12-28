"""Run the actual Lua callbacks with a simulated compositor API, no input capture."""
import subprocess
import unittest
from unittest.mock import patch
from _paths import BACKEND
from outside_clicks import OutsideClicks, lua_value


class ClickTests(unittest.TestCase):
    def test_lua_callback_lifecycle_geometry_and_non_consuming_flags(self):
        source=(BACKEND/'outside_clicks.lua').read_text()
        def script(operation='renew',session='test',x=275,w=550):
            spec=dict(operation=operation,session=session,pid=123,box=dict(x=x,y=0,w=w,h=150,r=36),command='CONFIRM '+session)
            return ';(function()\n'+source.replace('__SPEC__',lua_value(spec))+'\nend)();\n'
        prelude='''
local binds, timers, calls = {}, {}, {}
local pos = {x=500,y=100}
local layers = {{mapped=true,pid=123,x=100,y=50,w=1100,h=150}}
hl = {
 timer=function(callback,opts)
   assert(opts.timeout==1000 and opts.type=='repeat')
   local t={callback=callback,enabled=true}
   function t:set_enabled(v) self.enabled=v end
   table.insert(timers,t);return t
 end,
 bind=function(key,callback,opts)
   assert(opts.non_consuming and opts.transparent and opts.ignore_mods and opts.submap_universal)
   assert(not opts.locked and not opts.repeating)
   local b={key=key,callback=callback,removed=false}
   function b:remove() self.removed=true end
   table.insert(binds,b);return b
 end,
 get_cursor_pos=function() return pos end,
 get_layers=function(filter) assert(filter.namespace=='quickshell:wallpaperPicker');return layers end,
 exec_cmd=function(command) table.insert(calls,command) end,
}
'''
        check_inside='''
assert(#binds==8)
for _,b in ipairs(binds) do b.callback() end
assert(#calls==0, 'internal clicks confirmed')
layers[1].h=320;pos={x=500,y=300};binds[1].callback()
assert(#calls==0,'expanded panel click confirmed before geometry IPC')
layers[1].h=150
-- Keyboard focus, window activation and notification events do not invoke any callback.
local changedFocus = true
assert(#calls==0)
-- A click on a different monitor is a real external pointer event.
pos={x=2300,y=500};binds[1].callback()
assert(#calls==1 and calls[1]=='CONFIRM test')
binds[2].callback();assert(#calls==1, 'duplicate confirmation')
'''
        check_renew='''
assert(#binds==8,'renew duplicated bindings')
pos={x=375,y=50};binds[1].callback()
assert(#calls==2,'rounded transparent corner must count as external')
'''
        check_other_pid='''
layers[1].pid=999
pos={x=2300,y=500};binds[1].callback()
assert(#calls==2,'foreign panel triggered confirmation')
layers[1].pid=123
'''
        check_stop='''
for _,b in ipairs(binds) do assert(b.removed) end
assert(not timers[1].enabled and _G._wallpaper_picker_live_clicks.session==nil)
'''
        expiry='''
assert(#binds==16)
assert(#timers==1, "timer count grows on reopen")
for n=1,15 do timers[1].callback() end
for _,b in ipairs(binds) do assert(b.removed) end
assert(_G._wallpaper_picker_live_clicks.session==nil)
print('OUTSIDE_LUA_OK')
'''
        program=prelude+script()+check_inside+script()+check_renew+script()+check_other_pid+script('stop','old')
        program+="assert(_G._wallpaper_picker_live_clicks ~= nil, 'stale stop removed new session')\n"
        program+=script('stop')+check_stop+script(session='next')+expiry
        result=subprocess.run(['lua','-'],input=program,capture_output=True,text=True,timeout=5)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('OUTSIDE_LUA_OK',result.stdout)

    def test_only_own_handles_are_removed_no_global_unbind(self):
        source=(BACKEND/'outside_clicks.lua').read_text()
        self.assertNotIn('hl.unbind',source)
        self.assertNotIn('io.',source)
        self.assertNotIn('os.execute',source)

    def test_observer_uses_eval_argument_without_shell_and_reports_failure(self):
        observer=OutsideClicks()
        command=dict(session='test',pid=123,box=dict(x=1,y=2,w=550,h=150,r=36))
        with patch('outside_clicks.subprocess.run',return_value=subprocess.CompletedProcess([],0,'ok\n','')) as run:
            observer.update(command)
            args=run.call_args.args[0]
            self.assertEqual(args[:2],['hyprctl','eval'])
            self.assertTrue(args[2].startswith('do\n'), 'Lua comment was parsed as a hyprctl option')
            self.assertNotIn('shell',run.call_args.kwargs)
            observer.close()
        self.assertIsNone(observer.session)
        with patch('outside_clicks.subprocess.run',return_value=subprocess.CompletedProcess([],1,'','denied')):
            with self.assertRaises(RuntimeError): observer.update(command)

    def test_invalid_geometry_and_session_are_not_executed(self):
        observer=OutsideClicks()
        with patch.object(observer,'evaluate') as execute:
            with self.assertRaises(ValueError): observer.update(dict(session='bad;exec',pid=123,box={}))
            with self.assertRaises(ValueError): observer.update(dict(session='test',pid=1,box=dict(x=0,y=0,w=5,h=5,r=1)))
            execute.assert_not_called()
