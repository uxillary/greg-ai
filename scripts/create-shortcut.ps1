param([ValidateSet("studio", "speech")][string]$App = "studio")

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repoRoot ".venv-studio\Scripts\pythonw.exe"
$icon = Join-Path $repoRoot "website\favicon.ico"
if (!(Test-Path -LiteralPath $python)) { throw "Install the Studio runtime first. See STUDIO.md." }
if (!(Test-Path -LiteralPath $icon)) { throw "Missing Greg icon at $icon" }
if ($App -eq "speech" -and !(Test-Path -LiteralPath (Join-Path $repoRoot "gregg\speech\__main__.py"))) {
    throw "Greg Speak needs the full repository."
}
$name = if ($App -eq "speech") { "Greg Speak" } else { "Greg Recording Studio" }
$path = Join-Path ([Environment]::GetFolderPath("Desktop")) "$name.lnk"
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($path)
if (Test-Path -LiteralPath $path) {
    if ($link.TargetPath -ne $python -or $link.Arguments -ne "-m gregg.$App" -or $link.WorkingDirectory -ne $repoRoot) {
        throw "$name already points to a different app or installation. It was left unchanged."
    }
} else {
    $link.TargetPath = $python
    $link.Arguments = "-m gregg.$App"
    $link.WorkingDirectory = $repoRoot
    $link.Description = "$name - launch the local desktop app"
    $link.WindowStyle = 1
}
$link.IconLocation = "$icon,0"
$link.Save()
$verified = $shell.CreateShortcut($path)
if ($verified.IconLocation -ne "$icon,0" -or $verified.TargetPath -ne $python -or $verified.Arguments -ne "-m gregg.$App") {
    throw "Shortcut verification failed for $name."
}
Write-Output "$name uses $($verified.IconLocation)"
