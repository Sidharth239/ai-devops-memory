import os
from fastapi.testclient import TestClient
from incident_service.main import create_app
from incident_service.store import Store
from demo_target.main import app as demo_app
import pytest

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('LLM_API_KEY','')
    if os.getenv('TEST_POSTGRES') == '1':
        store = Store()
        store.initialize()
        with store.connection() as conn:
            store.execute(conn,'DELETE FROM incidents')
    else:
        store = Store(str(tmp_path/'test.sqlite3'))
    with TestClient(create_app(store)) as c:
        yield c

def alert(start='2026-01-01T00:00:00Z', status='firing', name='HighErrorRate',service='checkout',fingerprint='test-error'):
    return {'status':status,'labels':{'alertname':name,'service':service,'severity':'critical'}, 'annotations':{'summary':'Checkout HTTP error rate high' if name=='HighErrorRate' else 'Worker memory pressure high','description':'Elevated 5xx errors from upstream' if name=='HighErrorRate' else 'Heap growth and cache limits'},'startsAt':start,'fingerprint':fingerprint}

def send(client,a):
    response=client.post('/alerts',json={'alerts':[a]})
    assert response.status_code==200,response.text
    return response.json()['results'][0]

def test_full_memory_loop(client):
    first=send(client,alert());ident=first['id'];assert first['outcome']=='created'
    assert send(client,alert())=={'id':ident,'outcome':'duplicate'}
    initial=client.post(f'/api/incidents/{ident}/analyze').json()
    assert initial['matches']==[] and initial['mode']=='local_runbook'
    data={'root_cause':'Simulated upstream error flag enabled','resolution':'Disable the simulated error flag and check metric recovery'}
    assert client.post(f'/api/incidents/{ident}/verify',json=data).status_code==409
    assert send(client,alert(status='resolved'))['outcome']=='recovered'
    assert client.get(f'/api/incidents/{ident}').json()['status']=='open'
    assert client.post(f'/api/incidents/{ident}/verify',json=data).status_code==200
    assert client.post(f'/api/incidents/{ident}/verify',json=data).status_code==409
    assert send(client,alert())['outcome']=='duplicate'
    assert client.get(f'/api/incidents/{ident}').json()['monitoring_status']=='resolved'
    next_id=send(client,alert(start='2026-01-01T00:05:00Z'))['id'];assert next_id!=ident
    response=client.post(f'/api/incidents/{next_id}/analyze').json()
    assert response['mode']=='local_memory'
    assert response['matches'][0]['id']==ident
    assert response['matches'][0]['score']==1
    assert response['matches'][0]['resolution']==data['resolution']
    assert client.get('/api/stats').json()=={'total':2,'open':1,'verified':1,'firing':1}
    assert len(client.get('/api/incidents?status=verified').json())==1

def test_unknown_recovery(client):
    assert send(client,alert(status='resolved'))=={'id':None,'outcome':'unknown_recovery'}
    assert client.get('/api/stats').json()['total']==0

def test_validation_and_routes(client):
    assert client.get('/health').status_code==200
    assert 'AI DevOps Memory' in client.get('/').text
    assert client.get('/static/app.js').status_code==200
    assert client.post('/alerts',json={'alerts':[]}).status_code==422
    assert client.post('/alerts',json={'alerts':[alert(start='bad')]}).status_code==422
    assert client.get('/api/incidents/missing').status_code==404
    assert client.get('/api/incidents?limit=0').status_code==422

def test_unrelated_history(client):
    i=send(client,alert())['id'];send(client,alert(status='resolved'))
    assert client.post(f'/api/incidents/{i}/verify',json={'root_cause':'Upstream errors','resolution':'Disable upstream fault'}).status_code==200
    other=send(client,alert(name='HighMemoryUsage',service='worker',fingerprint='memory'))['id']
    assert client.post(f'/api/incidents/{other}/analyze').json()['matches']==[]

def test_demo_target():
    with TestClient(demo_app) as c:
        try:
            assert c.post('/fault/error/on').status_code==200
            assert 'demo_error_ratio 0.45' in c.get('/metrics').text
            assert c.post('/fault/error/off').status_code==200
            assert 'demo_error_ratio 0.01' in c.get('/metrics').text
            assert c.post('/fault/unknown/on').status_code==400
        finally:
            c.post('/fault/error/off')
