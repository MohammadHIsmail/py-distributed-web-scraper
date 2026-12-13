# Writes data\demo.dump from the running database. The dump holds crawled data and the accounts of this
# machine, so it is NOT committed: it goes into the submission archive.
# Run it last, after the final crawl, index and graph, from the repository root.
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force data | Out-Null
docker compose exec -T postgres pg_dump -U scraper -d scraper -Fc -f /tmp/demo.dump
if ($LASTEXITCODE -ne 0) { throw 'pg_dump failed' }
docker compose cp postgres:/tmp/demo.dump data/demo.dump
if ($LASTEXITCODE -ne 0) { throw 'could not copy the dump out of the container' }
Get-Item data/demo.dump | Select-Object Name, Length
git check-ignore data/demo.dump | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Warning 'data/demo.dump is NOT ignored by git. Add it to .gitignore before committing anything.' }
