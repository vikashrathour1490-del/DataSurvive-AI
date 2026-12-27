from typer.testing import CliRunner
from datasurvive.cli import app,root
from pathlib import Path
import pytest,shutil,json,yaml
runner=CliRunner()
def test_commands(tmp_path,monkeypatch):
    p=root/'example'
    monkeypatch.chdir(tmp_path)
    shutil.copy(p/'rename.yml','datasurvive.yml')
    Path('schemas').mkdir()
    for v in ['1.json','2.json']: shutil.copy(p/v,'schemas')
    shutil.copy(p/'A.sql','schemas/1-2.sql')
    def invoke(cmd,code=0):
        r=runner.invoke(app,cmd.split())
        assert r.exit_code==code,(r.output,r.exception)
    invoke('test --all-versions')
    invoke('timeline --all-versions')
    assert len(list(Path('reports').glob('timeline*.json')))==9
    invoke('timeline --years 5')
    invoke('explain')
    invoke('postgres init')
    for x in 'BCDE':
        shutil.copy(p/(x+'.sql'),'schemas/1-2.sql')
        invoke('test --annotations',1)
        invoke('suggest-fix --old schemas/1.json --new schemas/2.json --sql schemas/1-2.sql')
        assert len(json.loads(Path('reports/candidate.json').read_text())['regressions'])==3
        assert (p/(x+'.sql')).read_bytes()==Path('schemas/1-2.sql').read_bytes()
    Path('datasurvive.yml').write_text('testing: {records: -1}')
    invoke('test',2)

@pytest.mark.skipif(not shutil.which('docker'),reason='No Docker')
def test_pg(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert runner.invoke(app,['postgres','init']).exit_code==0
    assert runner.invoke(app,['postgres','test']).exit_code==0
    Path('postgres/migration.sql').write_text('DELETE FROM sample;')
    assert runner.invoke(app,['postgres','scan']).exit_code==1
def test_actions():
    for path in ('action.yml','.github/workflows/survival.yml'):
        assert yaml.safe_load(Path(path).read_text())['name']
