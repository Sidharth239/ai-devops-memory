from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from incident_service.models import Webhook, Verification
from incident_service.store import Store
from memory_engine.analysis import analyze
from incident_service.operations import router, configure_access
from incident_service.phase2 import router as phase2_router

DASHBOARD = Path(__file__).resolve().parents[1] / 'dashboard'

def create_app(store=None):
    store = store if store is not None else Store()
    @asynccontextmanager
    async def lifespan(app):
        store.initialize()
        yield
    app = FastAPI(title='AI DevOps Memory - Incident Service', version='1.0.0', description='Receives, analyzes and remembers DevOps incidents.', lifespan=lifespan)
    configure_access(app)
    app.include_router(router)
    app.include_router(phase2_router)
    app.mount('/static', StaticFiles(directory=DASHBOARD), name='static')

    def get_incident(ident):
        row = store.get(ident)
        if row is None:
            raise HTTPException(404, 'Incident not found')
        return row

    @app.get('/', include_in_schema=False)
    def home():
        return FileResponse(DASHBOARD / 'index.html')

    @app.get('/health')
    def health():
        try:
            store.ping()
        except Exception:
            raise HTTPException(503, 'Database unavailable')
        return {'status': 'ok', 'database': 'postgresql' if store.postgres else 'sqlite'}

    @app.post('/alerts')
    def webhook(payload: Webhook):
        return {'results': store.ingest(payload.alerts)}

    @app.get('/api/incidents')
    def incidents(status: Literal['open','verified'] | None = None, limit: int = Query(100,ge=1,le=500)):
        return store.list(status,limit)

    @app.get('/api/stats')
    def stats():
        return store.stats()

    @app.get('/api/incidents/{ident}')
    def incident(ident: str):
        return get_incident(ident)

    @app.post('/api/incidents/{ident}/analyze')
    def analysis(ident: str):
        current = get_incident(ident)
        return analyze(current,store.verified(ident))

    @app.post('/api/incidents/{ident}/verify')
    def verify(ident: str, payload: Verification):
        get_incident(ident)
        if not store.verify(ident,payload.root_cause,payload.resolution):
            raise HTTPException(409, 'Verification requires a recovered, open incident')
        return get_incident(ident)
    return app

app = create_app()
