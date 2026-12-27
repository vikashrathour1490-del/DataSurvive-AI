import pytest, sqlite3
from datasurvive.cli import config,root,run
from datasurvive.advice import candidate,LocalAdvisor

p=root/'example'
def execute(sql,c=None):
    return run([p/'1.json',p/'2.json'],[sql],c or config(p/'rename.yml'))

def test_patch():
    sql=(p/'B.sql').read_text()
    assert execute(sql)['status']=='FAIL'
    assert execute(candidate(sql)[0])['status']=='PASS'
    assert 'DELETE' in LocalAdvisor().explain(['Missing records'])
    with pytest.raises(ValueError): candidate('DELETE FROM x WHERE id=1;')

def test_transform():
    c=config(p/'rename.yml')
    c.rules[0].transform={'created_at':'ms_to_seconds'}
    assert execute((p/'D.sql').read_text(),c)['status']=='PASS'

def test_restrictions(tmp_path):
    target=tmp_path/'source.db'
    target.write_bytes(b'untouched')
    for sql in [f"ATTACH '{target}' AS disk;",'PRAGMA foreign_keys=OFF;', "VACUUM INTO 'other.db';"]:
        with pytest.raises(sqlite3.Error): execute(sql)
    assert target.read_bytes()==b'untouched'

@pytest.mark.parametrize('profile','empty normal new long-term heavy edge multilingual offline relational'.split())
def test_profile(profile):
    c=config(p/'rename.yml')
    c.testing.profile=profile
    assert execute((p/'A.sql').read_text(),c)['status']=='PASS'

