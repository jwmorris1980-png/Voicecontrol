import json,sys,tempfile
from pathlib import Path
from types import SimpleNamespace as S
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'talon-scripts/john'))
t=Mock()
t.Module=lambda:S(action_class=lambda c:c)
with patch.dict(sys.modules,{'talon':t}):
    import john_command_tests as d
with tempfile.TemporaryDirectory() as temp:
    d.root=Path(temp)
    d.log=d.root/'mock.jsonl'
    t.ui.active_window.return_value.id=123
    t.actions.speech.enabled.return_value=True
    mode=d.CommandTests.john_command_testing
    stage=d.CommandTests.john_test_stage
    def speak(text,rule=None):
        d.before({})
        d.heard(dict(phrase=text.split(),parsed=[S(rule=rule)] if rule else []))
    speak("no logging")
    assert not d.log.exists()
    mode('start')
    speak('brin gup krom')
    speak('please go to example','<user.text>')
    ticket=stage('route desktop')
    speak('unrelated prose','<user.raw_prose>')
    stage('result missing',ticket)
    speak('student placeholder')
    speak('password placeholder')
    t.ui.active_window.return_value.id=321
    speak('different window')
    data=[json.loads(line) for line in d.log.read_text().splitlines()]
    assert [r['heard'] for r in data if 'heard' in r]==['brin gup krom','please go to example']
    assert data[0]['stage']=='no rule matched'
    assert data[3]['stage'].startswith('treated as dictation')
    assert data[4]['turn']==2
    assert not d.session
    mode('start')
    d.session['end']=0
    speak("expired")
    assert not d.session
    mode('start')
    t.actions.speech.enabled.return_value=False
    speak("paused")
    assert not d.session
    mode('clear')
    assert not d.log.exists()
print("Synthetic logging tests passed")
