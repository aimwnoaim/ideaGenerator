# Minikube deployment

1. Start a CNI that enforces NetworkPolicy: `scripts/minikube_bootstrap.sh` (Docker driver, 8 CPU, 12 GiB RAM, Calico, Ingress and metrics-server).
2. Create local credentials: `kubectl create secret generic app-secrets -n idea-validator --from-literal=POSTGRES_PASSWORD="$POSTGRES_PASSWORD" --from-literal=DATABASE_URL="postgresql+psycopg://idea:$POSTGRES_PASSWORD@postgres:5432/idea_generator" --from-literal=JWT_SECRET="$JWT_SECRET"`. Do not commit a rendered Secret.
3. Build and deploy SHA-tagged images: `scripts/deploy_minikube.sh`. The renderer replaces `__IMAGE_TAG__` with the full Git commit SHA and loads the images into Minikube.
4. Add `$(minikube ip) idea-validator.local` to the local hosts file and open `http://idea-validator.local`.
5. Pull configured open models into the Ollama PVC with `scripts/import_models_minikube.sh`. This one-time M5-labelled job has external egress; the Ollama server itself has none. Enable `SCORER_MODE=ollama` in the scorer Deployment after import.
6. Run `scripts/smoke_test.sh`, `scripts/netpol_test.sh`, `scripts/rollout_demo.sh`, and `scripts/measure_resources.sh`.

`secret-template.yaml` is a template only and is deliberately excluded from the applied Kustomize base. CronJobs are suspended placeholders; `k8s/jobs/evaluation.yaml` is applied manually for an evaluation run. Package visibility and GHCR pull credentials are repository-owner settings.
