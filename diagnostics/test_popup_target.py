from test_interface_loop import s,t
import popup_target as p
from PIL import Image,ImageDraw,ImageOps,ImageGrab
from unittest.mock import Mock,patch
from types import SimpleNamespace as S
import sys
for text in ["go to San Francisco Gate","open S F Gate","take me to the San Francisco Gait","pull up SF Gate","get me to san francisco gates","go to san francisco gate dot com"]:
    assert s.screen_request(text)==("site","https://www.sfgate.com"),text
for text in ["close a pop-up","please close the popup","get rid of that ad","click the little X","could you dismiss this pop up please"]:
    assert s.screen_request(text)==("popup",""),text
print("Navigation and dismissal phrases passed")
plain=Image.new("RGB",(872,767),"gray")
d=ImageDraw.Draw(plain)
d.rectangle((126,87,750,711),fill="white",outline="black")
d.rectangle((319,630,560,677),fill="navy")
d.text((342,650),"Explore Plan Options",fill="white")
assert p.cross(plain) is None
if len(sys.argv)>1:
    a=Image.open(sys.argv[1])
    for scale in (.75,1,1.25,1.5):
        b=a.resize(tuple(round(i*scale) for i in a.size))
        for dx,dy in [(0,0),(200,80)]:
            hit=p.cross(ImageOps.expand(b,(dx,dy,dx,dy),fill="gray"))
            assert hit and abs(hit[0]-711*scale-dx)<2 and abs(hit[1]-126*scale-dy)<2,(scale,hit)
    with patch.object(p,"u") as u,patch.object(p,"cursor",side_effect=lambda:u.pos),patch.object(p,"document") as doc,patch.object(p,"close_buttons",return_value=[]),patch.object(p.Path,"exists",return_value=False),patch.object(ImageGrab,"grab",side_effect=[a,a,plain]),patch.object(p.time,"sleep"):
        doc.return_value.BoundingRectangle=S(left=0,right=872,top=0,bottom=767)
        u.GetForegroundWindow.return_value=u.GetAncestor.return_value=555
        def rect(hwnd,ptr):
            ptr._obj.right=872
            ptr._obj.bottom=767
        u.GetWindowRect.side_effect=rect
        u.pos=(20,20)
        def move(x,y):
            u.pos=(x,y)
            return True
        u.SetCursorPos.side_effect=move
        assert p.run({"window":555},Mock())=="dismissed"
        assert u.pos==(711,126) and u.mouse_event.call_count==2
    print("Eight image cases, negative control and simulated click passed")
if len(sys.argv)>2:
    a=Image.open(sys.argv[2])
    for phrase in ("close the side ad","close that video","get rid of this pop up on the side"):
        assert s.screen_request(phrase)==("popup","side")
    for scale in (.75,1,1.25,1.5):
        b=a.resize(tuple(round(i*scale) for i in a.size))
        for dx,dy in [(0,0),(720,350)]:
            x,y=p.side_cross(ImageOps.expand(b,(dx,dy,10,30),fill="white"))
            assert abs(x-524*scale-dx)<2 and abs(y-38*scale-dy)<2
    assert p.side_cross(a.crop((0,52,a.width,a.height))) is None
    for query in ("side",""):
        with patch.object(p,"u") as u,patch.object(p,"cursor",side_effect=lambda:u.pos),patch.object(p,"document") as doc,patch.object(p,"close_buttons",return_value=[]),patch.object(p.Path,"exists",return_value=False),patch.object(ImageGrab,"grab",side_effect=[a,a,plain]),patch.object(p.time,"sleep"):
            doc.return_value.BoundingRectangle=S(left=0,right=567,top=0,bottom=307)
            u.GetForegroundWindow.return_value=u.GetAncestor.return_value=555
            u.GetWindowRect.side_effect=rect
            u.pos=(20,20)
            u.SetCursorPos.side_effect=move
            assert p.run({"window":555,"query":query},Mock())=="dismissed"
            assert u.pos==(524,38) and u.mouse_event.call_count==2
    print("Side ad tests passed")
