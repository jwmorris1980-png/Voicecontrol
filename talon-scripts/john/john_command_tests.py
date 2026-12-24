"""User-started, window-bound speech diagnostics. No screen or audio capture."""
import json
import re
import time
from pathlib import Path
from talon import Module, actions, app, cron, speech_system, ui

mod = Module()
root = Path.home() / "Voicecontrol"
log = root / "diagnostics" / "personal-command-tests.jsonl"
session = {}
blocked = re.compile(r"\b(student|pupil|roster|grade\w*|grading|points?|school|assignment\w*|classroom|launch ?pad|buzz|work|viedu|work ?samples?|password|passcode|secret|token|pin|verification|credit card|address|phone|social security|dictate|type|insert|write|compose|paste|message|email|search for|look up)\b|@|\d{4}", re.I)
command = re.compile(r"^(?:(?:hey|computer|please|can you|could you|would you|just|okay|um|i want to|i need to) )*(?:go|open|find|click|switch|take|show|pull|navigate|scroll|bring|launch|select|press|focus|turn|where|close|move|get|jump|head|refresh|back|forward|visit|start|stop|look|try|help|return|load)\b", re.I)

def current():
    window = ui.active_window()
    return window.id if window else None

def active():
    if not session:
        return False
    if (time.monotonic() >= session["end"] or not actions.speech.enabled()
            or (root/"talon-manual-pause.flag").exists() or current()!=session["window"]):
        session.clear()
        return False
    return True

def record(stage, text=None, number=None):
    if not session:
        return
    data = dict(time=time.strftime("%Y-%m-%d %H:%M:%S"), session=session["id"],
                turn=session["turn"] if number is None else number, stage=stage)
    if text:
        data["heard"]=text
    try:
        log.parent.mkdir(exist_ok=True)
        if log.exists() and log.stat().st_size>512000:
            log.write_text("",encoding="utf-8")
        with log.open("a",encoding="utf-8") as out:
            out.write(json.dumps(data)+"\n")
    except OSError:
        session.clear()
        app.notify("Voice tests","Unable to save test results. Logging stopped.")

def before(event):
    if active():
        session["turn"]+=1

def heard(event):
    if not active():
        return
    words=" ".join(" ".join(map(str,event.get("phrase") or [])).split())
    if not words or words.lower() in ("start command testing","stop command testing","clear command tests"):
        return
    parsed=event.get("parsed") or []
    rules=" ".join(str(getattr(p,"rule","")) for p in parsed).lower()
    prose=any(k in rules for k in ("prose","dictation","<phrase>"))
    stage="no rule matched" if not parsed else ("treated as dictation" if prose else "rule matched")
    if prose or blocked.search(words) or len(words)>160 or (parsed and not command.search(words)):
        record(stage+" (text withheld)")
    else:
        record(stage,words)

@mod.action_class
class CommandTests:
    def john_command_testing(operation: str):
        """Start a private 15-minute test, stop recording, or erase the test log."""
        session.clear()
        if operation=="clear":
            log.unlink(missing_ok=True)
            app.notify("Voice tests","Test log erased.")
        elif operation=="start" and current():
            session.update(window=current(),end=time.monotonic()+900,id=time.time_ns(),turn=0)
            app.notify("Personal command testing","15 minutes in this window. Stop before switching to school or private content.")
        else:
            app.notify("Voice tests","Logging stopped.")

    def john_test_stage(stage: str, ticket: str = "") -> str:
        """Record fixed diagnostic labels without logging targets or page content."""
        if not active() or not re.fullmatch(r"[a-z_ ]{1,48}",stage):
            return ""
        group,_,turn=ticket.partition("/")
        if group and (group!=str(session["id"]) or not turn.isdigit()):
            return ""
        record(stage,number=int(turn) if turn else None)
        return ticket or f"{session['id']}/{session['turn']}"

speech_system.register("pre:phrase",before)
speech_system.register("phrase",heard)
cron.interval("500ms",active)
