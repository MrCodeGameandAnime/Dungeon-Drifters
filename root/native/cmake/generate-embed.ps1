param(
    [string]$Make = "make",
    [string]$Python = "python",
    [string]$Compiler = "clang",
    [ValidateSet("windows", "android-arm64", "android-x64")]
    [string]$Target = "windows"
)

$ErrorActionPreference = "Stop"
$native = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$source = Join-Path $native "out/vendor/micropython"
$expected = "0fd6c573ea815774668bbb16b8e197c8822368b2"
$actual = & git -C $source rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $actual -ne $expected) {
    throw "MicroPython source must be checked out at $expected"
}
$changes = & git -C $source status --porcelain
if ($LASTEXITCODE -ne 0 -or $changes) {
    throw "MicroPython source must be clean"
}
$package = if ($Target -eq "windows") { "out/generated/micropython_embed" } else { "out/generated/$Target/micropython_embed" }
$android = if ($Target -ne "windows") { "1" } else { "0" }
$abi = if ($Target -eq "android-x64") { "x86_64" } else { "aarch64" }
$output = [IO.Path]::GetFullPath((Join-Path $native $package))
$allowed = [IO.Path]::GetFullPath((Join-Path $native "out/generated"))
if (-not $output.StartsWith($allowed + [IO.Path]::DirectorySeparatorChar)) {
    throw "Unsafe generated output path"
}

Push-Location $native
try {
    # A fresh directory avoids stale split identifiers when features change.
    $build = "out/obj-" + [Guid]::NewGuid().ToString("N")
    & $Make -f cmake/micropython_embed.mk "BUILD=$build" `
        "PACKAGE_DIR=$package" "DD_ANDROID=$android" "DD_ANDROID_ABI=$abi" "CC=$Compiler" "PYTHON=$Python"
    if ($LASTEXITCODE -ne 0) { throw "MicroPython generation failed" }
} finally {
    Pop-Location
}
