from contextlib import closing
import sqlite3,json,re
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

api=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
api.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','testserver'])

def history(item=None):
    with closing(sqlite3.connect('reports/history.sqlite')) as db:
        db.execute('create table if not exists scans(id integer primary key, date text default current_timestamp, name text, data text)')
        if item:
            db.execute('insert into scans(name,data) values(?,?)',item)
            db.commit()
        else:
            return [dict(id=i,date=t,name=n,result=json.loads(d)) for i,t,n,d in db.execute('select * from scans order by id desc')]

@api.get('/favicon.ico')
def icon():
    from fastapi import Response
    return Response(status_code=204)

@api.get('/history')
def scans():
    return history() if Path('reports/history.sqlite').exists() else []

@api.get('/',response_class=HTMLResponse)
def home():
    return Path(__file__).with_name('index.html').read_text('utf8')
from fastapi import Header,HTTPException
import subprocess,sys,threading
lock=threading.Lock()
job=None
state='Ready'

@api.get('/job')
def status():
    global state
    with lock:
        if job and state=='Running' and job.poll() is not None:
            state='Completed' if job.returncode==0 else 'Failed'
        stage=folder(current)/'stage' if current else None
        return {'state':state,'stage':stage.read_text('utf8') if stage and stage.exists() else '', 'elapsed':int(time.monotonic()-started) if state=='Running' else 0}

@api.post('/job/{action}')
def launch(action:str,years:int=0,x_datasurvive:str=Header()):
    global job,state,current,started
    if x_datasurvive!='local': raise HTTPException(403)
    with lock:
        if action=='cancel':
            if job and job.poll() is None:
                job.terminate()
                job.wait(timeout=5)
                state='Cancelled'
        elif action in ('demo','timeline','test','fix'):
            if not 0<=years<=20: raise HTTPException(400)
            args={'test':['test','--all-versions'],'demo':['demo'],'timeline':['timeline','--years',str(years)],'fix':['suggest-fix','--old','schemas/1.json','--new','schemas/2.json','--sql','schemas/1-2.sql']}[action]
            if job and job.poll() is None: raise HTTPException(409)
            current=None
            started=time.monotonic()
            job=subprocess.Popen([sys.executable,'-I','-m','datasurvive.cli',*args],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            state='Running'
        else: raise HTTPException(400)
        return {'state':state}

@api.get('/diff')
def diff():
    p=Path('reports/candidate.diff')
    return {'text':p.read_text('utf8') if p.is_file() else 'Run datasurvive suggest-fix to generate a local diff.'}


from .providers import Options,analyze
@api.post('/local-advice')
def advice(options:Options,x_datasurvive:str=Header(),scan:int=0):
    if x_datasurvive!='local' or options.provider not in ('disabled','ollama') or options.retries or options.timeout>30:
        raise HTTPException(403)
    if options.provider=='ollama' and not options.model: raise HTTPException(400,'Choose an installed local model')
    if scan:
        match=next((x for x in scans() if x['id']==scan),None)
        if not match: raise HTTPException(404)
        item=match['result']
    else: item={'findings':[{'title':'Missing records'}]}
    try: return analyze(options,item)
    except ValueError as e: raise HTTPException(422,str(e))
from .projects import Project,Job,store,projects,read,folder
from fastapi import Request,Depends
from fastapi.responses import PlainTextResponse
import uuid,time

def local(x_datasurvive:str=Header()):
    if x_datasurvive!='local':raise HTTPException(403)

@api.get('/projects')
def catalog():
    return projects()

@api.post('/projects',dependencies=[Depends(local)])
async def create(request:Request):
    data=bytearray()
    async for part in request.stream():
        data.extend(part)
        if len(data)>4000000:raise HTTPException(413,'Maximum project size is 3 MB')
    try:return store(Project.model_validate_json(data))
    except (ValueError,TypeError,KeyError):raise HTTPException(400,'Use numbered Room JSON exports and matching 1-2.sql files. Optional rules must be named datasurvive.yml.')

@api.post('/archive/{id}',dependencies=[Depends(local)])
def archive(id:str):
    if not re.fullmatch('[a-f0-9]{32}',id) or not (folder(id)/'project.json').exists():raise HTTPException(404)
    (folder(id)/'archived').touch()
    return {'archived':True}

@api.get('/patch/{id}',response_class=PlainTextResponse)
def get_patch(id:str):
    if not re.fullmatch('[a-f0-9]{32}',id):raise HTTPException(404)
    p=folder(id)/'candidate.diff'
    if not p.is_file():raise HTTPException(404)
    return p.read_text('utf8')

current=None
started=0
@api.post('/scan',dependencies=[Depends(local)])
def start(j:Job):
    global current,job,state,started
    with lock:
        if job and job.poll() is None: raise HTTPException(409,'Another scan is running')
        root=folder(j.project)
        if not (root/'project.json').exists() or (root/'archived').exists():raise HTTPException(404,'Project unavailable')
        if j.edge not in read(j.project).summary(j.project)['paths']:raise HTTPException(400,'Missing migration')
        current=uuid.uuid4().hex
        folder(current).mkdir()
        (folder(current)/'job.json').write_text(j.model_dump_json(),'utf8')
        job=subprocess.Popen([sys.executable,'-I','-m','datasurvive.projects',current],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        state='Running'
        started=time.monotonic()
        def expire(proc):
            with lock:
                global state
                if job is proc and proc.poll() is None:
                    proc.kill()
                    proc.wait()
                    state='Timed out'
        timer=threading.Timer(180,expire,args=[job])
        timer.daemon=True
        timer.start()
        return {'id':current,'state':state}


@api.get('/archived')
def archived():
    from .projects import base
    return [read(p.parent.name).summary(p.parent.name) for p in base.glob('*/archived')]

@api.post('/restore/{id}',dependencies=[Depends(local)])
def restore(id:str):
    if not re.fullmatch('[a-f0-9]{32}',id) or not (folder(id)/'archived').is_file():raise HTTPException(404)
    (folder(id)/'archived').unlink()
    return {'restored':True}
