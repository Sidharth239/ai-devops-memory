from fastapi.testclient import TestClient
from incident_service.main import create_app
from incident_service.store import Store
from incident_service import operations as ops
from demo_target.main import app as demo

def test_operations(tmp_path,monkeypatch):
    def upstream(service,path=None,params=None,method='GET',decode=True):
        if not decode:return None
        if service=='prometheus':return {'data':{'result':[{'values':[[1,'0.1'],[2,'0.2']]}]}}
        if service=='loki':return {'data':{'result':[{'values':[['10','example']]}]}}
        if service=='alertmanager':return []
        if method=='POST':return {'active':False}
        return {'simulated_faults':{'error':False}}
    monkeypatch.setattr(ops,'upstream',upstream)
    with TestClient(create_app(Store(str(tmp_path/'x.db')))) as c:
        assert len(c.get('/api/ops/health').json())==7
        assert len(c.get('/api/ops/metrics').json()['series'])==6
        assert c.get('/api/ops/metrics?minutes=100').status_code==422
        assert c.get('/api/ops/logs').json()[0]['line']=='example'
        assert c.get('/api/ops/alerts').json()==[]
        assert c.post('/api/ops/faults',json={'scenario':'error','mode':'off','confirm':False}).status_code==422
        assert c.post('/api/ops/faults',json={'scenario':'error','mode':'off','confirm':True}).status_code==200

def test_access(tmp_path,monkeypatch):
    monkeypatch.setenv('DASHBOARD_ACCESS','protected');monkeypatch.setenv('DASHBOARD_OPERATOR_PASSWORD','operator-demo-1234');monkeypatch.setenv('DASHBOARD_VIEWER_PASSWORD','viewer-demo-12345')
    with TestClient(create_app(Store(str(tmp_path/'x.db')))) as c:
        assert c.get('/').status_code==401
        assert c.get('/api/stats',auth=('viewer','viewer-demo-12345')).status_code==200
        assert c.post('/api/incidents/nope/analyze',auth=('viewer','viewer-demo-12345'),headers={'X-DevOps-Action':'1'}).status_code==403
        assert c.post('/api/incidents/nope/analyze',auth=('operator','operator-demo-1234')).status_code==403
        assert c.post('/api/incidents/nope/analyze',auth=('operator','operator-demo-1234'),headers={'X-DevOps-Action':'1'}).status_code==404
        assert c.get('/health').status_code==200
        assert c.post('/alerts',json={'alerts':[]}).status_code==422

def test_measured_workload():
    with TestClient(demo) as c:
        try:
            c.post('/fault/error/off');assert c.get('/checkout').status_code==200
            c.post('/fault/error/on');assert c.get('/checkout').status_code==500
            assert 'demo_http_requests_total{status="500"}' in c.get('/metrics').text
        finally:c.post('/fault/error/off')
