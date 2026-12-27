from datasurvive import providers as ai
from datasurvive.cli import root,run,config,app
import pytest
p=root/'example'
def test_provider(monkeypatch):
    report={'findings':[{'title':'Missing records','secret':'PRIVATE'}]}
    assert ai.analyze(ai.Options(),report)['status']=='disabled'
    o=ai.Options(provider='gemini',model='test',retries=1)
    with pytest.raises(ValueError): ai.analyze(o,report)
    monkeypatch.setenv('GEMINI_API_KEY','secret')
    with pytest.raises(ValueError): ai.analyze(o,report,True)
    o.max_usd_per_million=1
    o.budget_usd=1
    calls=[]
    def fake(opt,prompt,key):
        assert 'PRIVATE' not in prompt
        calls.append(1)
        if len(calls)==1: raise TimeoutError()
        return json.dumps(dict(explanation='secret',causes=[],candidate_sql='',edge_cases=[],impact='',regression_test='')),100
    monkeypatch.setattr(ai,'request',fake)
    monkeypatch.setattr(ai.time,'sleep',lambda x:None)
    assert ai.analyze(o,report,True)['advice']['explanation']=='[redacted]'
    monkeypatch.setattr(ai,'request',lambda *args:('{}',1))
    with pytest.raises(ValueError): ai.analyze(o,report,True)

def test_trigger():
    assert run([p/'1.json',p/'2.json'],[(p/'A.sql').read_text()+' CREATE TRIGGER t AFTER INSERT ON mood_entries BEGIN DELETE FROM mood_entries; END;'],config(p/'rename.yml'))['status']=='FAIL'

import json
