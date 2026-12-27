from datasurvive.core import run,config
from datasurvive.cli import root
from datasurvive.web import api
from fastapi.testclient import TestClient
import pytest
p=root/'example'
def test_stream():
    c=config(p/'rename.yml')
    c.testing.records=1000
    sql=(p/'A.sql').read_text()+"UPDATE mood_entries SET journal='x',created_at=0 WHERE id<=13; UPDATE mood_entries SET id=2000 WHERE id=14;"
    r=run([p/'1.json',p/'2.json'],[sql],c)
    assert (r['lost'],r['changed'],r['preserved'])==(1,13,3986)
    assert all(len(x['examples'])<=5 for x in r['findings'])
    assert any(x['title']=='Unexpected records' for x in r['findings'])
def test_web_guards():
    client=TestClient(api)
    h={'X-DataSurvive':'local'}
    assert client.post('/local-advice',json={},headers=h).json()['status']=='disabled'
    assert client.post('/local-advice',json={'provider':'openai'},headers=h).status_code==403
    assert client.post('/job/timeline?years=30',headers=h).status_code==400
    assert client.post('/job/cancel',headers=h).status_code==200
    assert client.post('/job/demo').status_code==422
