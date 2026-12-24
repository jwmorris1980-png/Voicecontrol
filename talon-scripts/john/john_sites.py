import re
import json
import subprocess
import threading
from urllib.parse import urlencode
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from talon import Module, Context, actions, app, ui, cron
mod = Module()
mod.list("john_site", desc="Websites you can open by name")
ctx = Context()
sites = {
    "google news": "https://news.google.com", "the news": "https://news.google.com", "news": "https://news.google.com",
    "google": "https://www.google.com", "youtube": "https://www.youtube.com", "you tube": "https://www.youtube.com",
    "weather": "https://weather.com", "the weather": "https://weather.com",
    "amazon": "https://www.amazon.com", "reddit": "https://www.reddit.com", "wikipedia": "https://www.wikipedia.org",
    "google maps": "https://maps.google.com", "maps": "https://maps.google.com",
    "netflix": "https://www.netflix.com", "facebook": "https://www.facebook.com",
    "personal gmail": "https://mail.google.com", "my email": "https://mail.google.com",
    "google drive": "https://drive.google.com", "drive": "https://drive.google.com",
    "chat gpt website": "https://chatgpt.com", "claude website": "https://claude.ai",
    "espn": "https://www.espn.com", "sports": "https://www.espn.com",
    "best buy": "https://www.bestbuy.com", "steam store": "https://store.steampowered.com",
    "sf gate": "https://www.sfgate.com", "s f gate": "https://www.sfgate.com", "san francisco gate": "https://www.sfgate.com", "the san francisco gate": "https://www.sfgate.com", "s.f. gate": "https://www.sfgate.com",
    "sac bee": "https://www.sacbee.com", "sack bee": "https://www.sacbee.com", "sack be": "https://www.sacbee.com", "sac be": "https://www.sacbee.com", "sacramento bee": "https://www.sacbee.com", "sacramento be": "https://www.sacbee.com", "the sacramento bee": "https://www.sacbee.com", "the sac bee": "https://www.sacbee.com",
    "fidelity": "https://www.fidelity.com", "fidelity investments": "https://www.fidelity.com", "fidel ity": "https://www.fidelity.com",
    "messenger": "https://www.messenger.com", "passenger": "https://www.messenger.com", "facebook messenger": "https://www.messenger.com",
}
for alias in ("sacb", "sacbee", "sac b", "sack b", "s a c b", "sacramento b"):
    sites[alias] = sites["sac bee"]
ctx.lists["user.john_site"] = sites

destinations = {}
for name, url in sites.items():
    destinations.setdefault(url, name)
targets = {name:url for url,name in destinations.items()}
scrolls = {"scroll right":(480,0), "scroll left":(-480,0),
           "scroll down":(0,600), "scroll up":(0,-600),
           "scroll right a little":(120,0), "scroll left a little":(-120,0)}
apps = {"calculator":"calc.exe", "notepad":"notepad.exe", "paint":"mspaint.exe"}
choices = ["unclear", "find row upload", *targets, *scrolls, *apps]
pool = ThreadPoolExecutor(max_workers=1)
pending = None


worker = None
proposal = None
conversation = {}

def remember_server(name):
    if name and name!=conversation.get("server"):
        conversation.update(previous=conversation.get("server"),server=name)

