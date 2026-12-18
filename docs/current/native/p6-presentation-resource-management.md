# P6 | Presentation resource management and startup qualification

**Owner** Luna · **State** P6.1 attribution recorded · **Baseline** [ade4033](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/commit/ade4033feae9d24afe7635ee5d7cbeffc1ae060b) · **Current decision** REVISE / HOLD

## Execution contract

Use the existing sibling `DD-Native` worktree on `native`. Run from its repository root unless specified. Preserve [P0–P5](portable-presentation-proof.md), [the architecture](portable-presentation-architecture.md), [P4 measurements](portable-presentation-p4-sdl.json) and [native platform scope](native-platform-plan.md). The inspected branch and remote matched the baseline. Treat this plan as an authorized input once execution begins. Include it in the first qualified checkpoint if still untracked.

Python resolves commands, progression, saves and settlement. Keep embedded MicroPython, browser Pyodide, the shared C++ evaluator, Wasm and SDL3. Hosts consume canonical plans and own resources. No choreography in loaders, gameplay from cues, default change, campaign migration, renderer rewrite, editor or 404 extraction. Keep proof switches and fallback usable. Future Hub, floor and region support means manifest-driven lifetimes tested with changing working sets, without shipping new content.

~~~powershell
git worktree list
git status --short --branch
git fetch origin native
$base = 'ade4033feae9d24afe7635ee5d7cbeffc1ae060b'
if ((git branch --show-current) -ne 'native' -or (Split-Path $PWD -Leaf) -ne 'DD-Native') { throw 'Wrong worktree' }
git merge-base --is-ancestor $base HEAD
if ($LASTEXITCODE -or (git rev-parse HEAD) -ne (git rev-parse origin/native)) { throw 'Reconcile branch first' }
git diff --stat "$base..HEAD"
Set-Location root
$o = Join-Path $PWD ('native/out/p6-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $o | Out-Null
$sdk = $env:EMSDK
~~~

Review newer commits before proceeding. Preserve all unrelated edits. Stop only affected work on conflicting changes, incompatible contracts, unsafe profiles, inaccessible hardware or unavailable toolchains. Record blocker, command, evidence and next action. Continue independent tracks including diagnostics on failed candidates. Never overwrite a baseline, reset a worktree, force push or change test expectations to get green.

For every package first reproduce its failure or inject the specified fault, save the failure, implement the smallest change, rerun positive and negative cases and review the diff. Check every external exit code immediately, including inside loops. On unexpected failure stop that sequence and retain logs. Use fresh output directories per run. Keep transient evidence in ignored build outputs or external scratch space. Commit portable summaries, tests and reproducible inputs only. No machine paths, profiles, secrets or assistant files. From the repository root stage only reviewed paths, run `git diff --cached --check`, `git diff --cached --stat`, inspect staged content, then `git commit -m "<checkpoint title>"` and `git push origin HEAD:native`. Verify remote SHA with `git ls-remote origin refs/heads/native`. Push each qualified checkpoint after authorization. A reproducible failing baseline qualifies instrumentation, never the optimized path. Revert faulty published changes with a focused follow-up commit. Keep the last passing implementation available by SHA.

## What the starting code measures

Paths below are relative to `root/`. P5 established parity inside a bounded sample, including 68 samples, three cues and 18 routes. It did not measure a complete user startup on either host.

| Endpoint | Legacy | Shared | Interpretation |
|---|---:|---:|---|
| Browser fresh-context median | 296.1 ms | 375.4 ms | +26.8%. Historical ceiling 325.71 ms |
| Windows hidden first present median | 429 ms | 614 ms | +43.1%. Historical ceiling 471.9 ms |
| Windows warm frame p95 | 16.693 ms | 16.693 ms | Shared sample plus bridge p95 0.0052 ms |
| Windows process peak | 144.5 MiB | 216.6 MiB | Process working set |
| Windows estimated textures | 53.7 MiB | 89.6 MiB | Logical allocation estimate, no direct GPU measurement |

Recompute gates against contemporaneous controls. Never subtract separate medians to infer a critical path.

**Browser.** `tests_graphics/presentation_wasm_smoke.mjs` starts the clock after harness navigation, before dynamic import, and stops after scene start before disposal. Five alternating fresh contexts share a browser process. Solo Branoc on Woodland Road is distinct from the SDL fixture. `presentation_benchmark.mjs` preloads runtime and warms playback. Its impact timing cannot establish first input latency.

Trace `web/play/woodland/presentation_wasm.mjs` from static legacy imports and early catalog decode through manifest fetch, glue import and verification, map and bundle verification, buffered Wasm hashing and overlapping compilation, instantiation, JS parsing, copy to linear memory and evaluator load. Separate module-ready from the join with early decode, scene preparation and painter readiness. Check whether imported and hashed glue actually transfer twice and whether execution can precede verification. Measure parsed JS and evaluator copies, pending promises, decoded images, cloned DOM nodes and release on disposal. The earlier diagnostic recorded seven decode calls for six expected early images. That run differs from the final benchmark. Correlate clip, resolved URL, hash, request, decoded object and clone before claiming duplication. The hand-maintained event list can gate a beat on unrelated images. Edge 160.0.4443.21 measured 16.9 ms warm p95 on both paths. Wasm linear heap was 16,908,288 bytes, only one memory component.

**SDL.** `native/tests_game/presentation_benchmark.cpp` reads its fixture before timing, then includes SDL initialization, hidden 1280×720 window, prepared battle plan, draw and first present return. No live VM startup. Quantized playback, pacing delay and synthetic event 404 to next present are separate from real action feedback. P4 used D3D11 on Intel HD 520. The shared 434.9 ms begin-and-preload median sits inside 438.5 ms setup. It includes synchronous work beyond evaluator CPU.

Trace `native/presentation/game_main.cpp` accepted batch and previous view → `portable_scene.cpp` load, wire serialization, prepare and dependency copies → `presentation/src/evaluator.cpp` plan and sorted conservative dependency union → `native/presentation/scene_renderer.cpp` preparation, draw and trim. Legacy catalog parsing (141 staged clips) coexists with the proof bundle (37 distinct clip hashes in the inspected build). Count actual shared bytes by lifetime. Texture misses can synchronously load PNGs during draw. Existing combined load/create timers obscure decode and driver cost. Failed entries can retain null, reset destroys textures and the 320 MiB soft trim protects the broad dependency set. The larger footprint warrants measurement even below that cap.

**Attribution rule.** Required work includes verified executable and content availability, valid plan creation, visible asset readiness and first submission. The amount serialized before each milestone is negotiable. Prove overlap, duplicate ownership, speculative work and driver waits independently. A slow present alone cannot identify GPU upload cost. Use GPU traces where available and mark unavailable counters unknown.

## Reproduction recipes

Use the pinned setup in [presentation README](../../../root/presentation/README.md), [native README](../../../root/native/README.md) and [game guide](../../../root/native/GAME.md). Configure Python, CMake, Windows compiler, SDL 3.4.22, embedded runtime prerequisites, JSON dependency, Node/Playwright and browser executable, Emscripten 7.0.5 via EMSDK, and Android tools for that track. Record exact versions. Run these PowerShell blocks from `root/` with the variables above. Recreate the output root for each build. Keep baseline binaries and site immutable, including a clean baseline build before modifying source. If HEAD advanced, use a disposable external source export of the pinned tree with matching dependencies for the historical build. Do not switch branches.

### A · Reference, core and regression

~~~powershell
python tools/build_browser_site.py --output "$o/site"
node tests_graphics/presentation_reference.mjs "$o/site" presentation/tests/fixtures/browser-reference.json c7ef4544ea2572bcc8744fe3cf93f34d277e2067 --verify
python tools/build_presentation.py --output "$o/bundle"
Get-FileHash "$o/bundle/bundle.json"
cmake -S presentation -B "$o/core" "-DDD_PROOF_BUNDLE=$o/bundle/bundle.json"
cmake --build "$o/core" --config Release
ctest --test-dir "$o/core" -C Release --no-tests=error --output-on-failure
python -m unittest discover -s presentation/tests -p 'test_*.py'
python -m unittest discover -s native/tests_game -p 'test_*.py'
python -m pytest tests/test_battle_operations.py
node --test tests_graphics/projection.test.mjs tests_graphics/movement.test.mjs
~~~

### B · Browser

~~~powershell
python tools/build_presentation_wasm.py --sdk $sdk --bundle "$o/bundle" --output "$o/wasm" --site "$o/site"
$smoke = 'tests_graphics/presentation_wasm_smoke.mjs'
node $smoke "$o/site" "$o/wasm" "$o/browser"
node $smoke "$o/site" "$o/wasm" "$o/packaged" --packaged
node $smoke "$o/site" "$o/wasm" "$o/detail" --cold-detail
node $smoke "$o/site" "$o/wasm" "$o/perf" --performance
python presentation/tests/make_mutations.py --wasm "$o/wasm" --output "$o/mut"
$check = (Get-ChildItem "$o/core" -Recurse -Filter dd-present-check.exe | Select-Object -First 1).FullName
node $smoke "$o/site" "$o/wasm" "$o/negative" --mutations "$o/mut" $check
~~~

### C · Native and cross-host visuals

~~~powershell
python native/tools/package_game.py --output "$o/data" --presentation-proof "$o/bundle"
& ./native/cmake/build-windows-game.ps1 -Build "$o/win" -PresentationProof
$game = "$o/win/dd-native-game-smoke.exe"
$bench = "$o/win/dd-native-presentation-benchmark.exe"
$fixture = 'presentation/tests/fixtures/browser-reference.inputs.json'
$old = $env:SDL_VIDEODRIVER,$env:SDL_AUDIODRIVER,$env:SDL_RENDER_DRIVER
try {
  $env:SDL_VIDEODRIVER='dummy'
  $env:SDL_AUDIODRIVER='dummy'
  $env:SDL_RENDER_DRIVER='software'
  foreach ($who in 'branoc','zhaivra') {
    & $game --data "$o/data" --profile-dir "$o/profile-$who" --journey $who
    if ($LASTEXITCODE) { throw "Journey failed $who" }
  }
} finally {
  $env:SDL_VIDEODRIVER,$env:SDL_AUDIODRIVER,$env:SDL_RENDER_DRIVER = $old
}
python native/tests_game/run_presentation_benchmark.py --exe $bench --data "$o/data" --fixture $fixture --output "$o/hidden.json"
python native/tests_game/run_presentation_benchmark.py --exe $bench --data "$o/data" --fixture $fixture --output "$o/visible.json" --visible
$times = @{'branoc'=1540; 'zhaivra'=730; 'woodland-rest'=0}
foreach ($case in $times.Keys) {
  foreach ($w in 1280,1920) {
    $h = [int]($w*9/16)
    & $bench --data "$o/data" --fixture $fixture --mode proof --seconds 0 --case $case --sample-ms $times[$case] --width $w --height $h --capture "$o/sdl-$case-${w}x$h.png"
    if ($LASTEXITCODE) { throw 'Capture failed' }
  }
}
& $bench --data "$o/data" --fixture $fixture --mode proof --seconds 0 --case branoc --sample-ms 1540 --width 1280 --height 720 --shift-actor-px 2 --capture "$o/shift.png"
node tests_graphics/presentation_visual_compare.mjs "$o/browser" "$o/sdl" "$o/diff" "$o/shift.png"
~~~

### D · Device build and controller

~~~powershell
& ./native/cmake/build-android-game.ps1 -Data "$o/data" -PresentationProof
$apk = 'native/out/android-presentation-proof/app/outputs/apk/debug/app-debug.apk'
python native/tools/verify_android_package.py $apk --manifest "$o/data/game-manifest.json"
Get-FileHash $apk
adb devices -l
~~~

Record and archive each build before reusing a fixed output path. Run the following only with the explicitly selected disposable device/profile. Confirm proof application ID from the built APK and stop installation if already occupied by a protected profile. Do not clear data, replace another installation or uninstall it.

~~~powershell
$serial = $env:DD_TEST_SERIAL
if (!$serial) { throw 'Select test device' }
$id = 'org.dungeondrifters.nativegame.proof'
adb -s $serial shell getprop ro.build.fingerprint
adb -s $serial shell pm path $id
# On a free test profile only
adb -s $serial install $apk
adb -s $serial shell monkey -p $id -c android.intent.category.LAUNCHER 1
adb -s $serial shell dumpsys meminfo $id
adb -s $serial logcat -d -s DD SDL
# Windows, real controller, fresh profile, hardware renderer
& $game --data "$o/data" --profile-dir "$o/controller" --controller-check
~~~

## Qualification protocol frozen before optimization

Keep the five-pair P5 suites intact. Add a test-only driver at `presentation/tests/p6.py` in P6.1. **All p6.py commands below specify new interfaces Luna must implement**, with later subcommands added in their owning packages. Do not report them as existing tests. Use standard-library orchestration around the existing Node and SDL harnesses. Accept `--run` as an absolute build/evidence root with A–C layout, `--baseline` as an immutable archived run, and unique result subdirectories. Identify artifacts by SHA, reject missing files or mismatched cases. Exit zero only on complete pass, 1 on failure, 2 on incomplete evidence. Assessment must still emit its verdict on nonzero exit. Set `$baseline = $o` after the initial build, retain that value across subsequent fresh builds.

1. **Controls.** Freeze baseline legacy and P5 proof binaries, fixture hashes, profiles, package and toolchain. Compare candidate to legacy for historical endpoints and to P5 proof for identical plan/packet work. Also run current legacy to detect drift. Use identical test-only probes in all measured variants, verify uninstrumented historical results independently. If legacy omits a visible event, require same-work P5 timing for that event, label legacy omission, preserve original legacy startup gate. Never count dropped work as faster.
2. **Conditions.** Record CPU/GPU, driver, renderer, refresh and sync, OS, browser build, ABI, memory, scale, network/cache policy, power and thermal state, asset hashes, order seed and background load. Match machine and session, 1280×720 primary, 1920×1080 confirmation and actual device layout separately. Separate fresh browser context, fresh browser process/profile with cold HTTP cache, fresh SDL process with OS cache disclosed, warm remount and visible full application launch. Use a controlled local server, record transfer sizes and cache hits. Do not call a fresh process a cold disk. No pooled host results.
3. **Sampling.** Per target and primary scenario run 20 balanced AB/BA cold pairs, five paired 60 s warm runs with at least 100 actions total per arm and three paired 30 min soaks. Replay identical inputs and seeds. Log every sample including misses. Report median, nearest-rank p95/p99, max, counts, missed refreshes and paired differences. For cold medians compute ratio of medians and 95% paired bootstrap interval (10,000 resamples, seed 604). If interval crosses 1.10, add 20 pairs once and evaluate pooled results. Unresolved uncertainty blocks qualification. Quarantine only documented external interruptions, retain originals and rerun both arms. Avoid p99 claims from a handful of cold observations.
4. **Clocks.** Track historical boundaries unchanged. Separately time process launch/navigation to first correct scene and to first meaningful interaction using a fixed isolated save with the same legal attack available. Require visible target, enabled controls and successful first dispatch at the earliest eligible frame, without waiting for prefetch. Trace input receipt → Python acceptance → first action-specific pose or effect → impact → return/final held frame → next eligible command. Include all waiting and queues. Capture real-time and accelerated modes separately. A button highlight alone fails. Report present return and browser animation callbacks as proxies. Correlate visible capture with frame IDs. For physical input use synchronized external high-speed video of actuation and display, calibrated frame rate and uncertainty. Without it report software timing separately and leave physical latency unverified.
5. **Proposed additional gates.** Freeze these before collecting candidate results. Each historical startup median and visible launch-to-scene and launch-to-interaction median must be ≤1.10× matched control, with upper cold interval ≤1.10. Require interaction p95, input-to-visible-response p95, input-to-impact and input-to-completion p95 and next-ready p95 ≤1.10× applicable control. Preserve exact authored times. Compare completion against identical choreography and require p95 excess beyond scheduled duration ≤ two refresh intervals after playback starts. Warm frame p95 and p99 ≤1.10× control, missed-refresh fraction ≤ control + 0.5 percentage points, zero load-induced gaps exceeding two refresh intervals. Sample plus bridge p95 ≤1 ms desktop and ≤2 ms phone. Record draw, bridge, upload and present separately. No averaging away a failed host.
6. **Memory.** Sample process working set/private bytes or Android PSS and equivalent browser process tree deltas using isolated sessions, consistent counters and sampling cadence (at least 1 Hz plus stage boundaries and OS peak where available). Track encoded buffers, decoded surfaces, queued bytes, live handles, DOM, linear heap, estimated texture bytes including format/mips and actual GPU counters separately. Instrument allocation high-water marks. Require peak process and logical textures ≤1.10× matched legacy on the original workload (historically about 159 and 59.1 MiB on Windows), retained process after 30 s idle ≤1.10× control. For expanded equal-work tests freeze per-device CPU and texture budgets from baseline measurements before optimization. Enforce those ceilings including in-flight work. Last ten cycles' median retained bytes ≤105% of cycles 11–20, no unexplained monotone growth, zero scene pins, pending jobs, subscriptions or live packets after release and zero owned textures after full purge. Report allocator plateaus. If a metric cannot be measured mark the gap. Never equate decoded estimates to driver residency.
7. **Correctness.** Apply every P0–P5 vector, mutation and acceptance rule in the linked proof, including authored boundary samples, exact event/target/order/visibility, route topology, cues, held poses, ≤0.05 logical pixel, ≤0.0001 progress, ≤1/255 opacity and ≤1 displayed pixel landmarks. Require the two-pixel shift caught only by visual checks. Compare off, normal, skip, interruption and accelerated state, rewards, settlement count, legal save and next outcome. Zero unexplained differences, stale effects, duplicate commands or hidden fallback. Reject deliberately changed rewards, missing terminal events and incorrect impact times. Preserve #59 bottom rail and touch/selection transforms.

## Execution sequence

### P6.1 · Attribute startup and residency

**Requires** preflight. **Checkpoint** `P6.1 Trace startup and freeze matched controls`.

- [x] Build A–C before edits and archive D if available. Implement driver, schema and test-only probes in the harnesses and load paths identified above. Record monotonic start/end, thread, parent/join, scene generation, request and resource IDs, bytes, cache outcome and errors. Include first correct pixel evidence, first interaction and command sequence. Separate file read from in-memory decode, texture creation from first use and synchronization. Record runtime initialization, each parse and copy, discovery, queue wait, upload, compose and present. Report critical path and overlap per trial.
- [x] Inject a 50 ms delay separately into fetch/read, decode, plan, upload and first action. Require the right span to grow by at least 45 ms and the delayed-action control to fail its gate. Suppress an end marker and require invalid evidence. Compare probes on/off, use uninstrumented runs for performance if median overhead exceeds 2%. Run isolated warm-module, warm-bundle, decoded-only and resident-texture variants. Keep correctness checks on and exclude these diagnostic variants from qualification.
- [x] Run A–C again and the following. Produce separate ranked browser and SDL costs with confidence, unresolved residuals, bytes and a falsifiable next change. Reconcile differences from P5 without forcing the original percentages. If reproduction fails, repair environment or instrumentation first. Preserve unaffected tracks.

~~~powershell
python presentation/tests/p6.py trace --run $o --baseline $baseline --host browser --faults
python presentation/tests/p6.py trace --run $o --baseline $baseline --host windows --faults
~~~

### Independent correctness track · [#58](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/58)

**Requires** frozen legacy artifacts. **Checkpoint** `Preserve ordered legacy terminal and target events (#58)`. Keep separate from [#60](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/60).

- [ ] In native queue tests reproduce lethal action followed by null-action victory and defeat, including `battle-1:result:8:2`, and consecutive same actor/action with different targets. Assert exact accepted IDs, sequence, targets, terminal pose and single settlement. Replay duplicate, gap, wrong battle and interruption. Fail old legacy before touching its queue.
- [ ] In the legacy branch of `game_main.cpp` preserve accepted event identity and order, handle terminal kind before move lookup and remove actor/action coalescing. Use existing batch validation and previous roster. Keep presentation read-only. Add legacy smoke assertions to a separate non-proof build and compare with proof journeys. Preserve the original frozen executable. On failure isolate this patch and keep the issue open. Never use a broken legacy terminal as an oracle.

~~~powershell
python native/tools/package_game.py --output "$o/legacy-data"
& ./native/cmake/build-windows-game.ps1 -Build "$o/legacy-win"
python presentation/tests/p6.py terminal --run $o --baseline $baseline
python -m unittest discover -s native/tests_game -p 'test_*.py'
~~~

### P6.2 · Establish the smallest sufficient dependency contract

**Requires** P6.1 trace for the affected host. **Checkpoint** `P6.2 Derive resource needs from shared plans`.

- [ ] Add C++ and Wasm tests for empty, first frame, delayed VFX, miss, absent target, held terminal, wrap, multi-beat, skip, truncated capacity and invalid handles. Intentionally remove a visible clip and demand failure. Compare against canonical packets at every boundary ±1 ms, dense fixture sweeps and deterministic varied rosters. Never consume a cue or advance a cursor during discovery.
- [ ] Inspect `dd_required_clips` capacity and lifetime rules. Expose the existing query through `tools/build_presentation_wasm.py` exports and the JS adapter with checked buffer ownership if using it. Start with visible dependencies from pure initial sample plus scene essentials and the existing conservative union as background work. Resolve conditional effects from accepted plans. Treat final/skip poses as deadlines. Keep the current scene until replacement is complete. Replace host guesses with evaluator output.
- [ ] Simulate recorded cold decode/upload costs against this simple policy. If overfetch, late deadlines or protected bytes break gates, compare shared precomputed first/last-use spans and a bounded look-ahead query. Prefer spans when cheaper. Specify half-open intervals, repeated use, loops, seek, speed changes, end holds, stable IDs, version/capacity and conservative fallback. Derive from the same planner, never a second timeline. Query on prepare, seek or scheduled horizon boundaries. No polling every frame. Keep a temporal ABI only with measured benefit and cross-host parity.
- [ ] Run A, B and the check below. Require zero missing dependencies, deterministic native/Wasm output, bounded metadata and unchanged samples/cues. Report false-positive bytes and deadline misses per strategy. On mismatch restore the conservative union and keep experiments opt-in.

~~~powershell
python presentation/tests/p6.py dependencies --run $o --baseline $baseline
~~~

### P6.3 · Stage resources and bound ownership

**Requires** P6.2 contract. **Checkpoints** separate `P6.3 Browser resource lifetimes` and `P6.3 SDL resource lifetimes`. Proceed independently.

- [ ] Test two consumers of one resource, overlapping scene changes, failed retry, reset and budget pressure first. Define host-owned states absent → queued → decoding → ready → resident → released, plus failed/cancelled. Key immutable content by verified digest and decode settings, texture by renderer generation and format too. Coalesce in-flight work, count leases, pin displayed/next-deadline resources, evict unpinned least-recently-used resources to a measured byte target and backpressure speculative jobs before reserving bytes. Account temporary copies. Reject impossible working sets explicitly. Cancel by generation and release late results exactly once.
- [ ] Browser: compare request and byte logs before consolidating early and verified caches. Share decoded sources, retain distinct display nodes when required, release references and listeners. Avoid duplicate parsing where proven safe. Compare parallel fetch/compile against streaming only if integrity and CSP remain intact. Never execute unverified replacement code. Preserve manifest/version mismatch rejection and packaged/offline behavior. Independently test glue integrity ordering.
- [ ] SDL: replace synchronous draw misses with ready-handle lookup. Read/decode immutable bytes on bounded workers where supported. Use [SDL PNG loading](https://wiki.libsdl.org/SDL3/SDL_LoadPNG) with isolated inputs. Keep [texture creation](https://wiki.libsdl.org/SDL3/SDL_CreateTextureFromSurface), destruction and [present](https://wiki.libsdl.org/SDL3/SDL_RenderPresent) on the main thread. Schedule uploads by earliest deadline within measured frame slack, limit bytes and time, release surfaces on success or error. On reset invalidate GPU handles, rehydrate visible pins first and resume from authoritative presentation state. No filesystem or network work from draw/sample.
- [ ] Predict only from the known plan. Cancel old horizons on skip/change. For unmet required assets retain a coherent prior frame, surface a bounded error or enter the existing safe fallback, never silently omit a layer or dispatch again. Test a five-second injected timeout. Log fallback and count any unexpected one as failure.
- [ ] If P6.1 shows parse/transfer dominates, compare a build-time indexed manifest plus common/scene packs against the single verified bundle. Keep canonical authoring, deterministic output, cross-pack references, package digests and version rejection. Benchmark one change at a time including total size, first scene and travel. Defer partitioning, binary compilation or alternate encodings without measured benefit. No character-specific shortcuts.
- [ ] Run A and B or C plus the corresponding command below. Require one ownership record per key, zero draw-time loads, no stale handle or double free and lower attributed cost with correct output. Disable only the failing optimization and rerun. If no safe gain survives, retain diagnostic evidence and recommend revision.

~~~powershell
python presentation/tests/p6.py resources --run $o --baseline $baseline --host browser
python presentation/tests/p6.py resources --run $o --baseline $baseline --host windows
~~~

### P6.4 · Detect deferred stalls and retained resources

**Requires** driver and each available P6.3 adapter. **Checkpoint** `P6.4 Guard first interaction, continuity and residency`.

- [ ] Build deterministic test packs from existing canonical inputs with disjoint and shared assets, total unique bytes at least three times cache budget, each required active set fitting independently. Traverse camp-like idle → combat → rest → changed region → original scene. Use real fixtures for player acceptance and label synthetic scale tests separately. Require eviction of cold resources, coalesced reuse of shared assets and correct reload after eviction. Run 100 mount/play/cancel/dispose cycles and the defined soaks. Sample retained memory after equivalent idle points.
- [ ] Inject slow, missing, corrupt and mismatched assets, upload failure, stale completion, reset, focus change twice, disposal during decode and remount. Skip before/on/after impact and while queued, seek beyond end, fast-forward 2× and 4× and test reduced motion. Require bounded recovery, no stale work, valid next input, exact cue policy and identical saves. Force a leaked pin, deferred 100 ms first input and a dropped effect independently. Each comparator must reject its own defect.
- [ ] Run both tracks below. Require protocol gates and correct failure classification. Trace failures back to P6.2 or P6.3 and rerun affected tests from fresh outputs. Never substitute a warm retry for the first action.

~~~powershell
python presentation/tests/p6.py stress --run $o --baseline $baseline --host browser --cycles 100 --soaks 3 --minutes 30
python presentation/tests/p6.py stress --run $o --baseline $baseline --host windows --cycles 100 --soaks 3 --minutes 30
~~~

### P6.5 · Browser and Windows qualification

**Requires** P6.4 per host. **Checkpoint** `P6.5 Record desktop qualification against frozen controls`.

- [ ] Rebuild A–C cleanly. Verify ordinary browser output before opt-in and a non-proof Windows build. Run the P5 journeys for both starters through terminal and Hub, verify eight accepted batches each against the recorded route, then check the #58 cases. Compare all six matched captures and shifted control. Confirm default builds still select legacy. Recheck [#59](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/59) at both resolutions with the action panel visible and inverse targeting near each rail edge.
- [ ] Run the frozen sampling protocol below on hardware. Include plain and packaged browser, hidden and visible Windows, equal-packet replay and live first attacks for both starters. Require all correctness, timing, memory and soak gates per target. Repeat one run with a known over-budget allocation and require rejection. Archive passing and failing evidence independently. If confidence remains inadequate mark HOLD on that dimension. For a measured regression return to attribution and preserve the failing run.

~~~powershell
python presentation/tests/p6.py qualify --run $o --baseline $baseline --host browser --pairs 20 --warm 5 --seconds 60
python presentation/tests/p6.py qualify --run $o --baseline $baseline --host windows --pairs 20 --warm 5 --seconds 60
~~~

### P6.6 · Physical Android and DualSense

**Requires** P6.1 for control packaging, SDL P6.3 for candidate, P6.4 for final pass. Start device discovery and build checks early. Browser completion is independent. **Checkpoint** `P6.6 Record device and controller evidence or blockers`.

- [ ] Run D. Use matching test-only legacy, frozen proof and candidate modes on isolated profiles with identical assets and signing/build settings. If needed add a test-only selector to smoke builds only. Validate mode in telemetry. Reject wrong APK manifest, emulator-as-physical and simulated controller inputs in the evidence checker. API 35 emulator touch/layout previously passed. Recheck API 36 16 KiB separately after the prior system UI ANR. Record system health and page size. An emulator failure or pass does not establish handset behavior.
- [ ] On physical Android record device model, ABI, OS, page size, display, temperature and power. Test real touches at center and edges with panel open, target confirmation, skip, pause/resume, lock/unlock, surface recreation, background during decode, terminal and return to Hub. Check #59 clipping against actual insets. Run matched cold/warm, eviction and soak protocols, capture PSS, traces and external timing. Require no stale textures, duplicate settlement, missed first touch or corrupt save.
- [ ] On Windows verify the actual DualSense identity and transport, disable synthetic input, run D controller check from entry through selection, targeting, attack, disconnect/reconnect, skip, terminal and Hub, then quit and require `SDL_CONTROLLER_JOURNEY|PASS`. Record manual button trace and physical latency using matched repeated input trials. Record USB and Bluetooth separately if tested. This does not qualify PS5.
- [ ] Implement device ingestion and validate recordings against run IDs. Collect at least 20 balanced paired physical trials per input method and starter, with matched controls. In each records directory require a CSV with pair, arm, run ID, starter, transport, video hash, frames per second, actuation frame, first action frame, impact frame and completion frame. Compute elapsed milliseconds from frame differences and report one-frame uncertainty at each endpoint. Reject unordered or missing markers. Apply the response and completion gates, marking borderline results unresolved if uncertainty can change the decision. Run below with fresh evidence. Report missing handset, controller, camera or permissions separately and proceed to P6.7. If interrupted preserve profiles, cool down and rerun matched pairs. No software or emulator substitutions.

~~~powershell
adb -s $serial shell getconf PAGE_SIZE
python presentation/tests/p6.py qualify --run $o --baseline $baseline --host android --serial $serial --pairs 20 --warm 5 --seconds 60
python presentation/tests/p6.py stress --run $o --baseline $baseline --host android --serial $serial --cycles 100 --soaks 3 --minutes 30
python presentation/tests/p6.py physical --run $o --baseline $baseline --host android --records "$o/touch"
python presentation/tests/p6.py physical --run $o --baseline $baseline --host windows --records "$o/dualsense"
~~~

### P6.7 · Decision and rollback

**Requires** results or explicit blockers from all tracks. **Checkpoint** `P6.7 Publish qualification matrix and adoption recommendation`.

- [ ] Produce `docs/current/native/p6-qualification.md` and a portable machine-readable summary beside it. Include baseline and candidate implementation SHAs, exact invocations, build/fixture hashes, conditions, metric definitions, raw paired values, percentiles, confidence intervals, traces or artifact hashes with retrieval notes, dependencies chosen/rejected, remaining risks and rollback SHA. Preserve the historical proof. Never publish local paths or private device identifiers.
- [ ] Add assessment tests removing a hardware record, injecting an 11% startup regression and swapping controls. Require HOLD, REVISE and invalid evidence respectively. Reject mixed candidate hashes, missing negative controls and unreported fallback. Regenerate twice from identical inputs and compare results. Review the default build diff and verify opt-in can be removed without save conversion. Rerun any invalidated downstream qualification after a fix.
- [ ] Keep #60 scoped to attributed startup and resource behavior. Link #58 independently and reopen #59 only for a reproduced layout regression. Current evidence alone does not justify a new issue. Isolate a confirmed integrity-ordering flaw, independent driver defect or reproducible emulator infrastructure failure with a minimal repro and impact. Record proposed issues separately and respect repository authorization for posting. No issue closure from a timing summary alone.

~~~powershell
python presentation/tests/p6.py assess --run $o --baseline $baseline --self-test
python presentation/tests/p6.py assess --run $o --baseline $baseline --output "$o/decision.json"
git diff --check
git status --short --branch
~~~

Report five independent conclusions.

| Dimension | Starting evidence | Required conclusion |
|---|---|---|
| Architectural viability | Shared evaluator viable within P5 scope | Can canonical plans drive bounded hosts under varying content loads? |
| Implementation correctness | Proof parity bounded, legacy #58 outstanding | All vectors, journeys, mutations, failure and lifecycle checks accounted for |
| Performance qualification | Failed cold startup on both desktops | Per-host cold, interaction, pacing and residency gates with no displaced cost |
| Physical qualification | Phone and DualSense unverified | Separate real-device results, input timing and explicit gaps |
| Production adoption readiness | Defaults unchanged, adoption held | Evidence-backed recommendation for the tested scope only |

**REVISE** for any confirmed unresolved mandatory failure, listing simultaneous holds. **HOLD** when there is no known remaining failure but required evidence is incomplete, invalid or inconclusive. **PROCEED** only when all gates pass on matching revisions. A proceed verdict authorizes a recommendation to the owner. It grants no permission to change defaults or migrate content. Until the new evidence exists, retain the P5 REVISE decision and adoption hold.
