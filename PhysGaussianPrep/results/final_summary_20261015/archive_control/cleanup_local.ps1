$ErrorActionPreference = 'Stop'
$taskDirectory = $PSScriptRoot
$sourceDirectory = 'D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA\复现与代码'
$resolvedSource = (Resolve-Path -LiteralPath $sourceDirectory).Path
if ($resolvedSource -cne $sourceDirectory) { throw 'Unexpected source target' }
if ((Get-Item -LiteralPath $resolvedSource -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Root reparse point refused' }
$state = Get-Content -LiteralPath (Join-Path $taskDirectory 'state.json') -Raw | ConvertFrom-Json
if ($state.status -ne 'VERIFIED_PUBLISHED_READY_FOR_SCOPED_CLEANUP') { throw 'Complete remote readback required' }
$manifest = Get-Content -LiteralPath (Join-Path $taskDirectory 'LOCAL_MANIFEST.json') -Raw | ConvertFrom-Json
$keep = @('README.md', 'PhysGaussian_最终实验总结_20261015.md', 'PhysGaussian_最终实验总结_汇报资料包_20261015.zip')
$all = @(Get-ChildItem -LiteralPath $resolvedSource -Recurse -Force)
if (@($all | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }).Count) { throw 'Reparse point refused' }
$actualFiles = @($all | Where-Object { -not $_.PSIsContainer })
if ($actualFiles.Count -ne $manifest.files.Count) { throw 'Source inventory count changed' }
$expectedPaths = @{}
foreach ($entry in $manifest.files) { $expectedPaths[$entry.path] = $entry }
$deletedFiles = @()
foreach ($file in $actualFiles) {
    if (-not $file.FullName.StartsWith($resolvedSource + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Path escaped source' }
    $relative = $file.FullName.Substring($resolvedSource.Length + 1).Replace('\', '/')
    if (-not $expectedPaths.ContainsKey($relative)) { throw "Uninventoried file: $relative" }
    if ($relative -eq 'PhysGaussian_最终实验总结_20261015.md') {
        $expectedHash = $state.report_sha256
    } else { $expectedHash = $expectedPaths[$relative].sha256 }
    if ((Get-FileHash -LiteralPath $file.FullName -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expectedHash) {
        throw "Unarchived change: $relative"
    }
    if ($relative -notin $keep) {
        $deletedFiles += [pscustomobject]@{path=$relative;bytes=$file.Length;sha256=$expectedHash;recovery=$expectedPaths[$relative].action}
    }
}
$targets = @(Get-ChildItem -LiteralPath $resolvedSource -Force | Where-Object { $_.Name -notin $keep })
foreach ($target in $targets) {
    $resolvedTarget = (Resolve-Path -LiteralPath $target.FullName).Path
    if ($resolvedTarget -cne $target.FullName -or -not $resolvedTarget.StartsWith($resolvedSource + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Exact target must stay inside source directory'
    }
    if ($target.PSIsContainer) { Remove-Item -LiteralPath $resolvedTarget -Recurse -Force }
    else { Remove-Item -LiteralPath $resolvedTarget -Force }
}
$remaining = @(Get-ChildItem -LiteralPath $resolvedSource -Recurse -File -Force)
if ($remaining.Count -ne $keep.Count -or @($remaining | Where-Object { $_.Name -notin $keep }).Count) { throw 'Unexpected remaining files' }
if ((Get-FileHash -LiteralPath (Join-Path $sourceDirectory $keep[1]) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $state.report_sha256) { throw 'Retained report changed' }
if ((Get-FileHash -LiteralPath (Join-Path $sourceDirectory $keep[2]) -Algorithm SHA256).Hash.ToLowerInvariant() -ne $state.offline_package_sha256) { throw 'Retained package changed' }
$receipt = [ordered]@{
    status='CLEANED_SCOPED_FILES_AND_RETAINED_DELIVERABLES_VERIFIED'
    time=(Get-Date).ToString('o')
    source=$resolvedSource
    release_url=$state.release_url
    final_commit=$state.final_git.commit
    verified_receipt_commit=$state.verification_git.commit
    deleted_files=$deletedFiles.Count
    deleted_bytes=($deletedFiles | Measure-Object bytes -Sum).Sum
    deleted=$deletedFiles
    retained=@($remaining | ForEach-Object { [ordered]@{name=$_.Name;bytes=$_.Length;sha256=(Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()} })
    non_recoverable_items='Only one rebuildable Python bytecode cache; all other removed files are in the fully verified Release snapshot.'
    unrelated_project_directories_touched=$false
    old_server_contacted=$false
    local_git_cleanup_deletions_committed=$false
    task_temporary_directory_cleanup='After receipt publication and project log update; not claimed complete in this receipt.'
}
$receipt | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $taskDirectory 'CLEANUP.json') -Encoding utf8NoBOM
[pscustomobject]@{status=$receipt.status;deleted_files=$receipt.deleted_files;deleted_bytes=$receipt.deleted_bytes;remaining=@($remaining.Name)} | ConvertTo-Json -Depth 4
