<# Creates a NEW Python 3.12 environment. Never installs into the legacy .venv. #>
param([string]$PythonExe = "", [switch]$EnvironmentOnly)
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$targetEnv = Join-Path $repoRoot ".venv-qwen3"
if (Test-Path -LiteralPath $targetEnv) {
    throw "$targetEnv already exists. It was left untouched. See docs/SETUP.md for resume commands."
}
if ($PythonExe) {
    $pythonCommand = $PythonExe
    $pythonPrefix = @()
} else {
    $pythonCommand = "py"
    $pythonPrefix = @("-3.12")
}
& $pythonCommand @pythonPrefix -c "import sys, struct; assert sys.version_info[:2] == (3, 12) and struct.calcsize('P') == 8, '64-bit Python 3.12 is required'"
if ($LASTEXITCODE -ne 0) { throw "Install 64-bit Python 3.12 or pass -PythonExe with its full path." }
& $pythonCommand @pythonPrefix -m venv $targetEnv
if ($LASTEXITCODE -ne 0) { throw "Could not create the isolated environment." }
$envPython = Join-Path $targetEnv "Scripts/python.exe"
Write-Host "Created $targetEnv; legacy environments were untouched."
if ($EnvironmentOnly) { return }
& $envPython -m pip install "pip==25.3"
if ($LASTEXITCODE -ne 0) { throw "pip setup failed." }
& $envPython -m pip install "torch==2.8.0" "torchaudio==2.8.0" --index-url https://download.pytorch.org/whl/cu126
if ($LASTEXITCODE -ne 0) { throw "CUDA wheel installation failed. See docs/SETUP.md." }
& $envPython -m pip install -r (Join-Path $repoRoot "requirements/qwen.txt") -c (Join-Path $repoRoot "requirements/constraints-qwen-win-py312.txt")
if ($LASTEXITCODE -ne 0) { throw "Qwen dependency installation failed." }
& $envPython -m pip check
if ($LASTEXITCODE -ne 0) { throw "Dependency check failed." }
Write-Host "Installed dependencies. Run the CUDA smoke check in docs/SETUP.md before inference."
