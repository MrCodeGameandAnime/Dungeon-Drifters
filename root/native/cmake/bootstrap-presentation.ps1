$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$vendor = Join-Path (Resolve-Path (Join-Path $PSScriptRoot "..")) "out/vendor"
New-Item -ItemType Directory -Force -Path $vendor | Out-Null

$files = @(
    @{ Name = "json.hpp"; Url = "https://raw.githubusercontent.com/nlohmann/json/55f93686c01528224f448c19128836e7df245f72/single_include/nlohmann/json.hpp"; Hash = "AAF127C04CB31C406E5B04A63F1AE89369FCCDE6D8FA7CDDA1ED4F32DFC5DE63" },
    @{ Name = "stb_truetype.h"; Url = "https://raw.githubusercontent.com/nothings/stb/21866938dc8288aec83f31bb02e655a0d3847cd7/stb_truetype.h"; Hash = "428CFE93520F2AED5E413A220B0DB5BBA5B17E2EBE5A64E4A8EFA9EEEB67EC5F" },
    @{ Name = "NotoSans-Regular.ttf"; Url = "https://raw.githubusercontent.com/notofonts/noto-fonts/ffebf8c1ee449e544955a7e813c54f9b73848eac/hinted/ttf/NotoSans/NotoSans-Regular.ttf"; Hash = "B85C38ECEA8A7CFB39C24E395A4007474FA5A4FC864F6EE33309EB4948D232D5" },
    @{ Name = "Noto-LICENSE.txt"; Url = "https://raw.githubusercontent.com/notofonts/noto-fonts/ffebf8c1ee449e544955a7e813c54f9b73848eac/LICENSE"; Hash = "0DAB92D0544F7B233403F14B84A663BDBFA746982EDA629E7F4F9FFE1B036FEB" }
)
foreach ($file in $files) {
    $path = Join-Path $vendor $file.Name
    if (-not (Test-Path -LiteralPath $path)) {
        for ($attempt = 1; ; $attempt++) {
            try {
                Invoke-WebRequest -Uri $file.Url -OutFile $path -ErrorAction Stop
                break
            } catch {
                if ($attempt -ge 6) { throw }
                Start-Sleep -Seconds ([Math]::Min(30, $attempt * 3))
            }
        }
    }
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $file.Hash) {
        throw "Presentation dependency hash mismatch: $path"
    }
    Write-Output "Verified $($file.Name)"
}
