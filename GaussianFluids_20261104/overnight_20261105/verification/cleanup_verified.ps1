$ErrorActionPreference='Stop'
$workspace=[System.IO.Path]::GetFullPath('D:\ChatGPT工作区\论文下载与阅读\3DGS+VLA')
$target=[System.IO.Path]::GetFullPath((Join-Path $workspace '复现与代码\GaussianFluids_源码审计_20261104'))
$out=[System.IO.Path]::GetFullPath((Join-Path $workspace '会议与计划\20261105_GaussianFluids双设计\展示文件'))
if (-not $target.StartsWith($workspace+[System.IO.Path]::DirectorySeparatorChar,[System.StringComparison]::OrdinalIgnoreCase)) {throw 'Target outside project'}
if ((Get-Item -LiteralPath $target).Attributes -band [System.IO.FileAttributes]::ReparsePoint) {throw 'Root target cannot be a junction'}
$proof=Get-Content -LiteralPath (Join-Path $out '08_交付归档核验.json') -Raw | ConvertFrom-Json
if ($proof.status -ne 'VERIFIED_DISPLAY_AND_EVIDENCE' -or -not $proof.all_bytes_read_back) {throw 'No verified archive'}
$preflight=Get-Content -LiteralPath (Join-Path $target '五步闭环_20261105\CLEANUP_PREFLIGHT.json') -Raw | ConvertFrom-Json
if ($preflight.status -ne 'ALL_LOCAL_FILES_ACCOUNTED_FOR') {throw 'File coverage not checked'}
$owned=Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" | Where-Object { $_.CommandLine -and $_.CommandLine.Replace('/','\') -match '\\GaussianFluids_源码审计_20261104\\(?:五步闭环_20261105\\)?(?:cloud_worker|archive_bridge)\.py(?:\s|"|$)' }
foreach($p in $owned) {Stop-Process -Id $p.ProcessId -ErrorAction Stop}
$junction=Join-Path $target '五步闭环_20261105\node_modules'
if(Test-Path -LiteralPath $junction) {
 $j=Get-Item -LiteralPath $junction
 if(-not ($j.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {throw 'node_modules must be dependency junction'}
 if([System.IO.Path]::GetFullPath([string]$j.Target) -ne 'C:\Users\Aroma\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules') {throw 'Unexpected junction target'}
 Remove-Item -LiteralPath $junction -Force
}
Add-Type -TypeDefinition 'using System; using System.Text; using System.Runtime.InteropServices; public static class GFCleanupDevice { [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)] public static extern uint QueryDosDevice(string name, StringBuilder target, int max); }'
$device=[System.Text.StringBuilder]::new(4096)
$mapped=[GFCleanupDevice]::QueryDosDevice('V:',$device,$device.Capacity)
if($mapped -ne 0) {
 $expected=Join-Path $target '五步闭环_20261105'
 if($device.ToString() -ne ('\??\'+$expected)) {throw 'V mapping owned by another task'}
 & subst.exe V: /D
 if($LASTEXITCODE -ne 0){throw 'Failed to remove own V alias'}
}
$count=(Get-ChildItem -LiteralPath $target -Recurse -File -Force | Measure-Object).Count
Remove-Item -LiteralPath $target -Recurse -Force
if(Test-Path -LiteralPath $target){throw 'Target remains'}
if(-not (Test-Path -LiteralPath 'C:\Users\Aroma\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules\@oai\artifact-tool')) {throw 'Runtime dependency unexpectedly absent'}
$receipt=[ordered]@{status='CLEANED_VERIFIED_LOCAL_TEMP';at=(Get-Date).ToString('o');target=$target;removed_files=$count;display_dir=$out;verified_display_commit=$proof.commit;main_archive_commit=$proof.main_archive_commit;cloud_archive_commit=$proof.cloud_archive_commit;dependency_runtime_preserved=$true;other_projects_untouched=$true;server_status='shutdown';scientific_acceptance='INCOMPLETE_RESEARCH_ACCEPTANCE'}
$receipt|ConvertTo-Json -Depth 8|Set-Content -LiteralPath (Join-Path $out '09_清理核验.json') -Encoding utf8
Write-Output ('Cleaned own verified temporary tree; retained display files. Removed '+$count+' files.')
