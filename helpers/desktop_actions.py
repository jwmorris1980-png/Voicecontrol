"""Bounded foreground UI Automation actions. Model output only selects a control."""
import re
import time
from collections import deque
from visible_target import norm, rank, document, u, wt, Path

BLOCK = re.compile(r"\b(send|submit|publish|pay|purchase|buy|order|delete|erase|remove|uninstall|format|transfer|share|invite|post|upload|allow|authorize|install|reset|confirm|accept|password|admin|run|execute|close|discard|sign out|shutdown|shut down)\b")
KINDS = {"ButtonControl","MenuItemControl","CheckBoxControl","RadioButtonControl",
         "EditControl","ComboBoxControl","TreeItemControl","ListItemControl",
         "HyperlinkControl","TabItemControl","SplitButtonControl"}

def steps(text):
    if BLOCK.search(norm(text)) or re.search(r"\b(not|never|dont|don t|cancel|stop)\b", norm(text)):
        return []
    parts=re.split(r"\s+(?:and then|then|and)\s+(?=(?:open|go|click|press|choose|select|turn|enable|disable|focus|put|check|uncheck|switch|take|show|find)\b)",text.lower())
    return parts if len(parts)<=5 else []

def parse(part):
    phrase=norm(part)
    verb=re.match(r"^(?:please )?(turn on|turn off|enable|disable|check|uncheck|switch on|switch off|focus|put the cursor in|put my cursor in|click on|click|press|open|choose|select|go to|take me to|switch to|show me|find) (?:the )?(.+)$",phrase)
    if not verb:
        return "find",phrase
    op,label=verb.groups()
    label=re.sub(r" (?:button|field|box|tab|checkbox|for me)$","",label)
    if op in ("turn on","enable","check","switch on"):
        return "on",label
    if op in ("turn off","disable","uncheck","switch off"):
        return "off",label
    if "cursor" in op or op=="focus":
        return "focus",label
    return ("find" if op=="find" else "activate"),label

def snapshot(root,valid):
    nodes=[]
    todo=deque([root])
    end=time.monotonic()+4
    while todo:
        if not valid() or time.monotonic()>end or len(nodes)>350:
            return []
        item=todo.popleft()
        kind=item.ControlTypeName
        if kind in ("TitleBarControl","ImageControl","TextControl") or item.IsOffscreen:
            continue
        if kind in KINDS and item.IsEnabled and not item.IsPassword:
            name=norm(item.Name)
            rect=item.BoundingRectangle
            if name and len(name)<90 and rect.right>rect.left and rect.bottom>rect.top:
                nodes.append((name,kind,item))
        if kind not in ("EditControl","ButtonControl","CheckBoxControl"):
            todo.extend(item.GetChildren())
    return nodes

def choose(label,nodes):
    exact=[n for n in nodes if rank(label,n[0])>=2]
    if exact:
        return (exact[0],True) if len(exact)==1 else (None,False)
    if not nodes:
        return None,False
    from goal_search import reason
    options=[n[0] for n in nodes[:65]]
    i=reason(label,options)-1
    if 0<=i<len(options) and sum(n[0]==options[i] for n in nodes)==1:
        return nodes[i],False
    return None,False

def run_steps(text,read,valid,perform):
    parts=steps(text)
    if not parts:
        return "unsafe"
    for index,part in enumerate(parts):
        if not valid():
            return "changed"
        op,label=parse(part)
        nodes=read()
        item,exact=choose(label,nodes)
        if not item:
            return "ambiguous" if sum(rank(label,n[0])>=2 for n in nodes)>1 else "missing"
        if not valid():
            return "changed"
        result=perform(item,op,exact,valid)
        if result!="verified":
            return result
    return "verified"

def perform(auto,item,op,exact,valid,owns,read):
    name,kind,node=item
    def current():
        return valid() and not node.IsOffscreen and node.IsEnabled and norm(node.Name)==name
    if not current():
        return "changed"
    r=node.BoundingRectangle
    point=((r.left+r.right)//2,(r.top+r.bottom)//2)
    if not owns(point):
        return "changed"
    if op=="find" or BLOCK.search(name) or (not exact and (kind not in ("EditControl","CheckBoxControl","TabItemControl") or
            kind=="CheckBoxControl" and op not in ("on","off"))):
        return "pointed" if current() and u.SetCursorPos(*point) else "changed"
    def pattern(pid):
        try:
            return node.GetPattern(pid)
        except Exception:
            return None
    def verified(test):
        for _ in range(12):
            if not valid():
                return "changed"
            if test():
                return "verified"
            time.sleep(.1)
        return "unverified"
    if op in ("on","off") or kind=="CheckBoxControl":
        p=pattern(auto.PatternId.TogglePattern)
        if not p or p.ToggleState not in (0,1):
            return "missing"
        desired=int(op=="on") if op in ("on","off") else 1-p.ToggleState
        if p.ToggleState!=desired and current():
            p.Toggle()
        return verified(lambda:p.ToggleState==desired)
    if kind=="EditControl" or op=="focus":
        if not current():
            return "changed"
        node.SetFocus()
        return verified(lambda:node.HasKeyboardFocus)
    p=pattern(auto.PatternId.SelectionItemPattern)
    if p and current():
        p.Select()
        return verified(lambda:p.IsSelected)
    p=pattern(auto.PatternId.ExpandCollapsePattern)
    if p and p.ExpandCollapseState==0 and current():
        p.Expand()
        return verified(lambda:p.ExpandCollapseState==1)
    p=pattern(auto.PatternId.InvokePattern)
    if not p or not current():
        return "pointed" if current() and u.SetCursorPos(*point) else "changed"
    before={(a,b) for a,b,_ in read()}
    if not current():
        return "changed"
    p.Invoke()
    time.sleep(.25)
    return verified(lambda:bool({(a,b) for a,b,_ in read()}-before))

def pointed_item(auto,point):
    node=auto.ControlFromPoint(*point)
    for _ in range(7):
        if not node or node.ControlTypeName in ("WindowControl","DocumentControl","TabControl","TabItemControl","TitleBarControl"):
            return None
        if node.ControlTypeName in KINDS and not node.IsPassword and node.IsEnabled:
            name=norm(node.Name)
            if not name or BLOCK.search(name):
                return None
            return name,node.ControlTypeName,node
        node=node.GetParentControl()

def run(job,auto):
    import ctypes,psutil
    hwnd=job["window"]
    def valid():
        return u.GetForegroundWindow()==hwnd and not (Path.home()/"Voicecontrol/talon-manual-pause.flag").exists()
    if not valid():
        return "changed"
    pid=wt.DWORD()
    u.GetWindowThreadProcessId(wt.HWND(hwnd),ctypes.byref(pid))
    browser=psutil.Process(pid.value).name().lower() in ("chrome.exe","msedge.exe","firefox.exe","brave.exe")
    def read():
        if not valid():
            return []
        root=document(auto) if browser else auto.ControlFromHandle(hwnd)
        return snapshot(root,valid) if root else []
    def owns(point):
        return u.GetAncestor(u.WindowFromPoint(wt.POINT(*point)),2)==hwnd
    if job["kind"]=="pointer":
        point=cursor()
        if not valid() or not owns(point):
            return "changed"
        item=pointed_item(auto,point)
        if not item or item[1] not in ("ButtonControl","HyperlinkControl","ListItemControl","TreeItemControl","MenuItemControl","EditControl"):
            return "unsafe"
        return perform(auto,item,"activate",True,lambda:valid() and cursor()==point,owns,read)
    return run_steps(job["query"],read,valid,lambda *args:perform(auto,*args,owns,read))
