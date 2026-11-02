$ErrorActionPreference = 'Stop'
$taskRoot = (Resolve-Path -LiteralPath $PSScriptRoot).Path
if (-not $taskRoot.EndsWith('\复现与代码\OmniPhysGS_加速设计_20261102', [StringComparison]::OrdinalIgnoreCase)) { throw 'Unexpected cleanup root' }
$deliverDir = Join-Path $taskRoot '交付'
$proof = Get-Content -LiteralPath (Join-Path $deliverDir '归档核验.json') -Raw | ConvertFrom-Json
if ($proof.status -ne 'VERIFIED_IMMUTABLE_COMMIT_ALL_FILES_AND_ZIP_MEMBERS') { throw 'No complete remote readback proof' }
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'PACKAGE_MANIFEST.json') -Raw | ConvertFrom-Json -AsHashtable
foreach ($entry in $manifest.GetEnumerator()) {
    $local = if ($entry.Key.StartsWith("presentation_qa/")) { Join-Path (Join-Path $taskRoot ".build_slides") ([IO.Path]::GetFileName($entry.Key)) } else { Join-Path $taskRoot $entry.Key }
    if ((Get-FileHash -LiteralPath $local -Algorithm SHA256).Hash.ToLowerInvariant() -ne $entry.Value.sha256) { throw "Changed after archive: $($entry.Key)" }
}
if (Get-ChildItem -LiteralPath $taskRoot -Recurse -Force -Attributes ReparsePoint) { throw 'Reparse point requires separate review' }
$guards = @{}
foreach ($name in @('cloud_runtime','cloud_runtime_omni_dedicated')) {
    $guards[$name] = Get-Content -LiteralPath (Join-Path $taskRoot "$name\state.json") -Raw | ConvertFrom-Json
}
$guards['power_receipt'] = Get-Content -LiteralPath (Join-Path $taskRoot 'CLOUD_POWER_RECEIPT.json') -Raw | ConvertFrom-Json
$guards['excluded_MPM_instance'] = '7c04469055-843e232f'
$guards['rule'] = 'Reconcile these UUIDs and remote launch intent before any future rental or restart. Never replay old launch intent blindly.'
$guards | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $deliverDir '云实例归属与交易护栏.json') -Encoding utf8
$keepDisplay = @("收尾归档核验.json",'OmniPhysGS_加速设计与实验报告.pdf','OmniPhysGS_组会汇报.pptx','05_组会讲稿与问答.txt','汇报预览','报告预览','专用3090已关机.jpg','交付核验.json','归档核验.json','云实例归属与交易护栏.json','归档说明.txt','清理核验.json')
$targets = @(Get-ChildItem -LiteralPath $taskRoot -Force | Where-Object Name -ne '交付')
$targets += @(Get-ChildItem -LiteralPath $deliverDir -Force | Where-Object { $_.Name -notin $keepDisplay })
# Resolve every absolute target before the first recursive deletion. Never cross this task root.
foreach ($target in $targets) {
    $absolute = (Resolve-Path -LiteralPath $target.FullName).Path
    if (-not $absolute.StartsWith($taskRoot+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'Cleanup target escaped task workspace' }
}
$inventory = @()
foreach ($target in $targets) {
    $files = if ($target.PSIsContainer) { @(Get-ChildItem -LiteralPath $target.FullName -Recurse -Force -File) } else { @($target) }
    foreach ($file in $files) {
        $rel = [IO.Path]::GetRelativePath($taskRoot,$file.FullName).Replace('\','/')
        $inventory += @{path=$rel; bytes=$file.Length; archived=$manifest.ContainsKey($rel)}
    }
}
foreach ($target in $targets) { Remove-Item -LiteralPath $target.FullName -Recurse -Force }
foreach ($target in $targets) { if (Test-Path -LiteralPath $target.FullName) { throw 'Cleanup incomplete' } }
$bytes = ($inventory | Measure-Object -Property bytes -Sum).Sum
@{status='VERIFIED_ARCHIVE_THEN_CLEANUP'; commit=$proof.commit; deleted_files=$inventory.Count; deleted_bytes=$bytes; deleted=$inventory; retained=@(Get-ChildItem -LiteralPath $deliverDir -Force | Select-Object -ExpandProperty Name); cloud_shutdown_performed_by_cleanup=$false; timestamp=(Get-Date).ToString('o')} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $deliverDir '清理核验.json') -Encoding utf8
Write-Output "Cleaned $($inventory.Count) files, $bytes bytes; display and verification records retained."