def discord_turn(phrase, window, now):
    phrase=" ".join(phrase.casefold().strip(" .!?").split())
    c=conversation
    if c.get("window")!=window or now>=c.get("expires",0):
        c.clear()
    phrase=re.sub(r"^(?:(?:no|nope|actually|hey|okay|um|uh|please|just|could you|would you|can you|i want to|i need to|i'd like to|let's)[, ]+)+","",phrase)
    phrase=re.sub(r" (?:please|for me|real quick)$","",phrase)
    ordinal=re.fullmatch(r"(?:(?:choose|pick|open|try|use|go with) )?(?:the )?(first|second|third|one|two|three|1|2|3)(?: one| option)?",phrase)
    if ordinal:
        index=next(i for i,words in enumerate((("first","one","1"),("second","two","2"),("third","three","3"))) if ordinal[1] in words)
        if now>=c.get("option_expiry",0) or index>=len(c.get("options",[])):
            return ("expired","")
        name=c["options"][index]
        phrase="open "+c["kind"]+" "+name
        if c["kind"]=="server" and c.get("resume"):
            phrase+=" then open channel "+c["resume"]
    c.pop("options",None)
    phrase=re.sub(r"^(?:get me (?:over )?to|pull up|head (?:over )?to|jump (?:over )?to|go over to|bring me to|switch over to|let me see|take me over to) ","go to ",phrase)
    phrase=re.sub(r"^(?:find|where is|where's|look for|help me find) (?:the )?(.+? (?:server|channel)|(?:server|channel) .+)$",r"go to \1",phrase)
    phrase=re.sub(r"\b(server|channel) (?:called|named) ",r"\1 ",phrase)
    phrase=re.sub(r" (?:in|on) discord$","",phrase)
    phrase=re.sub(r"^go to (?:the )?(?:number )?(first|second|third) server$",lambda m:"server "+{"first":"1","second":"2","third":"3"}[m[1]],phrase)
    if phrase in ("show server names","show servers","show me my servers","label servers","list servers","show me the server names"):
        c.update(window=window,expires=now+180)
        return ("servers","")
    number=re.fullmatch(r"(?:(?:open|go to|click on) )?server (?:number )?(\d+)",phrase)
    if number:
        labels=c.get("labels",[])
        i=int(number[1])-1
        if not 0<=i<len(labels) or now>=c.get("label_expiry",0):
            c.update(window=window,expires=now+180)
            return ("servers","")
        phrase="open server "+labels[i]
    channel=c.get("channel")
    server=None
    if phrase=="try again":
        return ("discord",c["last"]) if c.get("last") else ("clarify","")
    if re.fullmatch(r"(?:(?:try|use|switch to|go to) )?(?:the |a )?(?:other|different|previous) server",phrase):
        if not channel:
            return ("clarify","")
        server=c.get("previous")
        if not server:
            c["awaiting"]=True
            return ("which","")
    elif phrase.startswith(("i meant ","on server ","use server ")):
        name=re.sub(r"^(?:i meant|on server|use server) (?:the )?| server$","",phrase)
        if c.get("awaiting") or "server" in phrase:
            server=name
        else:
            channel=name
    else:
        body=re.sub(r"^(?:click on|click|open|select|go to|switch to|take me to|bring up|show me) (?:the )?","",phrase)
        if body==phrase:
            return None
        pair=re.fullmatch(r"(?:server )?(.+?)(?: server)? (?:and then|then|and) (?:open|go to|click on|select) (?:the )?(?:channel )?(.+?)(?: channel)?",body)
        reverse=re.fullmatch(r"(?:channel )?(.+?)(?: channel)? (?:on|in) (?:the )?(.+?) server",body)
        if pair:
            server,channel=pair.groups()
        elif reverse:
            channel,server=reverse.groups()
        elif body.startswith("server ") or body.endswith(" server"):
            server=re.sub(r"^server | server$","",body)
            if not c.get("awaiting"):
                channel=None
        else:
            channel=re.sub(r"^(?:channel|room) | channel$","",body)
    query=" then ".join(x for x in (("open server "+server) if server else "",("open channel "+channel) if channel else "") if x)
    c.update(window=window,expires=now+180,channel=channel,last=query,awaiting=False)
    return ("discord",query)

browser_keys={"go back":"alt-left","back a page":"alt-left","previous page":"alt-left",
              "go forward":"alt-right","forward a page":"alt-right","next tab":"ctrl-tab",
              "previous tab":"ctrl-shift-tab","last tab":"ctrl-9","first tab":"ctrl-1",
              "refresh":"ctrl-r","reload":"ctrl-r","address bar":"ctrl-l",
              "zoom in":"ctrl-+","zoom out":"ctrl--","reset zoom":"ctrl-0"}

