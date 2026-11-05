$ErrorActionPreference='Stop'
$plan=Get-Content -LiteralPath (Join-Path $PSScriptRoot '已核验清理清单.json') -Raw | ConvertFrom-Json
$workspace=(Resolve-Path -LiteralPath '.').Path
$target=[IO.Path]::GetFullPath($plan.target)
if($target -ne (Join-Path $workspace '复现与代码\GaussianFluids_源码审计_20261104')){throw 'Target guard'}
foreach($f in $plan.files){
  $path=[IO.Path]::GetFullPath($f.path)
  if(-not $path.StartsWith($target+[IO.Path]::DirectorySeparatorChar)){throw 'Path escaped target'}
  if((Get-Item -LiteralPath $path).Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Link rejected'}
  if((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLower() -ne $f.sha256){throw 'File changed'}
}
foreach($f in $plan.files){Remove-Item -LiteralPath $f.path -Force}
$left=@(Get-ChildItem -LiteralPath $target -File -Recurse -Force)
if($left.Count -ne 0){throw 'Unexpected remaining files'}
$proofPath=Join-Path $PSScriptRoot '清理核验.json'
$proof=Get-Content -LiteralPath $proofPath -Raw | ConvertFrom-Json
$proof.status='VERIFIED_FILES_CLEANED_EMPTY_DIRECTORIES_RETAINED'
$proof | Add-Member -NotePropertyName remaining_files -NotePropertyValue $left.Count
$proof | Add-Member -NotePropertyName recursive_delete_rejected -NotePropertyValue $true
$proof | Add-Member -NotePropertyName original_pdf_retained -NotePropertyValue (Test-Path -LiteralPath (Join-Path $workspace '论文PDF\GaussianFluids.pdf'))
$proof | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $proofPath -Encoding utf8
Write-Output ('Cleaned '+$plan.files.Count+' explicitly verified files; empty folders retained.')
