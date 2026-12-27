import json, random, re, sqlite3, time
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field
import yaml

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')

class Rule(Strict):
    table: str
    identity: str | None = None
    rename: dict[str,str] = {}
    preserve: list[str] | None = None
    remove: list[str] = []
    transform: dict[str,str] = {}

class Testing(Strict):
    records: int = Field(100,ge=0,le=1000000)
    age_days: int = Field(0,ge=0,le=36500)
    seed: int = 42
    profile: str = 'normal'
    timeout: int = Field(10,ge=1,le=120)

class Config(Strict):
    version: int = 1
    database: dict = {'type':'room'}
    testing: Testing = Testing()
    rules: list[Rule] = []

def config(path):
    c=Config.model_validate(yaml.safe_load(Path(path).read_text('utf8')))
    if c.version!=1 or c.database.get('type')!='room':
        raise ValueError('Unsupported config version or database')
    return c

def check(ok,msg):
    if not ok: raise ValueError(msg)

def quote(name):
    return '"'+name.replace('"','""')+'"'

def memory(seconds):
    db=sqlite3.connect(':memory:')
    db.execute('pragma trusted_schema=off')
    db.execute('pragma temp_store=memory')
    db.execute('pragma foreign_keys=on')
    db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED,0)
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,2000000)
    db.execute('pragma max_page_count=32768')
    end=time.monotonic()+seconds
    db.set_progress_handler(lambda: time.monotonic()>end,1000)
    def authorize(op,a,b,*rest):
        if op in (sqlite3.SQLITE_ATTACH,sqlite3.SQLITE_DETACH,sqlite3.SQLITE_CREATE_VTABLE,sqlite3.SQLITE_CREATE_TEMP_TABLE): return 1
        if op==sqlite3.SQLITE_PRAGMA and (a.lower() not in ('page_count','page_size','table_info','foreign_key_list','index_list','index_xinfo','foreign_key_check','integrity_check','user_version') or (a.lower() in ('user_version','page_count','page_size') and b)): return 1
        if op==sqlite3.SQLITE_FUNCTION and b.lower() in ('load_extension','writefile','readfile'): return 1
        return 0
    db.set_authorizer(authorize)
    return db

def load(path,t):
    data=json.loads(Path(path).read_text('utf8'))['database']
    d=memory(t.timeout)
    for e in data['entities']:
        for item in [e,*e.get('indices',[])]:
            sql=item['createSql'].replace('${TABLE_NAME}',e['tableName'])
            check(re.match(r'CREATE\s+(?:UNIQUE\s+)?(?:TABLE|INDEX)\s',sql,re.I),'Unsupported Room DDL')
            d.execute(sql)
    check(not data.get('views'),'Views unsupported')
    check(bool(data['entities']),'Empty Room schema unsupported')
    check(isinstance(data['version'],int),'Invalid version')



    return data['version'],d

def schema(d):
    result={}
    for n,sql in d.execute("select name,sql from sqlite_master where type='table' and name not glob 'sqlite_*'"):
        def pragma(k,x=n): return list(d.execute(f'pragma {k}({quote(x)})'))
        result[n]=({r[1]:r[2:] for r in pragma('table_info')},sorted(pragma('foreign_key_list')),
                   sorted((i[1],*i[2:],pragma('index_xinfo',i[1])) for i in pragma('index_list')),
                   re.findall(r'CHECK\s*\([^)]*\)|COLLATE\s+\w+|AUTOINCREMENT',sql,re.I))
    return result

def value(rng,name,kind,i,t,nullable):
    k=name.lower()
    if nullable and i%7==0: return None
    if t.age_days:
        if k.endswith('_at') or 'time' in k:
            return 1735689600000 - int(t.age_days*86400000*(1-(i-1)/max(t.records,1))) - (2592000000 if t.profile=='inactive' else 0)
        if k in ('deleted','archived','is_deleted','is_archived'): return int(i%5==0)
    if kind=='BLOB': return bytes(str(i),'ascii')
    if kind=='TEXT':
        if 'email' in k: return f'test{i}@example.invalid'
        if 'name' in k: return f'Mira {i}'
        if t.profile=='offline': return f'pending {i}'
        if i==2: return ''
        return ('x'*4096 if i==3 or t.profile=='heavy' else 'आज अच्छा लगा 🌱 hello ' if i==1 or t.profile=='multilingual' else 'Daily note ')+str(i)
    if 'time' in k or k.endswith('_at'): return (946684800000 if t.profile=='long-term' else 1700000000000)+i*86400001
    if k.startswith(('is_','has_')) or 'enabled' in k: return i%2
    if 'score' in k: return rng.randint(1,5)
    if kind=='REAL': return i+0.125
    return 2**63-1 if i==1 and t.profile=='edge' else i

