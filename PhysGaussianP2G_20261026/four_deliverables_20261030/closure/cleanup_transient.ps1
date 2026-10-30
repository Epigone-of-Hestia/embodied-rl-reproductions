$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$projectRoot = Split-Path -Parent (Split-Path -Parent $taskRoot)
$rtlRoot = Join-Path $projectRoot '复现与代码\P2G_RTL_20261029'
$proof = Get-Content -Raw -LiteralPath (Join-Path $taskRoot '证据\归档核验.json') | ConvertFrom-Json
if ($proof.status -ne 'VERIFIED_REMOTE_FINAL_FILES') { throw 'Remote verification incomplete' }
$package = Get-Content -Raw -LiteralPath (Join-Path $taskRoot '证据\PACKAGE_VERIFICATION.json') | ConvertFrom-Json
$zipPath = Join-Path $taskRoot $package.file
if ((Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLower() -ne $package.sha256) { throw 'Package changed' }
# Only generated, replaceable caches in the two NEW variants. Never remove M0 caches or sources.
$records = [System.Collections.Generic.List[object]]::new()
foreach ($variant in @('coeff_reuse_20261030','separable_reuse_20261030')) {
    $allowed = [System.IO.Path]::GetFullPath((Join-Path $rtlRoot "variants\$variant"))
    foreach ($cacheName in @('db','incremental_db')) {
        $candidate = Join-Path $allowed "quartus\$cacheName"
        if (-not (Test-Path -LiteralPath $candidate)) { continue }
        $resolved = (Resolve-Path -LiteralPath $candidate).Path
        if (-not $resolved.StartsWith($allowed + '\',[System.StringComparison]::OrdinalIgnoreCase)) { throw 'Cache outside variant' }
        if ((Get-Item -LiteralPath $resolved).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Refuse linked cache' }
        $items = @(Get-ChildItem -LiteralPath $resolved -File -Recurse)
        $bytes = ($items | Measure-Object -Property Length -Sum).Sum
        $records.Add([pscustomobject]@{ path=$resolved; files=$items.Count; bytes=$bytes; kind='regenerable Quartus cache'; preserved='source, frozen fit/sta/pow, compile receipts and ZIP verified on GitHub' })
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}
[pscustomobject]@{ status='REMOVED_ONLY_NEW_VARIANT_REGENERABLE_CACHES'; files=$records; package_sha256=$package.sha256; git_commit=$proof.commit } | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $taskRoot '证据\编译缓存清理.json') -Encoding utf8
$records | Select-Object path,files,bytes
