from datasurvive.cli import demo, folder
import json

def test_matrix(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    demo()
    a,b,c,d,e,f,g=[json.loads((folder/f'demo-{x}.json').read_text()) for x in 'ABCDEFG']
    assert a['preserved']==f['preserved']==g['preserved']==40
    assert b['findings'][0]['count']==10
    assert c['preserved']==31 and d['preserved']==30
    assert 'FOREIGNKEY' in e['findings'][0]['title']
