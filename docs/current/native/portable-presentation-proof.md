# Portable presentation | Execution plan for the parity proof

17 December 2026 · Implementation authorized through P5

Read the [architecture assessment](portable-presentation-architecture.md) first. The deliverable is a decision backed by a runnable, reversible comparison on browser, Windows and physical Android. Stop at the decision. Do not expand to the campaign, extract 404 Engine, implement Studio, change gameplay or publish packages.

## Execution rules

Execute P0 through P5 in order. Each package ends with its evidence and an explicit pass, revise or hold disposition; a failed gate does not authorize widening the proof. Keep the browser reference and the existing native path selectable. Use the same pinned fixtures throughout, and keep candidate output separate from reference expectations.

The first slice is Branoc melee, Zhaivra projectile and Woodland Rest. Additional cases below are targeted negative or lifecycle controls, not a campaign migration. No package authorizes gameplay, save-schema, balance, new artwork, graphical Hub or platform-release work. Paths marked proposed are new only when that package is authorized.

Keep generated bundles, captures and measurements in a fresh ignored output directory. Record commands, revisions, input hashes and artifact locations in the package handoff. Do not change production defaults or remove the legacy renderer during the proof.

## P0 — Pin the reference and capture behavior

**Dependency:** None. **File boundary:** `root/tests_graphics/run.mjs`, `projection.test.mjs`, `movement.test.mjs` and `root/web/play/woodland/{scene,projection}.mjs` are reference inputs. Proposed test-only capture and fixtures live under `root/tests_graphics/` and `root/presentation/tests/fixtures/`. Keep the production path unchanged; any observer belongs to the test entry point.

**Handoff:** pinned source identities, real offered-action inputs, ordered results and independent browser picture/cue expectations for the three slices. Record the capture method and any timing ambiguity. Stop before compiler work if two captures disagree or instrumentation changes behavior.

- [x] Confirm the integration checkout contains native ff664d4 or an agreed descendant. Record HEAD, clean/dirty state and hashes for the browser Woodland tree, environment manifest, native client and test sources. Preserve unrelated changes. Verify whether the updated native qualification report has landed. Read `root/native/GAME.md` and the [native plan](native-platform-plan.md). Use the existing host and its dependency pins.
- [x] Run the existing controls from root/. Use the project's configured interpreters and stop on unexpected failures.

~~~powershell
node --test tests_graphics/projection.test.mjs tests_graphics/movement.test.mjs
python -m pytest tests/test_battle_operations.py
Push-Location native
try { python -m unittest discover -s tests_game -p 'test_*.py' } finally { Pop-Location }
~~~

- [x] Use the existing browser builder and graphics runner with their documented dependencies. Build into a fresh output location. From root/ the browser build command is `python tools/build_browser_site.py --output web/dist` for a disposable distribution. Serve the built site and run `node tests_graphics/run.mjs <built-site-url> <fresh-evidence-directory>`. Preserve required CI, including Classic and platform checks.
- [x] Add a test-only reference capture under `root/tests_graphics/`. Intercept the reference module in the test harness or expose a narrow observer under a test entry point. Capture the actual browser picture list AND paint's final frame, source cell, destination transform, opacity and order. Capture woodland-result separately. Preserve production timing and logic. Use a controlled clock for performance.now, animation frames and timers, and finish asset decoding before starting the beat. Check an uninstrumented screenshot and emitted event IDs to guard against instrumentation drift.
- [x] Record real offered Branoc and Zhaivra commands from the Python-backed browser journey, prior roster, ordered response and final view. Capture a terminal result and an opening batch. Use existing seed controls or a documented legal starting save. Record route, roster, seed and content hashes. Keep synthetic geometry and malformed batches clearly marked as supplemental.
- [x] Save sanitized immutable fixtures under proposed `root/presentation/tests/fixtures/`. Store expected packets separately from source inputs. Generate expectations only from the pinned browser. Never regenerate them from the candidate. If live data differs from a derived example, diagnose and retain both before proceeding.

**Pass** when two reference runs give identical normalized decisions and cue order, with explicit notes for any legacy scheduling ambiguity. Document raw, unrounded values. Capture a baseline discrepancy in the existing native path.

### P0 evidence

