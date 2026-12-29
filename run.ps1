$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    $py = $env:PATROLKIT_PYTHON
    if (-not $py) {
        if (Get-Command python3.13 -ErrorAction SilentlyContinue) { $py = "python3.13" }
        else { $py = "python" }
    }
    & $py -m venv .venv
}
& ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
& ".venv\Scripts\python.exe" verifier\run.py
exit $LASTEXITCODE
