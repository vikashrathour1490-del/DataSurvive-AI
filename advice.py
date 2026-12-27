import difflib,re
from typing import Protocol

class Advisor(Protocol):
    def explain(self, codes:list[str])->str: ...

class LocalAdvisor:
    def explain(self,codes):
        tips=[]
        if 'Missing records' in codes:
            tips.append('Check DELETE and table recreation. Assert all old IDs survive before dropping the source.')
        if any('value' in x.lower() for x in codes):
            tips.append('Check copied columns and time units. Assert a nonempty Hindi note and a millisecond timestamp survive.')
        if 'SQLITE_CONSTRAINT_FOREIGNKEY' in codes:
            tips.append('A parent reference failed. Check parent insertion order and key mappings.')
        return ' '.join(tips) or 'No specific diagnosis available.'

def candidate(sql):
    # Only offer a diff for a simple, unconditional DELETE. Never print literals.
    pattern=r'(?im)^[ \t]*DELETE\s+FROM\s+[a-zA-Z_]\w*\s*;[ \t]*$'
    matches=list(re.finditer(pattern,sql))
    if len(matches)!=1: raise ValueError('Only one isolated unconditional DELETE is supported')
    m=matches[0]
    return sql[:m.start()]+sql[m.end():],''.join(difflib.unified_diff([m.group()+'\n'],[],fromfile='before',tofile='after',n=0)),sql.count('\n',0,m.start())+1