def browser_request(phrase):
    # Resolve destinations before considering controls in the foreground app.
    phrase=re.sub(r"[,?!]+"," ",phrase)
    phrase=" ".join(phrase.split())
    phrase=re.sub(r"^(?:hey computer |computer |hey |okay |um |uh |please |just |can you |could you |would you |will you |can we |let s |let's |i want to |i'd like to |i need to |go ahead and )+","",phrase)
    phrase=re.sub(r"(?: please| for me| right now| thanks| real quick| if you would)+$","",phrase)
    chrome=r"(?:(?:my |the )?(?:personal )?(?:google )?(?:chrome|crome|chrom|browser)(?: browser)?)"
    phrase=re.sub(r"^"+chrome+r" (?:and |then )?", "in chrome ",phrase)
    phrase=re.sub(r"^(?:i wanna|i want to|let me|i'd like to) (?:see|read|check|look at) ","go to ",phrase)
    phrase=re.sub(r"^(?:see|read|check|look at) ","go to ",phrase)
    phrase=re.sub(r"^(?:get|bring|pull) (.+?) up$",r"open \1",phrase)
    nav=r"(?:go(?: back| over)? to|get(?: me)?(?: back| over)? to|switch(?: back| over)? to|return to|head(?: over)? to|take me(?: back| over)? to|bring me to|navigate to|pull up|open(?: up)?|launch|start|fire up|bring up|show me|visit|check out|look at|load|goto)"
    explicit=bool(re.match(r"^(?:in|on|using) "+chrome+r" ",phrase) or re.match(r"^"+nav+" "+chrome+r" (?:and then |and |then |to )",phrase))
    phrase=re.sub(r"^(?:in|on|using) "+chrome+r" (?:and )?","",phrase)
    phrase=re.sub(r"^"+nav+" "+chrome+r" (?:and then |and |then |to )","",phrase)
    phrase=re.sub(r" (?:in|on|using|with) "+chrome+r"$","",phrase)
    if re.fullmatch(nav+" "+chrome,phrase):
        return ("focus_chrome","")
    control=re.sub(r"^(?:go to|switch to|take me to|open|show me) (?:the )?","",phrase)
    control=re.sub(r"^(?:the )?","",control)
    control=re.sub(r"^(refresh|reload) (?:this |the )?(?:page|tab)$",r"\1",control)
    if control in browser_keys and (ui.active_app().name or "").lower() in ("chrome","google chrome"):
        return ("browser_key",control)
    search=re.fullmatch(r"(?:search (?:google |the web |online )for|look up) (.+)",phrase)
    if search and not phrase.startswith("google chrome"):
        return ("site","https://www.google.com/search?"+urlencode({"q":search[1]}))
    if re.fullmatch(r"(?:open|click(?: on)?|go to|select|press) (?:this|that|it)(?: one| link| button)?",phrase):
        return ("pointer","")
    if explicit and not re.match(nav+" ",phrase):
        phrase="open "+phrase
    target=re.fullmatch(nav+r" (.+)",phrase)
    if not target:
        return None
    name=re.sub(r"^(?:the |my )+","",target[1])
    name=re.sub(r"(?: in a new tab| in another tab| website| homepage| home page| site| page)+$","",name)
    if name in ("new tab","a new tab","blank tab"):
        return ("focus_chrome","")
    aliases={"gmail":"personal gmail","g mail":"personal gmail","email":"personal gmail",
             "personal email":"personal gmail","google mail":"personal gmail",
             "sackbee":"sac bee","sacramento newspaper":"sac bee","bee newspaper":"sac bee"}
    if re.fullmatch(r"(?:san (?:francisco|fransisco|fran)|s ?f) ?(?:gate|gait|gates)(?: dot com| news| newspaper)?",name):
        name="sf gate"
    name=aliases.get(name,name)
    if name in sites:
        return ("site",sites[name])
    compact=re.sub(r"[\s.]+","",name)
    for label,url in sites.items():
        if compact==re.sub(r"[\s.]+","",label):
            return ("site",url)
    domain=re.sub(r"\s+dot\s+|\s*\.\s*",".",name)
    if re.fullmatch(r"(?:[a-z0-9][a-z0-9-]*\.)+(?:com|net|org|edu|gov|io|dev|app|co|us)",domain) and not any(word in domain for word in ("launchpad","viedu","schoolpathways")):
        return ("site","https://"+domain)
    return None

