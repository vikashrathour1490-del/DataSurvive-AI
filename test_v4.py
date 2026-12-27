import json
from fastapi.testclient import TestClient
from datasurvive.web import api
from datasurvive.projects import Project,store,Job,worker,folder
from datasurvive.cli import root
from pathlib import Path
import pytest

def bundle():
    p=root/'example'
    return dict(name='Test',files={k:(p/v).read_text('utf8') for k,v in [('1.json','1.json'),('2.json','2.json'),('1-2.sql','B.sql'),('datasurvive.yml','rename.yml')]})

def test_guard(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(api)
    h={'X-DataSurvive':'local'}
    data=bundle()
    assert c.post('/projects',json=data).status_code==422
    data['files']['../evil.sql']='SELECT 1'
    assert c.post('/projects',headers=h,json=data).status_code==400
    p=c.post('/projects',headers=h,json=bundle()).json()
    assert c.get('/projects').json()==[p]
    assert c.post('/scan',headers=h,json={'project':p['id'],'edge':'1-3'}).status_code==400
    assert c.post('/archive/'+p['id'],headers=h).status_code==200
    assert c.get('/projects').json()==[]
    assert c.get('/archived').json()==[p]
    assert c.post('/restore/'+p['id'],headers=h).status_code==200
    assert c.get('/projects').json()==[p]
    assert c.get('/patch/invalid').status_code==404

@pytest.mark.parametrize('mode,count',[('compare',1),('scan',1),('timeline',6),('repair',2)])
def test_worker(mode,count,tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    project=store(Project(**bundle()))
    id='a'*32
    folder(id).mkdir()
    (folder(id)/'job.json').write_text(Job(project=project['id'],edge='1-2',mode=mode,records=20).model_dump_json())
    worker(id)
    result=TestClient(api).get('/history').json()
    assert len(result)==count
    if mode=='repair':
        assert result[0]['result']['preserved']==80
        assert result[1]['result']['lost']==20
        assert 'DELETE FROM' in (folder(id)/'candidate.diff').read_text()
    if mode=='scan':assert result[0]['result']['lost']==20
    if mode=='timeline':assert all(x['result']['lost']==20 for x in result)
    if mode=='compare':assert result[0]['result']['status']=='Not verified'


def test_typed_evidence():
    from datasurvive.core import run,config
    p=root/'example'
    r=run([p/'1.json',p/'2.json'],[(p/'D.sql').read_text()],config(p/'rename.yml'))
    values=r['findings'][0]['comparison']
    assert values['source']==values['expected']!=values['actual']
