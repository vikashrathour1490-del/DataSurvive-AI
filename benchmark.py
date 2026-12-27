import time,sys,platform,ctypes,sqlite3,subprocess,json
from pathlib import Path
from datasurvive.core import config,run
if len(sys.argv)==1:
    with open('BENCHMARKS.md','w') as f:
        print('# Windows SQLite measurement\n',platform.platform(),sys.version,sqlite3.sqlite_version,file=f)
        print('One process per case. Peak working set includes Python. Seeded DB bytes measured before SQL. A correct, B deletes all mood rows.\n\n|Rows/table|Case|Seconds|Verification s|Peak MiB|DB bytes|Lost|Result|\n|---|---|---|---|---|---|---|---|',file=f)
        for n in (100,1000,10000,100000):
            for case in 'AB':
                print(subprocess.check_output([sys.executable,__file__,str(n),case],text=True).strip(),file=f,flush=True)
else:
    n=int(sys.argv[1]);case=sys.argv[2]
    c=config('datasurvive.yml')
    c.testing.records=n
    c.testing.timeout=120
    start=time.perf_counter()
    r=run(['schemas/1.json','schemas/2.json'],[Path(f'datasurvive/example/{case}.sql').read_text()],c)
    elapsed=time.perf_counter()-start
    buf=(ctypes.c_uint64*10)()
    assert ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(buf),80)
    print(f"|{n}|{case}|{elapsed:.4f}|{r['verification_seconds']:.4f}|{buf[1]/2**20:.1f}|{r['database_bytes']}|{r['lost']}|{r['status']}|")
    assert r['lost']==(n if case=='B' else 0) and r['status']==('FAIL' if case=='B' else 'PASS')

