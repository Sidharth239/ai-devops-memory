"""Bounded local HTTP workload. Does not alter fault flags."""
import argparse,time,statistics
from urllib.request import urlopen
from urllib.error import HTTPError
p=argparse.ArgumentParser();p.add_argument('--seconds',type=int,default=60,choices=range(5,301));p.add_argument('--interval',type=float,default=.5);a=p.parse_args()
if not .2<=a.interval<=5:p.error('interval must be 0.2–5 seconds')
end=time.monotonic()+a.seconds; durations=[]; errors=0
while time.monotonic()<end:
    start=time.monotonic()
    try:
        with urlopen('http://127.0.0.1:8001/checkout',timeout=5) as r:r.read()
    except HTTPError:errors+=1
    except OSError:errors+=1
    durations.append(time.monotonic()-start);time.sleep(a.interval)
print(f'Observed {len(durations)} requests; {errors} failures; mean latency {statistics.mean(durations):.3f}s')
