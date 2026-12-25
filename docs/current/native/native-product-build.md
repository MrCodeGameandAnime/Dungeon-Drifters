# Authored native product build and Android identity

## Build operation

On the documented Windows native toolchain, run:

```text
404 setup windows android
404 doctor windows android
404 build windows android --authored --dry-run
404 build windows android --authored --log
404 run windows --authored --profile-dir <existing-isolated-profile>
```

The opt-in operation compiles the Approach bundle from the canonical sources,
stages its matching data, and explicitly selects authored presentation with
both historical proof and resource experiments off. The normal build and
production defaults are unchanged. Authored builds have separate CLI records
and do not replace the default build. The Windows build is Release; the Android
qualification build is debug-signed for arm64-v8a and x86_64, with an isolated
application ID. The CLI does not install, publish or sign a production APK.

Authored Windows builds use two parallel jobs. An interrupted, unrecorded
CLI-owned Windows build can be resumed with
`404 build windows --authored --resume-build <existing-build-directory>`.
The CLI checks the cache and checkout, stages fresh data, and rechecks source
identity. It refuses to alter a previously recorded build.

The record under `.404/records/*-authored.json` binds the source state,
configuration, executable or APK, data manifest, CMake caches and toolchain
checks. Windows records a content snapshot of the working-tree inputs, including
untracked source; Android retains its isolated source snapshot and tool hashes.
Dirty working trees are not exact-commit qualification. Rebuilds need the same
source content and toolchain; APK bytes and debug signing certificates can
vary between isolated builds. This is configuration reproducibility, not a
claim of bit-for-bit reproducibility.

The wrappers validate the data inventory and authored identity before
compilation. The runtime must still report
`DD_NATIVE|PRESENTATION|authored|resource=off` and successful authored batches
without failure markers during interactive qualification. A build flag alone is
not runtime evidence. Preserve the matching data directory with the executable.

## Prerequisites

Native staging on both platforms invokes Node.js 24 to extract the canonical
formation geometry, including for legacy data. Node is checked by native setup,
doctor and build; unrelated web and Python operations keep their own
requirements. Staging also requires Python 3.14 and ffmpeg. The native setup
uses Git, PowerShell, the pinned MicroPython/SDL3/presentation inputs and the
platform toolchain. Android requires SDK 35, build tools 35.0.0, NDK
27.0.12077973, CMake 3.22.1, JDK 17 and Gradle 8.11.1. Authored APK verification
also checks aapt2 and apksigner before building. Setup never creates or
changes production signing credentials.

## Android identity policy

The intended production application ID is
`org.dungeondrifters.nativegame`, subject to director release authorization.
The authored qualification ID remains
`org.dungeondrifters.nativegame.authored`. The historical proof ID is also
separate. These IDs have separate Android application storage and cannot
upgrade one another in place. An authored fresh install does not establish
historical or production upgrade compatibility.

Production distribution must use the authorized, retained production signing
identity (or an Android-supported, authorized signing lineage). A different
certificate cannot replace an existing installation with the same ID.
Historical temporary/debug signatures are not production credentials. Before
claiming an upgrade, verify the installed ID, certificate/lineage, supported
Android versions and a strictly increasing `versionCode`. Allocate each
distributed release a higher integer code; use a user-facing version name
independently. Never reuse a published code for a different build.

Save storage must remain in the same app sandbox for an in-place upgrade.
Qualify a signed upgrade from each supported prior production version with
representative saves, including launch, Continue and recovery. For a different
ID or incompatible signer, use an explicit user-controlled export/import or
documented recovery path only after validating the save schema and integrity;
back up before migration and do not uninstall the old application to make
room. Android sandbox isolation prevents automatic access to its private saves.
No migration or production upgrade is claimed until tested with authorized
signatures and real prior installations.

Fresh-install, upgrade/save preservation and physical-device qualification are
separate gates. The isolated debug APK may be tested without production keys.
Production signing, identity finalization and distribution require director
authorization.
