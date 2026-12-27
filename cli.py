import html, sys, shutil, functools
import typer
from .core import *

app=typer.Typer(pretty_exceptions_enable=False)
root=Path(__file__).parent
folder=Path('reports')

def command(fn):
    @functools.wraps(fn)
    def wrapped(*args,**kw):
        try: return fn(*args,**kw)
        except typer.Exit: raise
        except Exception as e:
            typer.echo(f'ERROR {type(e).__name__}: '+(str(e) if type(e)==ValueError else 'Check inputs, SQL, constraints and permissions'),err=True)
            raise typer.Exit(2)
    return app.command()(wrapped)

def save(name,r):
    folder.mkdir(exist_ok=True)
    data=json.dumps(r,indent=2)
    (folder/(name+'.json')).write_text(data,'utf8')
    (folder/(name+'.html')).write_text('<meta charset=utf-8><title>DataSurvive AI</title><style>body{background:#0b0f14;color:#f1f5f9;margin:5%;font:16px system-ui}pre{white-space:pre-wrap}h1{color:#55d6a5}</style><h1>DataSurvive / '+r['status']+'</h1>Synthetic preservation = preserved / tested × 100. Android not verified.<pre>'+html.escape(data)+'</pre>','utf8')
    typer.echo(f"{name} {r['status']} {r['preserved']}/{r['tested']} preserved",err=True)
    from .web import history
    history((name,data))
    return r

@command
def init(example:bool=False):
    if example:
        check(not Path('schemas').exists() and not Path('datasurvive.yml').exists(),'Use an empty directory')
        Path('schemas').mkdir()
        for name in ['1.json','2.json']: shutil.copy(root/'example'/name,'schemas')
        shutil.copy(root/'example/A.sql','schemas/1-2.sql')
        shutil.copy(root/'example/rename.yml','datasurvive.yml')
        print('Run datasurvive test --all-versions')
        return
    with open('datasurvive.yml','x') as f: f.write('version: 1\ntesting: {records: 100, seed: 42}\n')

@command
def doctor():
    print('Docker',shutil.which('docker'),'Java',shutil.which('java'),'Config',Path('datasurvive.yml').is_file())
    print('Python',sys.version,'SQLite',sqlite3.sqlite_version,'adb',shutil.which('adb'),'Gradle',shutil.which('gradle'))

@command
def analyze(old:Path=typer.Option(...),new:Path=typer.Option(...),kotlin:Path=None):
    r=run([old,new],[],Config(),True)
    if kotlin:
        r['review_lines']=[i for i,line in enumerate(kotlin.read_text('utf8').splitlines(),1) if re.search('fallbackToDestructive|DROP TABLE|UPDATE |DELETE FROM|REPLACE INTO',line,re.I)]
    save('latest',r)

@command
def generate(old:Path=typer.Option(...),records:int=100,profile:str='normal'):
    t=Testing(records=records,profile=profile)
    _,d=load(old,t)
    seed(d,t)
    print(json.dumps(snapshot(d),default=str))

def simulate(paths,scripts,c):
    try: return run(paths,scripts,c)
    except sqlite3.Error as e:
        code=getattr(e,'sqlite_errorname','SQL_ERROR')
        return dict(status='FAIL',tested=0,preserved=0,mode='SQLite simulation',android='Not verified',testing=c.testing.model_dump(),path=[p.stem for p in paths],findings=[dict(id='DS-001',title=code,severity='High',status='Execution failed',action='Inspect schema, seed constraints and SQL. No preservation measured.')])

@command
def scan(old:Path=typer.Option(...),new:Path=typer.Option(...),sql:Path=typer.Option(...),cfg:Path=Path('datasurvive.yml'),fail_code:int=1):
    r=save('latest',simulate([old,new],[sql.read_text('utf8')],config(cfg)))
    if r['status']=='FAIL': raise typer.Exit(fail_code)

