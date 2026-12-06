# Verification record - V3.2

## Reported by project owner (Dec 4-6, 2026)

- Docker: 14 application containers; optional gateway made 15. Four-service HTTP dependency, unified API, observability and strict live AI smoke tests passed. Dashboard and teaching shop were visually verified.
- Kubernetes: 13 ready pods (14 containers, Alloy sidecar), 7 bound PVCs, four integration tests passed; actual namespace deployments were displayed in the dashboard.
- Docker shop medians (ms): healthy 10.7 (n=5), failure 10.0 (n=5), delay 1011.6 (n=3), recovered 10.5 (n=5). Observed alert detection after warmup 23.1 s.
- Kubernetes shop medians (ms): healthy 10.5 (n=5), failure 10.8 (n=5), delay 1012.1 (n=3), recovered 10.5 (n=5). Observed alert detection after warmup 20.7 s.
- Synthetic TF-IDF benchmark: 5/5 correct (including two rejections), mean retrieval 0.231 ms; tiny dataset only.
- Three live Kubernetes analyses: 163.06, 42.87 and 49.37 s (mean 85.10 s); all semantic_qdrant / ollama_ok; 2 historical matches and top similarity 0.962 each. Similarity is not a probability or general accuracy.
- Public tunnel: viewer login and live read access observed; unauthenticated 401, viewer GET 200, operator POST via gateway 404, webhook POST 404; rate-limit test observed HTTP 429 after 73 HTTP 401 responses. Mobile-data access is not confirmed by supplied evidence.

## Scope and remaining checks

This split reconstructs the three later sharing configuration changes from conversation, not a direct copy of the owner's disk. The owner should compare them against the laptop. Contributors must run their own checks and record their own results. A complete post-packaging Docker/Kubernetes run, dependency vulnerability review and live GitHub Actions verification remain pending. No claim of production readiness, sustained load performance, general retrieval accuracy or reduced MTTR is supported. The local simulated metric gauges are distinct from measured synthetic HTTP calls. Logs cover the simulator, not all workloads; they are not automatically injected into the LLM prompt. Public tunnel availability depends on the owner's laptop and internet connection.
