# P6 Revision 3 | Resource delivery implementation plan

**Goal** — Deliver the first correct scene and action on time with bounded memory. Isolate the cost of scheduling from asset representation and evaluator work.

**Architecture** — Compile static information once. Keep the shared evaluator authoritative for dynamic presentation. Browser and SDL hosts own asynchronous preparation and lifetime. Renderers consume ready handles. All changes stay opt-in.

**Stack** — Python tooling and gameplay, embedded MicroPython, C++17, SDL3, WebAssembly, browser JavaScript and Playwright. Execute sequentially in the existing native worktree. Use the executing-plans workflow where available. Each checked item requires recorded evidence.

## Scope and starting evidence

Read [R2 assessment](p6-r2-assessment.md), [asset architecture](asset-compilation-architecture.md), [R2 recipes](p6-r2-implementation-plan.md), [P6 protocol and recipes A–D](p6-presentation-resource-management.md), [P6 findings](p6-qualification.md) and [P0–P5 vectors](portable-presentation-proof.md). Carry forward all correctness, latency, memory and hardware gates. This plan supersedes earlier execution order. R3 is an investigation with a possible adoption recommendation. Defaults stay unchanged even on PROCEED.

Verified start on `native` is `a8a93efd4bd54e35ab0d27f4299dbeec50e63891`. R2 preserved a compiler and measurements. Its [rejected host patch](p6-r2-rejected-host.patch) targets `0cd651cd2c568df17a08d93840d34ee231a77c4a`. It is not the current host. The older P6 two-worker experiment and R2 synchronous integration are distinct controls. Preserve both.

R2 measured native Branoc historical scene 463.65 → 465.40 ms and interaction 509.44 → 665.04 ms. Browser historical scene 320.25 → 425.40 ms and interaction 576.90 → 675.45 ms. Native equal-work interaction was inconclusive after 40 pairs. Atlas inventory fell from 1773.4 to 666.1 MiB logical RGBA. Inventory sums cannot establish critical path, actual GPU usage or latency. R2 found no sampled duplicate upload. Require evidence before adding a global deduplication layer.

Keep Python, battle settlement, saves, current scene contracts, canonical artwork, #58 terminal ordering, #59 rail targeting and #61 verify-before-execution intact. Preserve #60 and #62 for owner review. No platform choreography, Redis service, campaign migration, new renderer, evaluator replacement, engine extraction, new branches or worktrees. Record any opportunity to remove runtime evaluation separately with its measured cost.

## Preflight and checkpoint discipline

- [ ] From the existing `DD-Native` root run the following in PowerShell. Review instructions, pending changes, tool versions and recent commits. An untracked copy of this approved plan is expected. Coordinate any overlapping work before editing. If clean and strictly behind, fast-forward only after review. If HEAD advanced, keep the pinned reference via a disposable source export and record the new starting SHA.

~~~powershell
git worktree list
git status --short --branch
git fetch origin native
if ($LASTEXITCODE) { throw 'Fetch failed' }
$start = 'a8a93efd4bd54e35ab0d27f4299dbeec50e63891'
if ((Split-Path $PWD -Leaf) -ne 'DD-Native' -or (git branch --show-current) -ne 'native') { throw 'Wrong checkout' }
git merge-base --is-ancestor $start HEAD
if ($LASTEXITCODE -or (git rev-parse HEAD) -ne (git rev-parse origin/native)) { throw 'Reconcile checkout' }
git diff --stat "$start..HEAD"
$docs = 'docs/current/native'
if ((Get-FileHash "$docs/p6-r2-evidence.json.gz").Hash -ne 'a152e673cf20a7c560f0cae4e4319834a38a8634fa4388f8ea89bda8c1eba103') { throw 'Evidence mismatch' }
if ((Get-FileHash "$docs/p6-r2-rejected-host.patch").Hash -ne '0eb173978c11667eab579d37fcb2a9acc72e3a8fb75511e2c5f7e3d9ad147094') { throw 'Patch mismatch' }
Set-Location root
~~~