@command
def test(threshold:str='High',annotations:bool=False,directory:Path=Path('schemas'),all_versions:bool=False,cfg:Path=Path('datasurvive.yml')):
    paths=version_paths(directory)
    check(len(paths)>=2,'Need numeric version JSON files')
    failed=False
    for i in range(len(paths)-1) if all_versions else [len(paths)-2]:
        chain=paths[i:]
        scripts=[(directory/f'{a.stem}-{b.stem}.sql').read_text('utf8') for a,b in zip(chain,chain[1:])]
        r=save('from-'+chain[0].stem,simulate(chain,scripts,config(cfg)))
        levels=['Informational','Low','Medium','High','Critical']
        check(threshold in levels,'Invalid severity')
        for f in r['findings']:
            if f.get('status')=='Execution failed' or levels.index(f['severity'])>=levels.index(threshold):
                failed=True
                if annotations: print('::error::DataSurvive migration check failed. See artifact.')
    if failed: raise typer.Exit(1)

@command
def report(format:str='json',name:str='latest'):
    check(format in ('html','json') and re.fullmatch('[A-Za-z0-9-]+',name),'Invalid report')
    print((folder/f'{name}.{format}').read_text('utf8'))

@command
def demo():
    p=root/'example'
    for letter in 'ABCDEFG':
        removal=letter=='F'
        c=config(p/('remove.yml' if removal else 'rename.yml'))
        if letter=='G': c.testing.profile='multilingual'
        paths=[p/f'{v}.json' for v in ([2,3] if removal else [1,2])]
        r=save('demo-'+letter,simulate(paths,[(p/f'{letter}.sql').read_text()],c))
        if letter in 'BCD': check(r['preserved']=={'B':30,'C':31,'D':30}[letter] and r['tested']==40,'Wrong loss evidence')
        if letter=='E': check(any('FOREIGNKEY' in f['title'] for f in r['findings']),'Expected FK failure')
        check((r['status']=='PASS')==(letter in 'AFG'),'Unexpected demo outcome')

@command
def dashboard():
    import uvicorn
    from .web import api
    uvicorn.run(api,host='127.0.0.1',port=8765)

@command
def suggest_fix(old:Path=typer.Option(...),new:Path=typer.Option(...),sql:Path=typer.Option(...),cfg:Path=Path('datasurvive.yml')):
    from .advice import candidate,LocalAdvisor
    source=sql.read_text('utf8')
    c=config(cfg)
    original=save('before',simulate([old,new],[source],c))
    titles=[x['title'] for x in original['findings']]
    print(LocalAdvisor().explain(titles))
    from .repair import rebuild,patch
    check(original['status']=='FAIL','No failing baseline')
    replacement=rebuild(old,new,c,source)
    diff=patch(source,replacement)
    runs=[]
    for profile in (c.testing.profile,'multilingual','edge'):
        setting=c.model_copy(deep=True)
        setting.testing.profile=profile
        if runs: setting.testing.records=25
        result=simulate([old,new],[replacement],setting)
        runs.append(dict(profile=profile,status=result['status'],tested=result['tested']))
        if result['status']!='PASS' or not result['tested']:
            result.update(candidate='Rejected',regressions=runs)
            save('candidate',result)
            raise typer.Exit(1)
        if len(runs)==1: first=result
    first.update(candidate='Passed sampled SQLite checks',confidence='Limited to supplied rules',regressions=runs)
    save('candidate',first)
    with open('reports/candidate.diff','w',encoding='utf8',newline='') as f: f.write(diff)
    print('Review local reports/candidate.diff before applying. Source unchanged.')

@command
def explain(name:str='latest',cloud:bool=False,settings:Path=Path('ai.yml'),probe:bool=False):
    from .providers import analyze,Options
    check(re.fullmatch('[A-Za-z0-9-]+',name),'Invalid report')
    o=Options.model_validate(yaml.safe_load(settings.read_text('utf8'))) if settings.exists() else Options()
    r={'findings':[{'title':'Missing records'}]} if probe or o.provider=='disabled' else json.loads((folder/(name+'.json')).read_text('utf8'))
    print(json.dumps(analyze(o,r,cloud)))

from .timeline import timeline,paths as version_paths
from .postgres import app as postgres
app.add_typer(postgres,name='postgres')
command(timeline)

if __name__=='__main__': app()

