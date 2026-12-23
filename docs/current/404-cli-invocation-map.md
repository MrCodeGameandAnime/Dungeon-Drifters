# 404 CLI Repository Audit

Gate 1 is a source audit, not a build or qualification run. The authoritative
machine-readable mapping is `root/tools/cli404/manifest.py`. Commands below
are relative to `root/` unless noted. Braced names in the manifest are CLI
paths, not shell substitutions. Never run a blocked mapping.

## Build And Run

| Target | Existing invocation and outputs | Limits |
| --- | --- | --- |
| Web | `python tools/build_browser_site.py --output <site>` creates `index.html` and `game/dd_runtime.zip`. Serve with `python -m http.server 8765 --bind 127.0.0.1 --directory <site>`. | Python 3.14 is the CI version. The builder deletes existing output; the CLI must use a fresh disposable directory with process-local `DD_KEEP_PREVIEWS=1` and a `.pytest-tmp-*` path. No browser is opened. |
| Windows | `python native/tools/package_game.py --output <data>`, then `powershell -NoProfile -File native/cmake/build-windows-game.ps1 -Build <build>`. Outputs are `<build>/DungeonDrifters.exe` and `<data>/game-manifest.json`. Launch the executable with `--data <data>`. | The script accepts a separate CMake output directory. Explicit Windows setup prepares pinned inputs and runs `native/cmake/generate-embed.ps1` when tables are missing. The build itself never installs or generates setup inputs. |
| Android | The CLI copies tracked project and packaging inputs into a fresh private project, stages game data, and calls the existing `native/cmake/build-android-game.ps1` there. It collects the debug APK into the CLI build directory. | Windows host only. No device install, launch, production signing or release qualification is automatic. |
| macOS, Linux, iOS | No supported CLI game build or launch invocation was established. | Recognized for selection only; do not infer support from CMake portability. |

Native commands and package requirements are documented in
[`root/native/GAME.md`](../../root/native/GAME.md) and
[`root/native/README.md`](../../root/native/README.md). The native game is
the Approach candidate, not a full campaign or production distribution.
The default native build does not opt into presentation or resource experiments.

## Prerequisites And Setup

- CI uses Python 3.14 and Node 24. Python test dependencies are in
  `requirements-dev.txt`; native documentation uses pytest 9.2.0.
- Native Windows requires Git, PowerShell, Visual Studio Build Tools and the
  Windows SDK, NDK Clang 27.0.12077973, CMake/Ninja, ffmpeg, and the pinned
  vendor files and generated embed tables. The script supplies its own
  process-local Visual Studio developer shell.
- Android additionally requires SDK Platform 35, build tools 35.0.0, NDK
  27.0.12077973, CMake 3.22.1, JDK 17 and Gradle 8.11.1. SDK terms and
  system installations remain manual. The CLI uses explicit tool paths or
  repository-local JDK/Gradle fallbacks; the script runs only in the private
  project, including its generated tables and Gradle outputs.
- `native/cmake/bootstrap-windows.ps1`, `bootstrap-sdl3.ps1` and
  `bootstrap-presentation.ps1` populate repository-local pinned inputs.
  MicroPython is pinned to `0fd6c573ea815774668bbb16b8e197c8822368b2`
  and SDL3 to 3.4.22; the scripts verify their downloaded identities.
  `native/cmake/generate-embed.ps1` creates generated build inputs, not
  development dependencies. Windows setup invokes it through a CLI wrapper
  with the process-local Visual Studio environment and NDK Clang's MSVC
  target. It requires Make, Git and Python.
  The CLI prefers `pwsh` when available. Its Windows PowerShell fallback
  prioritizes built-in modules, but the VS developer shell may drop inherited
  empty Git configuration values on some hosts; use PowerShell 7 in that case.
  Do not overwrite existing generated tables or use the Gradle bootstrap's
  default user-global cache as an automatic setup action.

## Tests And Qualification

| Scope | Existing invocation | Evidence boundary |
| --- | --- | --- |
| Gameplay | `python -m pytest tests` | Independent Python gameplay suite. |
| Browser | `python -m pytest web_tests` | Python browser contracts; the separate Playwright smoke in CI needs a built site, server and installed browser. |
| Native host contracts | `python -m unittest discover -s native/tests_game -p 'test_*.py'` | Host-only tests shared by Windows and Android. Windows CTest additionally uses `ctest --test-dir <build> -C Release --no-tests=error --output-on-failure` on a previously built target. No device qualification is implied. |
| Resource pipeline | `node tests_resource_pipeline/run.mjs` | Independent synthetic Node contracts; its optional `--native <build>` requires a separate native CTest build. Never implicit in gameplay. |
| Content | `python -m tools.validate_content`; `python -m tools.generate_content_catalog --check`; `python -m tools.generate_dataclass_manifest --check` | Read-only checks, not a replacement for tests. |
| Presentation | `python tools/build_presentation.py --output <new-dir> --scope approach` | Optional bounded proof, requires Node and pinned vendor inputs; Wasm has a separate pinned SDK. Not part of default builds. |

The [M9 release record](milestones/m9-release-qualification.md) and
[evidence ledger](milestones/m9-release-evidence-ledger.md) identify the
sealed browser source and exact-SHA hosted checks. They do not qualify a
new CLI revision. [Native candidate evidence](../../root/native/GAME-QUALIFICATION.md)
is historical, includes outstanding device/signing limits and is not a
production release. Only the sealed web release has an exact-SHA verification
adapter; other release operations remain blocked. A build or package alone
must never promote a platform or publish artifacts.

## Android Isolation

The Android script's `-Data` selects input assets, not an output directory.
Its default Gradle invocation writes the app's `build/`, `.cxx/` and
project cache locations. `-GradleUserHome` only changes the Gradle user
cache. When embed tables are missing, the script also generates into
`native/out/generated/android-{arm64,x64}`. The only existing Gradle
build-directory override is `-PresentationProof`, which changes the build
mode and writes to the shared `native/out/android-presentation-proof` tree.
Neither mode alone isolates the normal game build. The Android CLI now copies
tracked native and packaging sources into a unique `.404/builds/a-*/p/`
project, copies verified pinned inputs, creates a private Python environment,
and runs the unchanged script with private Gradle, Android user and temporary
directories. It never writes to the shared native project. Setup reuses
verified shared inputs read-only or prepares a private `.404/android-inputs/`
cache. Existing mismatched inputs require manual repair.

The build checks both APK ABIs and ZIP integrity, records source snapshot and
file hashes, configuration, selected toolchain file hashes and artifact hashes,
and rechecks source and toolchain files before publishing the record. The
configuration is also fingerprinted, and each build retains its own
`provenance.json` alongside the APK. The latest record is updated only after
successful verification. Toolchain hashes cover selected executables,
libraries and revision metadata,
not every SDK file. The debug build uses an isolated debug keystore location;
no production signing or device qualification is implied. Host-only Android
contract tests remain separate.

The web release adapter uses the existing Pages builder only after verifying
the existing published `v1.0` seal, a clean matching source SHA, successful
exact-SHA dungeon push CI jobs and rolling export, and the release-note
attestation of those runs. Verification is read-only against the public
GitHub API and fails closed if evidence is missing or inaccessible. This
does not authorize a new release, tag, deployment or publication. Native
release qualification and signing remain outside the V1.0 policy.
