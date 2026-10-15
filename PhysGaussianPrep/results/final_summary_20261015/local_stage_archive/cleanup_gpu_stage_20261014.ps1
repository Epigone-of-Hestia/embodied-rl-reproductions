$ErrorActionPreference = 'Stop'
$archiveRepo = 'D:\ChatGPT工作区\论文下载与阅读\复现记录'
$expectedCommit = 'd6b2e59a7fee0da77e66a2b91b6da4befc85990d'
$receiptPath = 'D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA\复现与代码\PhysGaussian_GPU_远程核验回执_d6b2e59.json'
$receipt = Get-Content -Raw -LiteralPath $receiptPath | ConvertFrom-Json
if ($receipt.status -ne 'VERIFIED_REMOTE_COMMIT_TREE_AND_ALL_BLOBS' -or $receipt.commit -ne $expectedCommit -or -not $receipt.private) {
    throw 'Verified private remote archive receipt required'
}
$actualHead = git -C $archiveRepo rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $actualHead -ne $expectedCommit) { throw 'Unexpected local commit' }
git -C $archiveRepo diff --exit-code HEAD -- PhysGaussianPrep
if ($LASTEXITCODE -ne 0) { throw 'Unarchived tracked changes' }
$untracked = git -C $archiveRepo ls-files --others --exclude-standard -- PhysGaussianPrep
if ($untracked) { throw 'Unarchived files in preparation package' }
python 'D:\ChatGPT工作区\论文下载与阅读\复现记录\PhysGaussianPrep\scripts\make_manifest.py' --verify
if ($LASTEXITCODE -ne 0) { throw 'Manifest mismatch' }
$cleanupTargets = @(
    'D:\ChatGPT工作区\论文下载与阅读\复现记录\PhysGaussianPrep',
    'D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA\复现与代码\云端部署_20261014'
)
$inventory = @()
foreach ($target in $cleanupTargets) {
    $resolved = (Resolve-Path -LiteralPath $target).Path
    if ($resolved -ne $target -or -not $resolved.StartsWith('D:\ChatGPT工作区\论文下载与阅读\',[StringComparison]::OrdinalIgnoreCase)) {
        throw 'Unexpected absolute cleanup path'
    }
    $item = Get-Item -LiteralPath $resolved -Force
    $all = @(Get-ChildItem -LiteralPath $resolved -Recurse -Force)
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or @($all | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }).Count) {
        throw 'Reparse point refused'
    }
    $files = @($all | Where-Object { -not $_.PSIsContainer })
    $inventory += [pscustomobject]@{Path=$resolved;Files=$files.Count;Bytes=($files | Measure-Object Length -Sum).Sum}
}
$failed = @()
foreach ($target in $cleanupTargets) {
    try { Remove-Item -LiteralPath $target -Recurse -Force } catch { $failed += [pscustomobject]@{Path=$target;Error=$_.Exception.Message} }
}
$report = [pscustomobject]@{
    Updated=(Get-Date -Format 'yyyy-MM-dd HH:mm:ss');Commit=$expectedCommit;
    Scope='Archived preparation checkout and this-task temporary download/upload directory only';
    Targets=$inventory;Failed=$failed;
    Remaining=@($cleanupTargets | Where-Object { Test-Path -LiteralPath $_ });
    Recovery='GitHub private archive for code/results; official Google Drive for model; formal papers preserved'
}
$report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath 'D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA\复现与代码\GPU阶段清理回执_20261014.json' -Encoding utf8
$report | ConvertTo-Json -Depth 6
if ($failed.Count -or $report.Remaining.Count) { exit 2 }
