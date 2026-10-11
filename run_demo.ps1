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
if ($Rebuild -or !(Test-Path -LiteralPath '.\outputs\ledger2026_counterparts\benchmark.json')) {
    & '.\.venv\Scripts\python.exe' ledger_robust.py --counterparts
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($Rebuild -or !(Test-Path -LiteralPath '.\outputs\ledger2026_counterparts_controls\benchmark.json')) {
    & '.\.venv\Scripts\python.exe' ledger_controls.py --counterparts
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($Rebuild -or !(Test-Path -LiteralPath '.\outputs\ledger2026_ensemble\benchmark.json')) {
    & '.\.venv\Scripts\python.exe' ledger_robust.py --ensemble
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($Rebuild -or !(Test-Path -LiteralPath '.\outputs\ledger2026_ensemble_controls\benchmark.json')) {
    & '.\.venv\Scripts\python.exe' ledger_controls.py --ensemble
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
# A version with an evaluation is immutable; rebuilding legacy comparisons must
# not silently replace its frozen model or change the recorded results.
if (!(Test-Path -LiteralPath '.\outputs\ledger2026_cents_v1_ensemble_controls\benchmark.json')) {
    if (!(Test-Path -LiteralPath '.\outputs\ledger2026_cents_v1_ensemble_controls\cents_v1_freeze.json')) {
        & '.\.venv\Scripts\python.exe' ledger_cents_v1.py --phase develop
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    & '.\.venv\Scripts\python.exe' ledger_cents_v1.py --phase evaluate
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
if ($WithResearch) {
    & '.\.venv\Scripts\python.exe' real_data_review.py
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
# The preference is applied only if H1 cannot separate it from the rule choice; see README.
& '.\.venv\Scripts\python.exe' ledger_release.py --prefer ledger2026_ensemble_controls
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($WithReplication) {
    foreach ($seed in '20261011', '20261012', '20261013') {
        if (!(Test-Path -LiteralPath ".\outputs\ledger_replica_$seed\journal_entries_${seed}_features.csv")) {
            & '.\.venv\Scripts\python.exe' prepare_ledger_replica.py --seed $seed
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        }
    }
    # Each artifact keeps one primary seed; the other seed is stored beside it with a tag.
    foreach ($run in @(@('ledger2026_controls', '20261011', $null), @('ledger2026_controls', '20261012', '20261012'), @('ledger2026_controls', '20261013', '20261013'),
                       @('ledger2026_counterparts_controls', '20261012', $null), @('ledger2026_counterparts_controls', '20261011', '20261011'), @('ledger2026_counterparts_controls', '20261013', '20261013'),
                       @('ledger2026_ensemble_controls', '20261013', $null), @('ledger2026_ensemble_controls', '20261011', '20261011'), @('ledger2026_ensemble_controls', '20261012', '20261012'),
                       @('ledger2026_cents_v1_ensemble_controls', '20261011', '20261011'), @('ledger2026_cents_v1_ensemble_controls', '20261012', '20261012'), @('ledger2026_cents_v1_ensemble_controls', '20261013', '20261013'))) {
        $arguments = @('ledger_replication.py', '--artifact', $run[0], '--replica-dir', "outputs/ledger_replica_$($run[1])")
        if ($run[2]) { $arguments += @('--tag', $run[2]) }
        & '.\.venv\Scripts\python.exe' @arguments
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
}
& '.\.venv\Scripts\python.exe' project_report.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if (Get-NetTCPConnection -LocalPort 8501 -State Listen -ErrorAction SilentlyContinue) {
    Write-Host '8501 portunda sunucu zaten acik. Arayuz: http://127.0.0.1:8501/'
    return
}
& '.\.venv\Scripts\python.exe' -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
