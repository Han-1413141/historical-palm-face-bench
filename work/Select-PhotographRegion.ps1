# Record one rectangular archival excerpt without interpolation or retouching.
param(
  [Parameter(Mandatory=$true)][ValidatePattern('^[a-z0-9-]+$')][string]$Id,
  [Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z0-9_-]+\.jpg$')][string]$Source,
  [Parameter(Mandatory=$true)][int]$X,
  [Parameter(Mandatory=$true)][int]$Y,
  [Parameter(Mandatory=$true)][int]$Width,
  [Parameter(Mandatory=$true)][int]$Height
)
$ErrorActionPreference = 'Stop'
$project = [System.IO.Directory]::GetParent($PSScriptRoot).FullName
if ((Get-Location).ProviderPath -ne $project) {throw 'Run from the project directory.'}
$sourceFile = Join-Path $PSScriptRoot "cache\$Source"
$target = Join-Path $project "cases\assets\$Id.png"
$stagingFile = $target + '.partial'
if ((Test-Path -LiteralPath $target) -or (Test-Path -LiteralPath $stagingFile)) {throw 'File already exists.'}
$original = Get-Item -LiteralPath $sourceFile
if ($original.Length -lt 256 -or $original.Length -gt 1500000 -or $original.LinkType -eq 'SymbolicLink') {
  throw 'Source path or size out of bounds.'
}
python -B -c "from work.guard import enough; enough(6*1024**2)"
if ($LASTEXITCODE -ne 0) {throw 'Resource check paused the extraction.'}
Add-Type -AssemblyName System.Drawing
$bitmap = [Drawing.Bitmap]::new($sourceFile)
try {
  $originalSize = @($bitmap.Width, $bitmap.Height)
  if ($bitmap.Width*$bitmap.Height -gt 9600000 -or $Width -lt 128 -or $Height -lt 128 -or $Width*$Height -gt 1800000 -or
      $X -lt 0 -or $Y -lt 0 -or $X+$Width -gt $bitmap.Width -or $Y+$Height -gt $bitmap.Height) {throw 'Invalid region.'}
  $letter = $bitmap.Clone([Drawing.Rectangle]::new($X,$Y,$Width,$Height), $bitmap.PixelFormat)
  try {
    foreach ($tag in $letter.PropertyIdList) {$letter.RemovePropertyItem($tag)}
    $letter.Save($stagingFile,[Drawing.Imaging.ImageFormat]::Png)
  } finally {
    $letter.Dispose()
  }
  $verify = [Drawing.Bitmap]::new($stagingFile)
  try {
    if ($verify.Width -ne $Width -or $verify.Height -ne $Height) {throw 'Size mismatch.'}
    foreach ($column in @(0, [math]::Floor($Width / 2), ($Width - 1))) {
      foreach ($row in @(0, [math]::Floor($Height / 2), ($Height - 1))) {
        if ($bitmap.GetPixel(($X+$column), ($Y+$row)).ToArgb() -ne $verify.GetPixel($column,$row).ToArgb()) {throw 'Decoded sample mismatch.'}
      }
    }
  } finally {
    $verify.Dispose()
  }
} finally {
  $bitmap.Dispose()
}
$record = [ordered]@{
  file=($Id+'.png')
  source=$Source
  program='work/Select-PhotographRegion.ps1'
  source_size=$originalSize
  xywh=@($X,$Y,$Width,$Height)
  original_sha256=(Get-FileHash -Algorithm SHA256 -LiteralPath $sourceFile).Hash.ToLowerInvariant()
  sha256=(Get-FileHash -Algorithm SHA256 -LiteralPath $stagingFile).Hash.ToLowerInvariant()
}
[System.IO.File]::Move($stagingFile, $target)
$line = ConvertTo-Json -InputObject $record -Depth 5 -Compress
[System.IO.File]::AppendAllText((Join-Path $project 'research\case-image-log.jsonl'),($line+[Environment]::NewLine),[Text.UTF8Encoding]::new($false))
Write-Output $line
