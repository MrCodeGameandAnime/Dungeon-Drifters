# Native Dungeon Approach Qualification

## Candidate and scope

The candidate embeds the existing DD operations and save coordinator in the
shared SDL3 host. Graphical scope ends at first Hub arrival. The N0 baseline is
`e89d9ca9d05e60811962e9045e79d5cf7b704d1f` on `native`. No game content,
balance or save schema was changed. Build outputs and captures live in ignored
`root/native/out/` and are not part of the source commit.
The embedded MicroPython source is v1.29.0, pinned to
`0fd6c573ea815774668bbb16b8e197c8822368b2` by the bootstrap script.

## Build and package evidence

- Windows x64: clean CMake/Ninja build with Visual Studio Build Tools, NDK
  27.0.12077973 Clang, static CRT and SDL 3.4.22. The portable ZIP was checked
  for CRC integrity and the packaged executable launched from outside the
  repository using its adjacent data.
- Android: JDK 17, Gradle 8.11.1, SDK/build tools 35, CMake 3.22.1 and NDK
  27.0.12077973. The release APK contains arm64-v8a and x86_64; the package
  verifier checked all 561 staged asset hashes and 16 KiB ELF and ZIP alignment.
- `DungeonDrifters-Windows-x64-playtest.zip` SHA-256:
  `D8BEC0AF6E70F772FEDA3940B29EC6E8B74AD6F337726042ECEC25FEDFC454EF`.
  A second build had a different PE link timestamp and archive hash; bitwise
  reproducibility is not established. Both packages passed content validation.
- `DungeonDrifters-native-approach.apk` SHA-256:
  `2431C019D777E83C1F2068BF390D2E57C6C6C44E3CC774C5D41461B67DCDE72C`.
  APK signature schemes v2 and v3 verified with a temporary local test key.
  The key was deleted; this is not a production signing identity. A future
  upgrade needs a retained, external signing key and the same package identity.

## Checks

- `python -m unittest discover -s tests_game -p 'test_*.py'`: 8 passed.
- Windows CTest: 3 passed, including VM lifecycle and fault checks.
- Native CPython/MicroPython parity: 17 checkpoints passed on the final runtime. The portable bridge
  contract, bidirectional save reading and fresh-process reload passed.
- Native game portable contract passed with a 32 MiB VM heap. This is separate
  from the standalone engine's qualified heap profiles.
- The Windows SDL software journeys drive real offered actions through first Hub
  arrival for all four starters. They use seed 431 and the documented smoke
  advancement policy; playback is skipped without resubmitting commands. The
  lifecycle check exercises focus loss, overlapping backgrounding, ignored input
  and duplicate resume while a result is playing.
- Clean-build Windows journeys against packaged data reached the Hub: Branoc
  233 turns, Azhvielle 648, Joruun 244, Zhaivra 215.
  Each also passed title-button bounds, non-overlap and hit-testing for all four
  Drifters, action-list layout and suspended playback. Sampled VM peaks ranged
  from 30,308,960 to 31,741,760 bytes; the
  smallest sampled contiguous free block was 594,592 bytes. Software frame p95
  ranged from 153.37 to 265.72 ms. Logs are in `out/clean-journey-*.log`.
- `DD-Approach-API35` installed the signed release and rendered the Approach;
  an earlier signed candidate used touch to complete Goblin Ambush, returning
  to the next route node with its rewards. The recording is in
  `out/android-battle-resolved.mp4`.
- The preceding signed candidate installed and rendered on `DD-Approach-API36-16k`
  with `getconf PAGE_SIZE` reporting 16,384. Home and launcher return brought
  the game back to its title. Android's System UI showed ANR dialogs and the
  emulator Bluetooth service repeatedly crashed; these are not app crashes,
  but prevent a clean emulator stability or performance pass. See
  `out/android-api36-clear.png`.
- The final signed candidate installed on `DD-Approach-API37-16k`, reporting a
  16,384-byte page size. Touch selected a Drifter, opened the Approach map with
  all 12 nodes visible, entered Goblin Ambush, and scrolled to the lower combat
  actions. Home and launcher return preserved the same process and battle.
  Captures: `out/android-final-map.png`, `out/android-final-scroll.png` and
  `out/android-final-resumed.png`. The emulator's vendor UWB service also
  repeatedly crashed independently of the game; this is not a clean device
  stability or performance qualification.

## Owner playtests and scope decisions

The following results are owner-reported physical playtests, not automated or
independently captured device traces:

- Windows: a PS5 controller completed the Approach to first Hub arrival. The
  game was closed and reopened, and Continue restored progress. The supplied
  desktop screenshot shows the first Hub.
- Android: the Approach was completed on a phone. Touch controls worked, with
  no major issues reported. Closing and reopening restored progress through
  Continue; backgrounding and returning also worked without a notable issue.
- The owner described animation and presentation as rough but the game as
  working. No specific presentation corrections were requested in this report.
- The development PC is accepted for Windows testing; a clean Windows machine
  or sandbox is not required. A packaged launch from outside the repository was
  tested, but absence of Python or the repository was not independently tested.
- Physical DualSense reconnect remains unverified and is nonblocking for this
  Windows candidate. The owner accepted this disposition; forced battery drain
  or disabling Bluetooth is not required. This is not PS5 console qualification.
- The owner deferred the Android signed-upgrade test for now. It is not passed
  or evidence of production distribution readiness.

## Interpretation and remaining checks

Heap values are sampled after collection, not continuous high-water marks.
Texture byte counts are the renderer's estimated retained textures, not measured
GPU VRAM. Frame and upload timings from dummy/software rendering on a loaded
development machine are diagnostic only, not hardware performance claims.
The emulator is not a physical Android device. The owner reports above cover
practical play and resume, not a captured video/trace or a signed upgrade.
Android upgrade retention remains deferred and unverified. When resumed, use
two builds with the same retained test key and package identity in an isolated
test installation, without removing the owner's playtest app. No production
signing key, store submission, cloud synchronization or graphical Hub
progression is included.

Use the commands in [GAME.md](GAME.md) for builds and contract checks. Keep
signing keys outside the repository and use disposable test profiles.
