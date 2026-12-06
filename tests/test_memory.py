from memory_engine.retrieval import retrieve
from memory_engine.analysis import analyze

def test_retrieval_only_verified_and_not_self():
    current={'id':'now','alert_name':'HighLatency','service':'checkout','summary':'Slow database queries'}
    base={**current,'root_cause':'Slow query','resolution':'Optimize query','status':'verified'}
    assert retrieve(current,[base,{**base,'id':'unverified','status':'open'}])==[]
    matches=retrieve(current,[{**base,'id':'past'}]);assert matches[0]['id']=='past' and matches[0]['score']==1

def test_optional_provider_fallback(monkeypatch):
    for key,val in [('LLM_API_URL','https://example.invalid'),('LLM_API_KEY','fake'),('LLM_MODEL','test')]:
        monkeypatch.setenv(key,val)
    def fail(*args,**kwargs):raise OSError('offline')
    monkeypatch.setattr('memory_engine.analysis.urlopen',fail)
    data=analyze({'id':'a','alert_name':'HighLatency'},[])
    assert data['llm_status']=='provider_unavailable' and data['mode']=='local_runbook'
