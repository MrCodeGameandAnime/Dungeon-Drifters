# Dungeon Drifters | Native Playtest

The [rolling playtest release](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/releases/tag/native-playtest-latest)
contains the latest explicitly selected, hosted-tested Windows and Android packages.
This is a development playtest, not the production release. The exact source SHA,
workflow run, package hashes and Android debug certificate are in `manifest.json`.

To refresh the two local packages from the latest published release, run from
the repository root:

```powershell
python root/tools/sync_native_playtest.py
```

The command requires the GitHub CLI (`gh auth login`). It verifies the
successful exact-SHA workflow and both package hashes before replacing local
files. Already matching packages are not downloaded again. The local receipt
is `.native-playtest-manifest.json`; the tracked `manifest.json` remains the
repository's publication snapshot. Local binaries and the receipt are ignored
by Git.

For a newly pushed `[playtest]` commit, use
`python root/tools/finish_native_playtest.py <full-commit-sha>` to wait for
hosted qualification and publication, then verify and sync both packages.
This command does not commit, push, or publish anything.

## Windows

Download `DungeonDrifters-Windows.zip`, extract the entire `DungeonDrifters`
folder, and run `DungeonDrifters.exe`. Keep `game-data` beside the executable.
The Windows x64 package is unsigned. Mouse, keyboard and controller input are
available; arrow keys and Enter select, Escape or Backspace goes back, and F11
toggles fullscreen. The controller D-pad and south/east buttons select and go back.

## Android

Install `DungeonDrifters-Android-debug.apk` on Android 8.0 (API 26) or newer,
using arm64-v8a or x86_64. Touch is supported. The portable UI app ID is
`org.dungeondrifters.nativegame.portableui`.

The hosted build uses a debug certificate, which may differ between builds or
from an existing installation. An in-place update requires the same signer.
Uninstalling deletes the app's private saves; preserve any needed progress before
changing installations. Do not treat the debug APK as production-signed.

## Saves and publication

Each client uses local profile slots; saves are not cloud synchronized. Save at
the available checkpoints. Windows also accepts `--profile-dir` with an existing
separate directory.

The `Native Playtest` workflow runs on `native-experiments` pushes. Include
`[playtest]` in the head commit message to select a checkpoint. The workflow
waits for exact-SHA Tests, builds and verifies both packages, then updates the
same non-prerelease rolling release. Unmarked commits do not publish. The fixed
release tag is not the source identity; use the manifest's `source_sha`.
