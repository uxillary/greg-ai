$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$speechPython = Join-Path $repoRoot ".venv-studio/Scripts/python.exe"
if (-not (Test-Path -LiteralPath $speechPython)) { throw "Run scripts/setup-studio.ps1 first; see docs/SPEECH.md." }
Push-Location $repoRoot
try {
    & $speechPython -m gregg.speech @args
    if ($LASTEXITCODE -ne 0) { throw "Greg Speak exited with code $LASTEXITCODE." }
} finally { Pop-Location }
