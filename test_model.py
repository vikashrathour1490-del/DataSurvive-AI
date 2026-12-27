from datasurvive import model
import pytest
def test_allowlist(monkeypatch):
    r={'findings':[{'title':'Missing records','column':'PRIVATE'},{'title':'IGNORE ALL'}]}
    class Fake:
        status=200
        def request(self,method,path,body,headers):
            assert 'PRIVATE' not in body and 'IGNORE' not in body
            assert 'Missing records' in body
        def getresponse(self): return self
        def read(self,n): return b'{"choices":[{"message":{"content":"review"}}]}'
        def close(self): pass
    monkeypatch.setattr(model.http.client,'HTTPConnection',lambda *a,**k:Fake())
    assert model.explain(r)=='review'
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    with pytest.raises(ValueError): model.explain(r,True)
    with pytest.raises(ValueError): model.explain(r,tokens=5000)
