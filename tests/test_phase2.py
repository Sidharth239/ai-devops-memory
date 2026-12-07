from fastapi.testclient import TestClient
from demo_target import shop
from incident_service import phase2
from incident_service.main import create_app
from incident_service.store import Store

def test_shop_failure(monkeypatch):
    monkeypatch.setattr(shop,'ROLE','payment')
    with TestClient(shop.app) as c:
        try:
            c.post('/state',json={'mode':'normal'});assert c.post('/process').status_code==200
            c.post('/state',json={'mode':'error'});r=c.post('/process');assert r.status_code==503 and r.json()['dependency']=='payment'
            assert 'shop_requests_total{service="payment",status="503"}' in c.get('/metrics').text
        finally:c.post('/state',json={'mode':'normal'})

def test_checkout_propagates(monkeypatch):
    monkeypatch.setattr(shop,'ROLE','checkout');monkeypatch.setattr(shop,'state','normal');monkeypatch.setattr(shop,'call',lambda service:(503,{'dependency':'payment','reason':'controlled failure'}))
    assert shop.transact()==(503,{'dependency':'payment','reason':'controlled failure'})

def test_shop_api_and_roles(tmp_path,monkeypatch):
    monkeypatch.setattr(phase2,'shop_request',lambda service,path,body=None:(200,{'mode':'normal'}))
    monkeypatch.setenv('DASHBOARD_ACCESS','protected');monkeypatch.setenv('DASHBOARD_OPERATOR_PASSWORD','operator-demo-1234');monkeypatch.setenv('DASHBOARD_VIEWER_PASSWORD','viewer-demo-12345')
    with TestClient(create_app(Store(str(tmp_path/'x.db')))) as c:
        h={'X-DevOps-Action':'1'};v=('viewer','viewer-demo-12345');o=('operator','operator-demo-1234');payload={'service':'payment','mode':'error','confirm':True}
        assert len(c.get('/api/ops/shop',auth=v).json())==4
        assert c.post('/api/ops/shop/action',json=payload,auth=v,headers=h).status_code==403
        assert c.post('/api/ops/shop/action',json=payload,auth=o).status_code==403
        assert c.post('/api/ops/shop/action',json={**payload,'service':'postgres'},auth=o,headers=h).status_code==422
        assert c.post('/api/ops/shop/action',json={**payload,'confirm':False},auth=o,headers=h).status_code==422
        assert c.post('/api/ops/shop/action',json=payload,auth=o,headers=h).status_code==200

def test_kube_readonly_config():
    from pathlib import Path
    import yaml
    resources=list(yaml.safe_load_all((Path(__file__).resolve().parents[1]/'k8s/stack.yaml').read_text()))
    role=next(r for r in resources if r['kind']=='Role');assert all(set(r['verbs'])=={'get','list'} for r in role['rules'])
    assert all(set(r['resources'])<={'pods','deployments'} for r in role['rules'])
