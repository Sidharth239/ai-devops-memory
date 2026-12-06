"""Real Compose integration smoke test; does not POST directly to /alerts.
Run against an idle, dedicated local demonstration stack. Creates real demo records.
"""
import argparse
import json
import time
from urllib.request import Request, urlopen

BASE='http://localhost:8000'
TARGET='http://localhost:8001'

def call(url, method='GET', data=None):
    req=Request(url,method=method,headers={'Content-Type':'application/json'},data=json.dumps(data).encode() if data is not None else None)
    with urlopen(req,timeout=300) as r:return json.load(r)

def wait_for(label, fn, timeout=120):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        result=fn()
        if result:return result
        time.sleep(3)
    raise RuntimeError('Timed out: '+label)

def rows():return call(BASE+'/api/incidents?limit=500')
def fault(mode):return call(TARGET+'/fault/error/'+mode,'POST')
def new_incident(exclude):return next((r for r in rows() if r['id'] not in exclude and r['alert_name']=='HighErrorRate' and r['monitoring_status']=='firing'),None)
def recovered(ident):return call(BASE+'/api/incidents/'+ident)['monitoring_status']=='resolved'

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--require-ai",action="store_true",help="Fail unless live Qdrant retrieval and Ollama chat both succeed")
    args=parser.parse_args()
    assert call(BASE+'/health')['database']=='postgresql','Compose smoke requires PostgreSQL'
    assert not call(TARGET+'/')['simulated_faults']['error'],'Turn off error fault first'
    assert not any(r['alert_name']=='HighErrorRate' and r['monitoring_status']=='firing' for r in rows()),'Wait for previous occurrence to recover first'
    old={r['id'] for r in rows()}
    try:
        fault('on');first=wait_for('automatic firing webhook',lambda:new_incident(old));print('PASS automatic webhook and database:',first['id'],flush=True)
        fault('off');wait_for('automatic recovery webhook',lambda:recovered(first['id']));print('PASS recovery',flush=True)
        resolution={'root_cause':'Controlled simulation: checkout error flag was enabled','resolution':'Disable the demo error flag and verify the error ratio is normal'}
        result=call(BASE+'/api/incidents/'+first['id']+'/verify','POST',resolution);assert result['status']=='verified';print('PASS verified memory saved',flush=True)
        old={r['id'] for r in rows()};fault('on');second=wait_for('new occurrence',lambda:new_incident(old))
        result=call(BASE+'/api/incidents/'+second['id']+'/analyze','POST');assert any(m['id']==first['id'] for m in result['matches']),result
        print('PASS historical retrieval:',first['id'],'->',second['id'],flush=True)
        print('Retrieval:',result['retrieval_mode'],'LLM:',result['llm_status'],flush=True)
        if args.require_ai:
            assert result['retrieval_mode']=='semantic_qdrant' and result['llm_status']=='ollama_ok' and result['llm_advice'],result
            print('PASS live semantic retrieval and Qwen inference',flush=True)
    finally:
        fault('off')
    wait_for('final recovery',lambda:recovered(second['id']));print('PASS full integration smoke',flush=True)

if __name__=='__main__':main()
