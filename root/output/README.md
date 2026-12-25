# Dungeon Drifters | Native Development Preview

These are playable development previews of the authored native Dungeon Approach,
not production releases. The native UI is independently composed: visual parity
with the approved web client is incomplete. The current native scope runs through
first arrival at the Hub.

## Windows

Download `DungeonDrifters-Windows.zip`, extract the entire `DungeonDrifters`
folder, and run `DungeonDrifters.exe`. Keep `game-data` beside the executable.
The package is Windows x64 and unsigned. Use mouse, keyboard or a controller;
arrow keys and Enter select, Escape or Backspace goes back, and F11 toggles
fullscreen. The controller D-pad and south/east buttons select and go back.

## Android

Install `DungeonDrifters-Android-debug.apk` on Android 8.0 (API 26) or newer
with an arm64-v8a or x86_64 device. Allow installation from the chosen source
when Android prompts, or use `adb install -r DungeonDrifters-Android-debug.apk`.
The isolated application ID is `org.dungeondrifters.nativegame.authored`,
version `1.0-native-dev` (code 1). It uses the existing preview debug certificate,
not a production signing key. An in-place update requires the same signer;
uninstalling removes the application's private data. Physical upgrade behavior
has not been qualified. Touch is supported.

## Saves and provenance

Each client uses three local profile slots; saves are not cloud synchronized.
Save at the available checkpoints. Windows also accepts `--profile-dir` with
an existing separate directory. Updated clients refuse concurrent access to the
same profile directory; older or external writers do not honor that lock.

Both artifacts were built from `aa62def91b2fea7572df477861cc9cf04f2cf5fd` in
the authored configuration with the resource experiment off. The Android debug
APK was re-signed with the previous preview's debug identity. `manifest.json`
records the source tree, toolchains, hashes, sizes and qualification evidence.
The checkpoint tag also includes this documentation, so its commit is distinct
from the runtime source above.

The development preview assets are attached to the draft
[checkpoint prerelease](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/releases/tag/native-experiments-checkpoint-1)
for director approval. Draft access requires repository permissions; publication
is a separate decision. Local staging paths are relative to this directory.

## Qualification and next work

The extracted Windows package passed title, selection, combat, Save, restart,
Continue and clean-exit checks. The signed APK passed integrity and ABI checks;
an API 35 emulator reached selection and the Approach. A System UI dialog cleared
after Wait. This is not physical-device, production-signing or store qualification.

The next work is the unified portable UI proof (U0/U1): author the interface
once and render it everywhere. Final NP7 qualification is deferred until that
architecture is in place. No production release is implied by these previews.
