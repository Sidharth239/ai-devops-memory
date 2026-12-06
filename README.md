# AI DevOps Memory V3.2

An isolated academic AIOps lab: automatic alerts, incident persistence, human-verified experience, semantic retrieval and local AI troubleshooting. The four teaching-shop services execute synthetic transactions through real HTTP calls. There is no production access or actual payment data.

## Architecture

- Prometheus scrapes the simulator and four shop services. Alertmanager sends firing and resolved webhooks to FastAPI.
- PostgreSQL stores incidents, deduplicates deliveries and distinguishes monitoring recovery from human verification.
- Ollama `nomic-embed-text` creates symptom embeddings; Qdrant ranks verified historical incidents. SQL remains the source of truth. Qwen2.5:3b generates advice; TF-IDF/runbooks provide explicitly labelled fallbacks.
- Alloy forwards simulator logs to Loki; Grafana provides operational charts. The custom dashboard exposes bounded read APIs, lab controls and verified experience. Kubernetes mode also lists namespace workloads through read-only RBAC.
- The optional Caddy gateway forwards GET/HEAD only and blocks internal webhook access; ngrok can provide HTTPS and a rate-limit policy. It is not independent cloud hosting.

## Fresh Windows setup

See [PHASE2_START.md](PHASE2_START.md) for complete local setup and sharing guidance. Use Docker Desktop, Git and Python 3.12. About 16 GB RAM and substantial free disk space are recommended; do not run both orchestration environments at once.

```powershell
Copy-Item .env.example .env
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull nomic-embed-text
```

Dashboard: http://localhost:8000/ ; Swagger: /docs ; Grafana: http://localhost:3000/ ; Prometheus: http://localhost:9090/targets ; Alertmanager: http://localhost:9093/ ; Qdrant: http://localhost:6333/dashboard ; simulator: http://localhost:8001/docs. All published Compose ports bind to loopback. Never expose raw services externally.

## Testing (local mode, isolated lab)

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q
python scripts/check_v3.py
python scripts/check_observability.py
python scripts/check_phase2.py --alert-test
python scripts/smoke.py --require-ai
python -m scripts.benchmark
```

Run sequentially, after faults from the previous test have recovered. The smoke test creates two incidents and a verified memory. The test suite uses isolated SQLite by default; never point its PostgreSQL test mode at valuable data because fixtures delete rows. See [DEMO.md](DEMO.md), [VERIFICATION.md](VERIFICATION.md), and [k8s/README.md](k8s/README.md). Stop with `docker compose stop`; keep volumes.

## Ownership and contribution

See [TEAM_OWNERSHIP.md](TEAM_OWNERSHIP.md). The split packages combine into one repository and are not standalone applications. Use the complete reference only in a separate test directory. Team members must review, test and accurately credit AI-assisted starter code and their own work. Never commit `.env`, tokens, logs, dumps, model weights or personal data.
