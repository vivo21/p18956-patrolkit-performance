$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    $py = $env:PATROLKIT_PYTHON
    if (-not $py) {
        if (Get-Command python3.13 -ErrorAction SilentlyContinue) { $py = "python3.13" }
        else { $py = "python" }
    }
    & $py -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 13) else 1)"
    if ($LASTEXITCODE -ne 0) {
        throw "Python 3.13 is required. Set PATROLKIT_PYTHON to a CPython 3.13 executable and retry."
    }
    & $py -m venv .venv
}
& ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --no-index --find-links wheelhouse -r requirements.txt
& ".venv\Scripts\python.exe" verifier\run.py
exit $LASTEXITCODE
