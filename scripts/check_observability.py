"""Check live Prometheus and Loki, then confirm Grafana reports healthy."""
import json
import time
from urllib.parse import urlencode
from urllib.request import urlopen, Request


def get(url):
    with urlopen(url,timeout=10) as response:return json.load(response)


def main():
    p=get('http://localhost:9090/api/v1/query?'+urlencode({'query':'up{job="demo-target"}'}))
    assert any(float(x['value'][1])==1 for x in p['data']['result']),p
    print('PASS Prometheus scraping simulator')
    # Generate a harmless simulator log without turning a fault on.
    with urlopen(Request('http://localhost:8001/fault/error/off',method='POST'),timeout=10) as response:response.read()
    for _ in range(24):
        now=time.time_ns()
        q=get('http://localhost:3100/loki/api/v1/query_range?'+urlencode({'query':'{job="demo-target"} |= "scenario=error active=False"','start':now-300_000_000_000,'end':now,'limit':10}))
        if q.get('data',{}).get('result'):break
        time.sleep(5)
    else:raise RuntimeError('No simulator recovery log found in Loki')
    print('PASS Loki simulator log ingestion')
    assert get('http://localhost:3000/api/health')['database']=='ok'
    print('PASS Grafana health (open dashboard to verify panels)')

if __name__=='__main__':main()
