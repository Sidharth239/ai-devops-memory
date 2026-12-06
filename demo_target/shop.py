"""Isolated teaching shop: HTTP service calls, no real payments or customer data."""
import os, json, time, logging
from threading import Lock
from collections import Counter
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, PlainTextResponse
from typing import Literal
from pydantic import BaseModel

app=FastAPI(title='Teaching shop service')
ROLE=os.getenv('SHOP_ROLE','checkout')
PORTS={'checkout':8100,'order':8100,'payment':8100,'inventory':8100}
lock=Lock(); state='normal'; counts=Counter(); elapsed=Counter(); deps=Counter()
logger=logging.getLogger('uvicorn.error')

def call(service):
    try:
        with urlopen(Request(os.getenv('SHOP_'+service.upper()+'_URL',f'http://shop-{service}:8100').rstrip('/')+'/process',method='POST'),timeout=2) as r:
            return r.status,json.loads(r.read(8192))
    except HTTPError as e:
        try:return e.code,json.loads(e.read(8192))
        except (ValueError,OSError):return e.code,{'dependency':service,'reason':'upstream HTTP failure'}
    except (OSError,ValueError):
        return 503,{'dependency':service,'reason':'upstream unavailable or timed out'}

def transact():
    with lock: mode=state
    if mode=='error': return 503,{'dependency':ROLE,'reason':'controlled failure'}
    if mode=='slow': time.sleep(1.0)
    for service in {'checkout':['order'],'order':['inventory','payment']}.get(ROLE,[]):
        code,body=call(service)
        with lock: deps[service,code]+=1
        if code!=200:return 503,{'dependency':body.get('dependency',service),'reason':body.get('reason','upstream failed')}
    return 200,{'service':ROLE,'result':'synthetic transaction accepted'}

@app.get('/health')
def health():return {'service':ROLE,'status':'ready'}
@app.get('/state')
def get_state():
    with lock:return {'service':ROLE,'mode':state}
class Mode(BaseModel):mode:Literal['normal','error','slow']
@app.post('/state')
def set_state(payload:Mode):
    global state
    with lock:state=payload.mode
    logger.info('shop service=%s controlled mode=%s',ROLE,state)
    return get_state()
@app.post('/process')
def process():
    start=time.monotonic(); code,body=transact()
    with lock: counts[code]+=1;elapsed[code]+=time.monotonic()-start
    logger.info('shop service=%s code=%s dependency=%s',ROLE,code,body.get('dependency','none'))
    return JSONResponse(body,status_code=code)
@app.get('/metrics',response_class=PlainTextResponse)
def metrics():
    with lock:
        lines=['# TYPE shop_requests_total counter','# TYPE shop_duration_seconds_sum counter','# TYPE shop_duration_seconds_count counter','# TYPE shop_dependency_requests_total counter']
        for code in (200,503):
            labels=f'service="{ROLE}",status="{code}"'
            lines += [f'shop_requests_total{{{labels}}} {counts[code]}',f'shop_duration_seconds_sum{{{labels}}} {elapsed[code]}',f'shop_duration_seconds_count{{{labels}}} {counts[code]}']
        for (dep,code),n in deps.items():lines.append(f'shop_dependency_requests_total{{service="{ROLE}",dependency="{dep}",status="{code}"}} {n}')
        return '\n'.join(lines)+'\n'
