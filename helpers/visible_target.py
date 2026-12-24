"""Local targeting for the foreground document. No text or images on disk."""
from collections import deque
import ctypes
import json
import re
import sys
import time
from pathlib import Path
from row_target import u, wt, cursor

def norm(s):
    return " ".join(re.findall(r"\w+", s.casefold().replace("_", " ")))

def rank(query, label):
    label = norm(label)
    query = norm(query)
    if not query or not label:
        return 0
    if label == query:
        return 3
    if label.replace(" ", "") == query.replace(" ", ""):
        return 2
    if len(query) >= 4 and " "+query+" " in " "+label+" ":
        return 1
    return 0

def pick(matches):
    if not matches:
        return None
    best = max(score for score,point in matches)
    points = {p for score,p in matches if score == best}
    if len(points) != 1:
        return "ambiguous"
    return next(iter(points))

def document(auto):
    node = auto.GetFocusedControl()
    for _ in range(48):
        if not node:
            break
        if node.ControlTypeName == "DocumentControl":
            return node
        if node.ControlTypeName == "WindowControl":
            break
        node = node.GetParentControl()

def scan(root, query, body, valid):
    queue = deque([root])
    matches = []
    end = time.monotonic()+4
    while queue:
        if not valid() or time.monotonic()>end:
            return None
        item = queue.popleft()
        kind = item.ControlTypeName
        if kind in ("TabControl","TabItemControl") or item.IsOffscreen:
            continue
        name = norm(item.Name)
        if body:
            score = 3 if name in ("message body","email body","body of message","message body edit") and (
                kind in ("EditControl","DocumentControl") or item.AriaRole == "textbox" or item.IsKeyboardFocusable) else 0
        else:
            score = rank(query,name)
        if score:
            r = item.BoundingRectangle
            if r.right>r.left and r.bottom>r.top:
                matches.append((score,((r.left+r.right)//2,(r.top+r.bottom)//2)))
                continue
        if kind not in ("TextControl","ImageControl","ButtonControl"):
            queue.extend(item.GetChildren())
    return pick(matches)

def optical(image, query, left, top):
    from rapidocr_onnxruntime import RapidOCR
    import numpy as np
    lines,_ = RapidOCR(intra_op_num_threads=3,inter_op_num_threads=1)(
        np.array(image.convert("RGB"))[:,:,::-1].copy(), use_cls=False)
    matches=[]
    for box,label,confidence in lines or []:
        score=rank(query,label)
        if score and confidence>=.83:
            x,y=np.mean(box,axis=0)
            matches.append((score,(left+int(x),top+int(y))))
    return pick(matches)

def run(job):
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    import uiautomation as auto
    if job["kind"]=="popup":
        from popup_target import run as dismiss
        return dismiss(job,auto)
    if job["kind"] in ("desktop","pointer"):
        from desktop_actions import run as desktop
        return desktop(job,auto)
    if job["kind"]=="explore":
        from goal_search import run as explore
        return explore(job,auto)
    if job["kind"] in ("discord","servers"):
        from interface_loop import run as navigate
        return navigate(job,auto)
    hwnd=job["window"]
    if job["kind"]=="mom":
        for _ in range(32):
            time.sleep(.35)
            if (Path.home()/"Voicecontrol/talon-manual-pause.flag").exists():
                return "changed"
            active=u.GetForegroundWindow()
            if active==hwnd:
                root=document(auto)
                url=root.GetValuePattern().Value if root else ""
                if url.startswith("https://mail.google.com/") and ("view=cm" in url or "compose=" in url):
                    field=auto.GetFocusedControl()
                    if (norm(field.Name) in ("to","to recipients","recipients") and
                        field.ControlTypeName=="EditControl" and field.GetValuePattern().Value=="" and
                        field.HasKeyboardFocus and active==u.GetForegroundWindow()):
                        field.GetValuePattern().SetValue("Mom")
                        return "mom" if field.GetValuePattern().Value=="Mom" else "recipient"
        return "recipient"
    start=cursor()
    def valid():
        return (hwnd==u.GetForegroundWindow() and start==cursor() and
                not (Path.home()/"Voicecontrol/talon-manual-pause.flag").exists())
    if not valid():
        return "changed"
    root=document(auto)
    if root is None:
        return "focus"
    body=job["kind"]=="body"
    query=job["query"]
    hit=scan(root,query,body,valid)
    if not hit and not body and valid():
        from PIL import ImageGrab
        r=root.BoundingRectangle
        w=wt.RECT()
        u.GetWindowRect(wt.HWND(hwnd),ctypes.byref(w))
        box=(max(w.left,r.left),max(w.top,r.top),min(w.right,r.right),min(w.bottom,r.bottom))
        def grab():
            return ImageGrab.grab(bbox=box,all_screens=True)
        image=grab()
        hit=optical(image,query,*box[:2])
        if hit and hit!="ambiguous" and valid():
            x,y=hit
            region=(x-box[0]-35,y-box[1]-10,x-box[0]+35,y-box[1]+10)
            if image.crop(region).tobytes()!=grab().crop(region).tobytes():
                return "changed"
    if not hit and job["kind"]=="point" and valid():
        from goal_search import run as explore
        return explore(job,auto)
    if not hit or hit=="ambiguous":
        return hit or "missing"
    if not valid() or u.GetAncestor(u.WindowFromPoint(wt.POINT(*hit)),2)!=hwnd:
        return "changed"
    if body:
        field=auto.ControlFromPoint(*hit)
        for _ in range(6):
            if not field:
                break
            if norm(field.Name) in ("message body","email body","body of message","message body edit") and valid():
                field.SetFocus()
                return "focused" if field.HasKeyboardFocus else "missing"
            field=field.GetParentControl()
        return "missing"
    return "pointed" if u.SetCursorPos(*hit) else "missing"

if __name__=="__main__":
    job=json.loads(sys.stdin.readline())
    if job.get("shared_model"):
        import goal_search
        def ask(goal,options):
            print(json.dumps(dict(goal=goal,options=options)),flush=True)
            return int(sys.stdin.readline())
        goal_search.reason=ask
    print(run(job))
