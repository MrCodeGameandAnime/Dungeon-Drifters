param(
    [Parameter(Mandatory)][string]$VsDevShell,
    [Parameter(Mandatory)][string]$CMake,
    [Parameter(Mandatory)][string]$NativeBuild,
    [Parameter(Mandatory)][string]$NativeData,
    [Parameter(Mandatory)][string]$Python,
    [Parameter(Mandatory)][string]$Sdk,
    [Parameter(Mandatory)][string]$WasmOutput,
    [Parameter(Mandatory)][string]$Site,
    [Parameter(Mandatory)][string]$EvidenceRoot,
    [Parameter(Mandatory)][string]$MutationDir,
    [string[]]$Variants = @("style", "layout", "composition", "visibility", "disclosure")
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
$node = (Get-Command node).Source
$mutation = Join-Path $PSScriptRoot "portable_ui_mutations.mjs"
$proof = Join-Path $PSScriptRoot "portable_ui_proof.mjs"

function Invoke-Checked([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with $LASTEXITCODE" }
}

function Build-Hosts([string]$Phase) {
    Invoke-Checked $Python @("-B", (Join-Path $root "root/tools/build_presentation_wasm.py"),
        "--sdk", $Sdk, "--output", $WasmOutput, "--ui-only", "--rebuild")
    Invoke-Checked $Python @("-B", (Join-Path $root "root/tools/build_browser_site.py"),
        "--output", $Site, "--refresh-portable-ui", (Join-Path $WasmOutput "portable-ui"))
    Invoke-Checked $CMake @("--build", $NativeBuild, "--target", "DungeonDrifters",
        "dd-native-game-smoke", "--parallel", "8") *> (Join-Path $EvidenceRoot "build-$Phase.log")
    Invoke-Checked $Python @("-B", (Join-Path $root "root/native/tools/package_game.py"),
        "--refresh-portable-ui", $NativeData)
}

function Capture-Hosts([string]$Variant) {
    $nativeEvidence = Join-Path $EvidenceRoot "native-$Variant"
    $profile = Join-Path $EvidenceRoot "profile-$Variant"
    if (Test-Path $nativeEvidence) { throw "Evidence already exists: $nativeEvidence" }
    New-Item -ItemType Directory $nativeEvidence, $profile | Out-Null
    Invoke-Checked (Join-Path $NativeBuild "dd-native-game-smoke.exe") @(
        "--data", $NativeData, "--profile-dir", $profile, "--ui-proof", $nativeEvidence)
    Invoke-Checked $node @($proof, $Site, $EvidenceRoot, $Variant)
}

& $VsDevShell -Arch amd64 -HostArch amd64 -SkipAutomaticLocation
New-Item -ItemType Directory -Force $EvidenceRoot | Out-Null
$active = $null
try {
    Build-Hosts "baseline"
    Capture-Hosts "baseline"
    foreach ($variant in $Variants) {
        Invoke-Checked $node @($mutation, "apply", $MutationDir, $variant)
        $active = $variant
        Build-Hosts $variant
        Capture-Hosts $variant
        Invoke-Checked $node @($mutation, "restore", $MutationDir, $variant)
        $active = $null
    }
} finally {
    if ($active) {
        Invoke-Checked $node @($mutation, "restore", $MutationDir, $active)
    }
}
Build-Hosts "restored"
