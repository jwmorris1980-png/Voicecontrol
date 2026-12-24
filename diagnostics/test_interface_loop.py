"""Isolated regression tests. No live desktop or browser calls."""
import sys
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace as S
from urllib.parse import parse_qs,urlparse
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/p) for p in ("helpers","talon-scripts/john")]
import interface_loop as loop
t=Mock()
t.Module=lambda:S(action_class=lambda c:c,list=Mock())
t.Context=lambda:S(lists={})
t.ui.active_app.return_value.name="Discord"
with patch.dict(sys.modules,{"talon":t}),patch("concurrent.futures.ThreadPoolExecutor.submit"):
    import john_sites as s

job=s.screen_request("Could you click on the Games server and then open the General channel")
assert job[0]=="discord"
steps=loop.goal_steps(job[1])
assert steps==["games","general"],steps
visited=[]
def observe(goal,verify=False):
    if verify:
        return "selected" if visited[-1]==goal else None
    assert goal==steps[len(visited)]
    return (50,60)
def activate(point,goal):
    visited.append(goal)
    return True
assert loop.follow(steps,observe,activate,lambda:True,lambda _:None)=="opened"
assert visited==steps
for status in ("ambiguous",None):
    assert loop.follow(steps,lambda g:status,activate,lambda:True) in ("ambiguous","missing")
assert loop.follow(steps,observe,activate,lambda:False)=="changed"
assert visited==steps
visited.clear()
assert loop.follow(steps,lambda *args:(50,60),activate,lambda:True,lambda _:None)=="unverified"
assert visited==["games"]
assert loop.goal_steps("click delete")==[]
assert s.screen_request("find general")==("point","general")
assert s.screen_request("open gmail and write a nice letter to my mom")[0]=="letter"
body="Hi Mom,\n\nI wanted to say thank you for always listening. How are you?"
s.dispatch(("draft",body))
params=parse_qs(urlparse(t.actions.user.john_personal_site.call_args.args[0]).query)
assert params["body"]==[body] and "to" not in params and params["view"]==["cm"]
print("Passed navigation, ambiguity, cancellation, failed verification and Gmail draft tests")
from goal_search import explore
assert s.screen_request("where can I change alerts")==("explore","change alerts")
events=[]
def snapshot():
    return [("notifications",(20,40),True)] if not events else [("alert sounds",(80,95),False)]
def act(item,expand):
    events.append((item[0],expand))
    return True
assert explore("alert sounds",snapshot,lambda *_:1,act,lambda:True,lambda _:None)=="pointed"
assert events==[("notifications",True),("alert sounds",False)]
assert explore("unknown",snapshot,lambda *_:0,act,lambda:True)=="missing"
print("Passed adaptive discovery and re-scan")
def icon(name,selected=False):
    return S(ControlTypeName="TreeItemControl",Name=name,IsOffscreen=False,AriaRole="treeitem",AriaProperties="selected=true" if selected else "",GetChildren=lambda:[])
sidebar=S(Name="Servers sidebar",ControlTypeName="TreeControl",IsOffscreen=False,AriaRole="tree",GetChildren=lambda:[icon("Games",True),icon("Unread messages, Book Club"),icon("Direct Messages")])
context=loop.server_context(sidebar,lambda:True)
assert context=={"server":"games","names":["games","book club"]},context
s.conversation.clear()
turn=lambda text:s.discord_turn(text,123,100)
assert turn("show server names")==("servers","")
s.conversation.update(labels=context["names"],label_expiry=130)
s.remember_server(context["server"])
assert turn("server 2")==("discord","open server book club")
s.remember_server("book club")
assert turn("go to general")==("discord","open channel general")
assert turn("no, the other server")==("discord","open server games then open channel general")
assert s.discord_turn("the other server",123,500)==("clarify","")
turn("go to general")
assert turn("the other server")==("which","")
assert turn("i meant games")==("discord","open server games then open channel general")
print("Passed server icons, spoken numbers, corrections, clarification and expiry")
s.conversation.clear()
assert turn("hey could you just get me over to the server called Book Club please")==("discord","open server book club")
assert turn("let's jump to the general channel")==("discord","open channel general")
assert turn("where's the games server")==("discord","open server games")
assert loop.suggestions("genral",["general","welcome"])==["general"]
assert set(loop.suggestions("games",["Games Night","Games Without Number","Other"]))=={"games night","games without number"}
assert loop.suggestions("weather",["general","welcome"])==[]
s.conversation.update(options=["games night","games without number"],kind="server",resume="general",option_expiry=120)
assert turn("go with the second one")==("discord","open server games without number then open channel general")
assert turn("the second one")==("expired","")
print("Passed conversational requests, partial names, misspellings and choice follow-ups")
assert loop.channel_choices("open server games then open channel genral",["general"],["general games"])==(["general"],"channel")
assert loop.channel_choices("open channel games",[],["games night"])==(["games night"],"server")
print("Passed channel suggestions after a server change")
