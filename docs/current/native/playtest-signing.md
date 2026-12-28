# Android Playtest Signing and Profile Migration

The portable UI playtest package uses a dedicated, pinned signing identity.
It is not a production signing key. The public certificate pin and the sole
approved legacy transition are in
`root/native/platform/android-game/playtest-signing.json`.
The Native Playtest workflow rejects a different candidate signer and rejects
an unexpected previous release identity before replacing the rolling assets.
The legacy exception requires both the recorded certificate and source SHA.

The Actions secrets `DD_PLAYTEST_KEYSTORE_B64` and
`DD_PLAYTEST_STORE_PASSWORD` provide the encrypted PKCS#12 keystore and its
password. The alias is `dd-playtest`. The workflow writes the key only to
runner temporary storage and removes it after the build. Neither the key nor
the password belongs in Git, logs, or playtest artifacts. Maintain a secure,
recoverable offline backup of the signing key and password separately.

Android cannot update an installed package signed with a different key.
Profile backups are sensitive plaintext; keep them outside the repository in
a private location. The migration tool never uninstalls an app and refuses
to overwrite different destination profiles.

1. Close the game. Identify the exact device with `adb devices`.
2. Back up with `python -B root/tools/android_playtest_profiles.py backup <new-private-directory> --serial <device-serial>`.
3. Run `python -B root/tools/android_playtest_profiles.py verify <new-private-directory>`.
   Check that every expected profile is present and keep a second secure copy.
4. Only after a verified backup and owner approval, remove the legacy
   installation and install the pinned-signer playtest. Removal deletes the
   app's local data. Do not remove the legacy app if backup verification fails.
5. Close the newly installed game, then run
   `python -B root/tools/android_playtest_profiles.py restore <new-private-directory> --serial <device-serial>`.
   Launch the game and verify the profiles and continuation. Retain the
   backup until the owner confirms recovery.

Use `--adb <path-to-adb>` when ADB is not on PATH. The package must be
debuggable for `run-as` to work. Android's ordinary backup is disabled.
Subsequent playtests signed with the pinned identity can update in place.

## Disposable migration verification

An Android API 35 x86_64 emulator rejected an in-place update from the
recorded legacy signer to a copy of that APK signed with the pinned identity.
After verifying the backup, the legacy app was removed from that disposable
emulator only. Two test profiles were restored and backed up again with
byte-identical SHA-256 hashes. Repeating the restore made no changes. This
was followed by a successful Continue into the campaign. The newly built
candidate also updated the pinned-signer installation in place without
changing either profile. This does not qualify a physical device or verify
an owner's actual save.
