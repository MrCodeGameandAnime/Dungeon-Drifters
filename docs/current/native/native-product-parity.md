# Native Product Parity

## NP-0: Baseline and ownership

The graphical online client is the presentation authority. The native client
consumes the same authored catalog; Python retains gameplay and persistence.
The portable evaluator produces logical pictures and cues, SDL draws them, and
resource scheduling is a separate optional concern.

The native-experiments checkout started at `f2d836c4e388c4bd89488e9b2fde5c98e9d46b39`.
Its runtime candidate was `f78e4ac17b0add7ea5acf44177a17aa535234151`;
the final commit documented static UI comparisons. The frozen comparison
directory records source checkpoint `7d2e4f92b9775d74528f8aa2523d652130297897`.
V1 uses legacy SDL playback, V2 enables the portable evaluator without the
resource experiment, and V3 enables the separate deadline resource policy.
These artifacts and the pre-UI measurements remain unchanged.

The V1 Windows and Android CMake caches have both presentation proof and
resource experiment disabled. `scene_renderer.cpp` selects legacy playback in
that configuration. It does not draw action layers or select the target hit
clip. `legacy_playback.hpp` schedules the attack clip rather than the full
approach, attack, effects and retreat. The browser's `scene.mjs`, `projection.mjs`
and catalog define those behaviors. The packaged catalog retains the authored
action layers; the discrepancy is execution, not missing artwork.

The portable evaluator already represents routes, hit clips, timed layers and
terminal poses. Reuse it without the resource experiment. Product adoption
requires an explicit packaged configuration and dynamic, time-aligned
comparison, not merely enabling the proof flag. Keep the legacy path available
for historical builds and unsupported content, and report failures on supported
scenes rather than silently claiming parity.

## NP-1 to NP-4: Product reconciliation

The previous [UI audit](native-ui-parity.md) records historical V1 behavior and
its limitations. The following matrix applies to the opt-in authored product
configuration, not the frozen V1, V2 or V3 artifacts. The reference is the
graphical [scene](../../../root/web/play/woodland/scene.mjs),
[projection](../../../root/web/play/woodland/projection.mjs),
[battle UI](../../../root/web/play/woodland/battle.mjs) and
[catalog](../../../root/web/play/woodland/catalog.json).

| Surface | Native disposition | Verification and limits |
| --- | --- | --- |
| Title, profiles, new game | Existing SDL title, three local slots, confirmation and illustrated Drifter selection | Title-layout smoke; native and browser reference images in the historical UI audit. Physical input is not inferred from layout tests. |
| Opening, Approach, Rest and first Hub | Scene-backed views and authoritative commands; native command rails and contextual panel | Isolated journey exercises navigation, Rest and Hub; Android uses landscape and a three-column overworld command rail. |
| Map and overlays | Scene-backed parchment map and encounter inspection; character, inventory and options panels retain local focus and scroll | SDL smoke clicks Map, Inspect, Back, Character and Items at the opening and Hub. Foreground edit, cancel and reload still need interactive verification. |
| Combat commands | Attack targets include ordinary and Super offers; the ability panel toggles Super only when the engine offers activation. Defend, Heal and Items use authoritative offers. | Focused UI smoke tests selection and the Super toggle without dispatch. Native controls are buttons rather than browser CSS widgets. |
| Results and recovery | Ordered batches drive playback; completion remains visible before returning to the authoritative view. Failed presentation does not replay the command. | Smoke exercises pause, renderer reset, skip and no-resubmission. Save and recovery remain owned by Python. |
| Input and accessibility | Shared command dispatch for keyboard, pointer, SDL gamepad and touch; scroll and modal focus stay local | Desktop and emulator observations are reported below; physical touch/controller behavior requires separate evidence. |