- [ ] Check every external exit code immediately, including loops. Capture command, exit, timestamps and output. Stop the failing sequence on unexpected status. No green result from an empty test selection. Preserve raw artifacts in ignored build output and scratch exports outside the repository. Keep support files, local paths, credentials, device identifiers and generated packs out of commits.
- [ ] At every checkpoint run focused red/green tests, negative controls and affected regression suites. Record changed files, exercised modes, observed benefits, costs, omissions, rollback SHA and next gate in `docs/current/native/p6-r3-results.md`. From repo root use the following sequence with explicit reviewed file paths in `$files` and the package title in `$title`. Include this plan at the first checkpoint. Commit and push each qualified checkpoint immediately. Recheck remote before continuing. Never force-push, reset or overwrite other work.

~~~powershell
git add -- $files
if ($LASTEXITCODE) { throw 'Staging failed' }
git diff --cached --check
if ($LASTEXITCODE) { throw 'Staged checks failed' }
git diff --cached --stat
git diff --cached
# Review the staged diff and confirm that only intended paths are present.
git commit -m $title
if ($LASTEXITCODE) { throw 'Commit failed' }
git push origin HEAD:native
if ($LASTEXITCODE) { throw 'Reconcile remote before retrying' }
$remote = git ls-remote origin refs/heads/native
if ($LASTEXITCODE -or ($remote -split '\s+')[0] -ne (git rev-parse HEAD)) { throw 'Remote mismatch' }
git status --short --branch
~~~

A qualified experiment can establish a negative finding. In that case commit the reproducer, tests, evidence and a portable inert patch or variant recipe. Withdraw only the failed runtime delta. A passing diagnostic is never an adoption pass. Fix published regressions through focused follow-up commits. Keep an opt-in candidate only if it passes its local checks and improves its targeted cost without a demonstrated new regression. Retest dependent packages after any change.

## Build and measurement contract

Run from `root/`. Use R2 pinned prerequisites, configured Playwright browser, EMSDK 7.0.5, SDL 3.4.22 and existing native build prerequisites. Record actual versions. Use a fresh `$o` for every artifact build. Initialize the Python environment once outside the frozen controls. Retain `$baseline` unchanged.

