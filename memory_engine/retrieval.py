"""Explainable local retrieval using weighted TF-IDF cosine and alert metadata."""
from collections import Counter
from math import log, sqrt
import re

STOP = set('a an the is are was were and or to of for in on at with from it this that as be exceeds inspect high'.split())

def tokens(incident):
    text = ' '.join(str(incident.get(k) or '') for k in ('alert_name','service','summary','description'))
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
    return Counter(t for t in re.findall(r'[a-z0-9]+', text.lower()) if t not in STOP and len(t)>1)

def retrieve(current, history, limit=3):
    candidates = [r for r in history if r.get('status') == 'verified' and r.get('id') != current.get('id') and r.get('resolution') and r.get('root_cause')]
    if not candidates:
        return []
    counts = [tokens(current)] + [tokens(r) for r in candidates]
    df = Counter(t for c in counts for t in c)
    n = len(counts)
    def vector(c):
        return {t:(1+log(v))*(1+log((n+1)/(df[t]+1))) for t,v in c.items()}
    query = vector(counts[0])
    def cosine(v):
        den = sqrt(sum(x*x for x in query.values())*sum(x*x for x in v.values()))
        return sum(query[t]*v.get(t,0) for t in query)/den if den else 0
    matches = []
    for r,c in zip(candidates,counts[1:]):
        name = r.get('alert_name') == current.get('alert_name') and current.get('alert_name') not in ('UnknownAlert',None,'')
        service = r.get('service') == current.get('service') and current.get('service') not in ('unknown',None,'')
        similarity = cosine(vector(c))
        score = 0.7*similarity + 0.2*name + 0.1*service
        # Matching service alone cannot qualify an unrelated incident.
        if score < 0.35 or (not name and similarity < 0.5):
            continue
        matches.append({'id':r['id'],'alert_name':r['alert_name'],'service':r['service'], 'score':round(min(score,1),3), 'root_cause':r['root_cause'],'resolution':r['resolution'],'verified_at':r.get('verified_at'), 'why':{'text_similarity':round(similarity,3),'same_alert':bool(name),'same_service':bool(service)}})
    return sorted(matches, key=lambda r:(r['score'],r['verified_at'] or '',r['id']),reverse=True)[:limit]
