param(
    [Parameter(Mandatory)][string]$NativeBuild,
    [Parameter(Mandatory)][string]$NativeData,
    [Parameter(Mandatory)][string]$Site,
    [Parameter(Mandatory)][string]$Output
)
$ErrorActionPreference = "Stop"
if (Test-Path $Output) { throw "Output must be a new directory: $Output" }
foreach ($file in @((Join-Path $NativeBuild "DungeonDrifters.exe"),
    (Join-Path $NativeBuild "DungeonDrifters.exe.ui.json"),
    (Join-Path $NativeData "game-manifest.json"), (Join-Path $Site "portable-ui/ui.wasm"),
    (Join-Path $Site "package/pyodide.asm.wasm"))) {
    if (!(Test-Path $file -PathType Leaf)) { throw "Missing proof artifact: $file" }
}
$exe = Join-Path $NativeBuild "DungeonDrifters.exe"
$nativeRecord = Get-Content -Raw (Join-Path $NativeBuild "DungeonDrifters.exe.ui.json") | ConvertFrom-Json
$dataRecord = Get-Content -Raw (Join-Path $NativeData "native-product.json") | ConvertFrom-Json
$dataIdentityPath = Join-Path $NativeData "ui/identity.json"
$dataIdentity = Get-Content -Raw $dataIdentityPath | ConvertFrom-Json
$webRecord = Get-Content -Raw (Join-Path $Site "portable-ui/manifest.json") | ConvertFrom-Json
if ((Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash -ne $nativeRecord.binary_sha256 -or
    (Get-FileHash -LiteralPath $dataIdentityPath -Algorithm SHA256).Hash -ne $dataRecord.portable_ui_sha256 -or
    $nativeRecord.ui.identity_sha256 -ne $dataIdentity.identity_sha256 -or
    $nativeRecord.ui.identity_sha256 -ne $webRecord.ui.identity_sha256) {
    throw "Native, browser and data artifacts do not share the same UI identity."
}
New-Item -ItemType Directory $Output | Out-Null
$native = Join-Path $Output "native"
$browser = Join-Path $Output "browser"
New-Item -ItemType Directory $native, $browser | Out-Null
New-Item -ItemType Directory (Join-Path $native "data"), (Join-Path $browser "site") | Out-Null
Copy-Item (Join-Path $NativeBuild "DungeonDrifters.exe") $native
Copy-Item (Join-Path $NativeBuild "DungeonDrifters.exe.ui.json") $native
Copy-Item (Join-Path $NativeData "*") (Join-Path $native "data") -Recurse
Copy-Item (Join-Path $Site "*") (Join-Path $browser "site") -Recurse
Copy-Item (Join-Path $PSScriptRoot "portable_ui_demo_native.cmd") (Join-Path $native "Play.cmd")
Copy-Item (Join-Path $PSScriptRoot "portable_ui_demo_browser.cmd") (Join-Path $browser "Play.cmd")
Copy-Item (Join-Path $PSScriptRoot "portable_ui_demo_server.mjs") (Join-Path $browser "serve.mjs")
Write-Host "U1 proof packaged at $Output"
