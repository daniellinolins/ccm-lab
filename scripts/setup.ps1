param([switch]$SkipModelPull)
# Fresh synthetic demo; non-destructive, stops on the first failed command.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
function Compose {
    & docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose command failed (exit $LASTEXITCODE)." }
}
if (-not (Test-Path '.env')) {
    if (-not (Test-Path '.env.example')) { throw 'Missing .env.example' }
    Copy-Item '.env.example' '.env'
}
Write-Host '[1/7] Build and start services'
Compose up -d --build --wait --wait-timeout 180 db api llm
Write-Host '[2/7] Prepare document and embedding tables'
Compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/003_document_ingestion.sql
Compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/004_embeddings.sql
Write-Host '[3/7] Ingest synthetic documents only'
Compose exec -T api python ingestion.py --ingest --profile synthetic
Write-Host '[4/7] Install rules and workflow (requires synthetic evidence)'
Compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/005_conference.sql
Compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/006_workflow.sql
Compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/007_async_jobs.sql
Compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/008_master_data.sql
Compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/009_document_library.sql
Write-Host '[5/7] Generate embeddings (downloads pinned E5 on first run)'
Compose exec -T api python embeddings.py --index
if (-not $SkipModelPull) {
    Write-Host '[6/7] Download local LLM'
    Compose exec -T llm ollama pull qwen3:4b-instruct
} else { Write-Host '[6/7] Skip LLM download; RAG and agent require a cached model' }
Write-Host '[7/7] Start worker, create deterministic demo and verify'
Compose up -d --build worker
Compose exec -T api python tests/seed_demo.py
Compose exec -T api python tests/acceptance_fase7_1b.py
Write-Host 'Setup complete. Open http://localhost:8097 (or LAB_PORT defined in .env).'
