"""Observe the focused document again after every navigation step."""
import ctypes
import json
from difflib import SequenceMatcher
import re
import time
from collections import deque
from visible_target import norm, rank, document, u, wt, cursor, Path

def goal_steps(request):
    steps=[]
    for part in re.split(r"\s+(?:and then|then|and)\s+(?=(?:go|click|open|select|switch|find|choose|the channel|channel)\b)",request.lower()):
        part=re.sub(r"^(?:go to|switch to|click on|click|open|select|choose|find) ","",part)
        part=re.sub(r" (?:on|in) discord$","",part)
        part=re.sub(r"^(?:the )?(?:(?:server|channel|room) (?:called |named )?)?","",part)
        part=re.sub(r" (?:channel|server|room)$","",part)
        if not norm(part) or re.search(r"\b(send|delete|leave|remove|block|kick|ban|buy|submit|pay|authorize|confirm|accept|join|post|call|disconnect|mute|share|invite|logout|log out)\b",norm(part)):
            return []
        steps.append(norm(part))
    return steps if len(steps)<=5 else []

def follow(steps,observe,activate,valid,pause=time.sleep):
    if not steps:
        return "unsafe"
    for index,goal in enumerate(steps):
        if not valid():
            return "changed"
        state=observe(goal)
        if not state:
            return "missing"
        if state=="ambiguous":
            return state
        if state=="selected":
            continue
        if not valid() or not activate(state,goal):
            return "changed"
        for _ in range(7):
            pause(.3)
            if not valid():
                return "changed"
            if observe(goal,True)=="selected":
                break
        else:
            return "unverified"
    return "opened"

def matches(name,goal):
    name=re.sub(r"^(?:unread messages|\d+ mentions?),\s*","",name,flags=re.I)
    clean=re.sub(r"^(?:unread |muted |text channel |channel )+", "",norm(name))
    clean=re.sub(r" (?:text channel|unread|selected|server|channel|\d+ unread messages)$","",clean)
    return rank(goal,clean)>=2

def server_context(root,valid,items=None):
    todo=deque([(root,False)])
    selected=set()
    names=[]
    end=time.monotonic()+1.5
    while todo:
        if not valid() or time.monotonic()>end:
            return {}
        node,inside=todo.popleft()
        kind=node.ControlTypeName
        if kind in ("TextControl","ImageControl","EditControl") or node.IsOffscreen:
            continue
        if not inside and norm(node.Name) in ("servers sidebar","servers","server list"):
            inside=True
            todo.clear()
        if inside and (kind=="TreeItemControl" or node.AriaRole=="treeitem"):
            name=norm(re.sub(r"^(?:unread messages|\d+ mentions?),\s*|, (?:scheduled event|\d+ mentions?|unread).*$","",node.Name,flags=re.I))
            if name and name not in ("direct messages","add a server","discover") and not re.search(r"\b(?:and|then) (?:open|click|go|select)\b",name):
                names.append(name)
                if items is not None:
                    items.append((name,node))
                props=norm(node.AriaProperties or "")
                if "selected true" in props or "current page" in props:
                    selected.add(name)
        todo.extend((child,inside) for child in node.GetChildren())
    return {"server":next(iter(selected)) if len(selected)==1 else None,"names":names}

def show_labels(items,hwnd):
    import tkinter as tk
    root=tk.Tk()
    root.withdraw()
    marks=[]
    for i,(name,node) in enumerate(items,1):
        r=node.BoundingRectangle
        if r.bottom<=r.top or r.right<=r.left:
            continue
        mark=tk.Toplevel(root)
        mark.withdraw()
        mark.overrideredirect(True)
        mark.attributes("-topmost",True)
        tk.Label(mark,text=f"{i}   {name}",font=("Segoe UI",11,"bold"),
                 bg="#172039",fg="white",padx=9,pady=4).pack()
        mark.update_idletasks()
        handle=wt.HWND(mark.winfo_id())
        win=wt.HWND(u.GetAncestor(handle,2))
        u.SetWindowLongW(win,-20,u.GetWindowLongW(win,-20)|0x08000000|0x80)
        mark.geometry(f"+{max(0,r.right+6)}+{max(0,(r.top+r.bottom)//2-15)}")
        mark.deiconify()
        marks.append(mark)
    def check():
        if u.GetForegroundWindow()!=hwnd or (Path.home()/"Voicecontrol/talon-manual-pause.flag").exists():
            root.destroy()
        else:
            root.after(150,check)
    root.after(12000,root.destroy)
    root.after(150,check)
    root.mainloop()

