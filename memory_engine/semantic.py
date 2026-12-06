"""Ollama embeddings + Qdrant index. PostgreSQL remains authoritative."""
import hashlib
import json
import os
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from incident_service.vector_data import incident_text


def request(url, method='GET', data=None, timeout=20):
    req = Request(url, method=method, data=json.dumps(data).encode() if data is not None else None,
                  headers={'Content-Type': 'application/json'})
    with urlopen(req, timeout=timeout) as response:
        return json.load(response)


def semantic_retrieve(current, history, limit=3):
    ollama = os.getenv('OLLAMA_URL', '').rstrip('/')
    qdrant = os.getenv('QDRANT_URL', '').rstrip('/')
    model = os.getenv('EMBED_MODEL', 'nomic-embed-text')
    if not (ollama and qdrant):
        return None, 'not_configured'
    candidates = {r['id']: r for r in history if r.get('status') == 'verified' and r['id'] != current['id'] and r.get('root_cause') and r.get('resolution')}
    if not candidates:
        return [], 'no_verified_history'
    # Include model name in collection identity; never mix vector spaces.
    collection = qdrant + '/collections/experience_' + hashlib.sha256(model.encode()).hexdigest()[:12]
    def embed(texts):
        result = request(ollama+'/api/embed', 'POST', {'model':model, 'input':texts}, timeout=30)['embeddings']
        if len(result) != len(texts) or not result[0] or any(len(v)!=len(result[0]) for v in result):
            raise ValueError('Invalid embedding response')
        return result
    try:
        query = embed(['search_query: '+incident_text(current)])[0]
        try:
            request(collection)
        except HTTPError as e:
            if e.code != 404: raise
            try:
                request(collection,'PUT',{'vectors':{'size':len(query),'distance':'Cosine'}})
            except HTTPError as exc:
                if exc.code != 409: raise
        ids = list(candidates)
        # Reconcile missing vectors after service interruption; no data loss if Qdrant resets.
        for offset in range(0,len(ids),32):
            batch=ids[offset:offset+32]
            existing=request(collection+'/points','POST',{'ids':batch,'with_payload':False,'with_vector':False})['result']
            present={str(p['id']) for p in existing}
            missing=[i for i in batch if i not in present]
            if missing:
                vectors=embed(['search_document: '+incident_text(candidates[i]) for i in missing])
                request(collection+'/points?wait=true','PUT',{'points':[{'id':i,'vector':v,'payload':{'verified':True}} for i,v in zip(missing,vectors)]})
        result=request(collection+'/points/query','POST',{'query':query,'filter':{'must':[{'has_id':ids}]},'limit':limit,'score_threshold':0.65,'with_payload':False})['result']['points']
        matches=[]
        for hit in result:
            r=candidates.get(str(hit['id']))
            if r is None: continue
            matches.append({'id':r['id'],'alert_name':r['alert_name'],'service':r['service'],'score':round(float(hit['score']),3),'root_cause':r['root_cause'],'resolution':r['resolution'],'verified_at':r.get('verified_at'),'why':{'method':'ollama_qdrant_cosine'}})
        return matches,'ok'
    except Exception:
        return None,'semantic_unavailable'
