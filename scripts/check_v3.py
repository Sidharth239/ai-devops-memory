"""Local live verification, no fault injection. Run after Compose and model setup."""
import json,time
from urllib.request import urlopen
base='http://127.0.0.1:8000'
def get(path):
    with urlopen(base+path,timeout=30) as r:return json.load(r)
health=get('/api/ops/health');assert all(x=='reachable' for x in health.values()),health
print('PASS unified service health',flush=True)
assert isinstance(get('/api/ops/alerts'),list);print('PASS unified alerts',flush=True)
assert isinstance(get('/api/ops/logs'),list);print('PASS unified logs endpoint',flush=True)
assert 'simulated_faults' in get('/api/ops/faults');print('PASS unified demo controls state',flush=True)
for _ in range(30):
    data=get('/api/ops/metrics')['series']
    if all(data[k] for k in ['error_ratio','latency_seconds','memory_ratio','requests_per_second']):break
    time.sleep(3)
else:raise AssertionError('Missing expected metrics: '+str(data))
print('PASS unified metric series',flush=True)
print('PASS unified API smoke (browser and fault actions still require verification)')
