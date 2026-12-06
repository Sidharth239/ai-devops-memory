"""Fixed-target teaching-shop controls and namespace-scoped read-only Kubernetes view."""
import json, os, ssl, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from concurrent.futures import ThreadPoolExecutor
from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
router=APIRouter(prefix='/api/ops')
SHOP=('checkout','order','inventory','payment')
def shop_request(service,path,body=None):
    if service not in SHOP: raise ValueError('Unknown service')
    req=Request(os.getenv('SHOP_'+service.upper()+'_URL',f'http://shop-{service}:8100').rstrip('/')+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    try:
        with urlopen(req,timeout=8) as r:return r.status,json.loads(r.read(65536))
    except HTTPError as e:return e.code,json.loads(e.read(65536))
    except (OSError,ValueError):return 503,{'reason':'service unavailable'}
@router.get('/shop')
def shop():
    def probe(name):
        code,body=shop_request(name,'/state');return {'service':name,'reachable':code==200,'mode':body.get('mode','unknown')}
    with ThreadPoolExecutor(max_workers=4) as pool:return list(pool.map(probe,SHOP))
class ShopAction(BaseModel):
    service:Literal['checkout','order','inventory','payment'];mode:Literal['normal','error','slow'];confirm:Literal[True]
@router.post('/shop/action')
def action(payload:ShopAction):
    code,body=shop_request(payload.service,'/state',{'mode':payload.mode})
    if code!=200:raise HTTPException(503,'Teaching service unavailable')
    return body
@router.post('/shop/transaction')
def transaction():
    start=time.monotonic();code,body=shop_request('checkout','/process',{})
    return {'http_status':code,'elapsed_ms':round((time.monotonic()-start)*1000,1),'result':body}
SA=Path('/var/run/secrets/kubernetes.io/serviceaccount')
def kube_get(path):
    namespace=(SA/'namespace').read_text().strip()
    if namespace!='devops-memory':raise ValueError('unexpected namespace')
    token=(SA/'token').read_text().strip();ctx=ssl.create_default_context(cafile=str(SA/'ca.crt'))
    req=Request('https://kubernetes.default.svc'+path.format(ns=namespace),headers={'Authorization':'Bearer '+token})
    with urlopen(req,context=ctx,timeout=5) as r:return json.loads(r.read(2_000_000))['items']
@router.get('/kubernetes')
def kubernetes():
    if not (SA/'token').exists():return {'available':False,'reason':'Compose mode; Kubernetes API not attached','pods':[],'deployments':[]}
    try:
        pods=kube_get('/api/v1/namespaces/{ns}/pods');deploys=kube_get('/apis/apps/v1/namespaces/{ns}/deployments')
        return {'available':True,'pods':[{'name':p['metadata']['name'],'phase':p['status'].get('phase'),'ready':sum(bool(x.get('ready')) for x in p['status'].get('containerStatuses',[])),'containers':len(p['spec']['containers']),'restarts':sum(x.get('restartCount',0) for x in p['status'].get('containerStatuses',[]))} for p in pods], 'deployments':[{'name':d['metadata']['name'],'ready':d.get('status',{}).get('readyReplicas',0),'desired':d['spec'].get('replicas',1)} for d in deploys]}
    except Exception:return {'available':False,'reason':'Kubernetes API unavailable or RBAC denied','pods':[],'deployments':[]}

@router.get('/shop/metrics')
def shop_metrics():
    from incident_service.operations import upstream
    queries={'rps':'sum by (service) (rate(shop_requests_total[1m]))','error_percent':'100 * sum by (service) (rate(shop_requests_total{status="503"}[1m])) / sum by (service) (rate(shop_requests_total[1m]))','latency_ms':'1000 * sum by (service) (rate(shop_duration_seconds_sum[1m])) / sum by (service) (rate(shop_duration_seconds_count[1m]))'}
    import math
    output={name:{'service':name} for name in SHOP}
    for field,query in queries.items():
        try:
            result=upstream('prometheus','/api/v1/query',{'query':query})
            for row in result['data']['result']:
                name=row['metric'].get('service');value=float(row['value'][1])
                if name in output and math.isfinite(value):output[name][field]=value
        except Exception:pass
    return list(output.values())
