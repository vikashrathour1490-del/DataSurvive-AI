"""Opt-in advice. Only closed-set categories may cross the process boundary."""
import json, os, http.client

categories={'Missing records','Unexpected records','Changed value, intent unknown',
            'Value differs from preservation rule','Target schema mismatch','SQLITE_CONSTRAINT_FOREIGNKEY'}

def explain(report,cloud=False,tokens=256):
    if not 64<=tokens<=1024: raise ValueError('Token limit must be 64 to 1024')
    codes=sorted(categories.intersection(f['title'] for f in report['findings']))
    if not codes: raise ValueError('No supported finding categories')
    headers={'Content-Type':'application/json'}
    key=''
    if cloud:
        key=os.environ.get('OPENAI_API_KEY','')
        if not key: raise ValueError('Set OPENAI_API_KEY for explicit cloud mode')
        headers['Authorization']='Bearer '+key
        conn=http.client.HTTPSConnection('api.openai.com',timeout=30)
    else:
        conn=http.client.HTTPConnection('127.0.0.1',1234,timeout=60)
    body={'model':'gpt-4o-mini' if cloud else 'local-model','max_tokens':tokens,
          'messages':[{'role':'user','content':'Explain these SQLite simulation categories. Suggest possible causes, preservation rules and regression cases. State uncertainty. '+json.dumps(codes)}]}
    try:
        conn.request('POST','/v1/chat/completions',json.dumps(body),headers)
        res=conn.getresponse()
        if res.status!=200: raise ValueError(f'Model HTTP {res.status}')
        answer=json.loads(res.read(65536))['choices'][0]['message']['content']
        if key: answer=answer.replace(key,'[redacted]')
        return ''.join(ch for ch in answer if ch.isprintable() or ch=='\n')
    finally: conn.close()
