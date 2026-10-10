param([switch]$Rebuild, [int]$Port = 8000)
# Builds the React interface when needed and serves it together with the API from one process.
# Model files must exist first (run_demo.ps1); this script never trains anything.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if ($Rebuild -or !(Test-Path -LiteralPath '.\web\dist\index.html')) {
    if (!(Get-Command npm -ErrorAction SilentlyContinue)) {
        Write-Host 'Arayuzu derlemek icin Node.js (npm) gerekli: https://nodejs.org/'
        exit 1
    }
    Push-Location -LiteralPath '.\web'
    try {
        if (!(Test-Path -LiteralPath '.\node_modules')) {
            & npm ci
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        }
        & npm run build
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    finally { Pop-Location }
}
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "$Port portunda sunucu zaten acik. Arayuz: http://127.0.0.1:$Port/"
    return
}
Write-Host "Arayuz: http://127.0.0.1:$Port/   API belgeleri: http://127.0.0.1:$Port/api/docs"
& '.\.venv\Scripts\python.exe' -m uvicorn ledger_api.main:app --host 127.0.0.1 --port $Port
