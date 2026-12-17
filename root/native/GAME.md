# Native Dungeon Approach

The native candidate runs the existing Dungeon Drifters Python operations inside
MicroPython and presents the Dungeon Approach through first Hub arrival with
SDL3. The game owns no parallel combat or save rules. Hub and later graphical
coverage, cloud synchronization, and store publication are not part of this
candidate. The N0 diagnostic remains a separate executable; see [README.md](README.md).

## Playing

Choose a profile and Drifter on the title screen. Use mouse or touch to select
actions, arrow keys and Enter/Space to navigate, or the controller D-pad and
south button. Escape/Backspace or the controller east button goes back; F11
toggles fullscreen on Windows. Settings controls music and fullscreen.
The playback control skips presentation only; it never resubmits an action.
Scroll long action lists with a swipe or mouse wheel, or use the directional
controls to reach actions outside the visible portion of the list.
The three local profiles use separate files under the SDL platform preference
directory. Save at the existing allowed checkpoints. No account or network
connection is required; profiles are not synchronized to the profile service.

## Building

Use the N0 setup in [README.md](README.md) for the pinned MicroPython source,
Make, Python and embedding tools. The game additionally needs Git for Windows,
Visual Studio Build Tools and Windows SDK, Android NDK 27.0.12077973 for the
tested Clang compiler, CMake/Ninja, and `ffmpeg`. The pinned SDL3 and presentation
dependencies are downloaded and verified into ignored `out/vendor`.
Run from `root/native` in PowerShell:

```powershell
& cmake/bootstrap-windows.ps1
& cmake/bootstrap-sdl3.ps1
& cmake/bootstrap-presentation.ps1
python -m venv out/venv
& out/venv/Scripts/python.exe -m pip install pytest==9.2.0
$gitRoot = Split-Path (Split-Path (Get-Command git.exe).Source)
$env:PATH = "$(Resolve-Path out/tools/msys-make/usr/bin);$gitRoot/usr/bin;$(Resolve-Path out/venv/Scripts);$env:PATH"
& cmake/generate-embed.ps1
& out/venv/Scripts/python.exe tools/package_game.py --output out/game-data-local
& cmake/build-windows-game.ps1
```

The output directory must be new. The build script defaults to the Visual Studio
18 Build Tools and NDK Clang paths used for qualification; pass `-VisualStudio`
and `-Clang` if installed elsewhere. Launch `out/windows-game-ndk-clang18/DungeonDrifters.exe`
with `--data <absolute-game-data-path>` for development. To make a portable
folder and ZIP with the game data beside the executable:

```powershell
& out/venv/Scripts/python.exe tools/package_windows_game.py `
  --exe out/windows-game-ndk-clang18/DungeonDrifters.exe `
  --data out/game-data-local --output out/windows-local `
  --archive out/DungeonDrifters-Windows-x64.zip
```

## Android

Use JDK 17, Gradle 8.11.1, SDK Platform 35, build tools 35.0.0, CMake 3.22.1 and
NDK 27.0.12077973. Set `JAVA_HOME`, `GRADLE_HOME` and `ANDROID_HOME`, or pass
`-Java`, `-Gradle` and `-Sdk` to the build script. Its generated MicroPython
tables require the same Make/Git/Python tools as above. Build the shared data
first, then:

```powershell
& cmake/build-android-game.ps1 -Data (Resolve-Path out/game-data-local).Path
& cmake/build-android-game.ps1 -Data (Resolve-Path out/game-data-local).Path -Release
& out/venv/Scripts/python.exe tools/verify_android_package.py `
  platform/android-game/app/build/outputs/apk/release/app-release-unsigned.apk
```

Release builds are unsigned. Sign with a key stored outside the repository;
set the password in the process environment variable `DD_NATIVE_KEY_PASSWORD`.
The signing script aligns and verifies the APK and never writes the password:

```powershell
& cmake/sign-android-game.ps1 `
  -UnsignedApk platform/android-game/app/build/outputs/apk/release/app-release-unsigned.apk `
  -OutputApk (Join-Path (Resolve-Path out).Path 'DungeonDrifters-local.apk') `
  -KeyStore <outside-repository-keystore> -KeyAlias <alias>
```

The APK includes arm64-v8a and x86_64 libraries. On first launch the app verifies
and stages its packaged data into private storage; upgrades retain profile files.
Use a consistent signing identity for upgrades. A local qualification key is not
a production release key. Test on both standard and 16 KiB page-size devices;
emulator results do not replace physical-device qualification.

Before upgrading, back up the local profile files. Keep the previous Windows
package together with its matching data for rollback. Android updates require the
same signing identity; uninstalling to change keys removes app data. Restore a
compatible profile backup if rolling back to an older build. Do not put signing
keys or passwords in the repository.

## Checks

```powershell
& out/venv/Scripts/python.exe -m unittest discover -s tests_game -p 'test_*.py'
& out/windows-game-ndk-clang18/dd-native-game-check.exe `
  (Resolve-Path out/game-data-local/python).Path `
  (Join-Path (Resolve-Path out).Path 'disposable-profile.json') `
  tests_game/portable_contract.py
```

Use a new disposable profile for portable contract tests. The smoke executable
is built only with `DD_BUILD_GAME_TESTS=ON`. With SDL's dummy video and audio
drivers and software rendering, `--journey <drifter-id>` drives actual offered
commands to Hub. `--profile-dir` selects a disposable directory; optional
`--capture-dir` saves title, overworld, battle, Rest and Hub frames. Sampled VM
heap and software-render times are diagnostics, not hardware performance claims.
See `tests_game/cross_runtime.py` and `portable_cross_read.py` for bidirectional
CPython/MicroPython fixture verification.

See [GAME-QUALIFICATION.md](GAME-QUALIFICATION.md) for the candidate evidence
and hardware checks still required for acceptance.
