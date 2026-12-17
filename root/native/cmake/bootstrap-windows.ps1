$ErrorActionPreference = 'Stop'
$native = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$source = Join-Path $native 'out/vendor/micropython'
$tools = Join-Path $native 'out/tools'
$makeRoot = Join-Path $tools 'msys-make'
$make = Join-Path $makeRoot 'usr/bin/make.exe'
$archive = Join-Path $tools 'make-4.4.1-3-x86_64.pkg.tar.zst'
$revision = '0fd6c573ea815774668bbb16b8e197c8822368b2'
$archiveHash = 'AF0BDBA17F06FE037F0194069ADAA31A8FE45F1A11381501896AEA1FAE37BD5D'
$makeHash = '91B7E155590D59DB22E5EB0A3FFEEC6350149F70F9ED2C242D133E584EB72FEE'
New-Item -ItemType Directory -Force -Path (Split-Path $source), $tools | Out-Null
if (-not (Test-Path -LiteralPath $source)) {
    & git clone --depth 1 --branch v1.29.0 --no-checkout https://github.com/micropython/micropython.git $source
    if ($LASTEXITCODE -ne 0) { throw 'MicroPython clone failed' }
    & git -C $source checkout --detach $revision
    if ($LASTEXITCODE -ne 0) { throw 'MicroPython checkout failed' }
}
$actual = & git -C $source rev-parse HEAD
$changes = & git -C $source status --porcelain
if ($LASTEXITCODE -ne 0 -or $actual -ne $revision -or $changes) {
    throw 'Existing MicroPython checkout is not the clean pinned revision'
}
if (-not (Test-Path -LiteralPath $make)) {
    if (-not (Test-Path -LiteralPath $archive)) {
        Invoke-WebRequest -UseBasicParsing -Uri 'https://repo.msys2.org/msys/x86_64/make-4.4.1-3-x86_64.pkg.tar.zst' -OutFile $archive
    }
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $archiveHash) {
        throw 'GNU Make package checksum mismatch'
    }
    New-Item -ItemType Directory -Force -Path $makeRoot | Out-Null
    & tar.exe -xf $archive -C $makeRoot
    if ($LASTEXITCODE -ne 0) { throw 'GNU Make extraction failed' }
}
if ((Get-FileHash -LiteralPath $make -Algorithm SHA256).Hash -ne $makeHash) {
    throw 'GNU Make executable checksum mismatch'
}
Write-Output 'Pinned MicroPython source and GNU Make are ready.'