| Choreography | Reference and native ownership | Evidence |
| --- | --- | --- |
| Initial position, orientation and selection | Web projection and portable formation data, including the distinct Goblin Lord formation | Catalog samples and mixed-formation checks. |
| Approach, strike and retreat | Portable route geometry, stride timing, pivots and authored action duration | Crestgrave Reaping spans 3,000 ms, including approach and retreat; not the legacy 840 ms attack-only duration. |
| Impact, hit and miss | Evaluator selects target hit clips only for damage; ordered cues feed the native feedback display | Hit/miss reference samples, resource/status detail projection and no-resubmit checks. |
| Projectile | Authored release point, flight and destination; no independent gameplay calculation | Time-aligned Mournpoint Verdict samples and image comparison. |
| Spell and boss layers | Authored layer offsets, placement, order and standard attachment | Catalog-wide sampled clips and Black Banner Flame comparison; standard and action layers are independent. |
| Terminal and interruption | Terminal poses and cues stay in the ordered plan; explicit skip and suspension do not issue commands | Mixed victory/defeat and focused lifecycle checks; native clock preserves authored boundaries across stalls. |

## Architecture disposition

`DD_AUTHORED_PRESENTATION` is opt-in and mutually exclusive with the historical
proof and resource-experiment selectors. It uses the portable evaluator and
canonical artwork without the V3 scheduler. The packaged bundle declares the
Approach scope and catalog digest; the packager checks coverage, clip timing,
geometry and artwork hashes. The native loader checks the catalog contract
again. Missing or mismatched supported content fails explicitly instead of
quietly presenting an incomplete action. Unsupported locations retain the
existing fallback. The SDL client owns presentation time and disposal; Python
remains the sole gameplay and persistence authority.

The playback clock advances normally while frames are available. If a stall
would cross multiple authored boundaries, it presents the next boundary and
rebases the clock rather than discarding an entire stage. This can lengthen
wall-clock playback under load; it does not change the authored duration.
The explicit skip path is the exception. Resource preparation is synchronous
in this configuration; its cost must be measured separately from choreography.

## NP-5: Dynamic parity qualification

The full catalog reference was captured from web source
`f2d836c4e388c4bd89488e9b2fde5c98e9d46b39`. The browser/native evaluator
comparison passed 3,601 samples across 72 cues and 72 cases: hit and miss for
34 authored actions, mixed boss hit and miss, and mixed victory and defeat.
The maximum reported coordinate difference was 0.0050293 logical pixels.
This checks sampled geometry, frame selection and cue ordering; it is not a
pixel-equality or physical display timing claim.

Matched moving-sequence contact sheets and per-frame hashes are retained in
[action evidence](product-parity-evidence-bound/report.json) and
[terminal evidence](product-parity-terminal-evidence/report.json). The
[action binding](product-parity-evidence-bound/source-binding.json) and
[terminal binding](product-parity-terminal-evidence/source-binding.json) identify
native source `6e78b1060ee55cf6ecfb8708d85421258cde838c`, the browser
reference, executable, bundle, data manifest and build cache. Native frames
were rendered by the SDL benchmark with a software renderer; they are not
screen recordings of a physical device. Visual review covers the retained
sequences, not every possible encounter or display backend.

The final runtime source is `f6f8fc1e0e914d4022fdf7891ee40951be30b0d5`.
The delta from the bound source changes native UI, scene selection and the
actor-free Dungeon Entrance roster, plus smoke checks. The evaluator and data
identities remain unchanged; the prior
frame binding is evidence for those components, not a capture of the final
product executable. The ability picker displays active and target resources
beside the choices, with a separate focusable Super control. The map and
encounter inspection use the scene-backed parchment; the navigation smoke
checks their controls without submitting gameplay actions.
Active and Target details include status names and typed persistent effects with
their values. Only resources with positive capacity are shown.
The Dungeon Entrance is scenery-only, as in the web route scene. The map and
inspection retain that scene. The SDL smoke checks the evaluator's actual
explorer roster as well as scene identity on the opening and Hub paths.

## NP-6: Packaged and interaction evidence

The Windows Release build and Android Release build completed with authored
presentation enabled and the resource experiment disabled. The Android test
APK is locally debug-signed, not a production release. Its package is
`org.dungeondrifters.nativegame.authored`. Signature verification passed for
APK v2 and v3. The final artifacts are identified by SHA-256:

