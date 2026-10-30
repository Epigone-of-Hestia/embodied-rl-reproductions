$ErrorActionPreference='Stop'
$buildRoot=[IO.Path]::GetFullPath($PSScriptRoot)
$workRoot=Split-Path -Parent $buildRoot
$proof=Get-Content -Raw -LiteralPath (Join-Path $workRoot '归档核验.json') | ConvertFrom-Json
if ($proof.status -ne 'VERIFIED_REMOTE_FINAL_FILES') { throw 'Archive not fully verified' }
$manifest=Get-Content -Raw -LiteralPath (Join-Path $workRoot '交付清单_SHA256.json') | ConvertFrom-Json
foreach($property in $manifest.PSObject.Properties){
    $p=Join-Path $workRoot ('交付\'+$property.Name)
    if((Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLower() -ne $property.Value.sha256){throw 'Final file changed'}
}
$rows=[Collections.Generic.List[object]]::new()
foreach($name in @('previews_v1','previews_v2','previews_v3','pdf_check')){
    $p=Join-Path $buildRoot $name
    if(-not(Test-Path -LiteralPath $p)){continue}
    $resolved=(Resolve-Path -LiteralPath $p).Path
    if(-not $resolved.StartsWith($buildRoot+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Outside private build'}
    if((Get-Item -LiteralPath $resolved).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Refuse linked directory'}
    $files=@(Get-ChildItem -LiteralPath $resolved -File)
    if(@(Get-ChildItem -LiteralPath $resolved -Directory).Count -ne 0){throw 'Unexpected nested directory'}
    $rows.Add([pscustomobject]@{path=$resolved;files=$files.Count;bytes=($files|Measure-Object Length -Sum).Sum;kind='generated intermediate render'})
    Remove-Item -LiteralPath $resolved -Recurse -Force
}
$cachedFiles=@('candidate.pptx','candidate_v2.pptx','candidate_v3.pptx','candidate_v4.pptx','staged\deck_v1.pptx','staged\deck_v2.pptx','staged\deck_v3.pptx','staged\deck_v4.pptx')
foreach($name in $cachedFiles){
    $p=Join-Path $buildRoot $name
    if(-not(Test-Path -LiteralPath $p)){continue}
    $resolved=(Resolve-Path -LiteralPath $p).Path
    if(-not $resolved.StartsWith($buildRoot+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Outside private build'}
    $item=Get-Item -LiteralPath $resolved
    if($item.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Refuse linked file'}
    $rows.Add([pscustomobject]@{path=$resolved;files=1;bytes=$item.Length;kind='generated authoring or finalization staging file'})
    Remove-Item -LiteralPath $resolved -Force
}
[pscustomobject]@{status='CLEANED_ONLY_GENERATED_PRESENTATION_CACHES';git_commit=$proof.commit;records=$rows;bytes=($rows|Measure-Object bytes -Sum).Sum;preserved='final PPTX/PDF/notes, 45-member ZIP, build source, final preview PNGs and verification evidence'} | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $workRoot '清理核验.json') -Encoding utf8
$rows | Select-Object files,bytes,kind