**PASS.** Reference source `c7ef4544ea2572bcc8744fe3cf93f34d277e2067` was clean and matched `origin/native`. The browser build used Python 3.14.6; the capture used Node 24.18.0 and Edge 160.0.4443.21. The seeded live journeys completed Branoc and Zhaivra's first encounters in 7 and 5 submitted commands. The input file includes opening batches, offered intents, ordered results and resulting view fields.

`root/presentation/tests/fixtures/browser-reference.inputs.json` holds the inputs and live evidence. `browser-reference.json` holds independently sampled browser pictures, raw painter instructions and cue times. Each of the four cases was replayed twice; an additional live run produced the same normalized inputs and packets. The browser source, projection and resolved catalog hashes are pinned in the packet file. Reference capture uses a test-only clock and instrumentation of the served source; the live screenshots were taken with the production painter. Timer/RAF scheduling is normalized, not a claim about real-time browser latency.

The source hashes for the native renderer and queue were `B4A0767635106E719F748C4E3D689F894104E5491769DEC3A00C6D7CE6FC985F` and `77E5FB23D46270A4BF29EAE2D52D8B089A7E46881070ECBBD58FADEF299F5DC6`; the environment manifest was `02C370FE36F6A72D4D5155F76B588824DCF8CF1208D504B97866452A85A923A9`. The Branoc beat reaches impact at 1540 ms and returns at 3000 ms; the native queue budgets 840 ms and drops the terminal event with a null move ID. The latter is tracked in [#58](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/58).

Controls passed: 10 projection/movement tests, 39 battle-operation tests, 8 native game-host tests, browser build and the complete graphics runner. The native host and browser controls were not evidence of shared-evaluator parity.

To verify without changing fixtures, build a fresh site outside the repository and run from `root/`:

~~~powershell
node tests_graphics/presentation_reference.mjs <built-site> presentation/tests/fixtures/browser-reference.json c7ef4544ea2572bcc8744fe3cf93f34d277e2067 --verify
~~~

`--record` replaces both fixture files and runs real seeded gameplay; use it only for an intentional reference revision. Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` for a local Chromium installation when not using Playwright's pinned browser.

## P1 — Compile a narrow data subset

**Dependency:** P0 reference fixtures. **File boundary:** proposed `root/tools/build_presentation.py` and `root/presentation/tests/test_compiler.py`; reuse the existing environment resolver in `root/tools/build_browser_site.py` and the existing catalog. Do not introduce a second authored catalog.

**Handoff:** deterministic, versioned bundle and target resource maps for the selected slices, with source pointers and validation diagnostics. Stop if the same authored edit cannot reach both target packages or an unsupported feature is silently discarded.

- [x] Add `root/tools/build_presentation.py` and `root/presentation/tests/test_compiler.py`. Initially call the existing environment resolver on a private copy. Compare its output against the browser and native package catalogs by logical ID. Avoid a second environmental implementation. Limit roots to the chosen encounters and Woodland Rest, plus transitive dependencies.
- [x] Emit versioned debug JSON, source pointers, per-clip cumulative ends, static cell mapping, stable numeric IDs, instance order and logical bindings. Keep path remapping in target packagers. Preserve the distinction between artPivot and the resolved top-left placement. Include the native test pack only through an opt-in build.
- [x] Reject missing required IDs, duplicate instance keys, bad grid bounds, zero animated durations, malformed stride windows, unsupported major version and unknown required features. Compile twice and compare digests. Modify one copied pivot and one timing value separately. Both candidate clients must see the change without hand-editing either runtime. The baseline fixtures remain unchanged.

**Pass** when both targets agree on semantic hashes for the selected subset, every validation mutation fails for the intended reason and target hashes resolve all assets.

### P1 evidence

**PASS.** The five compiler tests passed. Two fresh builds produced four byte-identical files with bundle digest `596c80993f74cd7dc926f9d93d303cd9c0b4e584d5d99a96dc5105af55d7b489`. The browser and native resource maps bind the same logical clips; target runtime propagation is verified at P3/P4. No generated bundle or artwork is committed.

From `root/`: `python -m unittest discover -s presentation/tests -p test_compiler.py` and `python tools/build_presentation.py --output native/out/presentation-proof-p1-fresh`.

## P2 — Build one headless evaluator

**Dependency:** P0 expectations and P1 bundle contract. **File boundary:** proposed `root/presentation/` CMake target, C ABI header, evaluator sources and headless tests. No SDL, DOM, Python, storage or wall-clock dependency.

**Handoff:** one native evaluator that samples the selected slices and emits ordered pictures and cues. Compare against the captured browser output, not just another build of the evaluator. Stop at the first unexplained divergence; retain the fixture and diagnostic.

- [x] Add `root/presentation/CMakeLists.txt`, `include/dd_present.h`, `src/` and `tests/`. Keep this target independent of SDL, Python, DOM, storage and wall time. Use the existing native build's C++ standard and pinned dependencies where portable. Keep tests independently runnable.
- [x] Implement bundle validation and immutable scene creation first. Add pure clip lookup, placement and ordered output. Pass Woodland Rest before combat. Then port formation, contact search and movement from projection.mjs and scene.mjs. Preserve deterministic candidate enumeration and overlap escape. Add timed effects, hit, terminal poses and reconciliation last.
- [x] Expose a small C ABI. Use fixed-width fields, documented offsets, explicit lengths, error codes and opaque handles. Reject null handles, oversized inputs and incompatible layouts; callers must not pass freed pointers.

~~~text
load(bundle_bytes) -> bundle
prepare(bundle, scene, prior_roster, ordered_events, readiness, policy) -> plan
sample(plan, scene_ms, beat_ms, output_capacity) -> pictures or required_capacity
advance(cursor, to_ms, mode, cue_capacity) -> cues and cursor status
cancel(generation) -> invalidate any pending host deliveries
release(handle) -> free owned storage
~~~

- [x] Keep sample side-effect free. An undersized buffer cannot consume a cue or partially update a cursor. Use a fresh cursor per playback generation. Track immutable plan data separately from mutable playback and ready assets. Log the first mismatched field with fixture, timestamp, owner, expected and actual.
- [x] Supply a documented native test executable and CTest entries. Proposed build from root/ after implementation:

~~~powershell
cmake -S presentation -B native/out/presentation-proof
cmake --build native/out/presentation-proof --config Release
ctest --test-dir native/out/presentation-proof -C Release --no-tests=error --output-on-failure
~~~

**Pass** when the native headless sampler reproduces the pinned browser cases below, including the mutation suite. Do not accept only an agreement between two builds of the new code.

### P2 evidence

**PASS.** The Windows Clang 18 / Visual Studio linker build passed both CTest entries:
68 pinned browser samples and 3 cues (maximum coordinate difference 0.004697 px),
plus 18 independent browser route comparisons covering detours, overlap escape,
reverse movement and no-reach cases. Tests reject changed cells, pivot, order,
opacity and missing pictures; cue tests cover buffer exhaustion, duplicate IDs,
silent skips, cancellation and 30/60/120 Hz schedules. The build-time formation
extractor calls the existing browser layout function. The resulting bundle digest
is `e9c4154acc724e7cebc4e57bebc7745628a03600739f51ce1d36fdc667a4328d`.
The first configure attempt selected an incompatible linker; the established
Visual Studio linker resolved it. The ABI and reproducible build are documented
in `root/presentation/README.md`.

## P3 — Prove browser integration before widening the native port

**Dependency:** P2 headless parity. **File boundary:** proposed `root/web/play/woodland/presentation_wasm.mjs`, its test-only entry and `root/tools/build_presentation_wasm.py` for the pinned Emscripten build. Keep the existing `scene.mjs` path as the default and fallback.

**Handoff:** the browser paints evaluator packets without recalculating choreography, with startup, memory, bridge cost and fallback results recorded alongside the control. Hold adoption if the module cannot load safely or exceeds the agreed performance screen.

- [x] Compile the exact same target using a pinned Emscripten SDK. Document the version and flags. Use modularized ES output, explicit C exports, one module instance and no threads. Add an opt-in test entry and `web/play/woodland/` adapter. Load once, transfer bundle and event input once per change, and read a bounded contiguous packet each frame. Refresh typed-array views after allocations or memory growth. No per-picture calls or per-frame JSON parse.
- [x] Run the fixtures in actual Chromium alongside Pyodide. Compare Wasm packets against native and the independent reference. Bind the existing DOM image cache to explicit frame/rect instructions. Do not invoke legacy frameAt, routing or placement again in candidate mode. Keep DOM controls, aria announcements and targeting. Test hidden tabs, late fetch, disposal, reload, failed module load, stale bundle and fallback without resubmission.
- [x] Verify published-style relative URLs, Wasm MIME handling and existing deployment policy on the built site. Record module bytes, cold start, memory and first interaction separately. Disable the experimental path when unavailable. Keep the original reference path executable.

**Pass** when all reference samples and browser input/recovery checks pass and failure returns the player to a usable scene.

### P3 evidence

**PASS for the bounded browser proof; rollout performance flag retained.** Emscripten
7.0.5 revision `8a4769663e53a3b44b1da03809cb079b45e032a4` produced a 213,400-byte
Wasm module, SHA-256 `b5e1f25ae980f880398d101d7c2e7271a88c1f07c40710e7db83b1f3c8acd3e6`.
The bundle is `079779fe6e3ae5aac18c0bac037dafa9ff0c0b45e0ea76301ef299dc61091da5`;
it adds the two existing Goblin actions needed for the live encounter. Native and
Wasm agree on separately edited pivot and timing packages. All 68 browser samples
and three cues pass (maximum 0.004697 logical px); the two live Pyodide journeys
match P0 in 7 and 5 submissions. The browser checks cover 100 disposal cycles,
late failure, stale or missing packages, and relative-path reload with Wasm MIME.
Captures and raw data are in ignored `root/native/out/presentation-proof-p3-*`.

Five alternating 60-second pairs on Edge 160.0.4443.21 gave 16.9 ms p95 frames
for both paths, 0.1 ms p95 sample/bridge and 0.3 ms p95 paint. The Wasm heap is
16,908,288 bytes. Five fresh contexts had median startup 296.1 ms legacy versus
375.4 ms Wasm (+26.8%); observed maxima were 529.3 and 496.7 ms. Earlier runs
also showed variable tails. Parallel loading reduced avoidable serial work but
did not remove the median regression. This is a rollout flag, not a frame-cost
failure. Full per-run frame, missed-refresh, feedback, plan and memory measurements
are in `root/native/out/presentation-proof-p3-perf-final2/performance.json`.
No production default was switched. Reproduce with the commands in
`root/presentation/README.md` and `presentation_wasm_smoke.mjs ... --performance`.

## P4 — Prove both SDL targets

**Dependency:** P3 browser integration and P2 parity. **File boundary:** `root/native/CMakeLists.txt`, `root/native/platform/android-game/app/build.gradle`, `root/native/presentation/game_main.cpp` and `scene_renderer.cpp`; reuse the existing texture and input handling.

**Handoff:** opt-in Windows and Android builds consuming the same evaluator and bundle. Record matching packets, representative device captures, interruption behavior and real hardware measurements. Preserve playtest saves and the existing native candidate. Mark unavailable physical checks pending rather than substituting emulator results.

- [x] Link the same evaluator into `root/native/CMakeLists.txt` and the actual Android CMake build path. Trace Gradle to the active target before editing. Adapt `presentation/game_main.cpp` to pass the intact accepted batch with the prior roster and final view. Keep state_ and shown_ distinct. Preserve terminal events even after settlement. Never dispatch a command from a visual cue.
- [x] Add a packet consumer in `presentation/scene_renderer.cpp`. Reuse texture management, supply source/target rectangles directly and bypass per-actor clamps for migrated draws. Preload dependencies outside sampling. Test reset with a live packet. Match browser world space before composing for the real panel. Project selection markers and inverse pointer coordinates with the same transform.
- [ ] Follow `root/native/GAME.md` for Windows and Android builds, including staging and package verification. Run a real controller journey on Windows and a touch journey on physical Android. Use isolated test profiles. Preserve installed playtest saves and signing arrangements. Do not count emulator-only results as a device pass.
- [x] Verify skip, held input, overlapping pause reasons, resume, renderer loss and stale callbacks. Record the gameplay bridge call count during idle and playback, excluding explicit user commands and documented reconciliation reads. There must be zero per-frame VM calls.

**Pass** when all three actual adapters consume equivalent instructions, real outcomes agree and device captures show valid target alignment. Mark unavailable targets pending and finish remaining independent checks.

### P4 evidence

**Partial: physical controller and Android touch qualification remain pending.**
The Windows opt-in build and separate Android `.proof` package use the same C ABI
and bundle as the browser. The normal native build and installed playtest profiles
are unchanged. Windows SDL journeys completed the Surface with Branoc and Zhaivra;
8 batches each, 62/63 samples and 3/4 cues. Pause, overlapping suspension, renderer
reset, skip and no-resubmission checks passed. No per-frame gameplay requests were
observed. A user-operated controller journey has not been recorded.

The API 35 emulator displayed the corrected combat rail and target ring; a touch
swipe moved the offer range from 1-4 to 2-5. The 16 KB API 36 emulator reported
16,384-byte pages but its system UI became unresponsive during launch. Neither run
qualifies physical Android, touch latency or phone performance. The previous
right-panel obstruction is tracked in #59; the pre-existing legacy native terminal
event loss is tracked separately in #58.

At 1920x1080 and 1280x720, scene-only browser/SDL captures cover Branoc impact,
Zhaivra projectile and Woodland Rest. RGB mean absolute error ranges from 0.020 to
0.563 on the 0-255 scale; filtering and alpha differences are visible mainly at
sprite edges. No actor is masked. The test-only two-displayed-pixel SDL actor shift
increases the Branoc contact-region error from 2.164 to 6.841 without changing the
evaluator packet. Capture and amplified difference images are in ignored
`root/native/out/presentation-proof-p4-*` directories.

From the repository root, reproduce the visual comparison after capturing the
browser and SDL frames at the timestamps in the test vectors:

~~~powershell
node root/tests_graphics/presentation_visual_compare.mjs <browser-captures> <sdl-prefix> <new-diff-dir> <shifted-png>
~~~

The final Windows executable SHA-256 was
`44699193473636840a2f2b60f0b13365d1819381bad1e307b9465190224ada70`;
the Android APK was `a2cce737e6bf2dff82813be08ef83ba8d2a9742dd6553dffffce006022ed8745`.
The packaged bundle remains `079779fe6e3ae5aac18c0bac037dafa9ff0c0b45e0ea76301ef299dc61091da5`.
The APK contains arm64 and x86_64 native libraries and passes 16 KB zip alignment.

Five alternating 60-second pairs and five cold processes per mode ran on an
Intel HD Graphics 520 D3D11 adapter, identified by DXGI as non-software. These
were hidden windows with a 60 Hz software pacing target, not physical scanout.
The bounded Branoc first-beat workload was the same input for both paths; the
legacy renderer does less choreography. A separate ten-second cached replay
measured equal-packet drawing. Raw run summaries are in
[portable-presentation-p4-sdl.json](portable-presentation-p4-sdl.json).

| Median of run metrics | Legacy | Proof |
| --- | ---: | ---: |
| Cold first present, ms | 429.0 | 614.0 |
| Warm frame p50 / p95 / p99, ms | 16.675 / 16.693 / 16.890 | 16.675 / 16.693 / 16.763 |
| Sample and bridge p95, ms | n/a | 0.0052 |
| Sample and draw p95, ms | 0.0909 | 0.0506 |
| Present p95, ms | 8.675 | 4.127 |
| Synthetic SDL input to next present p95, ms | 16.798 | 16.813 |
| Total setup / begin-and-preload, ms | 1.60 / 0.0001 | 438.5 / 434.9 |
| Peak working set, bytes | 151,498,752 | 227,131,392 |
| Texture allocation estimate, bytes | 56,338,944 | 93,956,608 |

Cold first present regressed by 43.1%, above the 10% screen. The proof prepares
and uploads the beat's dependencies before playback; its setup includes this
work while the legacy path loads lazily. This also makes first-action latency a
concern, tracked in [#60](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/60).
Synthetic event-to-present does not measure physical input feedback.
The equal-packet replay draw p95 was 0.0487 ms. Scheduled intervals over 25 ms
were 2 legacy and 1 proof across the five runs; these are not measured vblanks.
No physical-phone performance result is available.

Reproduce from the repository root with a new output path:

~~~powershell
python root/native/tests_game/run_presentation_benchmark.py `
  --exe root/native/out/windows-proof/dd-native-presentation-benchmark.exe `
  --data root/native/out/game-data-presentation-proof `
  --fixture root/presentation/tests/fixtures/browser-reference.inputs.json `
  --output <new-json-path>
~~~

`--visible` additionally opens windows; use it for display-path measurements
when the desktop is available. Physical controller and phone checks remain
separate from either mode.

## Test vectors and acceptance

Use exact boundary samples at t−1, t, t+1 ms for every clip, marker, transition and cycle wrap. Include t=0, midpoints, sparse jumps across several cues and normal 30/60/120 Hz schedules. Compare at identical logical timestamps, independent of refresh rate.

| Fixture | Required observations |
| --- | --- |
| Branoc Crestgrave Reaping | Single Goblin geometry in assessment. Action starts at 1080, frame 3 at 1539, frame 4 and feedback at 1540, return starts at 1920 and home at 3000 ms. Check moving ground depth. Repeat with a blocked rear target and the existing dense and boss formations. |
| Zhaivra Mournpoint Verdict | Arrow absent at 559, released at 560, half distance at 730, final in-flight sample at 899, gone at 900 ms with one impact cue. The four 80 ms cells wrap at 880 before the 340 ms flight ends. Check misses and target absence. |
| Goblin Shaman Cinder Hex | Supplemental target-effect case. Flight from 780 to 1100 ms. Hit enables target layer at 1100, miss suppresses it. |
| Woodland Rest | Smoke, flame, embers in order after background and bounce. Flame starts at (1221,573), frame 0 at 79, frame 1 at 80, wraps at 1280 ms. Embers start at frame 3 from 480 ms offset. Verify a complete 5120 ms cycle and two wraps. |
| Terminal and recovery | Capture real lethal action followed by terminal event. Compare hit, winner/down, held last frame, living recovery and transition out. Preserve two events sharing actor/action with distinct targets. Reject wrong-battle, duplicate and gapped batches safely. |
| Interrupted presentation | Skip before, on and after impact. Abort while loading, remount, change focus twice, restore, then jump past end. No late effects, extra command, duplicate sound, stuck input or stale actor. Confirm reduced-motion behavior separately. |

**Required negative controls.** Mutate one candidate output at a time. Shift impact by 1 ms, substitute adjacent sheet cell, move the route through a blocker, swap draw order, expose a hidden target effect, duplicate a cue, perturb projectile progress and drop the terminal event. Each must fail the corresponding comparator. Shift an adapter's pivot by two displayed pixels while keeping packets correct. Only the visual/transform check should fail. Include a mismatched gameplay reward to demonstrate the state comparator detects it.

**Acceptance rules**

- Exact identity, count, ordering, visibility, frame, source cell, phase, marker time, cue multiplicity and final held poses. Equal route topology. Proposed tolerances for numerical output are 0.05 logical pixel per coordinate, 0.0001 normalized progress and 1/255 opacity. Report maxima and first divergence. Never round time or branch decisions into compliance.
- For the same command history compare authoritative before/after state, canonical save at a legal checkpoint, next eligibility, rewards, settlement count and subsequent controlled outcome across off, normal, skipped, interrupted and accelerated runs. Require zero unexplained differences. Verify no write or second submission from playback. Use immutable captured values for replay, then confirm through live runs.
- Compare matched 1920 × 1080 and 1280 × 720 scene-only captures and actual device layouts. Require projected landmarks within one displayed pixel after the declared transform, correct occlusion and zero unintended clipping. Inspect difference images at contact and effect edges. Document filtering and alpha differences separately. Never mask an entire actor or excuse packet differences with screenshot similarity.
- **Provisional performance screen**, subject to baseline review. Run five paired warm runs of at least 60 seconds on each target, plus five cold launches. Report median, p95, p99 frame time, missed refreshes, input-to-feedback, plan creation, sample plus bridge cost, draw/upload, peak memory, bundle size and startup. Target p95 sample plus bridge ≤1 ms on the test desktop and ≤2 ms on the test phone. Flag over 10% p95 frame or startup regression against matched workloads. Compare equal packets for draw cost since legacy SDL omits work. Investigate tails and repeat noisy trials. Do not call a software-renderer run a hardware pass.
- Loop 100 mount/play/cancel/dispose cycles. Require no retained scene handles, stale subscriptions or growth in live packet buffers after release. Attribute allocator and texture-cache plateaus separately. Fail on monotonic unexplained live-resource growth.

## P5 — Decision and rollback

**Dependency:** P0-P4 evidence or an explicit hold at the first failed gate. **File boundary:** qualification record and artifact references only; no production migration or default switch.

**Handoff:** a proceed, revise or hold recommendation with exact revisions, one-edit propagation evidence, unresolved differences, measured costs and rollback instructions. A pass permits a staged-adoption recommendation, not automatic rollout.

Return exact revisions, compiler and bundle identity, reproduction commands, a per-target matrix, traces, mutation failures, visual comparisons and measurements. Record the files changed for one authored adjustment and any duplicated runtime rules. A shared implementation with two hidden choreography fallbacks fails the reuse objective.

**Proceed** only with full correctness evidence and acceptable measured cost. **Revise** when numerical, deployment or performance deltas remain. **Hold** broader migration when physical evidence or parity is missing. Keep the legacy scene selectable at mount and restore it on the next generation if the proof is disabled. Never switch evaluators halfway through a beat. Preserve latest authoritative state across fallback. A passing proof authorizes a recommendation for staged adoption only.

### P5 decision and handoff

**REVISE the startup cost; HOLD broader adoption.** The bounded browser, Windows SDL
and Android emulator paths consume the shared evaluator and bundle. The legacy
production defaults remain unchanged. Physical Android touch and performance were
not qualified. A DualSense was detected, but the isolated Windows proof recorded
no controller input and closed with `INCOMPLETE`; scripted SDL journeys are not
physical-controller evidence. The API 36 emulator's unresponsive system UI is
also not a device pass.

| Package | Exact revision | Disposition |
| --- | --- | --- |
| P0 | `8170a687c5784e3216fc0f5ffcadf3cd9126494b` | Reference pinned; live Branoc/Zhaivra commands 7/5 |
| P1 | `c1800c0f5056e179cc4015b60460692053428f01` | Compiler and validation pass |
| P2 | `885b336b046eaad03368d34e35167d3f1e66ed23` | 68 samples, 3 cues and 18 route comparisons pass |
| P3 | `7efa31bf299b466fa2c2181a63c72ea52b9ecd74` | Browser/Wasm parity and fallback pass; cold startup flagged |
| P4 | `d37a4f8b4b1edf60ae09dcfb071b98dcf26f9f17` | SDL scripted journeys and visual comparison pass; physical checks pending |

The pinned Emscripten revision, Wasm SHA, bundle and binary hashes, commands,
mutation checks, screenshot comparisons and raw benchmark summaries are recorded
in P0-P4 above. The shared bundle is
`079779fe6e3ae5aac18c0bac037dafa9ff0c0b45e0ea76301ef299dc61091da5`.
The browser control/proof cold medians were 296.1/375.4 ms (+26.8%); hidden-window
SDL first-present medians were 429.0/614.0 ms (+43.1%). Both exceed the 10%
screen. The SDL proof's peak working set rose from 151,498,752 to 227,131,392
bytes; texture estimates rose from 56,338,944 to 93,956,608 bytes. Warm SDL
p95 was 16.693 ms for both; proof sample/bridge p95 was 0.0052 ms. These are
not physical display or input-latency measurements. Startup work and texture
preload, rather than per-frame evaluation, are the first areas to revisit in
[#60](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/60).

The one-edit control in `root/presentation/tests/test_compiler.py` changes a
private copy of the authored Branoc idle pivot or timings, recompiles the same
catalog and checks the changed bundle and unchanged target bindings. P3 also
checks edited output in native/Wasm, and P4 consumes the same evaluator through
SDL. `root/tools/build_presentation.py` owns compilation;
`root/presentation/src/evaluator.cpp` owns runtime choreography. The browser
Wasm adapter and SDL renderer consume its packets rather than implementing a
second choreography path. Legacy renderers remain intentionally available as
controls and fallback, not as a hidden proof-mode substitute.

For rollback, leave the default browser and native paths selected. Do not opt
into the browser proof or build/package with `--presentation-proof` or
`-PresentationProof`; the separate Android `.proof` application does not replace
the normal installation or its saves. If a proof generation fails, retain the
latest authoritative state and use the legacy scene on the next generation,
never switch mid-beat or resubmit gameplay. Keep
[#58](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/58) open for
the unchanged legacy native terminal-event path. The proof's corrected action
rail is recorded in [#59](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/59).
No campaign-wide migration or production default switch is authorized by this
decision. Reassess only after startup/memory work and physical input/device
qualification, using the same pinned controls and thresholds.
