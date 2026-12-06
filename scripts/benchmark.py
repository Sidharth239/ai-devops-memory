"""Small, reproducible synthetic retrieval benchmark, not production validation."""
from time import perf_counter
from memory_engine.retrieval import retrieve

history = [
 {'id':'error-1','alert_name':'HighErrorRate','service':'checkout','summary':'Checkout HTTP error rate is high','description':'Elevated 5xx errors from upstream dependency','status':'verified','root_cause':'Synthetic upstream error flag','resolution':'Disable error flag'},
 {'id':'latency-1','alert_name':'HighLatency','service':'checkout','summary':'Checkout request latency is high','description':'Slow database queries and connection pools','status':'verified','root_cause':'Synthetic latency flag','resolution':'Disable latency flag'},
 {'id':'memory-1','alert_name':'HighMemoryUsage','service':'worker','summary':'Worker memory usage is high','description':'Heap growth and memory pressure','status':'verified','root_cause':'Synthetic memory flag','resolution':'Disable memory flag'},
]
queries = [
 ({'alert_name':'HighErrorRate','service':'checkout','summary':'Checkout HTTP errors','description':'Upstream 5xx errors'},'error-1'),
 ({'alert_name':'HighLatency','service':'checkout','summary':'Slow checkout latency','description':'Database queries and connection pools'},'latency-1'),
 ({'alert_name':'HighMemoryUsage','service':'worker','summary':'Worker memory pressure','description':'Heap growth'},'memory-1'),
 ({'alert_name':'DiskFull','service':'storage','summary':'Disk volume nearly full','description':'Filesystem capacity exhausted'},None),
 ({'alert_name':'CertificateExpired','service':'checkout','summary':'TLS certificate expired','description':'Certificate rotation required'},None),
]

def main():
    correct=0;times=[]
    for i,(query,expected) in enumerate(queries):
        t=perf_counter();matches=retrieve({'id':f'query-{i}',**query},history);times.append((perf_counter()-t)*1000)
        actual=matches[0]['id'] if matches else None;ok=actual==expected;correct+=ok
        print(f'{"PASS" if ok else "FAIL"} {query["alert_name"]}: expected={expected}, actual={actual}')
    print(f'Synthetic top-1 / rejection accuracy: {correct}/{len(queries)} ({correct/len(queries):.0%})')
    print(f'Mean local retrieval time: {sum(times)/len(times):.3f} ms (tiny synthetic dataset; not MTTR)')
    if correct!=len(queries):raise SystemExit(1)

if __name__=='__main__':main()
