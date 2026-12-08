<# Sequential CLI invocations; one model load per prompt keeps the milestone simple. #>
param(
    [Parameter(Mandatory=$true)][string]$ReferenceWav,
    [Parameter(Mandatory=$true)][string]$ReferenceTextFile,
    [string]$OutputDir = "output/eval-gregg-scottish-v1",
    [switch]$Offline
)
$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repoRoot ".venv-qwen3/Scripts/python.exe"
$referencePath = (Resolve-Path -LiteralPath $ReferenceWav).Path
$transcriptPath = (Resolve-Path -LiteralPath $ReferenceTextFile).Path
$destination = [System.IO.Path]::GetFullPath($OutputDir)
if (Test-Path -LiteralPath $destination) {
    throw "Choose a new output directory; existing results are preserved."
}
$evaluation = Get-Content -Raw -Encoding UTF8 (Join-Path $repoRoot "eval/prompts.json") | ConvertFrom-Json
New-Item -ItemType Directory -Path $destination | Out-Null
$offlineArgs = @()
if ($Offline) { $offlineArgs = @("--offline") }
foreach ($item in $evaluation.prompts) {
    # UTF-8 files avoid Windows native argument quoting/code-page changes to evaluation text.
    $textPath = Join-Path $destination ($item.id + ".txt")
    $wavPath = Join-Path $destination ($item.id + ".wav")
    $metricsPath = Join-Path $destination ($item.id + ".metrics.json")
    [System.IO.File]::WriteAllText($textPath, $item.text, [System.Text.UTF8Encoding]::new($false))
    & $python (Join-Path $repoRoot "synth_qwen.py") --reference-wav $referencePath `
        --reference-text-file $transcriptPath --text-file $textPath `
        --language $evaluation.language --output $wavPath --seed $evaluation.seed `
        --max-new-tokens $evaluation.max_new_tokens --metrics-json $metricsPath @offlineArgs
    if ($LASTEXITCODE -ne 0) { throw "Generation failed for $($item.id). Existing results were kept." }
}
Write-Host "Generated prompts. Listen and record results using docs/EVALUATION.md."
