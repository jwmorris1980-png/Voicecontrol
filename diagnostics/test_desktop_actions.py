import sys,subprocess,ctypes,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"helpers"))
import uiautomation as auto
import desktop_actions as d
import goal_search
import json
from unittest.mock import Mock,patch
from types import SimpleNamespace as S
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"talon-scripts/john"))
t=Mock()
t.Module=lambda:S(action_class=lambda c:c,list=Mock())
t.Context=lambda:S(lists={})
t.ui.active_app.return_value.name="Offline Voice Test"
with patch.dict(sys.modules,{"talon":t}),patch("concurrent.futures.ThreadPoolExecutor.submit"):
    import john_sites as router
def shared_reason(goal,options):
    return int(router.semantic_choice(json.dumps(dict(goal=goal,options=options))))
goal_search.reason=shared_reason
p=subprocess.Popen(["powershell.exe","-NoProfile","-File",str(Path(__file__).with_name("offline_controls.ps1"))],stdout=subprocess.PIPE,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
try:
    hwnd=int(p.stdout.readline())
    time.sleep(.5)
    def owns(point=None):
        pid=d.wt.DWORD()
        d.u.GetWindowThreadProcessId(d.wt.HWND(hwnd),ctypes.byref(pid))
        return pid.value==p.pid
    assert owns()
    root=auto.ControlFromHandle(hwnd)
    def read():return d.snapshot(root,owns)
    def act(*args):
        result=d.perform(auto,*args,owns,read)
        print(args[0][:2],result)
        return result
    print([x[:2] for x in read()])
    job=router.screen_request("Could you please open preferences then turn on alerts and put the cursor in the search field for me?")
    assert job[0]=="desktop",job
    start=time.monotonic()
    outcome=d.run_steps(job[1],read,owns,act)
    print("Three steps",round(time.monotonic()-start,2),"seconds")
    assert outcome=="verified",outcome
    assert root.CheckBoxControl(Name="Notifications").GetTogglePattern().ToggleState==1
    assert root.EditControl(Name="Search").HasKeyboardFocus
    assert d.run_steps("turn on notifications",read,owns,act)=="verified"
    assert d.run_steps("turn off notifications",read,owns,act)=="verified"
    assert root.CheckBoxControl(Name="Notifications").GetTogglePattern().ToggleState==0
    assert d.run_steps("open preferences then delete everything",read,owns,act)=="unsafe"
    assert d.run_steps("turn on notifications",read,lambda:False,act)=="changed"
    print("PASS: real isolated Windows controls")
finally:
    if router.worker:router.worker.terminate()
    if p.poll() is None:p.terminate()
