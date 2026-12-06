# Evaluator demo: learn from an incident

Before recording, run the strict smoke test and observability check described in README. The demonstration uses controlled synthetic faults and real monitoring webhooks. If old smoke records exist, use the latest occurrence and show the actual IDs; do not represent synthetic examples as production incidents.

1. Open the custom dashboard at http://localhost:8000 and Swagger at /docs. Show the running containers (`docker compose ps`) or the Kubernetes deployments. Show the models with `docker compose exec ollama ollama list`.
2. Open the simulator Swagger at http://localhost:8001/docs. Trigger `POST /fault/error/on` using Try it out, scenario `error`, mode `on`. Alternatively in PowerShell: `Invoke-RestMethod -Method Post http://localhost:8001/fault/error/on`.
3. Show Grafana at http://localhost:3000, provisioned Observability dashboard. Prometheus at http://localhost:9090/alerts should show HighErrorRate firing. Alertmanager at http://localhost:9093 should show the corresponding alert.
4. Refresh incident dashboard until the automatic incident appears. Do not manually execute POST /alerts. Show service logs using `docker compose logs --tail=50 incident-service` and inspect PostgreSQL using `docker compose exec postgres psql -U devops -d devops_memory -c "SELECT id, alert_name, monitoring_status, status FROM incidents ORDER BY created_at DESC LIMIT 5;"`.
5. Select the incident, analyze it, and explain that suggestions are hypotheses. If no history exists yet, there should be no verified matches. Fix the simulated fault with `Invoke-RestMethod -Method Post http://localhost:8001/fault/error/off`. Show metric recovery and Loki's simulator recovery log in Grafana. Wait for the monitoring status to be resolved.
6. In the incident dashboard, record actual root cause `Controlled simulator: checkout error flag was enabled` and resolution `Disable the simulator error flag and confirm error ratio returns to normal`. Verify/save. The database now holds the human-approved experience.
7. Turn the same simulated fault on again. Wait for a new incident ID. Analyze it and show a prior verified historical match, retrieval mode `semantic_qdrant`, and LLM status `ollama_ok`. Qdrant dashboard at http://localhost:6333/dashboard displays the populated experience collection. The score is a cosine similarity, not a probability of correctness.
8. Clear the fault again. Explain that AI suggests, the human validates, and only verified experience becomes searchable. Show Kubernetes rollout or pod inspection separately if using the Kubernetes deployment.

## Troubleshooting

- API not reachable: `docker compose logs --tail=100 incident-service postgres`.
- No firing alert: inspect Prometheus targets and alerts, then Alertmanager logs; wait for the configured evaluation and notification intervals.
- No Qdrant results or Qwen narrative: check `docker compose exec ollama ollama list`, `docker compose logs --tail=100 ollama qdrant`, and the dashboard status labels. Model loading on CPU can take time. The fallback is not the full AI demonstration.
- No Loki logs: inspect `docker compose logs --tail=100 loki alloy demo-target`, then query `{job="demo-target"}` in Grafana Explore. Verify Grafana panel datasource settings.
- Need to demonstrate multiple scenarios: simulator also accepts `latency` and `memory`. Turn off every fault after the demo.

## Honest evaluation claims

Show measured results only after running tests on the real stack. If comparing time-to-triage, run several controlled trials with and without memory and report the method and recorded timings. Do not infer production reliability or MTTR reduction from a synthetic example.
