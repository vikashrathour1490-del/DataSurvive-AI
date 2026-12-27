import difflib,re
from .core import load,schema,quote,Rule,check

def rebuild(old,new,c,source):
    # Restrict to a single leaf table. Preserve every undeclared field.
    _,d=load(old,c.testing)
    _,target=load(new,c.testing)
    a,b=schema(d),schema(target)
    check(a.keys()==b.keys(),'Table additions/removals require review')
    names=[n for n in a if a[n]!=b[n]]
    if not names: names=[n for n in a if re.search(r'\b'+re.escape(n)+r'\b',source,re.I)]
    check(len(names)==1,'Need one identifiable table')
    n=names[0]
    check(not any(f[2]==n for v in a.values() for f in v[1]),'Incoming references require review')
    r=next((r for r in c.rules if r.table==n),Rule(table=n))
    check(r.preserve is None or set(r.preserve)==set(a[n][0])-set(r.remove),'Partial intent unknown')
    cols=[]; expr=[]
    for k,v in a[n][0].items():
        if k in r.remove: continue
        dest=r.rename.get(k,k)
        check(dest in b[n][0] and b[n][0][dest][0]==v[0],'Declare mapping or review type conversion')
        cols.append(quote(dest))
        expr.append(quote(k)+(' / 1000' if k in r.transform else ''))
    for k,(kind,req,default,pk) in b[n][0].items():
        check(quote(k) in cols or (default is not None and default.upper()!='NULL') or not req,'No target default')
    table=quote(n)
    ddl=target.execute("select sql from sqlite_master where name=? and type='table'",(n,)).fetchone()[0]
    indexes=[x[0] for x in target.execute("select sql from sqlite_master where tbl_name=? and type='index' and sql is not null",(n,))]
    return ';\n'.join(['BEGIN',f'ALTER TABLE {table} RENAME TO "__ds_backup"',ddl,
        f'INSERT INTO {table} ({", ".join(cols)}) SELECT {", ".join(expr)} FROM "__ds_backup"',
        'DROP TABLE "__ds_backup"',*indexes,'COMMIT'])+';\n'

def patch(source,result):
    return ''.join(difflib.unified_diff((source.rstrip()+'\n').splitlines(True),result.splitlines(True),'a/migration.sql','b/migration.sql'))

