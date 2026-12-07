"""Run only against an idle, isolated local lab. Restores payment state in finally."""
import argparse,json,time,statistics
from urllib.request import Request,urlopen
BASE='http://127.0.0.1:8000'
def call(path,body=None):
    req=Request(BASE+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json','X-DevOps-Action':'1'})
    with urlopen(req,timeout=30) as r:return json.load(r)
def mode(value):return call('/api/ops/shop/action',{'service':'payment','mode':value,'confirm':True})
def sample(n=5):return [call('/api/ops/shop/transaction',{}) for _ in range(n)]
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--alert-test',action='store_true');args=parser.parse_args()
    rows=call('/api/ops/shop');assert len(rows)==4 and all(r['reachable'] and r['mode']=='normal' for r in rows),rows
    print('PASS four healthy shop services',flush=True)
    good=sample();assert all(x['http_status']==200 for x in good),good
    print('PASS healthy checkout through dependencies',flush=True)
    before={r['id'] for r in call('/api/incidents?limit=500')}
    try:
        mode('error');bad=sample();assert all(x['http_status']==503 and x['result'].get('dependency')=='payment' for x in bad),bad
        print('PASS downstream payment failure propagated to checkout',flush=True)
        if args.alert_test:
            start=time.monotonic();found=None
            while time.monotonic()-start<120:
                call('/api/ops/shop/transaction',{});time.sleep(.5)
                found=next((r for r in call('/api/incidents?limit=500') if r['id'] not in before and r['alert_name']=='ShopServiceErrors' and r['service']=='checkout' and r['monitoring_status']=='firing'),None)
                if found:break
            assert found,'No automatic checkout alert in 120 seconds'
            print(f'PASS automatic shop alert: {found["id"]}; observed detection after warmup {time.monotonic()-start:.1f}s',flush=True)
        mode('slow');slow=sample(3);assert all(x['http_status']==200 and x['elapsed_ms']>=800 for x in slow),slow
        print('PASS downstream latency propagated',flush=True)
    finally:mode('normal')
    recovered=sample();assert all(x['http_status']==200 for x in recovered),recovered
    print('PASS restored payment and checkout',flush=True)
    for label,rows in [('healthy',good),('failure',bad),('delay',slow),('recovered',recovered)]:print(f'{label}: n={len(rows)} median HTTP time={statistics.median(x["elapsed_ms"] for x in rows):.1f} ms')
    print('PASS shop HTTP integration; monitoring recovery follows rolling windows. These timings are not MTTR.')
if __name__=='__main__':main()
