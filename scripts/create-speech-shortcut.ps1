$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$speechPython = Join-Path $repoRoot ".venv-studio\Scripts\pythonw.exe"
if (-not (Test-Path -LiteralPath $speechPython)) { throw "Install the Studio runtime first; see docs/SPEECH.md." }
$desktopPath = [Environment]::GetFolderPath('Desktop')
$shortcutPath = Join-Path $desktopPath 'Greg Speak.lnk'
$shortcutShell = New-Object -ComObject WScript.Shell
$shortcut = $shortcutShell.CreateShortcut($shortcutPath)
if ((Test-Path -LiteralPath $shortcutPath) -and $shortcut.TargetPath -ne $speechPython) {
    throw "Greg Speak.lnk already points to another application. It has been preserved."
}
$shortcut.TargetPath = $speechPython
$shortcut.Arguments = '-m gregg.speech'
$shortcut.WorkingDirectory = $repoRoot
$shortcut.Description = 'Greg Speak - type, generate, play and save using the latest local interface.'
$shortcut.WindowStyle = 1
$shortcut.Save()
$verified = $shortcutShell.CreateShortcut($shortcutPath)
if ($verified.TargetPath -ne $speechPython -or $verified.Arguments -ne '-m gregg.speech') {
    throw "Shortcut verification failed."
}
Write-Output "Created $shortcutPath"
Write-Output "Target: $($verified.TargetPath) $($verified.Arguments)"
