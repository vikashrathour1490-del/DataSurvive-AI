import os,time,json
from typing import Literal
from pydantic import BaseModel,Field,ConfigDict
from .model import categories

class Advice(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    explanation:str
    causes:list[str]
    candidate_sql:str
    edge_cases:list[str]
    impact:str
    regression_test:str

class Options(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    provider:Literal['disabled','gemini','openai','ollama']='disabled'
    model:str=Field('',max_length=120)
    timeout:int=Field(30,ge=1,le=120)
    retries:int=Field(0,ge=0,le=3)
    tokens:int=Field(512,ge=64,le=4096)
    budget_usd:float=Field(0,ge=0)
    max_usd_per_million:float=Field(0,ge=0)

def request(o,prompt,key):
    schema=Advice.model_json_schema()
    if o.provider=='openai':
        from openai import OpenAI
        with OpenAI(api_key=key,base_url='https://api.openai.com/v1',timeout=o.timeout,max_retries=0) as client:
            r=client.chat.completions.create(model=o.model,messages=[dict(role='user',content=prompt)],max_completion_tokens=o.tokens,response_format=dict(type='json_schema',json_schema=dict(name='advice',schema=schema,strict=True)))
            return r.choices[0].message.content,r.usage.total_tokens
    if o.provider=='gemini':
        from google import genai
        from google.genai import types
        with genai.Client(api_key=key,vertexai=False,http_options=types.HttpOptions(timeout=o.timeout*1000,retry_options=types.HttpRetryOptions(attempts=1))) as client:
            r=client.models.generate_content(model=o.model,contents=prompt,config=types.GenerateContentConfig(response_mime_type='application/json',response_json_schema=schema,max_output_tokens=o.tokens))
            return r.text,r.usage_metadata.total_token_count
    from ollama import Client
    r=Client(host='http://127.0.0.1:11434',timeout=o.timeout,trust_env=False).chat(model=o.model,messages=[dict(role='user',content=prompt)],format=schema,options={'num_predict':o.tokens})
    return r.message.content,(r.prompt_eval_count or 0)+(r.eval_count or 0)

def analyze(o,report,cloud=False):
    if o.provider=='disabled': return {'status':'disabled'}
    if not o.model: raise ValueError('Select a model')
    key=''
    if o.provider!='ollama':
        if not cloud: raise ValueError('Remote provider requires explicit --cloud')
        key=os.getenv('OPENAI_API_KEY' if o.provider=='openai' else 'GEMINI_API_KEY')
        if not key: raise ValueError('Missing provider key')
        if not o.max_usd_per_million or (2048+o.tokens)*(1+o.retries)*o.max_usd_per_million/1e6>o.budget_usd:
            raise ValueError('Estimated per-command budget exceeded or price missing')
    codes=sorted(categories.intersection(x['title'] for x in report['findings']))
    if not codes: raise ValueError('No supported categories')
    prompt='Explain SQLite findings as hypotheses. Suggest regression tests and fixes. Leave candidate_sql empty if intent unknown. '+json.dumps(codes)
    for attempt in range(o.retries+1):
        try:
            data,usage=request(o,prompt,key)
            if key: data=data.replace(key,'[redacted]')
            return dict(status='Unverified advice',tokens=usage,attempts=attempt+1,advice=Advice.model_validate_json(data).model_dump())
        except Exception as exc:
            code=getattr(exc,'status_code',None) or getattr(exc,'code',None)
            retry=code in (429,500,502,503,504) or any(s in type(exc).__name__ for s in ('Timeout','Connection','ConnectError'))
            if attempt==o.retries or not retry: raise ValueError('Model request failed or invalid structured response') from None
            time.sleep(2**attempt)

