from fastapi.testclient import TestClient
from datasurvive.web import api
from datasurvive.cli import demo
def test_web(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    client=TestClient(api)
    assert client.get('/history').json()==[]
    demo()
    assert len(client.get('/history').json())==7
    assert 'Migration health' in client.get('/').text
