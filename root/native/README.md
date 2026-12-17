# Native N0 diagnostic host

This section describes the N0 diagnostic host. It embeds MicroPython in-process
and uses the existing DD session, battle operations and save codec. The separate
[native game guide](GAME.md) covers the SDL3 Approach candidate and packaging.
The N0 diagnostic does not include a graphical game or account service. The N0
qualification record describes the completed local checks and remaining limits;
the candidate is awaiting owner review.

## Windows x64

Use Git for Windows, Python 3.14, Visual Studio Build Tools with the Windows SDK,
LLVM with `clang-cl` and `clang`, CMake and Ninja. The tested compiler combination
was Clang 11 and the MSVC linker. Run from `root/native` in a Visual Studio x64
developer PowerShell. Keep all generated files in `out/`.

```powershell
& cmake/bootstrap-windows.ps1
python -m venv out/venv
& out/venv/Scripts/python.exe -m pip install pytest==9.2.0
$gitRoot = Split-Path (Split-Path (Get-Command git.exe).Source)
$env:PATH = "$(Resolve-Path out/tools/msys-make/usr/bin);$gitRoot/usr/bin;$(Resolve-Path out/venv/Scripts);$env:PATH"
& cmake/generate-embed.ps1
cmake -S . -B out/windows -G Ninja -DCMAKE_C_COMPILER=clang-cl -DCMAKE_CXX_COMPILER=clang-cl "-DCMAKE_LINKER=$((Get-Command link.exe).Source)" -DCMAKE_BUILD_TYPE=Release
cmake --build out/windows --parallel 8
ctest --test-dir out/windows --no-tests=error --output-on-failure
& out/venv/Scripts/python.exe tools/package.py --output out/package
& out/venv/Scripts/python.exe tests/compare.py --host out/windows/dd-native-diagnostic.exe --package out/package --output out/evidence/parity
& out/venv/Scripts/python.exe tests/qualify_bridge.py --host out/windows/dd-native-diagnostic.exe --package out/package
& out/venv/Scripts/python.exe tests/hub_stress.py --host out/windows/dd-native-diagnostic.exe --package out/package --iterations 20
& out/venv/Scripts/python.exe tools/extended_check.py --host out/windows/dd-native-diagnostic.exe --package out/package
```

Check each command's exit status. The package destination must not exist. The
bootstrap checks the upstream MicroPython commit and the Make package and binary
hashes. The generated embedding tables are target-specific. The Windows host uses
a 32 MiB diagnostic heap; this is not a change to the separate standalone probe
profiles. The host owns one VM on one thread. `--pipe` accepts one JSON request per
line; `--pipe-stats` additionally prints a memory sample after each response.
The C API retains a response until copied; a short buffer must be retried with
`dd_vm_read`, not by repeating the operation. A VM fault requires a fresh VM.

For a 100-session and 30-minute mixed diagnostic run:

```powershell
& out/venv/Scripts/python.exe tests/soak.py --host out/windows/dd-native-diagnostic.exe --package out/package --sessions 100 --seconds 1800 --output out/evidence/windows-soak.json
```

Samples are taken after collection with the response pending and again after
copying it, not at every allocation.
The reported heap and stack maxima are sampled, not true allocation high-water
marks. Latencies include diagnostic collection and sampling overhead.

## Android ARM64

Install the Android SDK components only after reviewing and accepting the required
SDK terms. The pinned diagnostic setup uses SDK 34, build tools 35.0.0, NDK
27.0.12077973, CMake 3.22.1, JDK 17 and Gradle 8.11.1. The Gradle bootstrap verifies
the distribution SHA-256 when downloading to the user Gradle cache. Set
`GRADLE_HOME` to reuse an installed Gradle 8.11.1 instead. Use the Android Studio
SDK via `ANDROID_HOME` or `ANDROID_SDK_ROOT`; the SDK is not copied into the
worktree. Use an authorized ARM64 test device only; the package
ID is `org.dungeondrifters.nativeprobe` and uses private synthetic data.

With the pinned NDK's `toolchains/llvm/prebuilt/windows-x86_64/bin` first on the
process PATH, and the Make, Git and Python paths above:

```powershell
& cmake/generate-embed.ps1 -Target android-arm64
& out/venv/Scripts/python.exe tools/package.py --output out/android-package
Push-Location platform/android
try { .\gradlew.bat assembleDebug } finally { Pop-Location }
```

Set `JAVA_HOME` to the JDK 17 installation and the SDK location using the normal
Android SDK environment or local Gradle configuration. The SDK's `platform-tools`
provides `adb`. On an authorized device,
install the generated debug APK and launch `org.dungeondrifters.nativeprobe/.ProbeActivity`.
The app verifies the asset manifest and writes `files/n0-reference.trace` in its
private directory. Extract it with `adb exec-out run-as org.dungeondrifters.nativeprobe cat files/n0-reference.trace`.
Compare its `DD_NATIVE_TRACE` lines with the CPython trace using the normalization
in `tests/compare.py`, adding `--android-log <extracted-trace>` to the Windows
comparison command. A build or emulator is not a physical-device pass.

For the 100-session and 30-minute device soak, launch the same debug app with:

```powershell
adb shell am start -n org.dungeondrifters.nativeprobe/.ProbeActivity --ez soak true
adb exec-out run-as org.dungeondrifters.nativeprobe cat files/n0-reference.trace
```

Wait for the app's exit status before extracting the trace. The trace includes
sampled VM memory and process memory; the soak uses the device wall clock and
fails if it moves backward. The separate Hub stress fixture is synthetic and
does not establish campaign progression. Record device ABI, OS, and external
elapsed time, without a device serial.

The debug activity also accepts `--ez missing_module true` to test import
failure and recovery. For fresh-process cross-reading, generate a synthetic
request with `tools/device_cross_read.py make --source-trace <reference-trace>`
and pass the single base64 line as `--es restore_b64 <request>` to the activity.
Extract its trace and run `device_cross_read.py verify` with the source trace,
Android trace, Windows host and package. To exercise retained settlement failure,
use `make-hub` with `--ez settlement true --es restore_b64 <request>` and verify
the resulting trace with `verify-settlement`. Force-stop only the diagnostic app
between launches to establish a fresh process. Do not use personal saves.

For the separate inventory and story checks, generate a request with
`device_cross_read.py make-stress --mode inventory` or `--mode story`, then
launch with `--ez extended true --es restore_b64 <request>`. The optional Gradle
property `-PddNativePackage=<absolute-package-path>` selects a separate
diagnostic package; the default remains `out/android-package`.
