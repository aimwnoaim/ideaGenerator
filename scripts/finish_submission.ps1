param(
    [switch]$SkipE2E,
    [switch]$SkipDockerBuild
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$evidenceDir = Join-Path $repo 'docs/evidence/submission'
New-Item -ItemType Directory -Force -Path $evidenceDir | Out-Null
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$transcript = Join-Path $evidenceDir "final-checks-$stamp.log"
Start-Transcript -Path $transcript | Out-Null

function Invoke-Check([string]$Name, [scriptblock]$Action) {
    Write-Host "`n=== $Name ===" -ForegroundColor Cyan
    & $Action
    if ($LASTEXITCODE -ne 0) {
        throw "$Name failed with exit code $LASTEXITCODE"
    }
}

try {
    Set-Location $repo
    $python = Join-Path $repo '.venv/Scripts/python.exe'
    if (-not (Test-Path $python)) { throw "Repository virtualenv not found: $python" }

    Invoke-Check 'Python tests' { & $python -m pytest -q }
    Invoke-Check 'Ruff lint' { & $python -m ruff check libs services scripts tests jobs }
    Invoke-Check 'Ruff format' { & $python -m ruff format --check libs services scripts tests jobs }
    Invoke-Check 'Mypy' { & $python -m mypy libs services }
    Invoke-Check 'Pydantic schema export' { & $python scripts/export_schemas.py }
    Invoke-Check 'Rubric validation' { & $python -m scripts.validate_rubrics }
    Invoke-Check 'Compose configuration' { docker compose config --quiet }
    Invoke-Check 'Kubernetes manifest render' { kubectl kustomize k8s/base | Out-Null }

    Push-Location (Join-Path $repo 'services/ui')
    try {
        Invoke-Check 'UI lint and typecheck' { npm run lint }
        Invoke-Check 'UI component tests' { npm test -- --run }
        Invoke-Check 'UI production build' { npm run build }

        if (-not $SkipE2E) {
            if (-not $SkipDockerBuild) {
                Invoke-Check 'Compose build and healthy startup' { docker compose up --build --wait --wait-timeout 300 -d }
            }
            Invoke-Check 'Pull scorer model' { docker compose exec -T scorer-model ollama pull qwen2.5:3b }
            Invoke-Check 'Pull ideation model' { docker compose exec -T ollama ollama pull qwen2.5:3b }
            Invoke-Check 'Pull fallback model' { docker compose exec -T ollama ollama pull qwen2.5:7b }
            Invoke-Check 'Pull embedding model' { docker compose exec -T ollama ollama pull nomic-embed-text }
            Invoke-Check 'Pull critic model' { docker compose exec -T ollama ollama pull qwen2.5:0.5b }
            Invoke-Check 'Playwright Chromium install' { npx playwright install chromium }
            $env:API_PROXY_TARGET = 'http://127.0.0.1:8000'
            Invoke-Check 'Validate and Discover E2E' { npm run test:e2e }
        }
    }
    finally { Pop-Location }

    Write-Host "`nAutomated checks passed. Transcript: $transcript" -ForegroundColor Green
    if (-not $SkipE2E) {
        Write-Host 'Compose services remain running. Inspect them with: docker compose ps'
    }
    Write-Host 'Still required: data target, human labels/training, Minikube acceptance, screenshots, peer signatures/review, protected-main evidence, and GCR submission.'
}
catch {
    Write-Error "Submission checks stopped: $_. Transcript: $transcript"
    exit 1
}
finally {
    Stop-Transcript | Out-Null
}
