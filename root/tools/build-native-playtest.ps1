param(
    [Parameter(Mandatory = $true)][string]$SourceSha,
    [Parameter(Mandatory = $true)][string]$RunUrl
)

$ErrorActionPreference = 'Stop'
if ($SourceSha -notmatch '^[0-9a-f]{40}$') { throw 'A full source SHA is required' }
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$actual = (& git -C $repo rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $actual -ne $SourceSha) { throw 'Source checkout mismatch' }
if (!$env:DD_PLAYTEST_KEYSTORE_PATH -or !(Test-Path -LiteralPath $env:DD_PLAYTEST_KEYSTORE_PATH) -or
    !$env:DD_PLAYTEST_STORE_PASSWORD) { throw 'The pinned playtest signing key is required' }
$native = Join-Path $repo 'root/native'
$output = Join-Path $repo 'root/output'
$work = Join-Path $native 'out/native-playtest'
$windowsZip = Join-Path $output 'desktop/windows/DungeonDrifters-Windows.zip'
$androidApk = Join-Path $output 'android/DungeonDrifters-Android-debug.apk'
if ((Test-Path $work) -or (Test-Path $windowsZip) -or (Test-Path $androidApk)) {
    throw 'Build requires a fresh work directory and no existing output binaries'
}
if (!$env:ANDROID_HOME) { throw 'ANDROID_HOME is required' }
$sdk = (Resolve-Path $env:ANDROID_HOME).Path
$ndkBin = Join-Path $sdk 'ndk/27.0.12077973/toolchains/llvm/prebuilt/windows-x86_64/bin'
$clang = Join-Path $ndkBin 'clang-cl.exe'
$apksigner = Join-Path $sdk 'build-tools/35.0.0/apksigner.bat'
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
$vs = (& $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 Microsoft.VisualStudio.Component.VC.CMake.Project -property installationPath | Select-Object -First 1)
if (!$vs -or !(Test-Path $clang) -or !(Test-Path $apksigner)) { throw 'Required VS or Android tools are missing' }
$python = (Get-Command python.exe).Source
$make = Join-Path $native 'out/tools/msys-make/usr/bin/make.exe'

Push-Location (Join-Path $repo 'root')
try {
    & (Join-Path $native 'cmake/bootstrap-windows.ps1')
    & (Join-Path $native 'cmake/bootstrap-sdl3.ps1')
    & (Join-Path $native 'cmake/bootstrap-presentation.ps1')
    $gitRoot = Split-Path (Split-Path (Get-Command git.exe).Source)
    $env:PATH = "$ndkBin;$(Split-Path $make);$gitRoot/usr/bin;$(Split-Path $python);$env:PATH"
    Import-Module (Join-Path $vs 'Common7/Tools/Microsoft.VisualStudio.DevShell.dll')
    Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64' | Out-Null
    & (Join-Path $native 'cmake/generate-embed.ps1') -Make $make -Python python -Compiler 'clang --target=x86_64-pc-windows-msvc'
    foreach ($target in @('android-arm64', 'android-x64')) {
        & (Join-Path $native 'cmake/generate-embed.ps1') -Target $target -Make $make -Python python -Compiler clang
    }
    New-Item -ItemType Directory -Path $work | Out-Null
    $presentation = Join-Path $work 'presentation'
    $data = Join-Path $work 'data'
    $build = Join-Path $work 'windows'
    $env:DD_PORTABLE_UI = '1'
    & $python -B tools/build_presentation.py --output $presentation --scope approach
    if ($LASTEXITCODE -ne 0) { throw 'Presentation compilation failed' }
    & $python -B native/tools/package_game.py --output $data --authored-presentation $presentation --portable-ui
    if ($LASTEXITCODE -ne 0) { throw 'Game data staging failed' }
    & (Join-Path $native 'cmake/build-windows-game.ps1') -VisualStudio $vs -Clang $clang -Build $build -Data $data -Python $python -AuthoredPresentation -Parallel 4
    $exe = Join-Path $build 'DungeonDrifters.exe'
    & $python -B native/tools/product_contract.py --verify-ui-binary $exe
    if ($LASTEXITCODE -ne 0) { throw 'Windows UI identity verification failed' }

    $androidBuild = Join-Path $native 'out/android-portable-ui/native-playtest'
    $gradleArgs = @('-p', (Join-Path $native 'platform/android-game'), ':app:assembleDebug',
        '-PddPortableUi=true', '-PddAuthoredPresentation=true', "-PddGameData=$data",
        "-PddPortableUiBuildRoot=$androidBuild", "-PddPortableUiPython=$python", '--no-daemon', '--max-workers=2')
    & gradle @gradleArgs
    if ($LASTEXITCODE -ne 0) { throw 'Android build or UI verification failed' }
    $builtApk = Join-Path $androidBuild 'app/outputs/apk/debug/app-debug.apk'
    if (!(Test-Path -LiteralPath $builtApk)) { throw 'Android APK missing' }
    New-Item -ItemType Directory -Force -Path (Split-Path $windowsZip), (Split-Path $androidApk) | Out-Null
    & $python -B native/tools/package_windows_game.py --exe $exe --data $data --output (Join-Path $work 'windows-package') --archive $windowsZip
    if ($LASTEXITCODE -ne 0) { throw 'Windows packaging failed' }
    [IO.File]::Copy($builtApk, $androidApk, $false)
    $certOutput = (& $apksigner verify --print-certs $androidApk | Out-String)
    if ($LASTEXITCODE -ne 0 -or $certOutput -notmatch 'Signer #1 certificate SHA-256 digest: ([0-9a-fA-F]{64})') {
        throw 'Android signature verification failed'
    }
    $cert = $Matches[1].ToLowerInvariant()
    $signingPolicy = Get-Content -Raw (Join-Path $native 'platform/android-game/playtest-signing.json') | ConvertFrom-Json
    if ($cert -ne $signingPolicy.certificate_sha256) { throw 'Playtest APK signer does not match the pinned identity' }
    $identity = Get-Content -Raw (Join-Path $data 'ui/identity.json') | ConvertFrom-Json
    $manifest = [ordered]@{
        schema = 1
        source_sha = $SourceSha
        run_url = $RunUrl
        ui_identity_sha256 = $identity.identity_sha256
        android_debug_certificate_sha256 = $cert
        artifacts = @(
            [ordered]@{ path = 'desktop/windows/DungeonDrifters-Windows.zip'; sha256 = (Get-FileHash $windowsZip -Algorithm SHA256).Hash.ToLowerInvariant(); size_bytes = (Get-Item $windowsZip).Length }
            [ordered]@{ path = 'android/DungeonDrifters-Android-debug.apk'; sha256 = (Get-FileHash $androidApk -Algorithm SHA256).Hash.ToLowerInvariant(); size_bytes = (Get-Item $androidApk).Length }
        )
    }
    $manifest | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $output 'manifest.json') -Encoding utf8NoBOM
} finally {
    Pop-Location
}
