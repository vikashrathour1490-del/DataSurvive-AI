import subprocess,sys,json
from pathlib import Path
import tempfile,shutil
tmp=tempfile.TemporaryDirectory()
base=Path(tmp.name)
shutil.copytree('schemas',base/'schemas')
shutil.copy('datasurvive.yml',base)
shutil.copy('datasurvive/example/B.sql',base/'schemas/1-2.sql')
p=subprocess.Popen([sys.executable,'-I','-m','datasurvive.server',str(base)],stdin=-1,stdout=-1,text=True)
def send(method,params,i=None):
    m=dict(jsonrpc='2.0',method=method,params=params)
    if i:m['id']=i
    print(json.dumps(m),file=p.stdin,flush=True)
    if i:
        response=json.loads(p.stdout.readline())
        assert 'result' in response,response
        return response['result']
try:
    print(send('initialize',dict(protocolVersion='2025-11-25',capabilities={},clientInfo=dict(name='qa',version='1')),1)['protocolVersion'])
    send('notifications/initialized',{})
    tools=send('tools/list',{},2)['tools']
    assert len(tools)==12
    for i,t in enumerate(tools,3):
        r=send('tools/call',dict(name=t['name'],arguments={}),i)
        assert not r.get('isError') and 'error' not in r['structuredContent'],r
        if t['name']=='simulate_migration': assert r['structuredContent']['lost']==10
        if 'fix' in t['name']: assert r['structuredContent']['after']['status']=='PASS'
        print(t['name'],r['structuredContent'].get('status','returned'))
    assert send('tools/call',dict(name='simulate_migration',arguments={'records':1001}),30)['structuredContent']['error']
finally:
    p.stdin.close()
    p.wait(timeout=15)

