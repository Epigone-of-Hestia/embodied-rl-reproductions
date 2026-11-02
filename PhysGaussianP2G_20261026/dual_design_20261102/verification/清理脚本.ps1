$ErrorActionPreference = 'Stop'
$taskProject = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$taskSource = [IO.Path]::GetFullPath((Join-Path $taskProject '复现与代码/MPM双设计_20261102'))
$taskPapers = [IO.Path]::GetFullPath((Join-Path $taskProject '论文PDF/MPM双设计_20261102'))
$taskDisplay = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '展示文件'))
if ($taskProject -ne 'D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA') { throw 'Unexpected project root' }
foreach ($target in @($taskSource, $taskPapers)) {
    if (-not $target.StartsWith($taskProject + '\') -or (Split-Path $target -Leaf) -ne 'MPM双设计_20261102') { throw 'Unverified target' }
    if ((Get-Item -LiteralPath $target).LinkType) { throw 'Target is a link' }
}
$runtimePython = 'C:/Users/Aroma/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
& $runtimePython -X utf8 (Join-Path $PSScriptRoot 'check_before_cleanup.py')
if ($LASTEXITCODE -ne 0) { throw 'Archive/source verification failed' }
$status = Get-Content -LiteralPath (Join-Path $taskSource '云端监控/runtime/status.json') -Raw | ConvertFrom-Json
if ($status.worker_active) { throw 'Own local monitor still working' }
$ownGui = Get-CimInstance Win32_Process -Filter 'ProcessId=64432'
$guiStopped = $false
if ($ownGui) {
    $cmdText = $ownGui.CommandLine.Replace('/', '\').ToLowerInvariant()
    if (-not $cmdText.Contains($taskSource.ToLowerInvariant())) { throw 'PID is not our monitor' }
    Stop-Process -Id 64432
    $guiStopped = $true
}
# Remove only our dependency junction, never recursively traverse into app runtime.
$taskJunction = Join-Path $taskSource 'node_modules'
if (Test-Path -LiteralPath $taskJunction) {
    if ((Get-Item -LiteralPath $taskJunction).LinkType -ne 'Junction') { throw 'Unexpected node_modules type' }
    Remove-Item -LiteralPath $taskJunction -Force
}
if (-not (Test-Path -LiteralPath 'C:/Users/Aroma/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules')) { throw 'Runtime target missing' }
$deleted = @()
foreach ($target in @($taskSource, $taskPapers)) {
    $links = @(Get-ChildItem -LiteralPath $target -Recurse -Attributes ReparsePoint -Force)
    if ($links.Count -gt 0) { throw 'Unreviewed nested link' }
    $members = @(Get-ChildItem -LiteralPath $target -File -Recurse -Force)
    $totalBytes = ($members | Measure-Object -Property Length -Sum).Sum
    $deleted += [pscustomobject]@{ path=$target; files=$members.Count; bytes=$totalBytes }
    Remove-Item -LiteralPath $target -Recurse -Force
    if (Test-Path -LiteralPath $target) { throw 'Cleanup incomplete' }
}
$archive = Get-Content -LiteralPath (Join-Path $PSScriptRoot '归档核验.json') -Raw | ConvertFrom-Json
$retained = @(Get-ChildItem -LiteralPath $taskDisplay -File -Recurse | ForEach-Object {
    [pscustomobject]@{ path=$_.FullName; bytes=$_.Length; sha256=(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant() }
})
$record = [pscustomobject]@{
    status='COMPLETED_SCOPED_CLEANUP'; time=(Get-Date -Format o);
    archive_commit=$archive.commit; archive_zip_sha256=$archive.zip_sha256;
    deleted=$deleted; local_monitor_stopped=$guiStopped; runtime_junction_removed_only=$true;
    retained=$retained; cloud_shutdown_performed=$false; cloud_release_performed=$false;
    unchanged_scope='Other chats, old papers/results, root work logs, app runtime/config and remote instance retained';
    excluded_regenerable_cache='Quartus db/incremental_db, VVP and node_modules not archival evidence'
}
$record | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $PSScriptRoot '清理记录.json') -Encoding utf8
Write-Output 'COMPLETED_SCOPED_CLEANUP; cloud instance left running'