def screen_request(text):
    phrase = " ".join(text.lower().strip(" .?!").split())
    if re.search(r"\b(not|never|don't|dont|cancel|stop|send|delete|submit|purchase|pay|post|didn't|couldn't|tried)\b", phrase):
        return None
    destination=browser_request(phrase)
    if destination:
        return destination
    phrase = re.sub(r"^(?:(?:could|can|would|will) you |please |just |i (?:want|need) to |i'd like to )+", "", phrase)
    phrase = re.sub(r" (?:please|for me)$", "", phrase)
    phrase = re.sub(r"^(?:(?:hey|okay|um|uh|please|just|could you|would you|can you|will you|i want to|i need to|i'd like to|let's|go ahead and)[, ]+)+","",phrase)
    phrase = re.sub(r"^(?:bring me to|get me to|head over to|navigate to|pull up|bring up) ","go to ",phrase)
    phrase = re.sub(r"^go into ","open ",phrase)
    if re.fullmatch(r"(?:close|dismiss|get rid of|remove|stop|shut|clear) (?:the |that |this |a )?(?:side |floating |video |little |small )*(?:ad|add|video|advertisement|player|pop[ -]?up)(?: on (?:the )?(?:right |left )?side)?",phrase) and re.search(r"\b(side|video|floating|player)\b",phrase):
        return ("popup","side")
    if re.fullmatch(r"(?:(?:close(?: out of)?|dismiss|get rid of|remove|clear|shut) (?:this |that |the |a |an )?(?:pop[ -]?up|ad|add|advertisement|overlay)|(?:click|press|hit) (?:on )?(?:the |that )?(?:little |white )?(?:x|ex))",phrase):
        return ("popup","")
    discover=re.fullmatch(r"(?:help me find|figure out where|look for|search this screen for|find where|where do i|where can i|how do i) (.+)",phrase)
    if discover and not ("discord" in (ui.active_app().name or "").lower() and re.search(r"\b(server|channel)\b",phrase)):
        return ("explore",discover[1])
    if re.match(r"^(?:(?:open|go to) (?:personal )?gmail (?:and |then |and then )?)?(?:write|draft|compose)\b",phrase) and re.search(r"\b(?:letter|email|e mail)\b",phrase) and re.search(r"\b(?:letter|nice|warm|about|thanking|saying|gmail|tell|telling)\b",phrase):
        return ("letter",phrase)
    if re.fullmatch(r"(?:open|go to|switch to|bring up|take me to|pull up|get me to) (?:the )?dis ?cord",phrase):
        return ("focus_discord","")
    if "discord" in (ui.active_app().name or "").lower():
        turn=discord_turn(phrase,ui.active_window().id,time.monotonic())
        if turn:
            return turn
    if re.fullmatch(r"(?:(?:write|draft|compose|start) (?:me )?(?:an? |new )?)?(?:email|e mail|mail|message) (?:to )?(?:my )?(?:mom|mother|mum)",phrase):
        return ("mom","")
    if re.search(r"\b(?:email|message|mail) body\b|\bbody of (?:the |this |my |an? )?(?:email|message|mail)\b",phrase):
        return ("body","")
    if re.match(r"^(?:turn on|turn off|switch on|switch off|enable|disable|check|uncheck|focus|put (?:my|the) cursor in|click|press|choose|select|open|go to|take me to|switch to) ",phrase):
        if interpret(phrase):
            return None
        target=re.sub(r"^(?:go to|open|switch to|take me to) ","",phrase)
        if target in apps:
            return ("local_app",target)
        if target in ("zoom","claude","chatgpt","chat gpt"):
            return ("known_app",target.replace(" ",""))
        if not re.search(r"\b(?:upload|launchpad|submit|delete|send|post|purchase|pay)\b",phrase):
            return ("desktop",phrase)
    match=re.fullmatch(r"(?:click(?: on)?|point to|locate|find|show me where|move (?:my |the )?(?:mouse|pointer) to) (?:the )?(.+?)",phrase)
    if match and "upload" not in phrase:
        label=re.sub(r" (?:in discord|on discord|on this page|on the screen)$","",match[1])
        label=re.sub(r"^(?:channel|server|button|link) (?:called |named )?","",label)
        label=re.sub(r" (?:channel|button|link)$","",label)
        if label and label not in ("it","that","this"):
            return ("point",label)

