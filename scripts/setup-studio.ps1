param([string]$PythonExe = "", [switch]$EnvironmentOnly)
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$targetEnv = Join-Path $repoRoot ".venv-studio"
if (Test-Path -LiteralPath $targetEnv) {
    throw "$targetEnv already exists and was left untouched. Resume using docs/RS01.md."
}
if ($PythonExe) { $pythonCommand = $PythonExe; $pythonPrefix = @() }
else { $pythonCommand = "py"; $pythonPrefix = @("-3.12") }
& $pythonCommand @pythonPrefix -c "import sys, struct; assert sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8, '64-bit Python 3.12 is required'"
if ($LASTEXITCODE -ne 0) { throw "Pass -PythonExe with a 64-bit Python 3.12 interpreter." }
& $pythonCommand @pythonPrefix -m venv $targetEnv
if ($LASTEXITCODE -ne 0) { throw "Could not create the isolated environment." }
if ($EnvironmentOnly) { return }
$envPython = Join-Path $targetEnv "Scripts/python.exe"
& $envPython -m pip install -r (Join-Path $repoRoot "requirements-studio.txt")
if ($LASTEXITCODE -ne 0) { throw "Installation failed. Resume using docs/RS01.md." }
& $envPython -m pip check
if ($LASTEXITCODE -ne 0) { throw "Dependency verification failed." }
Write-Host "Studio ready. Run ./scripts/launch-studio.ps1"
