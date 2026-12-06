# Kubernetes deployment (alternative to Compose)

Use a local Docker Desktop Kubernetes cluster with a default StorageClass and sufficient disk/RAM. This is a single-replica teaching stack, not a production deployment. Do not run Compose and Kubernetes simultaneously on a memory-constrained laptop. Docker Desktop must expose local images to Kubernetes; for kind use `kind load docker-image devops-memory:phase2` after building.

From the repository root, in PowerShell:

```powershell
docker build -t devops-memory:phase2 .
kubectl config current-context
kubectl create namespace devops-memory
kubectl -n devops-memory create secret generic devops-secrets --from-literal=postgres-password=devops_local_password --from-literal=grafana-password=devops_local_password
kubectl apply --dry-run=server -f k8s/stack.yaml
kubectl apply -f k8s/stack.yaml
kubectl -n devops-memory scale deployment --all --replicas=1
kubectl -n devops-memory get pods,pvc,svc
kubectl -n devops-memory rollout status deployment/incident-service --timeout=300s
kubectl -n devops-memory rollout status deployment/ollama --timeout=300s
kubectl -n devops-memory exec deployment/ollama -- ollama pull qwen2.5:3b
kubectl -n devops-memory exec deployment/ollama -- ollama pull nomic-embed-text
```

Use separate terminal windows for these port forwards (bound to localhost by default):

```powershell
kubectl -n devops-memory port-forward svc/incident-service 8000:8000
kubectl -n devops-memory port-forward svc/demo-target 8001:8001
kubectl -n devops-memory port-forward svc/grafana 3000:3000
kubectl -n devops-memory port-forward svc/prometheus 9090:9090
kubectl -n devops-memory port-forward svc/alertmanager 9093:9093
kubectl -n devops-memory port-forward svc/qdrant 6333:6333
kubectl -n devops-memory port-forward svc/loki 3100:3100
```

Then follow the same demo and smoke test as Compose. For workload management, inspect `kubectl -n devops-memory get deployments,pods`, view `kubectl -n devops-memory logs deployment/demo-target -c demo-target`, and use `kubectl -n devops-memory rollout restart deployment/demo-target` in this **dedicated demo namespace only** to reset its in-memory fault flags. Normal controlled remediation is the `/fault/<scenario>/off` endpoint. Alloy collects simulator file logs, not all cluster logs. Kubernetes uses its own PVCs, not Compose data.

After editing shared monitoring files, run `python k8s/generate.py` (requires PyYAML), apply again, and restart the affected deployments to reload mounted configuration. For local dry run with an active cluster: `kubectl apply --dry-run=server -f k8s/stack.yaml` (namespace and secret must exist). To stop the lab without data loss, close port forwards and run `kubectl -n devops-memory scale deployment --all --replicas=0`. Do not delete the namespace or PVCs.

Status: the project owner reported successful V3.2 cluster integration; see VERIFICATION.md. Verify independently on your machine. The manifest uses local-only teaching credentials and is not production hardened.
