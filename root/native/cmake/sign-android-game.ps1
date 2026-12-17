param(
    [Parameter(Mandatory=$true)][string]$UnsignedApk,
    [Parameter(Mandatory=$true)][string]$OutputApk,
    [Parameter(Mandatory=$true)][string]$KeyStore,
    [Parameter(Mandatory=$true)][string]$KeyAlias,
    [string]$PasswordEnvironmentVariable = "DD_NATIVE_KEY_PASSWORD",
    [string]$Sdk = "$env:LOCALAPPDATA\Android\Sdk"
)

$ErrorActionPreference = "Stop"
if ($PasswordEnvironmentVariable -notmatch '^[A-Za-z_][A-Za-z0-9_]*$' -or
    -not [Environment]::GetEnvironmentVariable($PasswordEnvironmentVariable)) {
    throw "Set the signing password in the specified environment variable"
}
$unsigned = (Resolve-Path -LiteralPath $UnsignedApk).Path
$key = (Resolve-Path -LiteralPath $KeyStore).Path
$output = [IO.Path]::GetFullPath($OutputApk)
if (Test-Path -LiteralPath $output) { throw "Output already exists: $output" }
if (-not (Test-Path -LiteralPath (Split-Path $output) -PathType Container)) {
    throw "Output directory does not exist"
}
$tools = Join-Path $Sdk "build-tools/35.0.0"
$align = Join-Path $tools "zipalign.exe"
$sign = Join-Path $tools "apksigner.bat"
$id = [Guid]::NewGuid().ToString("N")
$aligned = "$output.$id.aligned.apk"
$signed = "$output.$id.signed.apk"
try {
    & $align -P 16 -f 4 $unsigned $aligned
    if ($LASTEXITCODE -ne 0) { throw "APK alignment failed" }
    & $sign sign --v4-signing-enabled false --ks $key --ks-key-alias $KeyAlias `
        --ks-pass "env:$PasswordEnvironmentVariable" --key-pass "env:$PasswordEnvironmentVariable" `
        --out $signed $aligned
    if ($LASTEXITCODE -ne 0) { throw "APK signing failed" }
    & $align -c -P 16 4 $signed
    if ($LASTEXITCODE -ne 0) { throw "Signed APK alignment verification failed" }
    & $sign verify --verbose --print-certs $signed
    if ($LASTEXITCODE -ne 0) { throw "APK signature verification failed" }
    Move-Item -LiteralPath $signed -Destination $output
} finally {
    if (Test-Path -LiteralPath $aligned) { Remove-Item -LiteralPath $aligned }
    if (Test-Path -LiteralPath $signed) { Remove-Item -LiteralPath $signed }
}
