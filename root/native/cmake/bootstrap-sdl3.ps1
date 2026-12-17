param([string]$Version = "3.4.22")

$ErrorActionPreference = "Stop"
if ($Version -ne "3.4.22") { throw "Only SDL3 3.4.22 is qualified" }
$vendor = Join-Path (Resolve-Path (Join-Path $PSScriptRoot "..")) "out/vendor"
$archive = Join-Path $vendor "SDL3-$Version.tar.gz"
$source = Join-Path $vendor "SDL3-$Version"
$sha256 = "60311D7EB782BA4DB8DCF29C01C25E04071973A464A31DD96016DCDBE3EC9427"
New-Item -ItemType Directory -Force -Path $vendor | Out-Null
if (-not (Test-Path -LiteralPath $archive)) {
    Invoke-WebRequest -Uri "https://github.com/libsdl-org/SDL/releases/download/release-$Version/SDL3-$Version.tar.gz" -OutFile $archive
}
if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $sha256) {
    throw "SDL3 archive hash mismatch: $archive"
}
if (-not (Test-Path -LiteralPath (Join-Path $source "CMakeLists.txt"))) {
    & tar.exe -xzf $archive -C $vendor
    if ($LASTEXITCODE -ne 0) { throw "SDL3 extraction failed" }
}
Write-Output "SDL3 $Version source: $source"
