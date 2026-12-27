"""Docker-only disposable adapter. No host mounts, network or DSN."""
import os,json,subprocess,time,uuid,shutil,typer
from pathlib import Path
from typing import Protocol

class Adapter(Protocol):
    def verify(self,ddl:str,seed:str,migration:str,target:str)->dict: ...

class Postgres:
    def verify(self,ddl,seed,migration,target):
        name='ds-'+uuid.uuid4().hex
        def docker(*args,data=None):
            p=subprocess.run(['docker',*args],input=data,capture_output=True,text=True,encoding='utf8',timeout=60)
            if p.returncode: raise ValueError('Docker or SQL failed. Verify local postgres:16 image and reviewed scripts.')
            return p.stdout
        def sql(text):
            if '\\' in text: raise ValueError('psql meta commands unsupported')
            return docker('exec','-i',name,'psql','-XqAt','-v','ON_ERROR_STOP=1','-U','postgres',data=text)
        embedded=os.environ.get('DATASURVIVE_PGLITE')
        proc=None
        try:
            if embedded:
                proc=subprocess.Popen(['node',str(Path(__file__).with_name('pg.cjs')),str(Path(embedded).resolve(strict=True))],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf8')
                import threading
                timer=threading.Timer(90,proc.kill)
                timer.daemon=True
                timer.start()
                def sql(text):
                    if '\\' in text: raise ValueError('No meta commands')
                    print(json.dumps(text),file=proc.stdin,flush=True)
                    answer=json.loads(proc.stdout.readline())
                    if 'error' in answer: raise ValueError('PostgreSQL error '+answer['error'])
                    return answer['rows']
            else:
                docker('run','--pull=never','--network=none','--memory=512m','--pids-limit=128','--rm','-d','--name',name,'-e','POSTGRES_HOST_AUTH_METHOD=trust','postgres:16')
            for _ in range(0 if embedded else 40):
                try: sql('SELECT 1;'); break
                except ValueError: time.sleep(.5)
            inspect="""SELECT jsonb_agg(x ORDER BY x::text)::text FROM (
              SELECT table_name,column_name,udt_name,is_nullable,numeric_precision::text,numeric_scale::text,column_default
              FROM information_schema.columns WHERE table_schema='public'
              UNION ALL SELECT conrelid::regclass::text,contype::text,pg_get_constraintdef(oid),'','','',''
              FROM pg_constraint WHERE connamespace='public'::regnamespace
              ) x;"""
            tables=sql(ddl+"; SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1;").splitlines()
            if not tables: raise ValueError('Empty schema')
            def rows(n):
                return 'SELECT jsonb_agg(t ORDER BY t::text)::text FROM public."'+n.replace('"','""')+'" t;'
            import decimal
            def parse(line): return json.loads(line,parse_float=decimal.Decimal) or []
            sql(seed)
            old={n:parse(sql(rows(n))) for n in tables}
            expected=sql('BEGIN; DROP SCHEMA public CASCADE; CREATE SCHEMA public;'+target+';'+inspect+'ROLLBACK;')
            data=sql("BEGIN; SET LOCAL statement_timeout='10s';"+migration+'; SET CONSTRAINTS ALL IMMEDIATE;'+inspect+''.join(map(rows,tables))+'ROLLBACK;').splitlines()
            if len(data)!=len(tables)+1: raise ValueError('Unexpected SQL output')
            if any(parse(sql(rows(n)))!=old[n] for n in tables):raise ValueError('Rollback failed')
            failures=[]
            if parse(expected)!=parse(data[0]): failures.append('Schema mismatch')
            total=kept=0
            for n,line in zip(tables,data[1:]):
                new=parse(line)
                total+=len(old[n])
                for row in old[n]:
                    if row in new: new.remove(row); kept+=1
                    else: failures.append('Missing or changed row')
                if new: failures.append('Unexpected rows')
            return dict(mode='PostgreSQL · PGlite' if embedded else 'PostgreSQL simulation',rollback_verified=True,path=['old','new'],tested=total,preserved=kept,status='FAIL' if failures else 'PASS',findings=[dict(title=x,severity='High',count=failures.count(x)) for x in sorted(set(failures))])
        finally:
            if proc:
                timer.cancel()
                proc.stdin.close()
                try:proc.wait(timeout=4)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
            elif not embedded:subprocess.run(['docker','rm','-f',name],capture_output=True,timeout=20)

app=typer.Typer(pretty_exceptions_enable=False)
@app.command()
def init():
    p=Path('postgres')
    p.mkdir(exist_ok=False)
    ddl='CREATE TABLE parent(id int PRIMARY KEY); CREATE TABLE sample(id uuid PRIMARY KEY, parent_id int REFERENCES parent(id), v numeric(20,6) UNIQUE, tags text[], info jsonb, recorded timestamptz, local_time timestamp);'
    for k,v in dict(old=ddl,target=ddl,seed="""INSERT INTO parent VALUES(1); INSERT INTO sample SELECT md5(i::text)::uuid,1,i+0.123456,ARRAY['आज'],jsonb_build_object('i',i),TIMESTAMPTZ '2020-01-01 00:00:00+05:30',TIMESTAMP '2020-01-01' FROM generate_series(1,10) i;""",migration='UPDATE sample SET v=v;').items():
        (p/(k+'.sql')).write_text(v,'utf8')

@app.command('test')
@app.command('scan')
def scan():
    from .cli import save
    if not os.environ.get('DATASURVIVE_PGLITE') and not shutil.which('docker'): raise typer.BadParameter('Docker unavailable. PostgreSQL not verified')
    try: r=Postgres().verify(*[(Path('postgres')/(n+'.sql')).read_text('utf8') for n in ('old','seed','migration','target')])
    except (ValueError,subprocess.SubprocessError,OSError) as exc: raise typer.BadParameter('Verification failed. Check Docker image and SQL inputs') from exc
    save('postgres',r)
    if r['status']=='FAIL': raise typer.Exit(1)

