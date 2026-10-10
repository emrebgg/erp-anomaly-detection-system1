param([switch]$Rebuild, [switch]$WithLaya, [switch]$WithResearch, [switch]$WithReplication)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (($WithResearch -or $WithLaya) -and ($Rebuild -or !(Test-Path -LiteralPath '.\outputs\bpi2019\summary.json'))) {
    if ($WithLaya) { & '.\.venv\Scripts\python.exe' bpi2019.py --laya }
    else { & '.\.venv\Scripts\python.exe' bpi2019.py }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($WithResearch -and ($Rebuild -or !(Test-Path -LiteralPath '.\outputs\erpsim\benchmark.json'))) {
    & '.\.venv\Scripts\python.exe' erpsim.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($WithResearch -and ($Rebuild -or !(Test-Path -LiteralPath '.\outputs\erpsim_advanced\benchmark.json'))) {
    & '.\.venv\Scripts\python.exe' -m erp_benchmark.advanced
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($Rebuild -or !(Test-Path -LiteralPath '.\outputs\ledger2026\benchmark.json')) {
    & '.\.venv\Scripts\python.exe' ledger2026.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($Rebuild -or !(Test-Path -LiteralPath '.\outputs\ledger2026_advanced\benchmark.json')) {
    & '.\.venv\Scripts\python.exe' ledger_advanced.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($Rebuild -or !(Test-Path -LiteralPath '.\outputs\ledger2026_robust\development.json')) {
    & '.\.venv\Scripts\python.exe' ledger_robust.py --phase develop
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($Rebuild -or !(Test-Path -LiteralPath '.\outputs\ledger2026_relations\benchmark.json')) {
    & '.\.venv\Scripts\python.exe' ledger_robust.py --relations
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($Rebuild -or !(Test-Path -LiteralPath '.\outputs\ledger2026_controls\benchmark.json')) {
    & '.\.venv\Scripts\python.exe' ledger_controls.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& '.\.venv\Scripts\python.exe' ledger_release.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($WithReplication) {
    if (!(Test-Path -LiteralPath '.\outputs\ledger_replica_20261011\journal_entries_20261011_features.csv')) {
        & '.\.venv\Scripts\python.exe' prepare_ledger_replica.py --seed 20261011
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    & '.\.venv\Scripts\python.exe' ledger_replication.py --artifact ledger2026_controls --replica-dir outputs/ledger_replica_20261011
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& '.\.venv\Scripts\python.exe' project_report.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if (Get-NetTCPConnection -LocalPort 8501 -State Listen -ErrorAction SilentlyContinue) {
    Write-Host '8501 portunda sunucu zaten acik. Arayuz: http://127.0.0.1:8501/'
    return
}
& '.\.venv\Scripts\python.exe' -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
