from test_interface_loop import s,t
from unittest.mock import Mock
import desktop_actions as desktop
samples={
"focus_chrome":["Open Chrome","Hey, can you bring up Google Chrome for me?","go back to my browser","fire up chrome","could you please take me back to chrome","open a new tab"],
"gmail":["go to Gmail","open up my G mail","Chrome and open Gmail","Can you open chrome and then go to Gmail","in Google Chrome pull up my personal email","take me to gmail in a new tab","bring up Gmail for me please"],
"bee":["Go to SACB","open the sac bee in Chrome","take me to the Sacramento newspaper","Go back to the Sacramento Bee","in chrome open sacbee","let's go over to sack bee"],
"youtube":["could you get me to YouTube","go to chrome and open You Tube","let's go to youtube in chrome","switch back to youtube","open chrome to youtube"],
"pointer":["open this","click on that link","open that one","go to it"]}
samples["gmail"].extend(["Get Gmail up","let me see my email"])
urls={"gmail":"https://mail.google.com","bee":"https://www.sacbee.com","youtube":"https://www.youtube.com"}
count=0
for name in ["Discord","Google Chrome","Notepad"]:
    t.ui.active_app.return_value.name=name
    for kind,phrases in samples.items():
        for phrase in phrases:
            result=s.screen_request(phrase)
            expected=("site",urls[kind]) if kind in urls else (kind,"")
            assert result==expected,(phrase,result,expected)
            count+=1
    assert s.screen_request("don't open YouTube") is None
    assert s.screen_request("open example dot com")==("site","https://example.com")
    assert s.screen_request("open gmail and write a nice letter to my mom")[0]=="letter"
t.ui.active_app.return_value.name="Google Chrome"
assert s.screen_request("go to preferences")==("desktop","go to preferences")
assert s.screen_request("could you refresh this page")==("browser_key","refresh")
assert s.screen_request("please switch to the next tab")==("browser_key","next tab")
assert s.screen_request("open that link")==("pointer","")
assert s.screen_request("search google for bird watching")==("site","https://www.google.com/search?q=bird+watching")
fake=Mock()
node=fake.ControlFromPoint.return_value
node.ControlTypeName="HyperlinkControl"
node.Name="Local News"
node.IsPassword=False
node.IsEnabled=True
assert desktop.pointed_item(fake,(0,0))[0]=="local news"
node.Name="Send"
assert desktop.pointed_item(fake,(0,0)) is None
print("Passed",count,"navigation cases plus pointer and guard tests")
