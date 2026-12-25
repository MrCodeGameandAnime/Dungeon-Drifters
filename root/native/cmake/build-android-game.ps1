param(
    [string]$Sdk = "$env:LOCALAPPDATA\Android\Sdk",
    [string]$Java = $env:JAVA_HOME,
    [string]$Gradle = $env:GRADLE_HOME,
    [string]$GradleUserHome = $env:GRADLE_USER_HOME,
    [string]$Data = "",
    [switch]$GenerateOnly,
    [switch]$Release,
    [switch]$PresentationProof,
    [switch]$AuthoredPresentation,
    [switch]$ResourceExperiment
)

$ErrorActionPreference = "Stop"
if ($ResourceExperiment -and !$PresentationProof) { throw "ResourceExperiment requires PresentationProof" }
if ($AuthoredPresentation -and $PresentationProof) { throw "Choose authored presentation or the historical proof" }
$native = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ndk = Join-Path $Sdk "ndk/27.0.12077973/toolchains/llvm/prebuilt/windows-x86_64/bin"
$make = Join-Path $native "out/tools/msys-make/usr/bin/make.exe"
$python = Join-Path $native "out/venv/Scripts/python.exe"
if (!$GenerateOnly) {
    if ($AuthoredPresentation -and !$Data) { throw "Authored presentation requires -Data" }
    if ($Data) {
        $validator = if (Test-Path -LiteralPath $python) { $python } else { (Get-Command python).Source }
        $mode = if ($AuthoredPresentation) { "authored" } elseif ($PresentationProof) { "proof" } else { "legacy" }
        & $validator -B (Join-Path $native "tools/product_contract.py") --data $Data --expect $mode
        if ($LASTEXITCODE -ne 0) { throw "Native data does not match the Android build configuration" }
    }
}
$gitRoot = Split-Path (Split-Path (Get-Command git.exe).Source)
if (-not (Test-Path -LiteralPath (Join-Path $ndk "clang.exe"))) { throw "Pinned Android NDK not found" }
$env:PATH = "$ndk;$(Split-Path $make);$gitRoot/usr/bin;$(Split-Path $python);$env:PATH"
foreach ($target in @("android-arm64", "android-x64")) {
    $generated = Join-Path $native "out/generated/$target/micropython_embed/genhdr/qstrdefs.generated.h"
    if (-not (Test-Path -LiteralPath $generated)) {
        & (Join-Path $PSScriptRoot "generate-embed.ps1") -Target $target -Make $make -Python python -Compiler clang
        if ($LASTEXITCODE -ne 0) { throw "MicroPython generation failed for $target" }
    }
}
if ($GenerateOnly) { return }
if (-not $Java -or -not (Test-Path -LiteralPath (Join-Path $Java "bin/java.exe"))) { throw "Set -Java to JDK 17" }
if (-not $Gradle -or -not (Test-Path -LiteralPath (Join-Path $Gradle "bin/gradle.bat"))) { throw "Set -Gradle to Gradle 8.11.1" }
if (-not (Test-Path -LiteralPath (Join-Path $Sdk "platforms/android-35/android.jar"))) { throw "Android SDK platform 35 is required" }
$env:JAVA_HOME = $Java
$env:GRADLE_USER_HOME = $GradleUserHome
$env:ANDROID_HOME = $Sdk
$env:ANDROID_SDK_ROOT = $Sdk
$gradleExe = Join-Path $Gradle "bin/gradle.bat"
$version = & $gradleExe --version | Out-String
if ($LASTEXITCODE -ne 0 -or $version -notmatch '(?m)^Gradle 8\.11\.1\s*$') { throw "Gradle 8.11.1 is required" }
$project = Join-Path $native "platform/android-game"
$task = if ($Release) { ":app:assembleRelease" } else { ":app:assembleDebug" }
$args = @("-p", $project, $task)
if ($Data) { $args += "-PddGameData=$((Resolve-Path $Data).Path)" }
if ($PresentationProof) { $args += '-PddPresentationProof=true' }
if ($AuthoredPresentation) { $args += '-PddAuthoredPresentation=true' }
if ($ResourceExperiment) {
    if (!$PresentationProof) { throw 'ResourceExperiment requires PresentationProof' }
    $args += '-PddResourceExperiment=true'
}
& $gradleExe @args
if ($LASTEXITCODE -ne 0) { throw "Android game build failed" }
