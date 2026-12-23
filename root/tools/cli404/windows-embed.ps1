param([Parameter(Mandatory = $true)][string]$Make)

$ErrorActionPreference = "Stop"
$vs = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\18\BuildTools"
Import-Module (Join-Path $vs "Common7\Tools\Microsoft.VisualStudio.DevShell.dll")
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64" | Out-Null
& (Join-Path (Get-Location) "native/cmake/generate-embed.ps1") -Make $Make `
    -Compiler "clang --target=x86_64-pc-windows-msvc"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