screen_process = None
screen_future = None
screen_pool = ThreadPoolExecutor(max_workers=1)
def semantic_choice(line):
    start_model()
    worker.stdin.write(line+"\n")
    worker.stdin.flush()
    value=worker.stdout.readline().strip()
    return value if value.isdigit() else "0"

def exchange(process,job):
    process.stdin.write(json.dumps(dict(job,shared_model=True))+"\n")
    process.stdin.flush()
    while True:
        line=process.stdout.readline().strip()
        if not line.startswith("{"):
            return line
        choice=pool.submit(semantic_choice,line).result(timeout=55)
        if process.poll() is not None:
            return "changed"
        process.stdin.write(choice+"\n")
        process.stdin.flush()

def locate(kind,query,window):
    global screen_process
    if screen_process and screen_process.poll() is None:
        screen_process.terminate()
    home=Path.home()
    process=subprocess.Popen([str(home/"AppData/Local/Programs/Python/Python311/python.exe"),
        str(home/"Voicecontrol/helpers/visible_target.py")],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,
        creationflags=subprocess.CREATE_NO_WINDOW)
    screen_process=process
    try:
        if kind in ("desktop","explore","point"):
            timer=threading.Timer(60,process.kill)
            timer.start()
            try:
                return exchange(process,dict(kind=kind,query=query,window=window))
            finally:
                timer.cancel()
                if process.poll() is None:
                    process.terminate()
        if kind=="servers":
            process.stdin.write(json.dumps(dict(kind=kind,query=query,window=window)))
            process.stdin.close()
            return process.stdout.readline().strip()
        return process.communicate(json.dumps(dict(kind=kind,query=query,window=window)),timeout=55)[0].strip()
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
        return "unverified"

def make_letter(text):
    start_model()
    worker.stdin.write(json.dumps({"letter":text})+"\n")
    worker.stdin.flush()
    body=json.loads(worker.stdout.readline())
    if not body.startswith(("Hi Mom,","Hi there,")):
        raise ValueError("Invalid draft")
    return ("draft",body)

def test_stage(label,ticket=""):
    try:
        return actions.user.john_test_stage(label,ticket)
    except Exception:
        return ""

