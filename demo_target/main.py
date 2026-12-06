"""Controlled fault simulator, not a real workload or production metric source."""
from threading import Lock
import logging
import os
import time
from collections import Counter
from pathlib import Path
logger = logging.getLogger("demo.fault")
if os.getenv("DEMO_LOG_FILE"):
    path=Path(os.environ["DEMO_LOG_FILE"])
    path.parent.mkdir(parents=True,exist_ok=True)
    handler=logging.FileHandler(path)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.info("demo simulator started")
from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse, JSONResponse

app = FastAPI(title="DevOps Memory - Demo Target")
lock = Lock()
counts=Counter(); durations=0.0
state = {"error": False, "latency": False, "memory": False}

@app.get("/")
def index():
    with lock:
        return {"simulated_faults": dict(state)}

@app.post("/fault/{scenario}/{mode}")
def fault(scenario: str, mode: str):
    if scenario not in state or mode not in {"on", "off"}:
        raise HTTPException(400, "Use error, latency or memory; on or off")
    with lock:
        state[scenario] = mode == "on"
        logger.info("scenario=%s active=%s",scenario,state[scenario])
        return {"scenario": scenario, "active": state[scenario]}

@app.get("/checkout")
def checkout():
    """Real HTTP response and elapsed time for an isolated teaching workload."""
    global durations
    started=time.monotonic()
    with lock: error,slow=state['error'],state['latency']
    if slow:time.sleep(1.2)
    code=500 if error else 200
    with lock:
        counts[code]+=1;durations+=time.monotonic()-started
    logger.info('checkout status=%s',code)
    return JSONResponse({'checkout':'failed' if error else 'ok'},status_code=code)

@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    with lock:
        values = {"demo_error_ratio": 0.45 if state["error"] else 0.01,
                  "demo_latency_seconds": 2.5 if state["latency"] else 0.1,
                  "demo_memory_ratio": 0.95 if state["memory"] else 0.35}
        extra='# TYPE demo_http_requests_total counter\n'+''.join(f'demo_http_requests_total{{status="{code}"}} {counts[code]}\n' for code in (200,500))
        extra+=f'# TYPE demo_http_duration_seconds_sum counter\ndemo_http_duration_seconds_sum {durations}\n# TYPE demo_http_duration_seconds_count counter\ndemo_http_duration_seconds_count {sum(counts.values())}\n'
    return extra+"".join(f"# TYPE {name} gauge\n{name} {value}\n" for name, value in values.items())
