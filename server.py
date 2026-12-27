"""Local read-only tools for one trusted workspace."""
from pathlib import Path
import sys,json,subprocess,os
if sys.argv[1:2]!=["--worker"]: from mcp.server import MCPServer
from .core import config,load,run,check,schema,seed
from .repair import rebuild
from .advice import LocalAdvisor

server=None if sys.argv[1:2]==["--worker"] else MCPServer("DataSurvive")
names="""list_projects inspect_schema compare_schemas generate_synthetic_data simulate_migration verify_data_preservation inspect_migration_risk explain_failure suggest_migration_fix verify_candidate_fix generate_report run_data_time_machine""".split()
def execute(name,old,new,records,years):
    base=Path.cwd().resolve()
    def read(rel):
        f=(base/rel).resolve(strict=True)
        check(f.is_relative_to(base) and f.is_file() and f.stat().st_size<=524288,'Invalid workspace input')
        return f
    if name=='list_projects': return dict(projects=[base.name] if (base/'datasurvive.yml').is_file() else [])
    check(0<old<new<=100000 and 1<=records<=1000 and 0<=years<=20,'Invalid limits')
    c=config(read('datasurvive.yml'))
    c.testing.records=records
    c.testing.timeout=5
    p=read(f'schemas/{old}.json')
    ver,d=load(p,c.testing)
    check(ver==old,'Wrong source version')
    if name=='inspect_schema': return {'tables':{n:list(x[0]) for n,x in schema(d).items()}}
    if name=='generate_synthetic_data':
        seed(d,c.testing)
        return {'counts':{n:d.execute('SELECT count(*) FROM "'+n.replace('"','""')+'"').fetchone()[0] for n in schema(d)}}
    q=read(f'schemas/{new}.json')
    check(load(q,c.testing)[0]==new,'Wrong target version')
    if name in ('compare_schemas','inspect_migration_risk'):return run([p,q],[],c,True)
    sql=read(f'schemas/{old}-{new}.sql').read_text('utf8')
    if name=='run_data_time_machine': c.testing.age_days=years*365
    from .cli import simulate
    report=simulate([p,q],[sql],c)
    if name=='explain_failure': return {'explanation':LocalAdvisor().explain([x['title'] for x in report['findings']])}
    if name in ('suggest_migration_fix','verify_candidate_fix'):
        check(report['status']=='FAIL','Baseline passes')
        candidate=rebuild(p,q,c,sql)
        return {'proposal':'Transactional leaf-table copy using declared mappings and defaults','before':report,'after':simulate([p,q],[candidate],c)}
    return report

def register(name):
    @server.tool(name=name,description=name.replace('_',' ')+' using numbered schemas and direct SQL in the configured trusted workspace')
    def invoke(old:int=1,new:int=2,records:int=10,years:int=5)->dict[str,object]:
        try:
            p=subprocess.run([sys.executable,'-I','-m','datasurvive.server','--worker',name,str(old),str(new),str(records),str(years)],capture_output=True,timeout=15,check=True)
            return json.loads(p.stdout)
        except subprocess.TimeoutExpired: return {'error':'15-second deadline exceeded'}
        except Exception: return {'error':'Check numbered exports, direct SQL, rule configuration and input limits'}
if server is not None:
    for name in names: register(name)
def main():
    if len(sys.argv)>1 and sys.argv[1]=='--worker':
        print(json.dumps(execute(sys.argv[2],*map(int,sys.argv[3:]))))
    else:
        if len(sys.argv)!=2: raise SystemExit('Usage: datasurvive-mcp WORKSPACE')
        os.chdir(Path(sys.argv[1]).resolve(strict=True))
        server.run()
if __name__=='__main__':main()

