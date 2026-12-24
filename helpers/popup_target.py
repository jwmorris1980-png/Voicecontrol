"""Dismiss a single page overlay. Never use browser title-bar coordinates."""
import ctypes
import re
import time
from collections import deque
from visible_target import document, cursor, u, wt, Path

def side_cross(image):
    """An isolated dark X above the top right edge of a video on a light page."""
    import cv2 as cv
    import numpy as np
    gray=np.asarray(image.convert("L"))
    h,w=gray.shape
    _,_,stats,_=cv.connectedComponentsWithStats((gray<222).astype(np.uint8))
    edges=cv.Canny(gray,40,100)
    hits=[]
    for x,y,a,b,area in stats[1:]:
        if not (8<=a<=36 and abs(a-b)<=2 and .16*a*b<area<.68*a*b):
            continue
        cx,cy=int(x+a//2),int(y+b//2)
        if x<4 or y<4 or x+a+4>w or cy+6*a>=h or cx<9*a:continue
        tile=gray[y-3:y+b+3,x-3:x+a+3]
        ring=tile.copy()
        ring[3:-3,3:-3]=255
        if np.count_nonzero(ring<224)>1:continue
        patch=cv.resize(gray[y:y+b,x:x+a],(21,21),interpolation=cv.INTER_LINEAR)
        yy,xx=np.mgrid[-10:11,-10:11]
        diagonal=abs(abs(xx)-abs(yy))
        if patch[diagonal<=1].mean()>205 or patch[diagonal>=6].mean()<240:continue
        # Require both video borders to meet just below this specific icon.
        for top in range(y+b+1,cy+2*a):
            if np.count_nonzero(edges[top,cx-8*a:cx])<4*a:continue
            if np.max(np.count_nonzero(edges[top:top+5*a,cx-a:cx+2*a],axis=0))>=2*a:
                hits.append((cx,cy))
                break
    return hits[0] if len(hits)==1 else None

def cross(image):
    import cv2 as cv
    import numpy as np
    gray=np.asarray(image.convert("L"))
    h,w=gray.shape
    edges=cv.Canny(gray,50,140)
    # A close icon must sit inside the upper-right corner of a bounded panel.
    def lines(src):
        joined=cv.morphologyEx(src,cv.MORPH_CLOSE,np.ones((1,13),np.uint8))
        opened=cv.morphologyEx(joined,cv.MORPH_OPEN,np.ones((1,55),np.uint8))
        return np.where(np.count_nonzero(opened,axis=1)>=120)[0]
    rows=lines(edges)
    cols=lines(edges.T)
    peaks=[]
    for top in rows:
        if top<4 or top>h*.6: continue
        for right in cols:
            if right<w*.5 or right>w-4: continue
            if not np.any((cols<right-170)&(cols<w*.5)): continue
            if not np.any(rows>top+130): continue
            if np.mean(edges[top,right-150:right])<130: continue
            if np.mean(edges[top:top+150,right])<120: continue
            if any(abs(right-x)<6 and abs(top-y)<6 for x,y in peaks): continue
            peaks.append((right,top))
    hits=[]
    for right,top in peaks[:40]:
        roi=gray[top:top+95,right-95:right]
        for size in range(9,34):
            mid=(size-1)/2
            for thickness in (.22,.33,.42):
                y,x=np.mgrid[:size,:size]-mid
                template=((abs(abs(x)-abs(y))<=size*thickness) & (abs(x)+abs(y)<size*.84)).astype(np.uint8)*255
                response=cv.matchTemplate(roi,template,cv.TM_CCOEFF_NORMED)
                _,score,_,(dx,dy)=cv.minMaxLoc(abs(response))
                if score<(.735 if size<=10 else .76): continue
                part=roi[dy:dy+size,dx:dx+size]
                fg=part[template>0]
                if fg.std()>44 or abs(fg.mean()-part[template==0].mean())<45: continue
                cx,cy=right-95+dx+mid,top+dy+mid
                if abs((right-cx)-(cy-top))>max(18,size): continue
                if right-cx<size*.7 or cy-top<size*.7: continue
                hits.append((score,(int(cx),int(cy))))
    if not hits:return None
    best=max(hits)[1]
    if any(abs(x-best[0])+abs(y-best[1])>8 for _,(x,y) in hits):return None
    return best

def close_buttons(root,valid):
    todo=deque([(root,False)])
    end=time.monotonic()+2
    found=[]
    while todo and valid():
        if time.monotonic()>end:return []
        node,dialog=todo.popleft()
        if node.IsOffscreen:continue
        role=(node.AriaRole or "").lower()
        dialog=dialog or role in ("dialog","alertdialog")
        if node.ControlTypeName=="ButtonControl" or role=="button":
            name=" ".join(node.Name.lower().split())
            if re.fullmatch(r"(?:close|dismiss) (?:this )?(?:ad|advertisement|popup|pop-up|pop up|overlay|dialog|modal)",name) or (dialog and name in ("close","dismiss","x","×","no thanks")):
                found.append(node)
        elif node.ControlTypeName not in ("TextControl","EditControl","ImageControl"):
            todo.extend((child,dialog) for child in node.GetChildren())
    return found

def run(job,auto):
    from PIL import ImageGrab
    hwnd=job["window"]
    start=cursor()
    def valid():
        return u.GetForegroundWindow()==hwnd and cursor()==start and not (Path.home()/"Voicecontrol/talon-manual-pause.flag").exists()
    def owned(pt):
        return u.GetAncestor(u.WindowFromPoint(wt.POINT(*pt)),2)==hwnd
    if not valid():return "changed"
    root=document(auto)
    if not root:return "focus"
    side=job.get("query")=="side"
    nodes=[] if side else close_buttons(root,valid)
    if not valid():return "changed"
    if len(nodes)>1:return "ambiguous"
    if nodes:
        node=nodes[0]
        r=node.BoundingRectangle
        if not owned(((r.left+r.right)//2,(r.top+r.bottom)//2)):return "changed"
        p=node.GetPattern(auto.PatternId.InvokePattern)
        if p and valid():
            p.Invoke()
            time.sleep(.4)
            if not valid():return "changed"
            try:
                return "dismissed" if node.IsOffscreen else "unverified"
            except Exception:
                return "dismissed"
    r=root.BoundingRectangle
    win=wt.RECT()
    u.GetWindowRect(wt.HWND(hwnd),ctypes.byref(win))
    box=(max(r.left,win.left),max(r.top,win.top),min(r.right,win.right),min(r.bottom,win.bottom))
    if box[2]-box[0]<200 or box[3]-box[1]<180:return "missing"
    def grab():return ImageGrab.grab(bbox=box,all_screens=True)
    frame=grab()
    detect=side_cross if side else cross
    hit=detect(frame)
    if not hit and not side:
        detect=side_cross
        hit=detect(frame)
    if not valid():return "changed"
    if not hit:
        auto.SendKeys("{Esc}")
        return "escape"
    point=(box[0]+hit[0],box[1]+hit[1])
    if not owned(point) or detect(grab())!=hit or not valid():return "changed"
    if not u.SetCursorPos(*point):return "changed"
    start=point
    if not valid() or not owned(point):return "changed"
    u.mouse_event(2,0,0,0,0)
    u.mouse_event(4,0,0,0,0)
    time.sleep(.5)
    if not valid():return "changed"
    return "dismissed" if detect(grab()) is None else "unverified"
