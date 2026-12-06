# Local verification - 2026-12-06

Workspace verification for the M9 HTTP 422 fix and submission-pack additions.

| Check | Result |
|---|---|
| `python -m pytest tests/test_discovery_orchestrator.py -q` | 4 passed |
| `python -m pytest -q` | 114 passed, 2 skipped |
| Ruff lint (`libs services scripts tests jobs`) | Passed |
| Ruff format check (`libs services scripts tests jobs`) | Passed; 86 files formatted |
| Mypy (`libs services`) | Passed; 34 source files |
| UI lint/typecheck | Passed |
| UI Vitest | 11 passed across 8 files |
| UI production build | Passed |
| `docker compose config --quiet` | Passed |
| `kubectl kustomize k8s/base` | Passed; rendered successfully |
| PowerShell parser for `scripts/finish_submission.ps1` | Passed |
| `git diff --check` | Passed |
| Compose runtime / Playwright Validate + Discover | Not run: Docker Desktop Linux engine returned permission denied at `npipe:////./pipe/dockerDesktopLinuxEngine` |

The reported HTTP 422 was caused by passing M7's list-valued `evidence_ids` provenance field inside M9's scalar-only `computed_features` object. M3 now filters that object to scalar values for both Validate and Discover. `tests/test_discovery_orchestrator.py` verifies the filter and asserts the Discover-to-M9 payload. Rebuild and run both Playwright flows in an environment where Docker is accessible to complete live confirmation.
