from memory_engine.semantic import semantic_retrieve
from memory_engine.analysis import analyze


def test_semantic_index_and_grounding(monkeypatch):
    monkeypatch.setenv('OLLAMA_URL','http://ollama:11434')
    monkeypatch.setenv('QDRANT_URL','http://qdrant:6333')
    current={'id':'current','alert_name':'HighLatency','service':'checkout','summary':'Slow request'}
    past={**current,'id':'past','status':'verified','root_cause':'Slow query','resolution':'Optimize query'}
    calls=[]
    def fake(url,method='GET',data=None,timeout=20):
        calls.append((url,method,data))
        if url.endswith('/api/embed'):return {'embeddings':[[0.1,0.9] for _ in data['input']]}
        if url.endswith('/points/query'):
            assert data['filter']['must']==[{'has_id':['past']}]
            return {'result':{'points':[{'id':'past','score':0.91},{'id':'unverified','score':0.99}]}}
        if url.endswith('/points?wait=true'):
            assert data['points'][0]['id']=='past'
            return {'result':{'status':'completed'}}
        if url.endswith('/points'):return {'result':[]}
        return {'result':{}}
    monkeypatch.setattr('memory_engine.semantic.request',fake)
    matches,status=semantic_retrieve(current,[past,{**past,'id':'unverified','status':'open'}])
    assert status=='ok' and len(matches)==1 and matches[0]['resolution']=='Optimize query'
    assert any('search_document:' in str(d) for _,_,d in calls)


def test_ollama_chat_and_failure(monkeypatch):
    monkeypatch.setenv('OLLAMA_URL','http://ollama:11434')
    def fake(url,method,data,timeout):
        assert url.endswith('/api/chat') and data['model']=='qwen2.5:3b' and data['stream'] is False
        return {'message':{'content':'Check slow queries.'}}
    monkeypatch.setattr('memory_engine.analysis.request',fake)
    result=analyze({'id':'a','alert_name':'HighLatency'},[])
    assert result['llm_status']=='ollama_ok' and result['llm_advice']=='Check slow queries.'
    def fail(*args,**kwargs):raise OSError('offline')
    monkeypatch.setattr('memory_engine.analysis.request',fail)
    assert analyze({'id':'a','alert_name':'HighLatency'},[])['mode']=='local_runbook'
