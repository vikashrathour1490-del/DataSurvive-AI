from datasurvive.cli import root,run,config
def test_chain():
    p=root/'example'
    c=config(p/'rename.yml')
    c.rules[0].remove=['legacy']
    assert run([p/f'{i}.json' for i in (1,2,3)],[(p/f'{s}.sql').read_text() for s in 'AF'],c)['preserved']==40
