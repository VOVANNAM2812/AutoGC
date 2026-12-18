$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$pythonExecutable = Join-Path $projectRoot '.venv\Scripts\pythonw.exe'
if (-not (Test-Path -LiteralPath $pythonExecutable -PathType Leaf)) {
    throw 'Python .venv not found. Follow README.md to install the application first.'
}
$shortcutPath = Join-Path $projectRoot 'AutuGC.lnk'
$shellObject = New-Object -ComObject WScript.Shell
$shortcut = $shellObject.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $pythonExecutable
$shortcut.Arguments = '"' + (Join-Path $projectRoot 'desktop_app.py') + '"'
$shortcut.WorkingDirectory = $projectRoot
$shortcut.IconLocation = (Join-Path $projectRoot 'assets\autugc-icon.ico') + ',0'
$shortcut.Description = 'AutuGC - Grow Castle automation controller'
$shortcut.Save()
Write-Output "Created: $shortcutPath"
