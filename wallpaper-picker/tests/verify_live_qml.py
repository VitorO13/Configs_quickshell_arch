#!/usr/bin/env python3
"""Real QML controller, carousel and keyboard/mouse handlers; mock rendering only."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

source=Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory(prefix='live-smart-qml-') as temp:
    base=Path(temp)
    for name in ('Picker.qml','Carousel.qml','Theme.qml','AssignmentPanel.qml','LiveController.qml'):
        shutil.copy2(source/name,base/name)
    (base/'runtime').mkdir(mode=0o700)
    (base/'mock.py').write_text('''import json,sys
confirmed='/test0.png'
snapshot=dict(items=[dict(path='/test0.png',name='Static A',type='image',source='local',thumbnail=''),dict(path='/test1.json',name='Scene B',type='scene',source='workshop',thumbnail='')],monitors=[dict(name='MOCK',activeWorkspace=dict(id=1,name='1'),focused=True)],workspaces=[dict(id=1,name='1',key='1',monitor='MOCK')],state=dict(mode='monitor',favorites=[],monitors={}),applied={'MOCK':dict(path=confirmed)},routes={'MOCK':confirmed},live=None,liveResult=None,confirmCount=0,cancelCount=0)
print(json.dumps(snapshot),flush=True)
for line in sys.stdin:
 c=json.loads(line);a=c['action']
 if a=='live_begin':
  snapshot['live']=dict(session=c['session'],previewWallpaper=confirmed,confirmedWallpaper=confirmed,output='MOCK')
  snapshot['liveResult']=None
 elif a=='live_select' and snapshot['live'] and snapshot['live']['session']==c['session']:
  snapshot['live']['previewWallpaper']=c['path'];snapshot['applied']['MOCK']={'path':c['path']}
 elif a=='live_confirm':
  confirmed=c['path'];snapshot['routes']['MOCK']=confirmed;snapshot['applied']['MOCK']={'path':confirmed}
  snapshot['liveResult']=dict(session=c['session'],status='confirmed',path=confirmed);snapshot['live']=None;snapshot['confirmCount']+=1
 elif a=='live_cancel':
  snapshot['live']=None;snapshot['applied']['MOCK']={'path':confirmed};snapshot['cancelCount']+=1
 print(json.dumps(snapshot),flush=True)
''')
    shell=(source/'shell.qml').read_text()
    shell=shell.replace('import QtQuick\n','import QtQuick\nimport QtQuick.Window\nimport QtTest\n',1)
    shell=shell.replace('Quickshell.shellPath("backend/service.py")','Quickshell.shellPath("mock.py")')
    shell=shell.replace('    PanelWindow {','    Window {\n        property real implicitWidth\n        property real implicitHeight\n        width: implicitWidth; height: implicitHeight')
    omitted=('        screen:', '        anchors.top: true', '        exclusionMode:', '        exclusiveZone:',
             '        margins.top:', '        WlrLayershell.', '        mask:')
    shell='\n'.join(line for line in shell.splitlines() if not line.startswith(omitted))
    tests='''
    TestCase {
        id: checks
        name: "LiveSmartFlow"
        parent: window.contentItem
        when: false
        optional: true
        function test_workflow() {
            root.toggle();
            tryCompare(root, "opened", true);
            window.requestActivate(); picker.forceActiveFocus();
            tryVerify(() => liveFlow.session.length > 0);
            tryCompare(picker, "selected", 0);
            wait(350); // Same opening animation as the desktop selector.
            mouseWheel(picker, picker.width/2, 80, 0, -120);
            tryCompare(picker, "selected", 1, 1000, "vertical wheel did not select next wallpaper");
            tryVerify(() => root.snapshot.live && root.snapshot.live.previewWallpaper === "/test1.json");
            mouseWheel(picker, picker.width/2, 20, 0, 120);
            tryCompare(picker, "selected", 0, 1000, "wheel over header did not select previous wallpaper");
            mouseWheel(picker, picker.width/2, 80, -120, 0);
            tryCompare(picker, "selected", 1, 1000, "horizontal wheel did not select next wallpaper");
            compare(root.snapshot.confirmCount, 0, "scroll confirmed the wallpaper");
            picker.expanded = true;
            mouseWheel(picker, picker.width/2, 180, 0, 120);
            wait(100);
            compare(picker.selected, 1, "workspace menu scroll changed wallpaper");
            picker.expanded = false;
            root.snapshot = Object.assign({}, root.snapshot, {outsideClickError: "Clique externo indisponível:\\nlinha 2\\nlinha 3"});
            const message = findChild(picker, "wallpaperMessage");
            verify(message !== null);
            verify(message.text.indexOf("\\n") < 0, "multiline error overlaps carousel");
            compare(message.maximumLineCount, 1);
            verify(message.height <= 10 * picker.unit);
            verify(message.y >= picker.height - 12 * picker.unit);
            keyClick(Qt.Key_Right);
            tryCompare(picker, "selected", 1);
            tryVerify(() => root.snapshot.live && root.snapshot.live.previewWallpaper === "/test1.json");
            mouseClick(picker, picker.width/2, 80);
            wait(100);
            compare(root.opened, true, "internal click closed the picker");
            compare(root.snapshot.confirmCount, 0, "internal click confirmed");
            // Moving keyboard focus never invokes the real-click IPC endpoint.
            picker.focus = false; wait(100);
            compare(root.opened, true);
            compare(root.snapshot.confirmCount, 0);
            picker.forceActiveFocus();
            // Endpoint called by the compositor callback, tested separately in Lua.
            liveFlow.externalClick("wrong_session"); wait(50);
            compare(root.opened, true);
            liveFlow.externalClick(liveFlow.session);
            tryCompare(root, "opened", false);
            tryVerify(() => root.snapshot.routes.MOCK === "/test1.json");
            root.toggle(); window.requestActivate(); picker.forceActiveFocus();
            tryCompare(picker, "selected", 1, 1000, "reopen did not highlight confirmed wallpaper");
            keyClick(Qt.Key_Left);
            tryVerify(() => root.snapshot.live && root.snapshot.live.previewWallpaper === "/test0.png");
            keyClick(Qt.Key_Return);
            tryCompare(root, "opened", false);
            tryVerify(() => root.snapshot.routes.MOCK === "/test0.png");
            root.toggle(); window.requestActivate(); picker.forceActiveFocus();
            keyClick(Qt.Key_Right);
            tryVerify(() => root.snapshot.live && root.snapshot.live.previewWallpaper === "/test1.json");
            keyClick(Qt.Key_Escape);
            tryCompare(root, "opened", false);
            tryVerify(() => root.snapshot.applied.MOCK.path === "/test0.png");
            compare(root.snapshot.routes.MOCK, "/test0.png", "Escape persisted preview");
            compare(root.snapshot.confirmCount, 2);
            wait(350);
            compare(window.visible, false, "exit animation did not hide surface");
            root.toggle(); window.requestActivate();
            const search = findChild(picker, "wallpaperSearch");
            verify(search !== null);
            search.forceActiveFocus();
            keyClick(Qt.Key_Escape);
            tryCompare(root, "opened", false);
            root.toggle(); window.requestActivate();
            search.forceActiveFocus();
            keyClick(Qt.Key_Return);
            tryCompare(root, "opened", false);
            tryCompare(root.snapshot, "confirmCount", 3);
            console.log("LIVE_SMART_QML_OK");
        }
    }
    Timer {
        interval: 500; running: true
        onTriggered: {
            try { checks.test_workflow(); }
            catch (error) { console.error("QML_CHECK_FAILED: " + error + " " + error.stack); }
            Qt.quit();
        }
    }
'''
    pos=shell.rfind('}')
    shell=shell[:pos]+tests+shell[pos:]
    (base/'shell.qml').write_text(shell)
    try:
        result=subprocess.run(['quickshell','-p',str(base)],capture_output=True,text=True,
            env={**os.environ,'QT_QPA_PLATFORM':'offscreen','XDG_RUNTIME_DIR':str(base/'runtime')},timeout=12)
    except subprocess.TimeoutExpired as error:
        print((error.stdout or b'').decode()+(error.stderr or b'').decode())
        raise SystemExit('QML integration timeout')
    output=result.stdout+result.stderr
    print(output)
    raise SystemExit(0 if result.returncode==0 and 'LIVE_SMART_QML_OK' in output and 'FAIL!' not in output else 1)
