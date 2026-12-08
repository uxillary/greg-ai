$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$studioPython = Join-Path $repoRoot ".venv-studio/Scripts/python.exe"
if (-not (Test-Path -LiteralPath $studioPython)) { throw "Run scripts/setup-studio.ps1 first; see docs/RS01.md." }
Push-Location $repoRoot
try {
    & $studioPython -m gregg.studio @args
    if ($LASTEXITCODE -ne 0) { throw "Studio exited with code $LASTEXITCODE." }
} finally { Pop-Location }
