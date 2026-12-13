# Restores a database dump made with scripts/demo_dump.ps1 and starts the stack.
# Usage (from the repository root): .\scripts\demo_restore.ps1 -Dump data\demo.dump
param(
    [Parameter(Mandatory = $true)][string]$Dump
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path $Dump)) { throw "Dump not found: $Dump" }
if (-not (Test-Path .env)) {
    Copy-Item .env.demo .env
    Write-Host 'Created .env from .env.demo. Open it, replace every <...> value, then run this script again.'
    exit 0
}
$open = Get-Content .env | Where-Object { $_ -notmatch '^\s*#' } | Select-String -Pattern '<[^>]+>' -Quiet
if ($open) { throw '.env still has <...> placeholders. Replace them with your own values, then run this script again.' }

docker compose up -d postgres redis rabbitmq
if ($LASTEXITCODE -ne 0) { throw 'docker compose could not start the database and the brokers' }
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    docker compose exec -T postgres pg_isready -U scraper -d scraper | Out-Null
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    Start-Sleep -Seconds 2
}
if (-not $ready) { throw 'PostgreSQL was not ready after 60 seconds' }

# The dump is binary: copy it into the container instead of piping it through PowerShell.
docker compose cp $Dump postgres:/tmp/demo.dump
if ($LASTEXITCODE -ne 0) { throw 'could not copy the dump into the container' }
docker compose exec -T postgres pg_restore -U scraper -d scraper --clean --if-exists --no-owner /tmp/demo.dump
if ($LASTEXITCODE -ne 0) { Write-Warning "pg_restore reported problems (exit code $LASTEXITCODE). Check the counts below." }

docker compose up -d --build
if ($LASTEXITCODE -ne 0) { throw 'docker compose could not start the services' }
docker compose exec -T postgres psql -U scraper -d scraper -c "select (select count(*) from documents) as documents, (select count(*) from chunks) as chunks, (select count(*) from kg_node) as nodes, (select count(*) from kg_edge) as edges;"
Write-Host 'Restored. Next: python scripts/demo_check.py (set VIEWER_EMAIL, VIEWER_PASSWORD and API_URL, or keep them in .env)'
