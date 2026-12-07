# V3.2 team ownership and upload order

The three contribution overlays are disjoint. Sidharth initializes main; Shivam submits his data/UI branch first; Rachit submits infrastructure and CI after Shivam is merged. A partial repository cannot run until all three are integrated. Each teammate uses the complete reference in a separate local test workspace, never as a GitHub upload.

## Sidharth - AI and backend
- `incident_service/__init__.py`, `main.py`, `models.py`, `operations.py`, `phase2.py` (within incident_service/)
- `memory_engine/`, `requirements.txt`
- `.gitignore` (moved to the initial owner package to protect secrets from the first commit)

## Rachit - DevOps and monitoring
- `Dockerfile`, `.dockerignore`, `.env.example`, `compose.yaml`, `compose.share.yaml`
- `.github/workflows/ci.yml`, `monitoring/`, `demo_target/`, `k8s/`, `gateway/`, `ngrok-policy.yml`
- PostgreSQL and Qdrant infrastructure deployment is here; SQL access and embedding data preparation are Shivam's work, semantic integration is Sidharth's work.

## Shivam - database, dashboard and integration
- `incident_service/store.py`, `incident_service/vector_data.py`
- `dashboard/`, `tests/`, `scripts/`, `requirements-dev.txt`
- `README.md`, `DEMO.md`, `VERIFICATION.md`, `TEAM_OWNERSHIP.md`, `PHASE2_START.md`, `V3_START.md`

The final source includes the original Phase 2 code plus reconstructed read-only gateway, host port 8181 and rate-limit configuration from the project owner's tested setup. No private .env or live data is included. Review any additional local edits with Sidharth before merging. Every contributor should understand, independently validate and document actual work, including AI assistance; do not claim generated files were authored unaided or fabricate commits.
