$ErrorActionPreference = 'Stop'
$taskPython = 'C:\Users\Aroma\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\pythonw.exe'
if (-not (Test-Path -LiteralPath $taskPython)) {
    throw '找不到当前电脑的Python运行库。可使用Python3.9+运行 autodl_watch.py --gui。'
}
Start-Process -FilePath $taskPython -ArgumentList @(('"' + (Join-Path $PSScriptRoot 'autodl_watch.py') + '"'), '--gui') -WorkingDirectory $PSScriptRoot -WindowStyle Normal
