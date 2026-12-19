# P6 Revision 2 | Runtime asset compilation and resource management

**State:** R2.1-R2.7 assessed. See the [R2 assessment](p6-r2-assessment.md) for measured results, stopped tracks and the REVISE disposition. Production defaults remain unchanged.

**Source baseline:** `0cd651cd2c568df17a08d93840d34ee231a77c4a` on `native`.

**Tracks:** [#60](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/60) (startup regression), [#62](https://github.com/MrCodeGameandAnime/Dungeon-Drifters/issues/62) (asset compilation).

**Inputs:** [Asset architecture](asset-compilation-architecture.md), [P6 execution and gates](p6-presentation-resource-management.md), [P6 evidence](p6-qualification.md), [P0-P5 proof](portable-presentation-proof.md).

## Scope and decision rule

Preserve canonical artwork, authored clips and scene geometry, the C++/Wasm evaluator, Python gameplay and persistence, Classic fallbacks, and production defaults. The evaluator owns time, pose, ordering and required clips. A build-time compiler may map those logical IDs to runtime pixel artifacts. Each existing browser/SDL host owns its resource handles and lifetime. No new gameplay rules, save schema, renderer rewrite, editor, 404 extraction or default rollout.

First measure asset cost and duplication. Only then choose the smallest demonstrably useful lossless representation; only then consider scheduling. Do not adopt a format or scheduler simply because it is more general. Test browser startup independently of SDL. A faster scene is not a win if first input, playback, memory or package cost regresses.

The P6.3 candidates were rejected, not accepted defaults: historical browser scene 291.5 to 376.8 ms; Windows hidden scene 453.9 to 422.1 ms but interaction 494.6 to 569.0 ms; logical textures 62,630,400 to 73,025,248 bytes. The sampled SDL attribution was about 384 ms PNG decode versus 40 ms upload and 13 ms reads. These are historical observations, not new measurements or universal budgets. Preserve the rejected patches and raw evidence. The P6.2 dependency contract and #61 verified-glue correction remain the starting point.

## Preflight and evidence protocol

Use the existing `DD-Native` worktree on `native`. At planning time `HEAD` and `origin/native` both pointed to the source baseline and the tree was clean. Before implementation, fetch and recheck; inspect any new commits and local changes. If clean and strictly behind, fast-forward only; otherwise stop for reconciliation. Never reset, force-push, switch branches, or overwrite another worktree.

```powershell
git worktree list
git status --short --branch
git fetch origin native
git rev-list --left-right --count HEAD...origin/native
git log -5 --oneline --decorate
# Only if clean, behind, and not ahead:
# git merge --ff-only origin/native
```

Run subsequent commands from `root/` in PowerShell. Check the exit code immediately after every external command; retain failed output. Use fresh output directories, never overwrite controls. Pin the compiler, SDL, Python, Node, browser, Emscripten and Android toolchains; record versions, OS/GPU/driver, refresh, viewport, power/thermal state, cache policy, ABI and exact source/fixture hashes. See the existing P6 recipes for tool installation and device safety. Use an isolated test profile, never clear or replace a player's installation.

```powershell
Set-Location root
$o = Join-Path $PWD ('native/out/r2-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $o | Out-Null
python -m venv "$o/asset-venv"
$py = "$o/asset-venv/Scripts/python.exe"
& $py -m pip install -r presentation/tests/requirements-r2.txt
npm ci --prefix tests_graphics
# Point to the installed Chromium-compatible browser used for the comparison.
$env:PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
$sdk = $env:EMSDK
$env:DD_KEEP_PREVIEWS = '1'
git rev-parse HEAD
python tools/build_browser_site.py --output "$o/.pytest-tmp-site"
python tools/build_presentation.py --output "$o/bundle"
python tools/build_presentation_wasm.py --sdk $sdk --bundle "$o/bundle" --output "$o/wasm" --site "$o/.pytest-tmp-site"
cmake -S presentation -B "$o/core" "-DDD_PROOF_BUNDLE=$o/bundle/bundle.json"
cmake --build "$o/core" --config Release
ctest --test-dir "$o/core" -C Release --no-tests=error --output-on-failure
python native/tools/package_game.py --output "$o/data" --presentation-proof "$o/bundle"
& ./native/cmake/build-windows-game.ps1 -Build "$o/win" -PresentationProof
python presentation/tests/p6.py freeze --run $o
python presentation/tests/p6.py freeze-assets --run $o
$baseline = $o
```

Build these controls from the pinned baseline **before** editing runtime code. The P6 freeze requires the proof binaries, site, bundle, Wasm and packaged data; keep them immutable. Build and record separate instrumented controls, with identical probes in both arms. If using an older baseline after development starts, export its committed tree to a disposable external directory and rebuild with the same toolchain; do not change branches. Validate the `p6-controls.json` and `p6-assets.json` hashes and record full source/toolchain identities. P6's strict workload check is retained; R2 compares derived artifacts separately to the same canonical inputs, not by weakening P6 validation.

For each candidate, repeat the build block above in a **new** `$o`, omitting the two `freeze` commands and `$baseline = $o`. Keep `$baseline` pointing to the original frozen controls. Build the candidate from its own source revision, record its SHA and hashes, and verify that both arms use identical canonical fixtures. Rebuild when source changes; do not compare the control build to itself. Pin Emscripten 7.0.5 / `8a4769663e53a3b44b1da03809cb079b45e032a4` and the JSON header SHA-256 `aaf127c04cb31c406e5b04a63f1ae89369fccde6d8fa7cdda1ed4f32dfc5de63` as checked by the existing Wasm build. The standard native build script uses the installed Windows/NDK toolchain; record its exact versions and configuration.

The R2 tools use the existing P6 controls without relaxing their validation. Use absolute paths and new output directories. A successful asset comparison is not a host qualification. Host collectors return 0 for pass, 1 for measured failure and 2 for incomplete or invalid evidence. Do not silently skip a host or use sampled telemetry as a hardware result. See the assessment for the commands actually executed and the stopped tracks.

## R2.1 | Per-asset inventory

**Depends on:** preflight. **Boundary:** diagnostics and reports only.

1. Inventory canonical source paths, byte hashes, logical clip/frame IDs, dimensions, alpha bounds, frame grids, pivots, usage and first/last use from existing evaluator plans. Distinguish sampled visible use from conservative dependency unions; keep scenario, time and sample count. Include unused assets and non-proof assets separately.
2. Instrument reads, decode, upload, first use and release per resource using P6's trace/probe path. Measure encoded bytes, decoded dimensions/pitch/bytes, temporary copies, peak live bytes, logical texture allocation and actual GPU metrics if available. Capture browser fetch/verify/compile/decode/paint independently; record overlapping spans rather than summing them.
3. Repeat at least three isolated probes per asset and report median/range, cold versus warm and measurement overhead. Attribute critical-path time separately from total work. Rank by measured cost and residency, not file size alone.
4. Add `presentation/tests/r2.py inventory` and deterministic fixtures; reject missing IDs, invalid bounds, untraceable samples and duplicate records. Re-run twice for stable identity fields (timings may vary).

```powershell
python presentation/tests/p6.py trace --run $o --baseline $baseline --host windows
python presentation/tests/p6.py trace --run $o --baseline $baseline --host browser
& $py presentation/tests/r2.py inventory --run $o --baseline $baseline --out "$o/r2-inventory" --browser
& $py presentation/tests/r2.py audit --inventory "$o/r2-inventory" --run $o --baseline $baseline --out "$o/r2-owners.json"
& $py -m unittest discover -s presentation/tests -p 'test_r2*.py'
```

**Pass:** every scoped resource has source identity, use coverage and cost or an explicit unavailable counter; reconcile aggregate bytes to trace totals and disclose unmeasured assets. **Commit boundary:** diagnostic driver, fixtures and inventory summary; no runtime change. Stop optimization selection if attribution is incomplete.

## R2.2 | Ownership and duplication

**Depends on:** R2.1. **Boundary:** audit actual allocation ownership before changing caches.

1. Trace legacy and proof requests through `native/presentation/scene_renderer.cpp` (texture creation, cache and trim), `portable_scene.cpp` (evaluator dependencies), and `web/play/woodland/presentation_wasm.mjs` (image decode, preloads, painter and disposal). Match logical IDs, source bytes, decoded pixels, decoded objects and renderer handles. Separate necessary DOM display nodes from duplicate image decodes or GPU handles.
2. Measure lifetimes and peaks for repeated entry, overlapping scenes and disposal. Distinguish encoded buffers, decoded surfaces, pending work, shared handles and renderer-generation allocations. Identical source bytes alone do not prove compatible textures: include pixel format, alpha/color treatment, sampling, mip settings and renderer generation in the proposed key.
3. Map each owner and lease; prove which objects can be shared without lifetime or visual changes. Add double-release, different-settings, reset and shared-consumer tests.

```powershell
python presentation/tests/r2.py audit --inventory "$o/r2-inventory" --run $o --baseline $baseline --out "$o/r2-owners.json"
python -m unittest discover -s presentation/tests -p 'test_r2*.py'
```

**Pass:** every observed allocation is classified as required, duplicate, unused or unknown; reconcile peak and release totals without counting a shared allocation twice. Treat unknown driver residency as unknown. **Commit boundary:** ownership evidence and tests only. If no material duplication exists, do not build a dedup layer.

## R2.3 | Build-time experiments and manifest

**Depends on:** R2.1-2. **Boundary:** opt-in generated artifacts only; never rewrite canonical artwork.

1. Implement a deterministic, versioned asset compiler beside `tools/build_presentation.py`, not inside the evaluator. Run one-variable experiments: (a) lossless transparent trim with sampling-safe padding; (b) split/repack sheets or layers with deterministic ordering and padding/extrusion; (c) raw/predecoded or a supported faster representation; (d) target formats only where the actual host supports them, with a lossless compatible fallback. Measure build time, artifact/transfer size, decode/copy/upload, peak bytes and visual quality for each. Do not add a codec dependency without measured benefit and portability review.
2. Start with a minimal manifest: schema version, source catalog/hash, compiler/options identity, target profile, artifact digest/size, logical clip/frame ID to artifact/subrect, original frame bounds, trim offset, pivot/registration, alpha/sampling, dependencies and estimated bytes. Cache by all output-affecting inputs. Stable sort, relative paths only, no machine-specific metadata. Validate bounds, unique IDs, references, versions and hashes before use. Shared pixel storage must not collapse distinct logical timing or pivots.
3. Generate twice from identical inputs; compare all bytes. Reconstruct frames and compare composited output at authored samples, including edges and filtering, layered effects, anchors and movement. Preserve P0-P5 tolerances and visual negative controls. Reject lossy results or unsupported formats unless separately approved. Test corrupt manifests, bad rectangles, missing artifacts and mismatched digests.
4. Keep baseline PNG and each candidate isolated. Select only an encoding/layout that improves attributed cost without violating size, correctness or runtime budgets; otherwise record REVISE and keep the control.

```powershell
foreach ($profile in 'reencode', 'trim', 'atlas', 'raw') {
    & $py presentation/tests/r2.py compile --run $o --baseline $baseline --keys "$o/r2-inventory/keys.json" --profile $profile --out "$o/r2-$profile"
    if ($LASTEXITCODE -ne 0) { throw "Compile failed: $profile" }
}
& $py presentation/tests/r2.py compare-assets --run $o --baseline $baseline --candidate "$o/r2-reencode" --candidate "$o/r2-trim" --candidate "$o/r2-atlas" --candidate "$o/r2-raw" --browser --out "$o/r2-assets"
& $py -m unittest discover -s presentation/tests -p 'test_r2*.py'
```

`compile` writes a manifest and artifacts to a fresh directory; `compare-assets` rejects mixed source identities. The canonical PNGs are the control. The atlas was selected for an isolated host experiment, not production adoption. See the assessment for the measured decision and the archived host patch.

Keep generated output out of Git. **Commit boundary:** compiler, manifest validation, fixtures and measured decision; no production enablement. Stop candidates with unexplained visual or identity differences.

## R2.4 | Independent browser startup

**Depends on:** R2.1 and a justified R2.3 candidate if assets are involved. **Boundary:** browser host only; may proceed independently of SDL work.

1. Trace navigation/import, verified glue, Wasm fetch/hash/compile/instantiate, plan parse, image fetch/decode, first paint and first meaningful input. Separate fresh context from fresh browser process and cold HTTP cache; do not call either cold disk. Preserve #61 verification before execution and packaged/offline fallback.
2. Test only evidenced changes: coalesce identical in-flight requests/decoded sources, avoid duplicate parsing or copies, and overlap independent work without executing unverified code. Preserve separate display nodes where needed. Dispose stale work and references on cancellation. Do not preload work outside the measured interval.
3. Compare legacy historical endpoints and same-work P5 playback separately, including fresh processes, first interaction, visible action, memory, and disposal. Verify bad glue/manifest rejection and no hidden fallback. Test both starters and bounded scene transitions.

```powershell
node tests_graphics/presentation_wasm_smoke.mjs "$o/.pytest-tmp-site" "$o/wasm" "$o/browser" --require-built-module
# Run the next steps only in a disposable baseline export with the archived host patch applied.
# Build a fresh site and native data from that patched source before packaging.
$candidate = "$o/r2-atlas"
$testSite = "$o/.pytest-tmp-r2-site"
& $py tools/package_presentation_assets.py --compiled $candidate --bundle "$o/bundle" --site $testSite
& $py presentation/tests/r2_browser.py --run $o --baseline $baseline --site $testSite --proof "$testSite/presentation-proof" --out "$o/r2-browser"
```

**Pass:** browser-specific historical and equal-work cold/interaction gates, integrity, fallback and lifetime tests pass. No SDL result substitutes for browser evidence. **Commit boundary:** opt-in browser changes plus tests and evidence, or a documented rejected experiment with no runtime change.

## R2.5 | Native scheduling and residency

**Depends on:** R2.2 and the selected R2.3 output; R2.4 is not a prerequisite. **Boundary:** SDL host only, opt-in proof.

1. Reuse evaluator dependency/first-use information; do not duplicate choreography. Start with visible and known upcoming resources, not the entire conservative union. Add a bounded host queue only if measurement justifies it. Key immutable work by content and decode settings; key textures by renderer generation and format. Reserve encoded, decoded, in-flight and resident bytes before scheduling.
2. Use worker reads/decodes only after verifying thread safety for the actual SDL path. Keep texture creation/destruction and rendering on the renderer thread. Bound upload work by measured frame slack, bytes and deadlines. Coalesce requests, pin visible resources, evict only unpinned entries, and release each lease once. Backpressure speculative work before exceeding budget.
3. Cancel stale generations on skip, scene change and disposal; discard late results safely. On device reset, invalidate handles and rebuild visible resources first. On missing/corrupt assets or deadline failure, hold a coherent frame or use the established safe fallback; never resend gameplay or silently drop layers. Reject impossible working sets explicitly.
4. Exercise read/decode/upload failure, stale completion, reset, eviction, remount, overlapping consumers and shutdown. Assert zero draw-time I/O, stale handles, double frees and leaked pins. Measure first input and each action, not only first present.

```powershell
$testData = "$o/r2-host/data"
& $py tools/package_presentation_assets.py --compiled $candidate --bundle "$o/bundle" --data $testData
& $py presentation/tests/r2_host.py --run "$o/r2-host" --baseline $baseline --data $testData --out "$o/r2-native"
& $py -m unittest discover -s presentation/tests -p 'test_r2*.py'
```

**Pass:** no deferred stall or memory regression, all ownership and fault tests pass, original production path unchanged. **Commit boundary:** smallest opt-in host adapter and tests, with rollback to the P6 control. If scheduling cannot meet the existing budget, retain the evidence and REVISE; do not raise the cap.

## R2.6 | Integrated qualification

**Depends on:** selected host candidates. Run each host independently and record missing hardware as HOLD. Rebuild clean controls and candidates with matched inputs, toolchains and instrumentation; verify both uninstrumented behavior and probe identities. Use the full P6 protocol, not just the diagnostic inventory.

```powershell
ctest --test-dir "$o/core" -C Release --no-tests=error --output-on-failure
python -m unittest discover -s presentation/tests -p 'test_*.py'
python -m unittest discover -s native/tests_game -p 'test_*.py'
python -m pytest tests/test_battle_operations.py
node --test tests_graphics/projection.test.mjs tests_graphics/movement.test.mjs
node tests_graphics/presentation_wasm_smoke.mjs "$o/.pytest-tmp-site" "$o/wasm" "$o/smoke" --require-built-module
python presentation/tests/make_mutations.py --wasm "$o/wasm" --output "$o/mut"
$check = (Get-ChildItem "$o/core" -Recurse -Filter dd-present-check.exe | Select-Object -First 1).FullName
node tests_graphics/presentation_wasm_smoke.mjs "$o/.pytest-tmp-site" "$o/wasm" "$o/negative" --mutations "$o/mut" $check
# Run the R2 host collectors first. Continue to the full P6 stress and physical
# protocol only for a candidate that passes the mandatory startup gates.
& $py presentation/tests/r2_browser.py --run $o --baseline $baseline --site $testSite --proof "$testSite/presentation-proof" --fresh-process --out "$o/r2-q-browser"
& $py presentation/tests/r2_host.py --run "$o/r2-host" --baseline $baseline --data $testData --visible --out "$o/r2-q-windows"
```

Use 20 balanced AB/BA cold pairs per scenario, five paired 60-second warm runs with at least 100 actions per arm, and three paired 30-minute soaks. Report all raw observations, medians, nearest-rank p95/p99, maxima and missed refreshes. Use the P6 paired bootstrap (10,000 resamples, seed 604); if the cold ratio interval crosses 1.10, add 20 pairs once and evaluate pooled results. Unresolved uncertainty is not a pass. Retain interrupted pairs and document external causes; rerun both arms. Include hidden/visible Windows and browser fresh context/fresh process, 1280x720 and 1920x1080 visual checks, actual device layout separately.

- Historical startup and visible launch-to-scene/interaction medians and upper cold intervals must meet the P6 1.10x control ceiling. Time first valid dispatch, first action-specific pose, impact, completion and next-ready; p95 values must meet P6 limits. Completion excess after playback starts is at most two refresh intervals. Keep authored timings. Report software proxies separately from physical input latency.
- Warm p95/p99 at most 1.10x control, missed-refresh fraction at most control +0.5 percentage points, no load-induced gap over two refresh intervals. Sample plus bridge p95 at most 1 ms desktop and 2 ms phone. Track draw/upload/present separately.
- Peak process and logical texture bytes and 30-second idle retained process at most 1.10x matched control. Freeze expanded-workload budgets before candidate collection. Track actual GPU counters separately where available. Last ten cycles' retained median at most 105% of cycles 11-20; no unexplained growth. Require zero pins, jobs, subscriptions or packets after release and zero owned textures after purge.
- Run P0-P5 vectors, mutation and #58/#59/#61 checks, including exact ordering, held poses, pivots, cues and visual tolerances. Test skip around impact, 2x/4x, reduced motion, failure and reset. Compare gameplay, settlement, rewards, save and next action. Synthetic packs must exceed 3x cache budget in unique bytes while each active set fits. Run 100 mount/play/cancel/dispose cycles; label synthetic scale separately from real content.
- Preserve bounded-proof scope: an accepted fallback journey is not a fully shared-evaluator campaign. Verify ordinary browser and non-proof native defaults separately. Do not claim entire-campaign or console qualification.

Physical qualification uses the P6 device recipe, a real Android handset and real Windows DualSense. Capture device/OS/ABI/page size, thermal/power, real touch edge/center and background/surface recreation, controller connection and transport, and at least 20 balanced physical pairs per input method and starter with calibrated external video. Validate physical evidence with P6 ingestion; emulators and scripted input do not count. Stop unsafe installations and report missing device/camera access.

```powershell
& ./native/cmake/build-android-game.ps1 -Data "$o/data" -PresentationProof
$apk = 'native/out/android-presentation-proof/app/outputs/apk/debug/app-debug.apk'
python native/tools/verify_android_package.py $apk --manifest "$o/data/game-manifest.json"
Get-FileHash $apk
adb devices -l
# Set DD_TEST_SERIAL to an explicitly selected disposable physical device.
$serial = $env:DD_TEST_SERIAL
if (!$serial) { throw 'Select test device' }
adb -s $serial shell getconf PAGE_SIZE
# Android qualification requires a passing native candidate and physical evidence.
python presentation/tests/p6.py physical --run $o --baseline $baseline --host android --records "$o/touch"
python presentation/tests/p6.py physical --run $o --baseline $baseline --host windows --records "$o/dualsense"
```

The P6 `qualify`/`stress` adapters require staged host implementations; retained controls alone cannot pass them. The R2 adapter must preserve P6 checks and compare the selected derived artifacts without changing the canonical workload. **Commit boundary:** qualification tools, tests and portable evidence summaries; preserve failed runs and exact hashes. Missing hardware, GPU counters or inconclusive metrics remain explicit limitations, not fabricated passes.

## R2.7 | Adoption assessment

**Depends on:** results or explicit blockers for every track. Produce a matrix for architecture, correctness, performance, physical qualification and adoption readiness. Include source and artifact SHAs, exact commands, raw-evidence digests/retrieval instructions, host conditions, package/build costs, confidence intervals, failures, limitations and rollback SHA. Compare all candidates against the same frozen controls, not only the best run.

```powershell
python presentation/tests/r2_stats.py --run $o --out "$o/r2-statistics.json"
python presentation/tests/r2_evidence.py --run $o --out "$o/r2-evidence.json.gz"
git diff --check
git status --short --branch
```

Require a negative self-test that rejects a changed artifact, an 11% regression, a leaked pin and missing hardware evidence. **REVISE** for a confirmed mandatory failure; **HOLD** for incomplete or inconclusive evidence with no known failure; **PROCEED** only when all required gates pass on the same candidate. PROCEED is a recommendation for owner adoption, not authorization to change defaults or close #60/#62. Record reusable compiler/manifest boundaries for a future second consumer without extracting a 404 Engine.

**Commit boundary:** evidence and recommendation with the final candidate SHA; record unresolved issues separately. Do not commit generated packs, raw private device IDs, local paths or binaries. Preserve historical P6 results. Stage only reviewed paths and push to `native`; no branch, PR, merge, force push or production-default change is authorized.

## Stop conditions

Stop the affected track on visual/identity mismatch, unsafe device access, incompatible toolchain, unverified executable code, changed gameplay/save behavior, unexplained memory growth or a mandatory regression. Preserve the raw failure and return to its owning package. Continue independent work where safe. Do not change thresholds, replace physical evidence with emulation, hide failed samples, widen the project into a renderer rewrite, or start unrelated refactoring. If no representation or scheduler passes, retain the baseline and report REVISE; if hardware is unavailable, report HOLD with the exact missing evidence.
