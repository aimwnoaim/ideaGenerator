# Phase 1 progress

## Done in this feature branch

- Read both authoritative PDFs in full (6 pages and 8 pages). The copies used are in the user's Downloads folder; they were not committed to the repository.
- Added the Guide 4.1 layout, development config templates, issue/PR templates and project docs.
- Added shared Pydantic models plus JSON Schema export and contract samples.
- Added M2 authentication/profile repositories, profile versioning, Postgres migration, Redis versioned retrieval cache and counters.
- Added M1 API routes, M3 validate workflow, M4-M13 service skeletons, M13 JSONL trace persistence and M11 deterministic rules.
- Added M1 React/TypeScript UI source and component tests.
- Added Dockerfiles, local Compose, CI, GHCR publishing, Jenkins, Kubernetes templates and scripts.

## Verified

- `python scripts/export_schemas.py` — exported 52 Pydantic JSON Schemas; rerun left the generated `schemas/` unchanged.
- `python -m ruff check libs services scripts tests` — passed.
- `python -m ruff format --check libs services scripts tests` — passed.
- `python -m mypy libs services` — passed with no issues in 32 source files.
- `python -m pytest -q` — 33 passed, 1 skipped. The HTTPX async retry test is skipped on Windows because its MockTransport stalls under this host's asyncio runtime; it remains enabled on Linux CI.
- `cd services/ui && npm run lint` — passed.
- `cd services/ui && npm test` — 3 component tests passed.
- `cd services/ui && npm run build` — passed (Vite production bundle).
- `docker compose config --quiet` — passed; this validates Compose syntax only, not container startup.
- `kubectl kustomize k8s/base` — passed.
- `git diff --check` — passed.
- Initial GitHub Actions runs on PR #2: Python checks, UI checks, verdict-engine, retrieval-quality, and manifest-validation passed. Run 2 failed on the invalid Trivy image namespace. Run 3 caught critical PyJWT and Debian Bookworm findings; these were fixed with PyJWT 2.15.1 and the Trixie Python base. Run 6 cleared all Python and UI image scans; Jenkins image build then failed because its kubectl copy path was missing. The Jenkins Dockerfile now downloads pinned kubectl v1.32.0 and verifies its published checksum; a new scan is pending.
- `npm audit` could not reach registry.npmjs.org in this session; the initial install reported 6 advisories (2 critical, 1 high, 3 moderate). Recheck with network before merge.

## Known gaps / external acceptance

- Docker Desktop's Linux engine is unavailable in this session. Compose builds, browser flow, image scans, Minikube, NetworkPolicy, rollout/rollback and Jenkins cannot be verified here yet.
- GitHub Actions, issue creation, and repository metadata are available through the connected GitHub integration. Git CLI reports an invalid configured token, so feature branch push/PR creation via git remains unavailable unless GitHub integration can publish the branch.
- `minikube status` reports no `minikube` profile. No CNI, ingress or resources are provisioned.
- Scorers default to recorded deterministic responses so offline tests run without model calls. Set `SCORER_MODE=ollama` after pulling configured open models to exercise Ollama. The fine-tuning dataset/training and full retrieval index remain later-phase work.
- User screenshots, second-member review/signatures, and GPU training are not performed by this branch.

## Reproduction

```sh
cp .env.example .env
docker compose up --build
```

For local checks run `python -m pytest -q`, `python -m ruff check libs services scripts tests`, `python -m ruff format --check libs services scripts tests`, `python -m mypy libs services`, and `cd services/ui && npm ci && npm run lint && npm test && npm run build`.

## HUMAN STEPS

- Enable protected `main` using the exact settings in `docs/github-settings.md` (PR-only, required checks, one review, no direct pushes).
- Ensure GHCR package visibility and configure `imagePullSecret` for the cluster.
- Configure Jenkins GHCR and kubeconfig credentials and create the polling job using `jenkins/README.md`.
- Resolve and screenshot the conflict exercise described in `docs/screenshots-checklist.md` after both branches are pushed.
- Run the real Compose and Minikube acceptance flow, NetworkPolicy test, rollout/rollback demo, and Jenkins green/failing builds when Docker and minikube are available.
- Capture the screenshots listed in `docs/screenshots-checklist.md`; have the other project member review the PR.
- Run GPU training on Colab/Kaggle only when M10 fine-tuning begins.
