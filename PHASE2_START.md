# V3.2 setup and verification

## Fresh local installation

Use an extracted complete source directory, not an individual contribution overlay. Install Git, Python 3.12 and Docker Desktop (WSL2). Start Docker Desktop; ensure old stacks and port forwards are stopped. In PowerShell:

```powershell
Copy-Item .env.example .env
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull nomic-embed-text
docker compose exec ollama ollama list
```

For an existing setup, keep the same Compose project name to reuse storage, use the matching database credentials, back up data before changing versions and never delete volumes. A new project name creates separate volumes. Dashboard: http://localhost:8000/. See README for other ports and tests. Run live scripts in local mode, not protected gateway mode. Use isolated lab data only. Restore all faults after testing. For Kubernetes follow k8s/README.md; do not run both stacks simultaneously on limited RAM.

## Optional protected sharing (owner only)

Use synthetic data only. Set DASHBOARD_ACCESS=protected and distinct random DASHBOARD_OPERATOR_PASSWORD and DASHBOARD_VIEWER_PASSWORD of at least 16 characters in the private .env; do not reuse or share them. The share overlay enforces protected mode. Restart with:

```powershell
docker compose -f compose.yaml -f compose.share.yaml up -d --wait
docker compose -f compose.yaml -f compose.share.yaml exec gateway caddy validate --config /etc/caddy/Caddyfile
```

The Caddy gateway is http://localhost:8181/ (container port 8080), GET/HEAD only. Check unauthenticated GET /api/stats = 401, viewer GET = 200, operator POST /api/ops/shop/transaction = 404, POST /alerts = 404. Use curl.exe -u viewer or -u operator to prompt for password. The local operator uses localhost:8000, not the gateway. Never tunnel raw port 8000 or other infrastructure ports. If sharing is approved, configure ngrok privately, then `ngrok http http://127.0.0.1:8181 --traffic-policy-file ngrok-policy.yml`. The policy limits requests per client IP. Recheck authentication, external POST blocking and rate limit; stop on failure. No token or domain is bundled. HTTPS terminates at ngrok; remote sharing depends on the host running. Local mode is for isolated local tests only; return to it by stopping gateway using both compose files, set DASHBOARD_ACCESS=local in .env, then recreate incident-service with the base compose file. Stop ngrok first. Never expose a local-mode stack.

## Shutdown

Stop ngrok (Ctrl+C); stop Compose with the same file list used to start it. For Kubernetes close port-forward terminals and scale the dedicated namespace deployments to zero. Preserve PVCs and named volumes. See VERIFICATION.md for the owner's actual measured results and limitations.
