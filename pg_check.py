from datasurvive.postgres import Postgres,init
from tempfile import TemporaryDirectory
from pathlib import Path
import os,json
home=Path.cwd()
with TemporaryDirectory() as tmp:
    os.chdir(tmp)
    init()
    ddl,seed=[Path('postgres/'+n+'.sql').read_text('utf8') for n in ['old','seed']]
    os.chdir(home)
    evidence={}
    for k,script,expected in [
        ('types','UPDATE sample SET recorded=(recorded AT TIME ZONE \'UTC\') AT TIME ZONE \'UTC\';','PASS'),
        ('loss','DELETE FROM sample;','FAIL'),
        ('precision','UPDATE sample SET v=round(v,2);','FAIL'),
        ('rebuild','CREATE TABLE replacement (LIKE sample INCLUDING ALL); INSERT INTO replacement SELECT * FROM sample; DROP TABLE sample; ALTER TABLE replacement RENAME TO sample; ALTER TABLE sample ADD FOREIGN KEY(parent_id) REFERENCES parent(id);','PASS'),
        ('fk','UPDATE sample SET parent_id=123;','23503'),
        ('unique','UPDATE sample SET v=1;','23505')]:
        try:
            r=Postgres().verify(ddl,seed,script,ddl)
            actual=r['status']
            evidence[k]=r
        except ValueError as e:
            actual=str(e).split()[-1]
            evidence[k]=dict(sqlstate=actual)
        print(k,actual,flush=True)
        assert actual==expected,(actual,expected)
    os.chdir(home)
    Path('evidence/postgres.json').write_text(json.dumps(evidence,indent=2),'utf8')

