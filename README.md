# Idea Generator with Go / No-Go

CS4032 semester project. The repository contains the Phase 1 platform plus Phase 2 data collection, KB and niche services and Phase 3 rubrics, scorer, validator, deterministic verdict engine and verdict card. The verdict is always computed by M11 code; model services return evidence-cited scores only. See `docs/progress.md` for implemented work, exact verification, acceptance gaps and required human steps.

## Start locally

1. Install Docker Desktop and start its Linux engine.
2. Copy `.env.example` to `.env` and set local secrets.
3. Run `docker compose up --build`.
4. Open `http://localhost:8080` (UI) or `http://localhost:8000/docs` (API).
5. Register, save a profile, start Validate, and watch progress in the run screen.

Open models are pulled separately with `scripts/pull_models.sh`; downloads are not automatic. The small scorer uses the isolated `scorer-model` Ollama service and the larger fallback, extractor and embedding model use `ollama`. `SCORER_MODE=base` clearly marks the untrained local model; switch to `finetuned` only after a reviewed model import. The local scorer does not call hosted model APIs.

## Development checks

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m ruff check libs services scripts tests jobs
python -m ruff format --check libs services scripts tests jobs
python -m mypy libs services
cd services/ui && npm ci && npm run lint && npm test && npm run build
python scripts/export_schemas.py
python -m scripts.validate_rubrics
```

## Kubernetes

Use `scripts/minikube_bootstrap.sh` to start Minikube with a NetworkPolicy enforcing CNI, ingress, and metrics-server. Build images using `scripts/build_images.sh`; manifests use SHA tags. Apply `k8s/` with Kustomize. See `docs/progress.md` for verified checks and outstanding acceptance work.

## Repository map

- `services/`: M1-M13, UI, and Ollama wrapper
- `libs/schemas/`: canonical Pydantic contracts
- `jobs/`: ingestion, fine-tuning, human review, model comparison and verdict evaluation/tuning workflows
- `rubrics/`, `prompts/`, `config/`, `eval/`: versioned scoring/decision inputs and evaluation workflows
- `k8s/`: namespace, workloads, policies and jobs
- `docs/`: decisions, progress, AI log, screenshots and conflict exercise
- `.github/workflows/`: PR verification and GHCR publishing
- `Jenkinsfile`, `jenkins/`: delivery pipeline and local setup

## Submission materials

The working report draft, requirement matrix, ten-minute demo script, viva notes, and contribution-table draft are in [`docs/submission-pack/`](docs/submission-pack/README.md). They distinguish implementation from acceptance evidence and list remaining data, live-runtime, labeling, screenshot, review, and submission gates.

To run the final automated checks, build Compose, download local Ollama models, and run the two Playwright flows, use `.\scripts\finish_submission.ps1` in PowerShell. The script records a transcript under `docs/evidence/submission/` and does not claim the remaining human/data/cluster acceptance items.

All external model inference is through open-weight Ollama models. Never put credentials in source control. See `.env.example` for variable names only.
