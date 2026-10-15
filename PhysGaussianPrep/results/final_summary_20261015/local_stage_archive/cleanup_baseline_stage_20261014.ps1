param(
    [Parameter(Mandatory=$true)][string]$ExpectedCommit,
    [Parameter(Mandatory=$true)][string]$ReceiptPath
)
$ErrorActionPreference = 'Stop'
$archiveRepo = 'D:\ChatGPT工作区\论文下载与阅读\复现记录'
$target = 'D:\ChatGPT工作区\论文下载与阅读\复现记录\PhysGaussianPrep'
$receipt = Get-Content -Raw -LiteralPath $ReceiptPath | ConvertFrom-Json
if ($receipt.status -ne 'VERIFIED_REMOTE_COMMIT_TREE_AND_ALL_BLOBS' -or $receipt.commit -ne $ExpectedCommit -or -not $receipt.private) {
    throw 'Verified private remote receipt required'
}
$head = git -C $archiveRepo rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $head -ne $ExpectedCommit) { throw 'Unexpected commit' }
git -C $archiveRepo diff --exit-code HEAD -- PhysGaussianPrep
if ($LASTEXITCODE -ne 0) { throw 'Unarchived tracked changes' }
$untracked = git -C $archiveRepo ls-files --others --exclude-standard -- PhysGaussianPrep
if ($untracked) { throw 'Unarchived files' }
python "$target\scripts\make_manifest.py" --verify
if ($LASTEXITCODE -ne 0) { throw 'Manifest mismatch' }
$resolved = (Resolve-Path -LiteralPath $target).Path
if ($resolved -ne $target -or -not $resolved.StartsWith('D:\ChatGPT工作区\论文下载与阅读\复现记录\',[StringComparison]::OrdinalIgnoreCase)) {
    throw 'Exact scoped target required'
}
$item = Get-Item -LiteralPath $resolved -Force
$all = @(Get-ChildItem -LiteralPath $resolved -Recurse -Force)
if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or @($all | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }).Count) {
    throw 'Reparse point refused'
}
$files = @($all | Where-Object { -not $_.PSIsContainer })
$report = [pscustomobject]@{
    Updated=(Get-Date -Format 'yyyy-MM-dd HH:mm:ss');Commit=$ExpectedCommit;
    Target=$resolved;Files=$files.Count;Bytes=($files | Measure-Object Length -Sum).Sum;
    Recovery='Private GitHub for code/metrics/logs/images; formal papers and report retained';
    Failed=@();Remaining=$true
}
try { Remove-Item -LiteralPath $resolved -Recurse -Force } catch { $report.Failed = @($_.Exception.Message) }
$report.Remaining = Test-Path -LiteralPath $resolved
$report | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath 'D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA\复现与代码\基线阶段本机清理回执_20261014.json' -Encoding utf8
$report | ConvertTo-Json -Depth 5
if ($report.Failed.Count -or $report.Remaining) { exit 2 }
