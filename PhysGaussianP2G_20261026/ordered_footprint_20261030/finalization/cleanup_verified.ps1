$ErrorActionPreference = 'Stop'
$buildDir = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$fourDir = (Resolve-Path -LiteralPath (Join-Path $buildDir '..\..')).Path
$projectDir = (Resolve-Path -LiteralPath (Join-Path $fourDir '..\..')).Path
$evidenceDir = Join-Path $fourDir '证据'
$proof = Get-Content -LiteralPath (Join-Path $evidenceDir '保序并行_Git归档核验.json') -Raw | ConvertFrom-Json
if ($proof.status -ne 'VERIFIED_REMOTE_FINAL_FILES') { throw 'Remote archive not verified' }
$zipPath = Join-Path $fourDir 'MPM保序并行_完整交付_20261030.zip'
$zipEntry = $proof.files.PSObject.Properties | Where-Object { $_.Name.EndsWith('/MPM保序并行_完整交付_20261030.zip') }
if (@($zipEntry).Count -ne 1) { throw 'Missing unique package proof' }
if ((Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $zipEntry.Value.sha256) { throw 'Package differs from verified Git object' }
$targets = [System.Collections.Generic.List[string]]::new()
foreach ($variantName in @('ordered_batch_20261030','footprint_pipeline_20261030','generic_vs_footprint_20261030')) {
 $variantDir = Join-Path $projectDir ('复现与代码\P2G_RTL_20261029\variants\' + $variantName)
 foreach ($cacheName in @('quartus\db','quartus\incremental_db','scripts\__pycache__')) {
  $cachePath = Join-Path $variantDir $cacheName
  if (Test-Path -LiteralPath $cachePath) { $targets.Add($cachePath) }
 }
 Get-ChildItem -LiteralPath (Join-Path $variantDir 'sim') -Filter '*.vvp' -File | ForEach-Object { $targets.Add($_.FullName) }
}
Get-ChildItem -LiteralPath $buildDir -Filter 'candidate_r*.pptx*' -File | ForEach-Object { $targets.Add($_.FullName) }
foreach ($revision in @('r1','r2','r3')) {
 $draftPath = Join-Path $buildDir ('staged\deck_' + $revision + '.pptx')
 if (Test-Path -LiteralPath $draftPath) { $targets.Add($draftPath) }
}
$rows = @()
foreach ($targetPath in $targets) {
 $resolvedPath = (Resolve-Path -LiteralPath $targetPath).Path
 if (-not $resolvedPath.StartsWith($projectDir + '\',[System.StringComparison]::OrdinalIgnoreCase)) { throw 'Target outside project' }
 $item = Get-Item -LiteralPath $resolvedPath -Force
 if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Reparse target prohibited' }
 $bytes = 0
 if ($item.PSIsContainer) {
  $children = @(Get-ChildItem -LiteralPath $resolvedPath -Recurse -Force)
  if (@($children | Where-Object { ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0 }).Count) { throw 'Reparse descendant prohibited' }
  $bytes = ($children | Where-Object { -not $_.PSIsContainer } | Measure-Object Length -Sum).Sum
 } else { $bytes = $item.Length }
 $rows += [pscustomobject]@{path=$resolvedPath;bytes=[long]$bytes}
}
foreach ($row in $rows) { Remove-Item -LiteralPath $row.path -Recurse -Force }
$receipt = [ordered]@{status='DELETED_ONLY_REBUILDABLE_CURRENT_TASK_CACHES';archive_commit=$proof.commit;package_sha256=$zipEntry.Value.sha256;bytes=($rows | Measure-Object bytes -Sum).Sum;targets=$rows;preserved='Final reports, PPT/PDF, code, test vectors, raw reports, receipts, final/reviewed PNGs, source deck and original papers';time=(Get-Date).ToString('o')}
$receipt | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $evidenceDir '保序并行_本机清理核验.json') -Encoding UTF8
[pscustomobject]$receipt | Select-Object status,bytes,archive_commit | ConvertTo-Json
