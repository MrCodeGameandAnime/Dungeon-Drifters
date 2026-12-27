# Dungeon Drifters | Native Playtest

The [rolling playtest release](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/releases/tag/native-playtest-latest)
provides the newest selected Windows x64 ZIP and Android debug APK. This is not
the production release. See `manifest.json` for the source SHA, workflow and
artifact checksums.

- Windows: extract the complete ZIP and run `DungeonDrifters.exe` with
  `game-data` beside it.
- Android: install the APK on API 26+ (arm64-v8a or x86_64). A changed debug
  signer prevents an in-place update; uninstalling removes local app saves.

Both packages use the authored presentation and portable UI with the resource
experiment off. The workflow verifies package identity and waits for exact-SHA
Tests. It does not constitute physical-device or production-signing qualification.