def seed(d,t):
    check(t.profile in 'normal new long-term heavy empty edge multilingual offline inactive relational'.split(),'Unsupported profile')
    count={'empty':0,'new':1}.get(t.profile,t.records)
    pending=schema(d)
    while pending:
        remaining=len(pending)
        for n,(cols,fks,*_) in list(pending.items()):
            if any(f[2] in pending for f in fks): continue
            links={}
            for f in fks:
                check(f[1]==0 and f[4],'Unsupported composite or implicit FK')
                links[f[3]]=[r[0] for r in d.execute(f'select {quote(f[4])} from {quote(f[2])}')]
            rng=random.Random(str(t.seed)+n)
            def rows():
              for i in range(1,count+1):
                yield [links[c][(i-1)//(2 if t.profile=='relational' else 1)] if c in links else i if pk else value(rng,c,k,i,t,not required) for c,(k,required,default,pk) in cols.items()]
            d.executemany(f'insert into {quote(n)} values ('+','.join('?'*len(cols))+')',rows())
            del pending[n]
        else:
            check(len(pending)<remaining,'Unsupported cyclic foreign keys')
    d.commit()

def snapshot(d):
    d.row_factory=sqlite3.Row
    try: return {n:[dict(r) for r in d.execute('select * from '+quote(n))] for n in schema(d)}
    finally: d.row_factory=None

def diff(a,b,rules):
    risks=[]
    for n in a.keys()|b.keys():
        r=rules.get(n,Rule(table=n))
        if n not in b: risks.append(('Table removed',n,''))
        elif n not in a: risks.append(('New table',n,''))
        else:
            x,y=a[n][0],b[n][0]
            for c in x:
                dest=r.rename.get(c,c)
                if dest not in y and c not in r.remove: risks.append(('Removed or renamed',n,c))
                elif dest in y and x[c]!=y[dest]: risks.append(('Type, key, nullability or default changed',n,c))
            for c,(k,req,default,pk) in y.items():
                if c not in x and c not in r.rename.values() and req:
                    risks.append(('Required without default' if default in (None,'NULL') else 'Review default',n,c))
            for j,title in enumerate(['Foreign keys','Indexes','Constraints'],1):
                if a[n][j]!=b[n][j]: risks.append((title+' changed',n,''))
    return sorted(risks)

def run(paths,scripts,c,static=False):
    t=c.testing
    versions,dbs=zip(*(load(p,t) for p in paths))
    check(list(versions)==sorted(set(versions)),'Expected increasing versions')
    d=dbs[0]
    a,b=schema(d),schema(dbs[-1])
    rules={r.table:r for r in c.rules}
    check(len(rules)==len(c.rules) and rules.keys()<=a.keys(),'Unknown or duplicate rule')
    result=dict(path=list(versions),mode='Static analysis' if static else 'SQLite simulation',android='Not verified',testing=t.model_dump(),findings=[],tested=0,preserved=0)
    def add(title,n='',col='',count=None,level='High',status='Observed',ids=()):
        fs=result['findings']
        fs.append(dict(id=f'DS-{len(fs)+1:03}',title=title,table=n,column=col,count=count,severity=level,status=status,migration=list(versions),evidence='Static analysis' if status=='Suspected' else result['mode'],examples=[[v if type(v)==int else '[redacted]' for v in key] if isinstance(key,tuple) else key for key in list(ids)[:5]],action='Review copy SQL and identity or declare intended mappings. Repeat the same path and seed.'))
    for risk in diff(a,b,rules): add(*risk,level='Medium',status='Suspected')
    if static:
        result['status']='Not verified'
        return result
    check(len(scripts)==len(paths)-1,'Missing migration path')
    seed(d,t)
    before=memory(t.timeout)
    d.backup(before)
    result["database_bytes"]=d.execute("pragma page_count").fetchone()[0]*d.execute("pragma page_size").fetchone()[0]
    for sql,target in zip(scripts,dbs[1:]):
        d.executescript(sql)
        check(not d.in_transaction,'Unclosed migration transaction')
        if d.execute("select 1 from sqlite_master where type='trigger'").fetchone(): add('Unverified trigger')
        if schema(d)!=schema(target): add('Target schema mismatch')
        for n,row,*_ in d.execute('pragma foreign_key_check'): add('Orphan',n,count=1,ids=[row])
        check(d.execute('pragma integrity_check').fetchone()[0]=='ok','Integrity failure')
    start=time.perf_counter()
    after=schema(d)
    result.update(lost=0,changed=0)
    for table in after.keys()-a.keys():
        count=d.execute('select count(*) from '+quote(table)).fetchone()[0]
        if count: add('Unexpected records in new table',table,count=count)
    for n,(cols,*_) in a.items():
        r=rules.get(n,Rule(table=n))
        keys=[r.identity] if r.identity else [k for k in cols if cols[k][-1]]
        check(keys and set(keys)<=cols.keys(),f'Identity required for {n}')
        fields=list(set(cols)-set(r.remove)) if r.preserve is None else r.preserve
        check((set(fields)|set(r.rename)|set(r.remove)|set(r.transform))<=cols.keys() and not set(keys)&set(r.remove),'Invalid rule fields')
        check(all(op=='ms_to_seconds' for op in r.transform.values()),'Unknown transformation')
        check(set(r.transform)<=set(fields) and not set(r.remove)&set(fields),'Conflicting preservation rules')
        check(not set(r.remove)&set(b.get(n,({},))[0]),'Declared removal still present')
        def ordered(db,names):
            if db is d and n not in after: return
            available=after[n][0] if db is d else cols
            check(set(names)<=available.keys(),'Missing identity column')
            order=','.join(quote(k)+' COLLATE BINARY' for k in names)
            cursor=db.execute('SELECT * FROM '+quote(n)+' ORDER BY '+order)
            labels=[x[0] for x in cursor.description]
            prev=None
            for values in cursor:
                row=dict(zip(labels,values))
                key=tuple(row[k] for k in names)
                check(None not in key and key!=prev,'Duplicate or null identity')
                prev=key
                yield key,row
        def rank(key):
            return tuple((0 if isinstance(v,(int,float)) else 1 if isinstance(v,str) else 2,v) for v in key)
        left=ordered(before,keys)
        right=ordered(d,[r.rename.get(k,k) for k in keys])
        x,y=next(left,None),next(right,None)
        counts={}
        samples={}
        comparisons={}
        def describe(v):
            if v is Ellipsis:return 'Missing column'
            if v is None:return 'NULL'
            if isinstance(v,str):return f'Text · {len(v)} characters'
            if isinstance(v,bytes):return f'Blob · {len(v)} bytes'
            return type(v).__name__+' · '+str(v)
        def mark(kind,key):
            counts[kind]=counts.get(kind,0)+1
            if counts[kind]<=5: samples.setdefault(kind,[]).append(key)
        while x or y:
            if not x or (y and rank(y[0])<rank(x[0])):
                mark(None,y[0])
                y=next(right,None)
                continue
            key,row=x
            result['tested']+=1
            if not y or key!=y[0]:
                mark(False,key)
                result['lost']+=1
            else:
                changed=False
                for f in fields:
                    v=row[f]
                    if f in r.transform and v is not None: v=v//1000
                    actual=y[1].get(r.rename.get(f,f),Ellipsis)
                    if type(v)!=type(actual) or v!=actual:
                        if f not in comparisons:
                            comparisons[f]={'source':describe(row[f]),'expected':describe(v),'actual':describe(actual)}
                        mark(f,key)
                        changed=True
                result['changed']+=int(changed)
                result['preserved']+=int(not changed)
                y=next(right,None)
            x=next(left,None)
        for f,count in counts.items():
            if f is False: add('Missing records',n,','.join(keys),count,'Critical',ids=samples[f])
            elif f is None: add('Unexpected records',n,','.join(keys),count,ids=samples[f])
            else: add('Value differs from preservation rule' if r.preserve or f in r.rename else 'Changed value, intent unknown',n,r.rename.get(f,f),count,ids=samples[f])
            if f in comparisons:
                result['findings'][-1]['comparison']=comparisons[f]
    before.close()
    result['status']='FAIL' if any(x['status']=='Observed' for x in result['findings']) else 'PASS'
    result['verification_seconds']=time.perf_counter()-start
    result['percent']=round(100*result['preserved']/result['tested'],3) if result['tested'] else None
    return result


