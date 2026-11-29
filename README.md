# Idea Generator with Go / No-Go

CS4032 semester project. Phase 1 provides the running service skeleton, shared contracts, profile/session storage, and an observable validate path. The verdict is always computed by M11 code; model services return scores only.

## Start locally

1. Install Docker Desktop and start its Linux engine.
2. Copy `.env.example` to `.env` and set local secrets.
3. Run `docker compose up --build`.
4. Open `http://localhost:8080` (UI) or `http://localhost:8000/docs` (API).
5. Register, save a profile, start Validate, and watch progress in the run screen.

The first Ollama model is pulled separately with `scripts/pull_models.sh`. It is not pulled automatically on `docker compose up` because model downloads are large. Local defaults are configurable in `.env`.

## Development checks

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m ruff check .
python -m mypy libs services
cd services/ui && npm ci && npm test && npm run lint
python scripts/export_schemas.py
```

## Kubernetes

Use `scripts/minikube_bootstrap.sh` to start Minikube with a NetworkPolicy enforcing CNI, ingress, and metrics-server. Build images using `scripts/build_images.sh`; manifests use SHA tags. Apply `k8s/` with Kustomize. See `docs/progress.md` for verified checks and outstanding acceptance work.

## Repository map

- `services/`: M1-M13, UI, and Ollama wrapper
- `libs/schemas/`: canonical Pydantic contracts
- `jobs/`: ingestion, fine-tuning, evaluation skeletons
- `rubrics/`, `config/`, `eval/`: versioned decision inputs and gates
- `k8s/`: namespace, workloads, policies and jobs
- `docs/`: decisions, progress, AI log, screenshots and conflict exercise
- `.github/workflows/`: PR verification and GHCR publishing
- `Jenkinsfile`, `jenkins/`: delivery pipeline and local setup

All external model inference is through open-weight Ollama models. Never put credentials in source control. See `.env.example` for variable names only.
