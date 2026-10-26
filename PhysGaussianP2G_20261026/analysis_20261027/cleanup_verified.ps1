$ErrorActionPreference = 'Stop'
$taskProject = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$taskPlanPath = Join-Path $taskProject '归档与核验_20261027\CLEANUP_PLAN.json'
$taskPlan = Get-Content -LiteralPath $taskPlanPath -Raw -Encoding UTF8 | ConvertFrom-Json
if ($taskPlan.status -ne 'PREPARED_VERIFIED_EXACT_FILE_PLAN') { throw 'Invalid cleanup plan' }
function Assert-TaskPath([string]$taskPath) {
    $taskResolved = [IO.Path]::GetFullPath($taskPath)
    $taskAllowed = $false
    foreach ($taskRoot in $taskPlan.allowed_roots) {
        if ($taskResolved.StartsWith(([IO.Path]::GetFullPath($taskRoot).TrimEnd('\') + '\'), [StringComparison]::OrdinalIgnoreCase)) { $taskAllowed = $true }
    }
    if (-not $taskAllowed) { throw 'Cleanup path outside exact allowed project roots' }
    $taskItem = Get-Item -LiteralPath $taskResolved -Force
    if ($taskItem.PSIsContainer -or ($taskItem.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Expected regular file' }
    $taskParent = $taskItem.Directory
    while ($taskParent) {
        if ($taskParent.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Reparse-point parent refused' }
        $taskParent = $taskParent.Parent
    }
    return $taskResolved
}
# Validate every path and digest before deleting the first file.
foreach ($taskRow in $taskPlan.files) {
    $taskFile = Assert-TaskPath $taskRow.path
    if ((Get-Item -LiteralPath $taskFile).Length -ne $taskRow.bytes -or (Get-FileHash -LiteralPath $taskFile -Algorithm SHA256).Hash.ToLowerInvariant() -ne $taskRow.sha256) { throw 'Changed file; no cleanup started' }
}
$taskDeleted = @(); $taskFailed = @()
foreach ($taskRow in $taskPlan.files) {
    try {
        $taskFile = Assert-TaskPath $taskRow.path
        if ((Get-FileHash -LiteralPath $taskFile -Algorithm SHA256).Hash.ToLowerInvariant() -ne $taskRow.sha256) { throw 'Changed after validation' }
        Remove-Item -LiteralPath $taskFile -Force
        $taskDeleted += $taskRow
    } catch { $taskFailed += @{ path = $taskRow.path; error = $_.Exception.GetType().Name } }
}
$taskBytes = ($taskDeleted | Measure-Object -Property bytes -Sum).Sum
$taskReceipt = @{ status = $(if ($taskFailed.Count -eq 0) { 'COMPLETED' } else { 'PARTIAL_STOP_REVIEW' }); time = (Get-Date).ToString('o'); deleted_count = $taskDeleted.Count; deleted_bytes = $taskBytes; failed = $taskFailed; files = $taskDeleted; recursive_delete_used = $false }
$taskReceipt | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $taskProject '归档与核验_20261027\CLEANUP_RECEIPT.json') -Encoding utf8
$taskReceipt | Select-Object status,deleted_count,deleted_bytes,@{N='failed_count';E={$_.failed.Count}} | ConvertTo-Json
