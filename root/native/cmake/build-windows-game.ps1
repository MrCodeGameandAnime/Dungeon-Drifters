param(
    [string]$VisualStudio = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\18\BuildTools",
    [string]$Build = "out/windows-game-ndk-clang18",
    [string]$Clang = "$env:LOCALAPPDATA\Android\Sdk\ndk\27.0.12077973\toolchains\llvm\prebuilt\windows-x86_64\bin\clang-cl.exe",
    [string]$Data = "",
    [string]$Python = "python",
    [ValidateRange(1, 64)][int]$Parallel = 8,
    [switch]$PresentationProof,
    [switch]$AuthoredPresentation,
    [switch]$ResourceExperiment
)

$ErrorActionPreference = "Stop"
if ($ResourceExperiment -and !$PresentationProof) { throw "ResourceExperiment requires PresentationProof" }
if ($AuthoredPresentation -and $PresentationProof) { throw "Choose authored presentation or the historical proof" }
if ($AuthoredPresentation -and !$PSBoundParameters.ContainsKey('Build')) {
    $Build = 'out/windows-authored-presentation'
}
$native = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if ($AuthoredPresentation -and !$Data) { throw "Authored presentation requires -Data" }
if ($Data) {
    $mode = if ($AuthoredPresentation) { "authored" } elseif ($PresentationProof) { "proof" } else { "legacy" }
    & $Python -B (Join-Path $native "tools/product_contract.py") --data $Data --expect $mode
    if ($LASTEXITCODE -ne 0) { throw "Native data does not match the Windows build configuration" }
}
$tools = Join-Path $VisualStudio "Common7\Tools\Microsoft.VisualStudio.DevShell.dll"
Import-Module $tools
Enter-VsDevShell -VsInstallPath $VisualStudio -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64"
$cmake = Join-Path $VisualStudio "Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin\cmake.exe"
$ninja = Join-Path $VisualStudio "Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja\ninja.exe"
$compiler = (Resolve-Path $Clang).Path
$linker = (Get-Command link.exe).Source
Push-Location $native
try {
    & $cmake -S . -B $Build -G Ninja "-DCMAKE_MAKE_PROGRAM=$ninja" `
        "-DCMAKE_C_COMPILER=$compiler" "-DCMAKE_CXX_COMPILER=$compiler" `
        "-DCMAKE_CXX_FLAGS=/EHsc /D_ALLOW_COMPILER_AND_STL_VERSION_MISMATCH /D_MSVC_STL_USE_ABORT_AS_DOOM_FUNCTION" `
        "-DCMAKE_LINKER=$linker" -DCMAKE_BUILD_TYPE=Release -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded `
        -DSDL_FORCE_STATIC_VCRT=ON -DDD_BUILD_GAME=ON -DDD_BUILD_GAME_TESTS=ON `
        "-DDD_RESOURCE_EXPERIMENT=$($ResourceExperiment.IsPresent.ToString().ToUpperInvariant())" `
        "-DDD_AUTHORED_PRESENTATION=$($AuthoredPresentation.IsPresent.ToString().ToUpperInvariant())" `
        "-DDD_PRESENTATION_PROOF=$($PresentationProof.IsPresent.ToString().ToUpperInvariant())"
    if ($LASTEXITCODE -ne 0) { throw "Native game configuration failed" }
    & $cmake --build $Build --parallel $Parallel
    if ($LASTEXITCODE -ne 0) { throw "Native game build failed" }
} finally {
    Pop-Location
}
