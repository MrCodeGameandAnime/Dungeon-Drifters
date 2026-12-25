# Dungeon Drifters | Native Development Preview

Draft checkpoint for director approval. This is not a production release.

- Windows x64: extract the complete ZIP and run `DungeonDrifters.exe`.
- Android: install the isolated debug APK on API 26+ (arm64-v8a or x86_64).
- Both packages use the authored presentation and embedded MicroPython with
  experimental resource scheduling off. See `manifest.json` for exact provenance.
- The native interface is independently composed and does not yet match the web
  client. Unified portable UI work and final NP7 qualification remain outstanding.
- The Android APK uses the existing preview debug certificate. Physical-device,
  signed-upgrade and production distribution qualification remain open.

The extracted Windows package passed interactive Save/Continue and clean-exit
checks. The Android APK passed signature, data and ABI verification and reached
the Approach on an API 35 emulator. Emulator System UI displayed a transient
unresponsive dialog that cleared after Wait. These are bounded smoke checks,
not a new full campaign or performance qualification.