| Artifact | SHA-256 |
| --- | --- |
| Windows `DungeonDrifters.exe` | `6ea3568cff2f20d1831867862b47380864fd8867cec50eff14fc0b819e3608c9` |
| Windows SDL smoke | `244c120de50f4bda7977a5676b81f1f3c59f799e6bc90b4e8471efaafd63a508` |
| SDL presentation benchmark | `85255178ae925c94f2336e5be9e7c8cde938227e3214085149d995f219b750cf` |
| Game data manifest | `c489588837f7dcbdd9fd0cc40e7f88b127f28e55ae7cc5cc309a24ef6553fe32` |
| Presentation bundle | `ff3f60d02b3cbe9b059b6e67e49ec7b05aa27e36194259a8fc37c80f247ee799` |
| Android test APK | `ec76042d887cc309964d0cfaf890c91b91b8b9a00cba0aa0867186313fd2288d` |

The Release executable rendered the title and logged `authored|resource=off`
with an isolated profile using SDL's dummy video driver. This establishes
packaged startup and rendering, not foreground interaction. A separate
foreground observer could not focus its launched window and sent no input.
An earlier Android build installed and started on the isolated API 35 emulator,
but system-level ANRs obstructed its foreground view. A subsequent bounded
emulator attempt did not finish booting within 150 seconds. The final APK was
not installed or interactively qualified. No physical Android device or
controller was attached for this qualification.

The four isolated SDL smoke journeys reached the Hub before the final UI-only
corrections. The final Joruun journey reached the Hub again and passed title
layout, battle commands/target/ability selection, Active/Target panel geometry,
action details pagination, navigation, suspension, reset, skip and
no-resubmission checks. These are automated SDL checks, not a human playthrough.
The [native capture set](product-parity-ui/) contains title, selection,
Approach, Rest, Hub, battle controls, map, inspection, character and items from
`f6f8fc1`. The title is from the Release client; the remaining captures use
the SDL smoke client and software renderer. The
[historical UI references](ui-parity-evidence/) contain the web and earlier
native views; layout changes make them unsuitable for pixel-difference scoring.

The final Windows and Android builds were compiled from the source contents
subsequently committed as `f6f8fc1`. Each automated journey used a new isolated
profile directory. The release startup capture used a separate empty profile;
the smoke executable is not the playable release executable. Build and binary
hashes are local artifact identities, not a hermetic build attestation.

Final local checks: CTest 8/8; `pytest root/native/tests_game -q` 23 passed
and 12 subtests passed. An earlier broader local run had 76 passes and two
image-format expectation failures with Pillow 13. The two affected tests
passed after switching to the repository-pinned Pillow 12.3.0. These counts
overlap and are not combined. No production dependency pins changed.

## NP-7: Performance disposition

No final product performance baseline is claimed while packaged interactive
qualification remains incomplete. The SDL smoke's render timings include
automated, software-rendered execution and are not physical input latency or
GPU presentation timing. Windows and Android require separate baselines once
the packaged parity gate is satisfied.

The historical matched-encounter working sets remain V1 302.1 MiB, V2 714.0
MiB and V3 395.3 MiB. These are pre-UI measurements of different workloads,
not acceptance limits for the authored product. The experimental 256 MiB
logical reservation budget is not process working set or GPU residency.

## NP-8: Review and remaining requirements

The authored runtime uses the established SDL renderer and portable evaluator,
not the experimental scheduler. Resource ownership and teardown are covered by
the existing native tests and isolated playback checks. Foreground input,
physical touch/controller and device lifecycle still require device evidence;
the final performance gate and production publication remain unapproved.
Independent source review requested corrections for typed effects, zero-capacity
resources, Hub map scenery and the actor-free Dungeon Entrance. The focused
corrections and smoke checks received PASS at
`f6f8fc1e0e914d4022fdf7891ee40951be30b0d5`. This is a source-review disposition,
not certification of foreground or physical-device behavior. NP-7 remains
deferred until packaged interactive parity is established.

The [exact-SHA hosted run](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/actions/runs/51682602237)
passed Tests, Graphics, Profile Service (PostgreSQL), Resource Pipeline and
Resource Pipeline (Native) at the same runtime source SHA.
