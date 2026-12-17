$ErrorActionPreference = 'Stop'
$cache = if ($env:GRADLE_USER_HOME) { $env:GRADLE_USER_HOME } else { Join-Path $HOME '.gradle' }
$env:GRADLE_USER_HOME = $cache
if ($env:GRADLE_HOME) {
    $gradle = Join-Path $env:GRADLE_HOME 'bin/gradle.bat'
    if (-not (Test-Path -LiteralPath $gradle)) { throw 'GRADLE_HOME does not contain Gradle' }
    $version = & $gradle --version | Out-String
    if ($LASTEXITCODE -ne 0 -or $version -notmatch '(?m)^Gradle 8\.11\.1\s*$') {
        throw 'GRADLE_HOME must provide Gradle 8.11.1'
    }
    & $gradle -p $PSScriptRoot @args
    exit $LASTEXITCODE
}
$tools = [IO.Path]::GetFullPath((Join-Path $cache 'wrapper/dists/dd-native'))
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
& (Join-Path $distribution 'bin/gradle.bat') -p $PSScriptRoot @args
exit $LASTEXITCODE