def suggestions(goal,names):
    """Offer partial names and near sounds without acting on a guess."""
    query=norm(goal)
    if len(query)<3:
        return []
    scored=[]
    for name in set(names):
        label=norm(name)
        if not label or len(label)>65 or len(goal_steps("open channel "+label))!=1:
            continue
        ratio=SequenceMatcher(None,query.replace(" ",""),label.replace(" ","")).ratio()
        if query in label:
            ratio=max(ratio,.91)
        elif set(query.split()).issubset(label.split()):
            ratio=max(ratio,.88)
        else:
            ratio=max(ratio,max((SequenceMatcher(None,query,w).ratio()*.93 for w in label.split()),default=0))
        if ratio>=.72:
            scored.append((-ratio,len(label),label))
    return [s[2] for s in sorted(scored)[:3]]

def channel_choices(query,candidates,servers):
    options=suggestions(goal_steps(query)[-1],candidates)
    if options or query.startswith("open server "):
        return options,"channel"
    return suggestions(goal_steps(query)[-1],servers),"server"

def controls(root,goal,valid,candidates=None):
    todo=deque([root])
    hits={}
    deadline=time.monotonic()+3
    while todo:
        if not valid() or time.monotonic()>deadline:
            return None
        node=todo.popleft()
        kind=node.ControlTypeName
        if node.IsOffscreen or kind in ("TabControl","TabItemControl"):
            continue
        role=(node.AriaRole or "").lower()
        if candidates is not None and (role in ("link","option") or kind=="HyperlinkControl"):
            if node.BoundingRectangle.left<root.BoundingRectangle.left+(root.BoundingRectangle.right-root.BoundingRectangle.left)*.35:
                candidates.add(norm(node.Name))
        if kind in ("HyperlinkControl","TreeItemControl","ListItemControl","ButtonControl") or role in ("treeitem","link","option","button"):
            if matches(node.Name,goal):
                rect=node.BoundingRectangle
                if rect.right>rect.left and rect.bottom>rect.top:
                    props=norm(getattr(node,"AriaProperties","") or "")
                    if "selected true" in props or "current page" in props or "current true" in props:
                        return "selected"
                    hits[((rect.left+rect.right)//2,(rect.top+rect.bottom)//2)]=node
                    continue
        if kind not in ("TextControl","ImageControl","EditControl"):
            todo.extend(node.GetChildren())
    if len(hits)>1:
        return "ambiguous"
    return next(iter(hits),None)

def run(job,auto):
    hwnd=job["window"]
    start=cursor()
    def valid():
        return (u.GetForegroundWindow()==hwnd and cursor()==start and
                not (Path.home()/"Voicecontrol/talon-manual-pause.flag").exists())
    if not valid():
        return "changed"
    import psutil
    pid=wt.DWORD()
    u.GetWindowThreadProcessId(wt.HWND(hwnd),ctypes.byref(pid))
    if psutil.Process(pid.value).name().lower() not in ("discord.exe","discordptb.exe","discordcanary.exe"):
        return "focus"
    if job["kind"]=="servers":
        items=[]
        context=server_context(document(auto),valid,items)
        if not context.get("names") or not valid():
            return "missing"
        print(json.dumps(dict(status="labels",**context)),flush=True)
        show_labels(items,hwnd)
        return "labels"
    ocr=None
    candidates=set()
    alternatives=[]
    choice_type="channel"
    server_goal=job["query"].split(" then ")[0] if job["query"].startswith("open server ") else ""
    def observe(goal,verify=False):
        nonlocal ocr,alternatives,choice_type
        root=document(auto)
        if not root or not valid():
            return None
        if server_goal and norm(server_goal[12:])==goal:
            items=[]
            context=server_context(root,valid,items)
            found=[node for name,node in items if rank(goal,name)>=2]
            if not found and not verify:
                alternatives=suggestions(goal,context.get("names",[]))
                choice_type="server"
            if len(found)>1:
                return "ambiguous"
            if context.get("server")==goal:
                return "selected"
            if found and not verify:
                r=found[0].BoundingRectangle
                return ((r.left+r.right)//2,(r.top+r.bottom)//2)
            return None
        state=controls(root,goal,valid,candidates)
        if state in ("selected","ambiguous") or (state and not verify):
            return state
        if not valid():
            return None
        from PIL import ImageGrab
        import numpy as np
        from rapidocr_onnxruntime import RapidOCR
        if ocr is None:
            ocr=RapidOCR(intra_op_num_threads=3,inter_op_num_threads=1)
        rect=root.BoundingRectangle
        w=wt.RECT()
        u.GetWindowRect(wt.HWND(hwnd),ctypes.byref(w))
        box=(max(w.left,rect.left),max(w.top,rect.top),min(w.right,rect.right),min(w.bottom,rect.bottom))
        if not valid():
            return None
        image=ImageGrab.grab(bbox=box,all_screens=True)
        lines,_=ocr(np.array(image.convert("RGB"))[:,:,::-1].copy(),use_cls=False)
        hits=set()
        for corners,label,confidence in lines or []:
            if not verify and confidence>=.88 and np.mean(corners,axis=0)[0]<image.width*.35:
                candidates.add(norm(label))
            if confidence<.90 or not matches(label,goal):
                continue
            x,y=map(int,np.mean(corners,axis=0))
            if verify and x>image.width*.22 and y<image.height*.13:
                return "selected"
            if x<image.width*.35:
                hits.add((x+box[0],y+box[1]))
        if verify:
            return None
        return "ambiguous" if len(hits)>1 else next(iter(hits),None)
    def activate(point,goal):
        nonlocal start
        if u.GetAncestor(u.WindowFromPoint(wt.POINT(*point)),2)!=hwnd:
            return False
        node=auto.ControlFromPoint(*point)
        for _ in range(6):
            if not node or node.ControlTypeName=="DocumentControl":
                break
            if matches(node.Name,goal) and valid():
                if node.ControlTypeName in ("HyperlinkControl","TreeItemControl","ButtonControl","ListItemControl") or node.AriaRole in ("link","treeitem","option","button"):
                    try:
                        pattern=node.GetPattern(auto.PatternId.InvokePattern)
                    except Exception:
                        pattern=None
                    if pattern:
                        pattern.Invoke()
                        return True
                    if not valid() or not u.SetCursorPos(*point):
                        return False
                    start=point
                    time.sleep(.1)
                    if not valid() or u.GetAncestor(u.WindowFromPoint(wt.POINT(*point)),2)!=hwnd:
                        return False
                    u.mouse_event(2,0,0,0,0)
                    u.mouse_event(4,0,0,0,0)
                    return True
            node=node.GetParentControl()
        return False
    context={}
    try:
        if valid():
            context=server_context(document(auto),valid)
    except Exception:
        pass
    status=follow(goal_steps(job["query"]),observe,activate,valid)
    if status=="missing" and choice_type=="channel":
        alternatives,choice_type=channel_choices(job["query"],candidates,context.get("names",[]))
    if status=="missing" and alternatives:
        context.update(options=alternatives,kind=choice_type)
    return json.dumps(dict(status=status,**context))
