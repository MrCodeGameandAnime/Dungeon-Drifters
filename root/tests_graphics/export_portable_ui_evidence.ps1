param(
    [Parameter(Mandatory)][string]$WitnessRoot,
    [Parameter(Mandatory)][string]$Output
)
$ErrorActionPreference = "Stop"
if (Test-Path $Output) { throw "Evidence output must be a new directory: $Output" }
Add-Type -AssemblyName System.Drawing
New-Item -ItemType Directory $Output | Out-Null

function Save-Crop([string]$Source, [string]$Destination, [int]$Y, [int]$Height) {
    $image = [System.Drawing.Bitmap]::FromFile($Source)
    try {
        $rect = [System.Drawing.Rectangle]::new(0, $Y, $image.Width, $Height)
        $crop = $image.Clone($rect, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
        try { $crop.Save($Destination, [System.Drawing.Imaging.ImageFormat]::Png) }
        finally { $crop.Dispose() }
    } finally { $image.Dispose() }
}

foreach ($label in @("baseline", "style", "layout", "composition", "visibility", "disclosure")) {
    $browser = Join-Path $WitnessRoot "$label-1280x720.png"
    $native = Join-Path $WitnessRoot "native-$label/native-1280x720-baseline.png"
    if ($label -eq "baseline") {
        Copy-Item $browser (Join-Path $Output "baseline-browser-1280.png")
        Copy-Item $native (Join-Path $Output "baseline-native-1280.png")
        Copy-Item (Join-Path $WitnessRoot "baseline-800x450.png") (Join-Path $Output "baseline-browser-800.png")
        Copy-Item (Join-Path $WitnessRoot "native-baseline/native-800x450-baseline.png") (Join-Path $Output "baseline-native-800.png")
    } else {
        Save-Crop $browser (Join-Path $Output "$label-browser.png") 520 200
        Save-Crop $native (Join-Path $Output "$label-native.png") 520 200
    }
}
foreach ($label in @("baseline", "visibility")) {
    Save-Crop (Join-Path $WitnessRoot "$label-1280x720-notice-only.png") (Join-Path $Output "$label-browser-notice.png") 520 200
    Save-Crop (Join-Path $WitnessRoot "native-$label/native-1280x720-notice-only.png") (Join-Path $Output "$label-native-notice.png") 520 200
}
Save-Crop (Join-Path $WitnessRoot "disclosure-1280x720-disclosure.png") (Join-Path $Output "disclosure-browser-toggled.png") 520 200
Save-Crop (Join-Path $WitnessRoot "native-disclosure/native-1280x720-disclosure.png") (Join-Path $Output "disclosure-native-toggled.png") 520 200
Get-ChildItem $Output -File | Sort-Object Name | ForEach-Object {
    [ordered]@{file=$_.Name; sha256=(Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant()}
} | ConvertTo-Json | Set-Content (Join-Path $Output "image-hashes.json") -Encoding utf8
