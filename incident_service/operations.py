"""Bounded, allowlisted operations API. Never proxies arbitrary URLs or queries."""
import json, os, time, hmac, base64
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from fastapi import APIRouter, HTTPException, Query, Request as Incoming
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Literal

router=APIRouter(prefix='/api/ops')
SERVICES={'prometheus':('PROMETHEUS_URL','http://prometheus:9090','/-/ready'), 'alertmanager':('ALERTMANAGER_URL','http://alertmanager:9093','/-/ready'), 'grafana':('GRAFANA_URL','http://grafana:3000','/api/health'), 'loki':('LOKI_URL','http://loki:3100','/ready'), 'qdrant':('QDRANT_URL','http://qdrant:6333','/readyz'), 'ollama':('OLLAMA_URL','http://ollama:11434','/api/tags'), 'demo':('DEMO_TARGET_URL','http://demo-target:8001','/')}
METRICS={'error_ratio':'demo_error_ratio','latency_seconds':'demo_latency_seconds','memory_ratio':'demo_memory_ratio','requests_per_second':'sum(rate(demo_http_requests_total[1m]))','measured_error_ratio':'sum(rate(demo_http_requests_total{status="500"}[1m])) / sum(rate(demo_http_requests_total[1m]))','measured_latency_seconds':'sum(rate(demo_http_duration_seconds_sum[1m])) / sum(rate(demo_http_duration_seconds_count[1m]))'}
def upstream(service,path=None,params=None,method='GET',decode=True):
    key,default,health=SERVICES[service]
    url=(os.getenv(key) or default).rstrip('/')+(path or health)
    if params:url+='?'+urlencode(params)
    with urlopen(Request(url,method=method),timeout=5) as r:
        body=r.read(2_000_001)
        if len(body)>2_000_000:raise ValueError('response too large')
        return json.loads(body) if decode else None

def protected(service,*a,**kw):
    try:return upstream(service,*a,**kw)
    except Exception:raise HTTPException(503,service+' unavailable') from None

@router.get('/health')
def health():
    def probe(service):
        try:upstream(service,decode=False);return service,'reachable'
        except Exception:return service,'unavailable'
    with ThreadPoolExecutor(max_workers=7) as pool:return dict(pool.map(probe,SERVICES))

@router.get('/metrics')
def metrics(minutes:int=Query(15,ge=5,le=60)):
    end=int(time.time()); start=end-minutes*60
    def fetch(item):
        name,expr=item
        try:
            r=upstream('prometheus','/api/v1/query_range',{'query':expr,'start':start,'end':end,'step':15})
            return name,r['data']['result'][0]['values'] if r['data']['result'] else []
        except Exception:return name,None
    with ThreadPoolExecutor(max_workers=6) as pool:return {'series':dict(pool.map(fetch,METRICS.items())), 'minutes':minutes}

@router.get('/alerts')
def alerts():
    rows=protected('alertmanager','/api/v2/alerts')
    return [{'name':r.get('labels',{}).get('alertname'),'service':r.get('labels',{}).get('service'),'severity':r.get('labels',{}).get('severity'),'state':r.get('status',{}).get('state'),'starts_at':r.get('startsAt')} for r in rows[:100]]

@router.get('/logs')
def logs(minutes:int=Query(15,ge=1,le=60)):
    end=time.time_ns();data=protected('loki','/loki/api/v1/query_range',{'query':'{job="demo-target"}','start':end-minutes*60*10**9,'end':end,'limit':100,'direction':'backward'})
    rows=[{'timestamp':ts,'line':line[:2000]} for stream in data['data']['result'] for ts,line in stream['values']]
    return sorted(rows,key=lambda r:int(r['timestamp']),reverse=True)[:100]

@router.get('/faults')
def faults():return protected('demo','/')
class Fault(BaseModel):
    scenario:Literal['error','latency','memory']; mode:Literal['on','off']; confirm:Literal[True]
@router.post('/faults')
def change_fault(payload:Fault):
    return protected('demo',f'/fault/{payload.scenario}/{payload.mode}',method='POST')

@router.get('/session')
def session(request:Incoming):return {'role':getattr(request.state,'role','local-operator')}

def configure_access(app):
    """Optional HTTP Basic roles for HTTPS sharing. Local mode preserves V2 scripts.
    /alerts is internal only when shared; a gateway must exclude it from public ingress.
    """
    @app.middleware('http')
    async def access(request,call_next):
        mode=os.getenv('DASHBOARD_ACCESS','local')
        if mode!='local' and request.url.path not in ('/health','/alerts'):
            operator=os.getenv('DASHBOARD_OPERATOR_PASSWORD','');viewer=os.getenv('DASHBOARD_VIEWER_PASSWORD','')
            if mode!='protected' or min(len(operator),len(viewer))<16 or operator==viewer:
                return JSONResponse({'detail':'Protected access not configured'},503)
            try:
                scheme,token=request.headers.get('authorization','').split(' ',1)
                if scheme.lower()!='basic':raise ValueError()
                user,pw=base64.b64decode(token,validate=True).decode().split(':',1)
            except Exception:user,pw='',''
            if user=='operator' and hmac.compare_digest(pw.encode(),operator.encode()):role='operator'
            elif user=='viewer' and hmac.compare_digest(pw.encode(),viewer.encode()):role='viewer'
            else:return JSONResponse({'detail':'Authentication required'},401,headers={'WWW-Authenticate':'Basic realm="DevOps Memory", charset="UTF-8"'})
            request.state.role=role
            if request.method not in ('GET','HEAD','OPTIONS'):
                if role!='operator':return JSONResponse({'detail':'Operator access required'},403)
                if request.headers.get('x-devops-action')!='1':return JSONResponse({'detail':'Missing action header'},403)
        response=await call_next(request)
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='no-referrer'
        return response