def run_screen(job):
    global pending, proposal, screen_future
    ticket=test_stage("route "+job[0])
    window=ui.active_window().id
    if job[0]=="popup" and (ui.active_app().name or "").lower() not in ("chrome","google chrome"):
        actions.key("escape")
        return
    if job[0]=="site":
        actions.user.john_personal_site(job[1])
        return
    if job[0]=="browser_key":
        if (ui.active_app().name or "").lower() in ("chrome","google chrome"):
            actions.key(browser_keys[job[1]])
        return
    if job[0]=="focus_chrome":
        actions.user.john_focus_chrome()
        return
    if job[0]=="known_app":
        actions.user.john_focus_app(job[1])
        return
    if job[0]=="local_app":
        dispatch(job[1])
        return
    if job[0]=="expired":
        app.notify("Discord","No current choices. Ask for a server or channel again.")
        return
    if job[0]=="focus_discord":
        actions.user.john_focus_app("discord")
        return
    if job[0] in ("which","clarify"):
        app.notify("Discord","Which server? Say I meant and its name." if job[0]=="which" else "Which channel should I open?")
        return
    if job[0]=="letter":
        proposal=None
        pending=(pool.submit(make_letter,job[1]),window,time.monotonic()+90,ticket)
        app.notify("Talon","Writing your draft locally…")
        cron.after("100ms",finish)
        return
    if job[0]=="mom":
        actions.user.john_personal_site("https://mail.google.com/mail/u/0/?view=cm&fs=1&tf=1")
    if screen_future and not screen_future.done():
        test_stage("previous search busy",ticket)
        app.notify("Talon","Still searching. Say cancel that to stop.")
        return
    future=screen_future=screen_pool.submit(locate,*job,window)
    def report():
        if not future.done():
            cron.after("100ms",report)
            return
        messages={"pointed":"Pointer ready. Say click if correct.",
                  "dismissed":"The pop-up close button disappeared.",
                  "escape":"No clear close button. Tried Escape.",
                  "verified":"Windows confirmed the control state or a change on screen.",
                  "missing":"No matching control found. Try a visible label.",
                  "opened":"Discord selection verified.",
                  "unverified":"I couldn't verify the selection. Stopped.",
                  "unsafe":"Stopped. This request needs manual review.",
                  "focused":"Message body focused. Dictate now.",
                  "ambiguous":"Multiple matches. Use a longer label.",
                  "focus":"Focus the page or Discord first.",
                  "changed":"Screen or pointer changed. Try again.",
                  "mom":"Choose the correct Mom suggestion before dictating.",
                  "recipient":"Choose Mom in the To field. Then say email body."}
        if future.cancelled():
            test_stage("cancelled",ticket)
            return
        result="" if future.exception() else future.result()
        if ticket:
            code=json.loads(result).get("status") if result.startswith("{") else result
            test_stage("result "+code if code in messages or code=="labels" else "helper failed",ticket)
        if job[0] in ("discord","servers") and result.startswith("{"):
            info=json.loads(result)
            result=info["status"]
            if conversation.get("window")==window:
                remember_server(info.get("server"))
                if info.get("options"):
                    resume=conversation.get("channel") if job[1].startswith("open server ") else None
                    conversation.update(options=info["options"],kind=info["kind"],resume=resume,
                                        option_expiry=time.monotonic()+35)
                    labels="   ".join(f"{i}. {name}" for i,name in enumerate(info["options"],1))
                    app.notify("Which "+info["kind"]+"? Say the first one, for example.",labels)
                    return
                if result=="labels":
                    conversation.update(labels=info["names"],label_expiry=time.monotonic()+30)
                    return
                server=re.match(r"open server (.+?)(?: then |$)",job[1])
                if result=="opened" and server:
                    remember_server(server[1])
        app.notify("Talon",messages.get(result,"Couldn't confirm the field or label." if job[0]!="mom" else messages["recipient"]))
    cron.after("100ms",report)

def start_model():
    global worker
    home = Path.home()
    if worker is not None and worker.poll() is None:
        return
    worker = subprocess.Popen([str(home / "AppData/Local/Programs/Python/Python311/python.exe"),
        str(home / "Voicecontrol/helpers/local_intent.py")],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        text=True, creationflags=subprocess.CREATE_NO_WINDOW)

def infer(text):
    start_model()
    worker.stdin.write(json.dumps(dict(request=text, choices=choices))+"\n")
    worker.stdin.flush()
    return worker.stdout.readline().strip()

pool.submit(start_model)


def dispatch(answer):
    if isinstance(answer,tuple) and answer[0]=="draft":
        params=urlencode({"view":"cm","fs":"1","su":"Thinking of you","body":answer[1]})
        actions.user.john_personal_site("https://mail.google.com/mail/u/0/?"+params)
        app.notify("Talon","Review the draft and choose the recipient. Nothing sent.")
    elif answer in targets:
        actions.user.john_personal_site(targets[answer])
    elif answer in scrolls:
        x,y = scrolls[answer]
        actions.mouse_scroll(x=x,y=y)
    elif answer == "find row upload":
        actions.user.john_seek_upload()
    elif answer in apps:
        subprocess.Popen([str(Path("C:/Windows/System32") / apps[answer])])
    else:
        app.notify("Talon", "I couldn't identify a single supported action.")


def finish():
    global pending, proposal
    if not pending:
        return
    future, window, deadline, ticket = pending
    if (not actions.speech.enabled() or time.monotonic() > deadline or
            not ui.active_window() or ui.active_window().id != window or
            (Path.home() / "Voicecontrol/talon-manual-pause.flag").exists()):
        pending = None
        future.cancel()
        if ticket:
            test_stage("model expired or interrupted",ticket)
    elif future.done():
        pending = None
        try:
            answer = future.result()
            if ticket:
                test_stage("model no match" if answer=="unclear" else "model suggested action",ticket)
            if isinstance(answer,tuple) and answer[0]=="draft":
                proposal=(answer,window,time.monotonic()+60)
                app.notify("Say do that to open in Gmail, or cancel that",answer[1])
            elif answer in choices and answer != "unclear":
                proposal = (answer, window, time.monotonic()+15)
                label = "Scroll right if needed and point to Upload" if answer == "find row upload" else answer
                app.notify("Talon suggests " + label, "Say do that or cancel that within 15 seconds.")
            else:
                app.notify("Talon", "I couldn't identify a supported action.")
        except Exception:
            if ticket:
                test_stage("model failed",ticket)
            app.notify("Talon", "Local model unavailable.")
    else:
        cron.after("100ms", finish)


