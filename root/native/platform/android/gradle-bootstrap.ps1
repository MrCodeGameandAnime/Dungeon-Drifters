$ErrorActionPreference = 'Stop'
$tools = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../out/tools'))
$distribution = Join-Path $tools 'gradle-8.11.1'
$archive = Join-Path $tools 'gradle-8.11.1-bin.zip'
$expected = 'F397B287023ACDBA1E9F6FC5EA72D22DD63669D59ED4A289A29B1A76EEE151C6'
New-Item -ItemType Directory -Force -Path $tools | Out-Null
if (-not (Test-Path -LiteralPath (Join-Path $distribution 'bin/gradle.bat'))) {
    if (-not (Test-Path -LiteralPath $archive)) {
        Invoke-WebRequest -UseBasicParsing -Uri 'https://services.gradle.org/distributions/gradle-8.11.1-bin.zip' -OutFile $archive
    }
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $expected) {
        throw 'Gradle distribution checksum mismatch'
    }
    Expand-Archive -LiteralPath $archive -DestinationPath $tools
}
$env:GRADLE_USER_HOME = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../out/gradle-home'))
& (Join-Path $distribution 'bin/gradle.bat') -p $PSScriptRoot @args
exit $LASTEXITCODE