~~~powershell
$work = Join-Path $PWD ('native/out/r3-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $work | Out-Null
python -m venv "$work/env"
$py = "$work/env/Scripts/python.exe"
& $py -m pip install -r presentation/tests/requirements-r2.txt
$sdk = $env:EMSDK
$env:DD_KEEP_PREVIEWS = '1'
~~~

**Build block** — Repeat for control and every candidate. Preserve R2's site directory name. Run the reference verification before opt-in packaging. Reuse P6 recipe C for separate dummy journeys and hardware capture comparisons. Substitute the site variable below for the site in older recipes.

~~~powershell
$o = Join-Path $work ([guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $o | Out-Null
$site = "$o/.pytest-tmp-site"
python tools/build_browser_site.py --output $site
node tests_graphics/presentation_reference.mjs $site presentation/tests/fixtures/browser-reference.json c7ef4544ea2572bcc8744fe3cf93f34d277e2067 --verify
python tools/build_presentation.py --output "$o/bundle"
cmake -S presentation -B "$o/core" "-DDD_PROOF_BUNDLE=$o/bundle/bundle.json"
cmake --build "$o/core" --config Release
ctest --test-dir "$o/core" -C Release --no-tests=error --output-on-failure
python tools/build_presentation_wasm.py --sdk $sdk --bundle "$o/bundle" --output "$o/wasm" --site $site
python native/tools/package_game.py --output "$o/data" --presentation-proof "$o/bundle"
& ./native/cmake/build-windows-game.ps1 -Build "$o/win" -PresentationProof
~~~

**Control only** — Before runtime edits freeze the original build. Inventory and compile with the documented R2 workflow. Preserve hashes of source inputs, packages, tools, site, binary and fixtures before and after measurement. If the existing harness expects a different site path, supply an identical verified copy at the expected path.

~~~powershell
python presentation/tests/p6.py freeze --run $o
python presentation/tests/p6.py freeze-assets --run $o
$baseline = $o
python presentation/tests/p6.py trace --run $o --baseline $baseline --host windows
python presentation/tests/p6.py trace --run $o --baseline $baseline --host browser
& $py presentation/tests/r2.py inventory --run $o --baseline $baseline --out "$o/r2-inventory" --browser
& $py presentation/tests/r2.py compile --run $o --baseline $baseline --keys "$o/r2-inventory/keys.json" --profile atlas --out "$o/r2-atlas"
~~~

**Candidate only** — Repeat build block first. Package into fresh copies, keep canonical and atlas modes independently selectable. Require matching bundle/manifest identities. Recompile derived packs when their inputs change.

~~~powershell
$testSite = "$o/.pytest-tmp-r3-site"
$testData = "$o/r3-data"
Copy-Item -LiteralPath $site -Destination $testSite -Recurse
Copy-Item -LiteralPath "$o/data" -Destination $testData -Recurse
& $py tools/package_presentation_assets.py --compiled "$baseline/r2-atlas" --bundle "$o/bundle" --site $testSite
& $py tools/package_presentation_assets.py --compiled "$baseline/r2-atlas" --bundle "$o/bundle" --data $testData
~~~

**Regression block** — Run on each affected build and both final modes. Check candidate telemetry proves the intended adapter and representation were exercised. If current smoke cannot select them, extend the test harness before counting coverage.

~~~powershell
& $py -m unittest discover -s presentation/tests -p 'test_*.py'
python -m unittest discover -s native/tests_game -p 'test_*.py'
python -m pytest tests/test_battle_operations.py
node --test tests_graphics/projection.test.mjs tests_graphics/movement.test.mjs
node tests_graphics/presentation_wasm_smoke.mjs $site "$o/wasm" "$o/smoke" --require-built-module
node tests_graphics/presentation_wasm_smoke.mjs $site "$o/wasm" "$o/packaged" --packaged
python presentation/tests/make_mutations.py --wasm "$o/wasm" --output "$o/mut"
$check = (Get-ChildItem "$o/core" -Recurse -Filter dd-present-check.exe | Select-Object -First 1).FullName
node tests_graphics/presentation_wasm_smoke.mjs $site "$o/wasm" "$o/negative" --mutations "$o/mut" $check
~~~

## R3 driver and comparison rules

All `r3.py` commands below are **new deliverables**. Implement one subcommand per package in `presentation/tests/r3.py`, with focused `test_r3_*.py` tests. Reuse P6 and R2 collectors and comparators. Keep older contracts intact. Resolve paths from the run layout above and write immutable per-trial records under `results/r3/<package>/<run-id>`. Use a separate experiment index under `$work` linking predecessor runs by digest. Exit 0 for passed requested checks, 1 for measured failure, 2 for incomplete evidence. Emit assessment even on failure. Reject invalid provenance before statistical analysis.

- Compare frozen legacy, frozen equal-work proof, R2 synchronous atlas reference and R3 variants. First measure canonical vs atlas with identical scheduling, then serial vs concurrent with identical assets. Change one variable per trial, then test interactions. Include control/control drift. Match authored work and fixtures. Compare historical and equal-work independently.
- Record revision, dirty delta hash for uncommitted experiments, flags, asset identity, mode, fallback count, hardware, versions, cache, display, power, thermal state, order and seed. Requalify the exact committed finalist before publishing a decision. Never mix runs across candidate identities.
- Require both starters, Woodland Rest, zero think time and a separate realistic dwell scenario. Include a wrong prediction. Preserve cold clocks from launch and historical harness boundaries separately. Include all prework. Measure first valid dispatch, first actual pose, impact, completion and next eligibility, with physical latency separately. Include queue wait, verification, decoded and uploaded bytes and deadline misses. Trace on/off overhead. Use uninstrumented measurements for gates.
- Screen each isolated variant with five alternating diagnostic pairs. Record median, range, stalls and bytes. Advance only repeatable gains on the target span beyond control drift with intact correctness. Repeat noisy screens once. Screen results cannot qualify production. Run full cold gates for finalists before expensive soaks. Do not stop independent work if one host fails.

## Implementation checkpoints

### R3.1 | Attribute the first action

**Requires** frozen controls. **Commit** `P6 R3.1 Attribute delivery cost and bind benchmark identities`.

- [ ] Extend `native/tests_game/presentation_benchmark.cpp`, `presentation/tests/r2_host.py`, `r2_browser.py` and their browser harnesses through test-only hooks. Reproduce the R2 patch solely in a disposable export following the R2 assessment. Check its hash and use `git apply --check` there first. Keep R2 tools separate from production files. Bind the resulting artifacts via the driver option below.
- [ ] Write failing tests for missing span, swapped executable, hidden fallback, altered input and a deliberately delayed first action. Inject 50 ms individually at read/fetch, hash, decode, upload/paint and first dispatch. Require ≥45 ms growth in the injected span. Check overlap using request, resource, generation and dependency IDs. Account for shared jobs once. Record the critical path to each endpoint and identify unexplained waits. Include Wasm compile, manifest validation and plan creation independently.
- [ ] Verify the original control still passes its correctness suite. Publish separate browser and native cost rankings. If R2 no longer reproduces, document environmental differences and use a named synchronous diagnostic arm. Leave historical equivalence unverified. Never alter an archived control to fit.

~~~powershell
& $py -m unittest discover -s presentation/tests -p 'test_r3_trace*.py'
& $py presentation/tests/r3.py trace --baseline $baseline --run $o --r2 $r2ExportRun --faults
~~~

Set `$r2ExportRun` to the absolute run root from the disposable reconstruction. Allow `--host browser` and `--host windows` separately for every dual-host check.

### R3.2 | Restore verified browser overlap

**Requires** browser trace. **Commit** `P6 R3.2 Overlap verified browser scene preparation`.

- [ ] In `web/play/woodland/presentation_wasm.mjs` and the browser smoke harness, reproduce serialized first-scene work. Test corrupt glue, image, stale manifest, mismatched catalog, failed retry and disposal during fetch before changing scheduling.
- [ ] Start independent runtime, manifest and eligible first-scene requests together. Use trusted build metadata to locate assets. Fetch early where safe, validate the exact bytes against the verified manifest before decode/use. Reuse one in-flight promise per verified content key, preserve #61 and existing CSP fallback. Release URLs, images, listeners and abandoned results. Preserve cancellation between consumers.
- [ ] Compare serialized atlas, overlapped atlas and early canonical controls. Verify no duplicate transfer introduced, no unverified execution or display, correct packaged reload and no first-action displacement. If CPU contention dominates, cap concurrent decodes and rerun. Roll back only the overlap policy on failure.

~~~powershell
& $py presentation/tests/r3.py browser --baseline $baseline --run $o --pairs 5 --faults
node tests_graphics/r2_browser_visual.mjs $testSite "$testSite/presentation-proof" "$o/r3-browser-visual.json"
~~~

### R3.3 | Bounded native read, verify and decode

**Requires** Windows trace. Independent of R3.2. **Commit** `P6 R3.3 Bound native asset preparation jobs`.

- [ ] Add host-local job ownership beside `native/presentation/scene_renderer.cpp`. Wire proof-only targets in `native/CMakeLists.txt` and the active Android build. Test cancellation, shared lease release, corrupt input, queue saturation, late completion after reset and shutdown with jobs in flight. Verify thread identity for every renderer operation.
- [ ] Use immutable jobs with content key, generation, priority, deadline, reservation and cancellation token. Each worker reads, hashes and decodes the same bytes using isolated CPU resources. Reject incorrect sizes, overflow and invalid dimensions before allocation. No interpreter, SDL renderer or texture access from workers. Reserve encoded, scratch and decoded bytes before admission. Keep completion and work queues bounded by count and bytes. Make cancellation wake blocked producers and consumers.
- [ ] Compare synchronous, one-worker and two-worker paths with the same full-set readiness barrier and upload policy. Time cold worker startup. Verify deterministic packets, bounded queues, no stale publication, no draw-time I/O and clean shutdown. If contention erases gains retain the smallest effective configuration or reject it. Run actual Android build early.

~~~powershell
& $py presentation/tests/r3.py workers --baseline $baseline --run $o --counts 0 1 2 --pairs 5 --faults
& ./native/cmake/build-android-game.ps1 -Data $testData -PresentationProof
python native/tools/verify_android_package.py 'native/out/android-presentation-proof/app/outputs/apk/debug/app-debug.apk' --manifest "$testData/game-manifest.json"
~~~

### R3.4 | Separate upload pacing from readiness

**Requires** R3.3 queue or deterministic decoded-buffer replay. **Commit** `P6 R3.4 Budget main-thread uploads against frame slack`.

- [ ] In the native renderer and benchmark add a failing sequence of eight small ready textures and one oversized upload. Compare immediate drain, one per frame and adaptive scheduling with identical completion times. Include a frame with no available slack. Keep readiness policy fixed.
- [ ] Create, use and destroy textures on the main thread. Budget both predicted milliseconds and bytes using measured frame slack and conservative recent upload cost by size. Allow multiple small jobs. Track actual overruns, driver stalls, queue age and starvation. Use a separate startup budget before first present. A single indivisible upload that cannot fit needs earlier admission, a smaller compiled unit or explicit rejection. Never defer it forever.
- [ ] Verify deterministic order on ties, no unbounded drain, missed deadline, hidden blocking or starvation. Replay winners with real cold decode. If replay wins disappear in live runs record the interaction and retain the simpler working path.

~~~powershell
& $py presentation/tests/r3.py uploads --baseline $baseline --run $o --policies drain one adaptive --replay --live --faults
~~~

### R3.5 | Compile static demand metadata

**Requires** R3.1 inventory. Independent of worker results. **Commit** `P6 R3.5 Compile verified resource-use metadata`.

- [ ] Add an optional versioned sidecar to the R2 compiler and `tools/package_presentation_assets.py`. Test missing dependencies, bad bounds, stale source hashes, incorrect hit-only effects, repeated windows and unknown versions. Preserve canonical manifests and existing consumers.
- [ ] Emit deterministic content ID, pack/page ID, digest, format, dimensions, encoded and decoded bytes, frame rectangles, original pivot, shared references and conditional use windows in authored time where statically known. Derive timing from canonical definitions or evaluator output. Include revision and units. Keep dynamic participants, miss/hit, route, seek, speed and branch resolution with the evaluator. Avoid duplicating event rules. No hardware timing constants in content.
- [ ] Compare two clean compilations byte-for-byte. Reconstruct every frame and registration. Validate coverage against pure sample packets at all boundaries ±1 ms, loops, terminal holds, misses and skip destinations. Check native/Wasm agreement. Start with initial sample and existing required-clip union. Add a versioned shared span query only if measured deadline or overfetch failures require it. On uncertain metadata retain conservative coverage and report its cost. Fail closed on corrupt packages.

~~~powershell
& $py presentation/tests/r3.py manifest --baseline $baseline --run $o --repeat 2 --all-frames --mutations
& $py -m unittest discover -s presentation/tests -p 'test_r2*.py'
~~~

### R3.6 | Eliminate unnecessary waits without moving stalls

**Requires** R3.5 and an available delivery path per host. **Commit separately** `P6 R3.6 Schedule browser deadlines` and `P6 R3.6 Schedule SDL deadlines`.

- [ ] Test with a fake clock first. Delay a late-only impact texture, delay a required first pose, cancel one of two leases, change target during prediction, seek to a terminal pose and force immediate input. The late-only delay must not block first pose when there is sufficient slack. A missing first pose must never be counted as ready.
- [ ] In `portable_scene.cpp`, `game_main.cpp`, renderer and browser adapter implement equivalent host scheduling from shared needs. Rank immediate visible assets, guaranteed future uses and revocable speculative choices. Compute slack from wall-clock first use minus current time, queue delay, conservative read/verify/decode/upload estimate and safety margin. Seed cold estimates from separate profiling. Recalculate after speed, focus, plan or scene changes. Schedule on demand changes and timers. Never scan files or poll a planner every frame.
- [ ] Reserve the visible set and near-term deadlines before speculative work. Preempt queued speculation. Cap in-flight speculative bytes and prevent nonpreemptible work from monopolizing workers. Pin active handles through render completion. Release expired leases, evict unpinned entries under pressure, distinguish CPU content from device-generation texture handles. Retain party assets across scenes only within budget. Cancel old generations and invalidate GPU handles on reset.
- [ ] Compare full barrier, visible-first conservative background, deadline-only and deadline-plus-prediction on identical decoded inputs. Cross the winning readiness policy with one-per-frame and adaptive upload to isolate interaction. Include no idle time, wrong prediction, simultaneous effects, combat return and a 4× jump. Preserve Branoc impact at 1540 ms and return at 3000 ms. Require correct first use and zero silent drops. Hold the last coherent frame on a fault, report misses, recover via bounded explicit fallback within five seconds and never resubmit gameplay. Any unexpected fallback fails timing.
- [ ] If deadlines cannot be met without exceeding memory, record the smallest failing active set and route to R3.7. If optional prediction hurts cold input, remove prediction independently. Roll back to the safe barrier on correctness failure.

~~~powershell
& $py presentation/tests/r3.py schedule --baseline $baseline --run $o --host browser --zero-dwell --wrong-prediction --faults
& $py presentation/tests/r3.py schedule --baseline $baseline --run $o --host windows --zero-dwell --wrong-prediction --faults
~~~

### R3.7 | Measure decode amplification before repacking

**Requires** R3.1 and R3.5. Use R3.6 traces where available. **Commit** `P6 R3.7 Measure atlas demand and test bounded grouping`.

- [ ] Determine actual atlas granularity first. Per startup, action and scene report unique decoded page bytes divided by unique needed trimmed pixel bytes, padding, unused cells, transfer count, time to first needed frame and eviction/reload churn. Count each rectangle once per window. Report zero-demand work separately. Inject a deliberately sparse page to validate detection.
- [ ] If the critical path shows material waste, compare original R2 atlas with one deterministic alternative partitioned by co-use and first-use window. Hold scheduler fixed. Include the cost of extra requests, draws and metadata. Repeat the reconstruction, hash and registration checks from R3.5 plus both visual comparators. If unnecessary, publish the evidence and skip the alternate pack. Reject any gain purchased with new stalls or registration errors.

~~~powershell
& $py presentation/tests/r3.py amplification --baseline $baseline --run $o --sparse-control --compare-if-warranted
~~~

### R3.8 | Integrated qualification and decision

**Requires** recorded outcomes from all tracks. **Commit** `P6 R3.8 Qualify integrated resource delivery`, followed by `P6 R3.8 Publish adoption assessment`. Split host checkpoints when independently ready.

- [ ] Freeze one configuration per host before final collection. Record selectors, exact committed source, digests and prior independent results. Repeat clean builds, regression block, P6 A–D, R2 visual comparisons and unmodified default journeys. Keep historical P6 site and fixture layout through a verified adapter. Confirm both default and candidate paths explicitly. Correct any collector that silently measures legacy or lacks candidate lifecycle coverage. Never relax identity checks to accommodate compiled assets.
- [ ] Extend the driver to run actual collectors and produce records accepted by the P6 assessor. Preserve raw individual timings, summaries, frame captures, memory timelines and failures. Test a swapped artifact, missing hardware, leaked pin, dropped effect, 11% startup regression, delayed first action, changed reward and two-pixel shift. Reject each for its intended reason.
- [ ] Run cold gates first. Stop expensive soaks for a rejected variant. Continue inexpensive correctness, independent hosts, packaging and assessment. Return to the owning package on an actionable failure and repeat invalidated checks. When no viable candidate remains, retain controls and publish REVISE with outstanding gates marked unrun.

~~~powershell
& $py presentation/tests/r3.py qualify --baseline $baseline --run $o --host browser --cold --pairs 20 --extend-once
& $py presentation/tests/r3.py qualify --baseline $baseline --run $o --host windows --cold --pairs 20 --extend-once
& $py presentation/tests/r3.py qualify --baseline $baseline --run $o --host browser --warm 5 --seconds 60 --cycles 100 --soaks 3 --minutes 30
& $py presentation/tests/r3.py qualify --baseline $baseline --run $o --host windows --warm 5 --seconds 60 --cycles 100 --soaks 3 --minutes 30
~~~

**Decision gates** — Evaluate every host, starter, workload and control separately. Keep the full P6 rules where more specific.

| Dimension | Pass condition |
|---|---|
| Cold | 20 balanced AB/BA pairs per scenario, median ratio and 95% upper bound ≤1.10 for scene and interaction. Bootstrap paired rows 10,000 times with seed 604. Extend crossing intervals once to 40 pooled pairs. Unresolved crossings remain inconclusive. Report fresh browser contexts and processes, hidden and visible SDL separately. |
| Action | Launch to meaningful interaction and input to pose, impact, completion and next-ready p95 ≤1.10× matched control. Exact authored timeline. Completion excess ≤2 refresh intervals. Preserve user-facing and equal-work comparisons. |
| Warm | Five paired 60 s runs, ≥100 actions per arm. Frame p95/p99 ≤1.10× control, missed-refresh increase ≤0.5 percentage points, no load-induced gap over two refreshes. Sample plus bridge p95 ≤1 ms desktop and ≤2 ms phone. |
| Memory | Peak process, peak logical textures and 30 s idle retained process ≤1.10× matched control. Track reservations, decoded buffers and GPU counters separately. Never claim logical bytes as measured GPU residency. Freeze expanded budgets before trials. |
| Lifecycle | 100 mount/play/cancel/dispose cycles, three paired 30 min soaks, synthetic unique bytes >3× cache with each active set fitting. Last ten retained median ≤105% of cycles 11–20. No unexplained growth, outstanding jobs, pins, subscriptions or packets after disposal. Zero owned textures after purge. Prove eviction and reuse. |
| Correctness | All P0–P5 vectors and mutations, real journeys through Hub, exact settlement, rewards, canonical save and next outcome across off, normal, interrupted, reduced motion, skip before/on/after impact, 2× and 4×. ≤0.05 logical pixel, ≤0.0001 progress, ≤1/255 opacity, ≤1 displayed pixel landmarks at 1280×720 and 1920×1080. No clipping or masked actors. |

**Hardware** — Check availability early. Follow P6 D using the verified candidate data. Preserve installed apps and profiles. Use an authorized disposable device/profile and physical Windows DualSense. Confirm actual candidate mode and signed package identity. Exercise touch edges, #59 rail, panel open, focus loss, background decode, lock, surface reset, controller reconnect, attack, skip, terminal and Hub. Record build, ABI, page size, thermal state, display and transport. Use ≥20 balanced physical pairs per input method and starter with calibrated external video and P6 record format. Run matching phone cold, warm and stress protocols. Validate the following only when records exist. Keep unavailable hardware or camera as explicit gaps. Emulators and synthetic events cannot satisfy physical gates.

~~~powershell
adb devices -l
$serial = $env:DD_TEST_SERIAL
if (!$serial) { throw 'Physical Android pending' }
& $py presentation/tests/r3.py qualify --baseline $baseline --run $o --host android --serial $serial --cold --pairs 20 --extend-once
& $py presentation/tests/r3.py qualify --baseline $baseline --run $o --host android --serial $serial --warm 5 --seconds 60 --cycles 100 --soaks 3 --minutes 30
python presentation/tests/p6.py physical --run $o --baseline $baseline --host android --records "$o/touch"
~~~

~~~powershell
& "$o/win/dd-native-game-smoke.exe" --data $testData --profile-dir "$o/controller" --controller-check
python presentation/tests/p6.py physical --run $o --baseline $baseline --host windows --records "$o/dualsense"
~~~

**Always assess**, including incomplete tracks. Bind all results to the experiment index, accept blocked stages as explicit missing evidence and reject inconsistent identities. Rebuild the summary twice from the same immutable inputs with stable ordering and no embedded wall-clock or local paths.

~~~powershell
python presentation/tests/p6.py assess --run $o --baseline $baseline --self-test
& $py presentation/tests/r3.py assess --baseline $baseline --run $o --self-test
& $py presentation/tests/r3.py assess --baseline $baseline --run $o --out "$o/decision-a.json"
& $py presentation/tests/r3.py assess --baseline $baseline --run $o --out "$o/decision-b.json"
if ((Get-FileHash "$o/decision-a.json").Hash -ne (Get-FileHash "$o/decision-b.json").Hash) { throw 'Unstable assessment' }
~~~

Capture expected nonzero verdicts from each assessment separately. A missing file, crash or failed self-test is never an expected verdict.

- [ ] Publish `p6-r3-assessment.md` and a sanitized portable evidence summary beside this plan. Include artifact hashes, reproducible commands, paired values, intervals, rejected variants, remaining uncertainty, rollback instructions and issue recommendations. Confirm ordinary builds keep prior defaults. Avoid issue changes or external messages beyond authorized branch pushes.
- [ ] Report architectural viability, implementation correctness, performance, physical qualification and adoption readiness separately. **REVISE** for a confirmed outstanding failure or exhausted rejected candidates. **HOLD** for missing or inconclusive required evidence with no known failure. **PROCEED** only for a matching finalist passing every gate. Owner approval is still required for production adoption. Never infer campaign or console readiness.
- [ ] Finish with checkpoint SHAs, local/remote verification, retained runtime, quantitative findings, blockers and the smallest next action. No speculative new work after the assessment.
