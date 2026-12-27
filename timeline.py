from pathlib import Path
from .core import config,check,json

def paths(directory):
    files=sorted(directory.glob('*.json'),key=lambda p:int(p.stem))
    check(len(files)>=2,'Need at least two numeric exports')
    for f in files:
        check(int(f.stem)==json.loads(f.read_text('utf8'))['database']['version'],'Version filename mismatch')
    return files

def timeline(directory:Path=Path('schemas'),years:int=0,all_versions:bool=False,cfg:Path=Path('datasurvive.yml')):
    from .cli import save,simulate,typer
    files=paths(directory)
    check(0<=years<=100,'Years out of range')
    profiles={f'{years}y':365*years} if years else {'new':1,'week':7,'month':30,'half-year':182,'year':365,'3y':1095,'5y':1825,'heavy':365,'inactive':365}
    failed=False
    for i in range(len(files)-1) if all_versions else [len(files)-2]:
        chain=files[i:]
        scripts=[]
        for a,b in zip(chain,chain[1:]):
            sql=directory/f'{a.stem}-{b.stem}.sql'
            check(sql.is_file(),f'Missing migration {a.stem}-{b.stem}')
            scripts.append(sql.read_text('utf8'))
        for label,days in profiles.items():
            c=config(cfg)
            c.testing.age_days=days
            c.testing.profile=label if label in ('new','inactive','heavy') else 'multilingual'
            if label=='heavy': c.testing.records=max(c.testing.records,1000)
            r=simulate(chain,scripts,c)
            r.update(history_profile=label,synthetic_history=True,skips_intermediate_releases=len(chain)>2,
                     broken_relationships=sum(f['title']=='Orphan' for f in r['findings']) if r['tested'] else None)
            save('timeline-'+chain[0].stem+'-'+label,r)
            failed |= r['status']=='FAIL'
    if failed: raise typer.Exit(1)
