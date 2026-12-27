"""Local project bundles. Imported file names never become filesystem paths."""
from pathlib import Path
from typing import Literal
import html,json,os,re,sys,uuid,time
from tempfile import TemporaryDirectory
from pydantic import Field,model_validator
from .core import Strict,config,load,schema,check,Testing

base=Path('.datasurvive')
class Project(Strict):
    name:str=Field(min_length=1,max_length=64)
    files:dict[str,str]=Field(min_length=3,max_length=50)

    @model_validator(mode='after')
    def validate_files(self):
        versions=set()
        edges=[]
        check(bool(self.name.strip()),'Enter a project name')
        check(sum(len(v.encode()) for v in self.files.values())<=3000000,'Bundle too large')
        for k,v in self.files.items():
            check(bool(v.strip()),'Empty file')
            if k=='datasurvive.yml': continue
            if re.fullmatch(r'[1-9]\d{0,5}\.json',k):
                data=json.loads(v)['database']
                check(str(data['version'])==k[:-5] and 0<len(data['entities'])<=100,'Version mismatch or unsupported table count')
                check(all('createSql' in e for e in data['entities']),'Missing Room DDL')
                versions.add(data['version'])
            else:
                check(re.fullmatch(r'[1-9]\d{0,5}-[1-9]\d{0,5}\.sql',k),'Use numbered migrations')
                edges.append(tuple(map(int,k[:-4].split('-'))))
        check(edges and all(a in versions and b in versions and a<b for a,b in edges),'Provide matching version pairs')
        return self

    def summary(self,id):
        return dict(id=id,name=self.name,paths=sorted(k[:-4] for k in self.files if k.endswith('.sql')),rules='datasurvive.yml' in self.files)

class Job(Strict):
    project:str=Field(pattern='^[a-f0-9]{32}$')
    edge:str=Field(pattern='^[1-9][0-9]{0,5}-[1-9][0-9]{0,5}$')
    mode:Literal['scan','compare','repair','timeline']='scan'
    records:int=Field(100,ge=1,le=10000)
    seed:int=Field(42,ge=0,le=2147483647)
    years:int=Field(5,ge=1,le=20)
    profile:Literal['normal','edge','multilingual','empty','new','heavy','relational','offline','long-term']='normal'

def folder(id):
    check(re.fullmatch('[a-f0-9]{32}',id),'Invalid identifier')
    path=base/id
    check(path.resolve().parent==base.resolve() and not base.is_symlink(),'Invalid directory')
    return path

def store(p):
    id=uuid.uuid4().hex
    root=folder(id)
    root.mkdir(parents=True)
    (root/'project.json').write_text(p.model_dump_json(),'utf8')
    return p.summary(id)

def read(id):
    return Project.model_validate_json((folder(id)/'project.json').read_text('utf8'))

def projects():
    return [read(p.parent.name).summary(p.parent.name) for p in base.glob('*/project.json') if not (p.parent/'archived').exists()]

def worker(id):
    from .cli import simulate,save,run
    from .repair import patch,rebuild
    j=Job.model_validate_json((folder(id)/'job.json').read_text('utf8'))
    p=read(j.project)
    a,b=j.edge.split('-')
    sql=p.files[j.edge+'.sql']
    with TemporaryDirectory() as tmp:
        old,new,cfg=[Path(tmp)/x for x in ('old.json','new.json','rules.yml')]
        old.write_text(p.files[a+'.json'],'utf8')
        new.write_text(p.files[b+'.json'],'utf8')
        cfg.write_text(p.files.get('datasurvive.yml','version: 1'),'utf8')
        c=config(cfg)
        c.testing=Testing(records=j.records,seed=j.seed,profile=j.profile,timeout=30)
        def stage(s): (folder(id)/'stage').write_text(s,'utf8')
        stage('Comparing Room schemas')
        def describe(path):
            _,db=load(path,c.testing)
            try: return {t:list(col[0]) for t,col in schema(db).items()}
            finally: db.close()
        tables=[describe(old),describe(new)]
        def record(r,tag):
            r.update(project_id=j.project,project_name=p.name,request=j.model_dump(),tables=tables,job=id)
            save(tag+'-'+id[:10],r)
        def simulate_pair():
            r=simulate([old,new],[sql],c)
            r['path']=[int(a),int(b)]
            return r
        if j.mode=='compare':
            record(run([old,new],[],c,True),'compare')
            return
        if j.mode=='timeline':
            for days in sorted(set([1,7,30,182,365,j.years*365])):
                stage(f'Testing {days} days of history')
                c.testing.age_days=days
                r=simulate_pair()
                r.update(history_profile=f'{days} days',synthetic_history=True)
                record(r,f'timeline-{days}')
            return
        stage('Seeding and verifying synthetic records')
        before=simulate_pair()
        record(before,'before' if j.mode=='repair' else 'scan')
        if j.mode!='repair':return
        check(before['status']=='FAIL','Baseline already passes')
        replacement=rebuild(old,new,c,sql)
        results=[]
        first=None
        for profile in [j.profile,'edge','multilingual']:
            stage('Retesting candidate · '+profile)
            c.testing.profile=profile
            r=simulate([old,new],[replacement],c)
            results.append(dict(profile=profile,tested=r['tested'],status=r['status']))
            if not first:first=r
            if r['status']!='PASS' or not r['tested']:
                r.update(status='FAIL',candidate='Rejected',regressions=results)
                record(r,'candidate')
                return
        (folder(id)/'candidate.diff').write_text(patch(sql,replacement),'utf8')
        first.update(candidate='Passed three sampled checks',regressions=results,patch_available=True,baseline=before['preserved'])
        record(first,'candidate')

if __name__=='__main__':
    try:worker(sys.argv[1])
    except Exception as exc:
        message=str(exc) if type(exc)==ValueError else 'Check Room exports, SQL constraints and preservation rules.'
        (folder(sys.argv[1])/'stage').write_text(message[:180],'utf8')
        sys.exit(2)