def interpret(text):
    phrase = " ".join(re.findall(r"[a-z0-9]+", text.lower()))
    phrase = re.sub(r"\b(um+|uh+|please|okay|hey|just|actually|thanks)\b", "", phrase)
    phrase = " ".join(phrase.split())
    phrase = re.sub(r"^(?:(?:can|could|would|will) you |(?:i want|i need|i d like|i would like|let s) (?:to )?|go ahead and )+", "", phrase)
    phrase = re.sub(r" (?:for me|thank you|right now)$", "", phrase)
    nav = re.fullmatch(r"(?:go (?:over )?to|go to the|goto|take me to|get me to|bring me to|navigate to|open(?: up)?|pull up|bring up|show me|look at|check out|read|visit) (.+)", phrase)
    if nav:
        name = re.sub(r"^(?:the |my )", "", nav[1])
        name = re.sub(r" (?:website|site|page|in chrome|in a new tab)$", "", name)
        url = sites.get(name) or sites.get(nav[1])
        if url:
            return "site", url
    if re.fullmatch(r"(?:find|show me|locate|point (?:me )?to|move (?:the mouse )?to) (?:the )?(?:row upload|upload(?: button)?(?: (?:on|in|for) this row)?)", phrase):
        return "upload", None
    scroll = re.fullmatch(r"(?:scroll|slide|move) (?:over )?(?:to the )?(left|right|over)(?: (a little|a bit|more|a lot))?", phrase)
    if scroll:
        size = {None:480, "a little":120, "a bit":120, "more":1200, "a lot":1200}[scroll[2]]
        return "scroll", -size if scroll[1] == "left" else size
    return None


@mod.action_class
class Requests:
    def john_accept_plan(accept: bool):
        """Accept or discard the most recent suggestion."""
        global proposal, pending
        plan, proposal, pending = proposal, None, None
        if not accept:
            conversation.clear()
            if screen_future:
                screen_future.cancel()
            if screen_process and screen_process.poll() is None:
                screen_process.terminate()
            actions.user.john_stop_seek()
        elif (plan and time.monotonic()<plan[2] and ui.active_window()
              and ui.active_window().id == plan[1] and actions.speech.enabled()
              and not (Path.home() / "Voicecontrol/talon-manual-pause.flag").exists()):
            dispatch(plan[0])
        else:
            app.notify("Talon", "No current suggestion.")

    def john_reason(text: str):
        """Interpret conversational speech with local Qwen."""
        global pending, proposal
        proposal = None
        if pending:
            pending[0].cancel()
            pending = None
        if not text.strip() or len(text)>500 or not ui.active_window():
            return
        if actions.user.john_request(text):
            return
        if re.search(r"\b(cancel|stop|never|not|don't|dont|didn't|couldn't|submit|delete|send)\b", text.lower()):
            test_stage("request blocked")
            app.notify("Talon", "No action taken.")
            return
        ticket=test_stage("local model fallback")
        app.notify("Talon", "Thinking locally…")
        pending = (pool.submit(infer,text), ui.active_window().id, time.monotonic()+60,ticket)
        cron.after("100ms", finish)

    def john_request(text: str) -> bool:
        """Resolve a spoken request locally without guessing a destination."""
        screen = screen_request(text)
        if screen:
            run_screen(screen)
            return True
        result = interpret(text)
        if not result:
            return False
        kind, value = result
        test_stage("route "+kind)
        if kind == "site":
            actions.user.john_personal_site(value)
        elif kind == "scroll":
            actions.user.john_horizontal_scroll(value)
        else:
            actions.user.john_find_row_upload()
        return True
