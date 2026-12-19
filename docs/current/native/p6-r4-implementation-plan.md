# P6 Revision 4 | Integrate resource delivery into live clients

**Goal** — Turn the useful R3 mechanisms into a single reproducible opt-in configuration for real Dungeon Drifters sessions. Prove that earlier poses survive through impact, completion, settlement and the next interaction without stalls or excess residency.

**Architecture** — Keep authoritative Python gameplay, embedded MicroPython, Pyodide, shared C++ presentation evaluation, Wasm and SDL3. Build-time metadata supplies static facts. The evaluator resolves dynamic presentation. Host resource managers own readiness and physical pages. Renderers draw ready resources. Keep the ordinary game and existing proof as selectable controls.

**Execution** — Luna works directly in the existing `DD-Native` worktree on `native`. Follow the executing-plans workflow where available. Use the checkpoints below. No new worktree, branch, engine extraction, campaign conversion, renderer replacement, source artwork edits, production switch, issue changes or release. Authorization to implement and publish checkpoints begins with the owner's handoff.

## Evidence and hypotheses

Read [R3 assessment](p6-r3-assessment.md), [results and exact harness commands](p6-r3-results.md), [experiment index](p6-r3-evidence-index.json), [R3 build recipes](p6-r3-implementation-plan.md), [P6 protocol](p6-presentation-resource-management.md), [P0–P5 correctness vectors](portable-presentation-proof.md) and [asset compilation architecture](asset-compilation-architecture.md). Preserve original archives. R4 inherits their gates and supersedes experimental ordering.

The reviewed local and remote tip was `58aab418b54740f3c02490b255e6f9e91fc6b85d`. R3 froze `a8a93efd4bd54e35ab0d27f4299dbeec50e63891`. Preserve that historical anchor and build fresh matched controls at the reviewed R4 start. Resolve any drift explicitly.

- `root/presentation/src/evaluator.cpp` returns a conservative plan-wide union from `dd_required_clips()`. Keep its semantics. `prepare_proof_textures()` in the native scene renderer currently gates playback on the entire set. Browser action preparation awaits `plan.requiredClips()`. The R3 SDL benchmark bypasses normal readiness through `benchmark_external(true)`. Its queue already allowed two concurrent jobs. Do not add worker and scheduling percentages together.
- Three zero-dwell, normal-speed pairs per policy yielded native adaptive Branoc first-pose medians 206.0 / 69.7 / 89.5 ms for full / visible / deadline. Zhaivra was 71.2 / 91.3 / 74.2 ms. Browser Branoc was 274.0 / 125.9 / 163.6 ms, but medians of within-run maximum frame gaps were 33.5 / 104.9 / 108.3 ms. Zero explicit resource holds cannot establish smooth playback. These are diagnostic software clocks, without causal attribution.
- R3 grouped native texture estimates rose 1.359×, 1.543× and 1.922× under per-clip uploads. Sharing a page should remove redundant allocations. Whether it improves cold latency remains an experiment. Do not make grouping a prerequisite for the canonical candidate.

## Start, build and checkpoint rules

- [ ] From the worktree root run preflight. Review all local changes, including this untracked plan. Respect simultaneous edits. For a clean branch strictly behind, review then fast-forward only. On divergence or overlapping work isolate the blocked scope. Never reset, switch, force-push or overwrite anyone's changes.

~~~powershell
git worktree list
git status --short --branch
git fetch origin native
if ($LASTEXITCODE) { throw 'Fetch failed' }
$start = '58aab418b54740f3c02490b255e6f9e91fc6b85d'
if ((Split-Path $PWD -Leaf) -ne 'DD-Native' -or (git branch --show-current) -ne 'native') { throw 'Wrong checkout' }
git merge-base --is-ancestor $start HEAD
if ($LASTEXITCODE -or (git rev-parse HEAD) -ne (git rev-parse origin/native)) { throw 'Reconcile checkout' }
git diff --stat "$start..HEAD"
Set-Location root
~~~

- [ ] Use the R3 plan's **Build and measurement contract** initialization, Build block and Control only block from `root/` before runtime edits. Set `$baseline` once. Keep frozen executables, ordinary and proof sites, manifests, art, bundle, Wasm and fixtures immutable. Record hashes before and after. Recover older builds from disposable source exports outside the worktree if required. Validate R3 archives against the index. Retain toolchain versions, machine and graphics settings, refresh rate, network, power, cache and thermal conditions.
- [ ] For each change repeat R3 Build block with a new `$o` and its `$site`. Never freeze the candidate into the control. Build both normal and proof-enabled executables. Use R3 Regression block, P6 recipe C journeys and visual checks, and the focused commands below. Keep separate fresh output names per invocation. Use the installed Playwright browser, pinned Emscripten and native dependencies. Keep generated output under ignored `root/native/out/`, private notes and exports outside the repo. No local paths or device identifiers in published evidence.
- [ ] First write a failing test or intentionally failing fixture. Record failure, implement, rerun positive and negative cases, review diff and document the result in `docs/current/native/p6-r4-results.md`. Check external exit codes immediately, including loops. Treat unexpected nonzero results, missing selectors and empty test sets as failures. A measured rejection qualifies a diagnostic checkpoint only. Withdraw the unsuccessful runtime delta and preserve its reproducer and evidence. Use a focused revert commit for published changes.
- [ ] **Commit and push immediately at each qualified checkpoint.** Include this plan at the first. Run the following from repo root after setting `$files` to explicit reviewed repository-relative paths and `$title` to the checkpoint title. Verify no unrelated staged changes. Resume from `root/`. On push mismatch reconcile before publishing more. Repeat dependent checks whenever a candidate changes.

~~~powershell
git add -- $files
if ($LASTEXITCODE) { throw 'Staging failed' }
git diff --cached --check
if ($LASTEXITCODE) { throw 'Staged checks failed' }
git diff --cached --stat
git diff --cached
# Inspect the complete diff before continuing.
git commit -m $title
if ($LASTEXITCODE) { throw 'Commit failed' }
git push origin HEAD:native
if ($LASTEXITCODE) { throw 'Push failed' }
$remote = git ls-remote origin refs/heads/native
if ($LASTEXITCODE -or ($remote -split '\s+')[0] -ne (git rev-parse HEAD)) { throw 'Remote mismatch' }
git status --short --branch
~~~

## Integration contract

Paths below are under `root/`. Add a thin `presentation/tests/r4.py` driver and focused `test_r4_*.py` tests as each package lands. **Every r4.py invocation describes new tooling Luna must implement.** Reuse existing collectors, fixtures and comparators. Leave historical modes runnable. Record immutable outputs under `$o/results/r4/<stage>/<trial-id>`. Return 0 for a passed requested check, 1 for measured failure, 2 for incomplete evidence and 3 for invalid inputs. Only assessment may treat a recorded nonzero verdict as a completed decision.

Use explicit proof-only selectors for delivery (original, queued-full, visible, deadline), representation (canonical, atlas, grouped), upload (drain, one, adaptive) and worker count. Reject unsupported combinations. Defaults retain prior behavior. Record requested and effective settings, active renderer, assets, source and binary hashes, fallback and bypass counts. A test that requested R4 but used the benchmark, classic fallback or original proof must fail. A proof-disabled build must work without R4 files.

The first integrated candidate uses canonical assets, two bounded native jobs, deadline readiness, no speculation and the simplest stable upload policy. Keep visible-first as a challenger. Use identical policy rules across characters. Host-specific resource budgets and upload policies are allowed. Freeze one cross-host configuration manifest before final qualification. Keep the atlas track independently reversible.

## R4.1 | Share the delivery path

**Requires** frozen controls. **Checkpoint** `P6 R4.1 Share bounded delivery between client and benchmark`.

- [ ] Extract reusable queue and lease management from `native/tests_game/r3_schedule_benchmark.cpp` into `native/presentation/resource_delivery.{hpp,cpp}`. Reuse `resource_jobs.{hpp,cpp}` and `deadline_schedule.hpp`. Wire proof client, smoke, benchmark and Android proof targets through their actual build definitions. Keep synthetic clocks, test delays and metrics injection in test targets. Remove any need for benchmark-only symbols in the live host.
- [ ] Implement generation-scoped request, pump, readiness, acquire, release, cancel and purge operations. Bound queued count and total encoded, scratch, decoded and upload bytes before admission. Reserve capacity for visible work. Process worker results on the owner thread. A cancelled Batch may still be running. Never wait or destroy an active worker batch on the frame path. Reap quiescent jobs, wake blocked producers on shutdown, join at teardown and reject stale publication.
- [ ] Preserve the full union for inventory. Use pure evaluator samples for current visibility and verified R3 demand metadata for static facts. Resolve dynamic use from the accepted plan. Derive first-use boundaries conservatively including sub-frame effects. The diagnostic 16 ms sweep can miss a short clip. Do not copy that sweep into the live frame loop. If timing is uncertain, admit early. A shared evaluator extension requires a failing coverage test and native/Wasm parity.
- [ ] Test a one-millisecond effect between samples, out-of-order completion, a cancelled generation, two consumers, impossible reservation, queue saturation and shutdown. Compare identical replay packets through extracted and historical paths. Fail on hidden draw-time read, duplicate cue, stale publication, unbounded reservation or any plan change. If extraction changes behavior, restore reference semantics before optimizing.

~~~powershell
ctest --test-dir "$o/win" -C Release --no-tests=error --output-on-failure
& $py -m unittest discover -s presentation/tests -p 'test_r4_delivery*.py'
& $py presentation/tests/r4.py delivery --run $o --baseline $baseline --replay --faults
~~~

## R4.2 | Own texture pages once

**Requires** R4.1 lease contract. Independent of live canonical integration. **Checkpoint** `P6 R4.2 Share verified atlas pages across clip leases`.

- [ ] Reproduce per-clip allocation using the archived R2 host only in an isolated export per [R2 reproduction](p6-r2-assessment.md). Do not apply archived patches to native. Build deterministic atlas and grouped fixtures using R3.5 and R3.7 recipes from the results. Include two clips sharing a page, different rectangles, distinct pivots and overlapping lifetimes.
- [ ] In the native delivery manager and `scene_renderer.cpp`, use verified page digest, dimensions, decode and sampling settings, pixel format and renderer generation for compatible ownership. Maintain a separate clip/frame lookup for original cell, trim offsets, source rectangle, pivot and draw order. Coalesce pending reads and decodes. Pin through completed submission. Evict only unleased pages. On reset invalidate GPU handles, rehydrate visible pages and reject prior-generation completions.
- [ ] Require one resident allocation and upload per simultaneously live compatible page per device generation. Count actual allocations, not just distinct keys. Releasing one clip cannot invalidate another. Verify exactly one new upload after forced eviction or reset, no double destruction, distinct incompatible variants, corrupt-page rejection and zero owned bytes after purge. Compare all reconstructed frames and registered captures including a shifted negative control.
- [ ] Compare ungrouped atlas and grouped pages with identical scheduling. Report logical bytes, decode amplification, uploads, draw count, process footprint and first action. If grouped remains slower, exclude it. Keep canonical integration moving even if no compiled variant survives.

~~~powershell
& $py presentation/tests/r4.py pages --run $o --baseline $baseline --representations canonical atlas grouped --faults --pairs 5
~~~

## R4.3 | Integrate native playback

**Requires** R4.1, plus R4.2 only for compiled arms. **Checkpoint** `P6 R4.3 Drive live SDL playback from visible resource readiness`.

- [ ] Change the proof boundary in `native/presentation/game_main.cpp`, `portable_scene.cpp` and `scene_renderer.cpp`. Test a delayed first texture on the real accepted batch before implementation. A pending plan must not fall through to legacy steps. Use explicit pending, ready, active, completed, cancelled and failed outcomes. Preserve previous roster and shown view while authoritative state advances once. Claim batch identity once. Block repeated commands while pending but continue input handling for skip, pause, close and reset.
- [ ] Pump preparation outside drawing. Set the playback origin once the opening packet is ready. Include all prior waits in user-facing latency. Only a ready packet may draw. Never synchronously materialize missing textures inside R4 draw. Advance cue cursor once for displayed progression. On a missed deadline hold a coherent frame and suspend visual time without consuming undelivered cues. Record both blocked time and presentation gaps. A timeout must recover explicitly within five seconds without replaying an accepted command, duplicating a cue or losing settlement.
- [ ] Recompute urgency on seek, skip, speed or focus changes. Preserve final poses and silent skip semantics. Keep worker read/verify/decode separate from SDL main-thread texture creation/destruction. Budget uploads by measured time and bytes. Test large nonpreemptible jobs, multiple tiny uploads and zero slack. If no adaptive advantage survives, retain the simpler pacing rule that meets deadlines.
- [ ] Exercise both real proof journeys through terminal and Hub with an isolated profile. Compare proof batch IDs, accepted commands, targets, exact final view, saves and rewards. Delayed late-only VFX must not block the opening when feasible. Delayed opening textures must block it. Record zero full-set waits in visible/deadline mode and zero synthetic bypasses. Upon regression disable only the affected selector and rerun original proof.

~~~powershell
& $py presentation/tests/r4.py native --run $o --baseline $baseline --live --starters branoc zhaivra --zero-dwell --faults
& ./native/cmake/build-android-game.ps1 -Data "$o/data" -PresentationProof -ResourceExperiment
$apk = 'native/out/android-presentation-proof/app/outputs/apk/debug/app-debug.apk'
python native/tools/verify_android_package.py $apk --manifest "$o/data/game-manifest.json"
~~~

Verify the Android flag reaches the same client module. If it currently selects only a diagnostic target, wire the proof-only client explicitly. Retain APK hash before another build. Packaging alone cannot qualify device behavior.

## R4.4 | Integrate browser playback and explain frame gaps

**Requires** frozen controls and R4.1 contract. Independent of Windows results. **Checkpoint** `P6 R4.4 Gate live browser playback on ready pictures and measure frame gaps`.

- [ ] Adapt `web/play/woodland/presentation_wasm.mjs` and `deadline_schedule.mjs` in the actual built and packaged client. Use `tests_graphics/fixtures/r3_schedule_host.mjs` and `r3_verified_images.mjs` as test references. Keep #61 verification before execution, verify the exact asset bytes used, preserve CSP handling and revoke abandoned object URLs. Separate decoded source ownership from per-layer DOM nodes. Prevent late promises from mutating a remounted scene.
- [ ] Reproduce the Branoc gap with requestAnimationFrame timestamps continuously from before input through next-ready, including the interval before playback starts. Record first callback, DOM pose, next paint proxy, asset fetch/hash/decode, publication, layout/paint, queue wait, long tasks where supported, Wasm calls and visibility state on one monotonic clock. Save raw maximum and count over two refresh intervals per run. Separate explicit holds from all other gaps. Inject a 100 ms main-thread block and an independent late image. Require detection even when the hold counter stays zero.
- [ ] Compare matched full, visible and deadline modes with the same assets. Isolate late decode versus publication using predecoded-only diagnostics and bounded DOM updates. Include a no-change browser control and Rest. Keep all work inside cold clocks for qualification. Repeat with tracing off. Never attribute a stall based solely on coincident spans. If the gap remains unexplained or trades first-pose gains for stalls, withhold that browser candidate.
- [ ] Run live and packaged reload, late failure, remount, skip, mutation and background/restore tests. Require exact packet/visual parity, no unintended fallback, no stale nodes and no missed authored cues. Preserve the original browser loader for rollback.

~~~powershell
node --test tests_graphics/r3_deadline_schedule.test.mjs tests_graphics/r3_verified_images.test.mjs tests_graphics/r4_delivery.test.mjs
& $py presentation/tests/r4.py browser --run $o --baseline $baseline --live --packaged --trace-gaps --faults
~~~

Create `tests_graphics/r4_delivery.test.mjs` in this checkpoint. A browser pose timestamp is a software proxy. Never report it as a physical display measurement.

## R4.5 | Select one integrated finalist

**Requires** working adapter per host. **Checkpoint** `P6 R4.5 Bind live journeys and freeze the delivery candidate`.

- [ ] Keep two independent controls. Historical legacy guards player-facing startup. Original proof guards equal presentation work. Compare queued-full against original proof, then visible versus deadline against queued-full with workers, assets and upload policy fixed. Only then test a compiled winner against canonical. Use the same actual session, isolated starting save, seed, roster, action and legal targets. Record control/control drift. Screen five balanced-order pairs per case, alternating the starting arm across cases. Do not select settings per character.
- [ ] Exercise Branoc, Zhaivra, Woodland Rest and the transition back to Hub. First command at earliest eligible frame, separate realistic dwell and wrong-prediction trials. Script rapid input, interruption, failure, repeated transitions, focus twice, reset, reduced motion, skip before/on/after impact and 2×/4×. Test all four starters proof-disabled. The known Azhvielle proof assertion is scoped to Branoc/Zhaivra. Record unsupported proof coverage separately. Do not weaken assertions or count fallback as proof coverage.
- [ ] Capture synchronized user-visible work and render counters. Prove the real host reached the selector. Use the complete P0–P5 mutation, state and visual suite. Verify exact marker order, targets, source cells, held poses, route topology, ≤0.05 logical pixel, ≤0.0001 progress, ≤1/255 opacity and ≤1 displayed pixel landmark error at 1280×720 and 1920×1080. Require the two-pixel shift and altered reward controls to fail. Preserve #58, #59 and #61 regressions.
- [ ] Rank only correct candidates. Reject shifted stalls, increased first-action latency outside gates or unbounded bytes. Prefer the simplest configuration with repeatable improvements beyond control drift. Record one manifest with host policy, representation, job counts, byte limits, clock definitions and exact build selectors. If one host is blocked, qualify the other independently and leave the combined decision open. If none survives, preserve evidence and proceed to assessment.

~~~powershell
& $py presentation/tests/r4.py screen --run $o --baseline $baseline --host windows --pairs 5 --live --visual --mutations
& $py presentation/tests/r4.py screen --run $o --baseline $baseline --host browser --pairs 5 --live --visual --mutations
& $py presentation/tests/r4.py select --run $o --baseline $baseline --out "$o/finalist.json"
~~~

## R4.6 | Qualify and publish

**Requires** documented prior outcomes. **Checkpoints** `P6 R4.6 Qualify live resource delivery` and `P6 R4.6 Publish adoption decision`.

- [ ] Before changing run roots, save `$selection = "$o/finalist.json"` for a surviving candidate. Rebuild cleanly at its committed source SHA in a fresh run root. Regenerate selected packs, bind the selection to final artifact hashes and require matching code, content, flags and workload. Run the regression block and original unmodified controls. If the candidate changes, invalidate dependent evidence. Compare cold before expensive warm/soak runs on each host. Do not spend hours soaking a known rejected variant. Continue other safe tracks.

~~~powershell
& $py presentation/tests/r4.py qualify --run $o --baseline $baseline --selection $selection --host windows --cold --pairs 20 --extend-once
& $py presentation/tests/r4.py qualify --run $o --baseline $baseline --selection $selection --host browser --cold --pairs 20 --extend-once
& $py presentation/tests/r4.py qualify --run $o --baseline $baseline --selection $selection --host windows --warm 5 --seconds 60 --cycles 100 --soaks 3 --minutes 30
& $py presentation/tests/r4.py qualify --run $o --baseline $baseline --selection $selection --host browser --warm 5 --seconds 60 --cycles 100 --soaks 3 --minutes 30
~~~

| Mandatory gate | Acceptance |
|---|---|
| Cold | 20 interleaved AB/BA pairs per primary scenario. Ratio of medians and upper 95% bound ≤1.10 for historical startup, visible launch to scene and meaningful interaction. Paired bootstrap 10,000 resamples, seed 604. Extend a crossing interval once to 40 pooled pairs. Unresolved crossings remain inconclusive. Separate hidden/visible SDL and fresh context/process browser. |
| Interaction | Measure first dispatch, pose, impact, completion and next-ready. Applicable p95 ≤1.10× matched control. Exact authored times, completion excess ≤2 refresh intervals. Include pending waits and launch-to-pose. No averaging across starters or hosts. |
| Pacing | Five paired 60 s runs, ≥100 actions per arm. Frame p95/p99 ≤1.10× control. Missed refresh increase ≤0.5 percentage points. Zero load-induced gaps over two refresh intervals. Sample plus bridge p95 ≤1 ms desktop and ≤2 ms phone. Preserve raw gaps and flag unexplained outliers. |
| Residency | Peak process and logical textures and retained process after 30 s idle ≤1.10× control. Measure queue, scratch, decoded, heap and page high-water marks. Report hardware GPU counters separately if available. Freeze expanded budgets before measurement. |
| Endurance | 100 mount/play/cancel/dispose cycles and three paired 30 min soaks. Synthetic unique demand >3× budget with each active set fitting. Prove eviction and reload. Last ten retained median ≤105% of cycles 11–20. No unexplained growth, stale jobs, handles or pins. Zero owned textures after purge. |

- [ ] Check device availability early. Follow P6 recipe D and the R3 physical protocol with the selected APK, verified ID and safe disposable profile. No overwriting installations or clearing user data. Test physical Android touch edges, action panel, pause/resume, lock and surface recreation. Test Windows DualSense identity, disconnect/reconnect, attack, skip and terminal-to-Hub journey. Record actual selector, ABI, page size, OS, refresh, transport and thermal conditions. Use ≥20 balanced physical pairs per input method and starter with calibrated external video. Run the same cold/warm and lifecycle checks on phone. Report missing phone, camera and controller independently. Emulation cannot qualify physical gates.

~~~powershell
adb devices -l
$serial = $env:DD_TEST_SERIAL
if (!$serial) { throw 'Physical Android pending' }
& $py presentation/tests/r4.py qualify --run $o --baseline $baseline --selection $selection --host android --serial $serial --cold --pairs 20 --extend-once
& $py presentation/tests/r4.py qualify --run $o --baseline $baseline --selection $selection --host android --serial $serial --warm 5 --seconds 60 --cycles 100 --soaks 3 --minutes 30
python presentation/tests/p6.py physical --run $o --baseline $baseline --host android --records "$o/touch"
~~~

~~~powershell
& $py presentation/tests/r4.py controller --run $o --selection $selection --device dualsense
python presentation/tests/p6.py physical --run $o --baseline $baseline --host windows --records "$o/dualsense"
~~~

- [ ] **Always assess**, even without a finalist. Build an evidence index under `$work` across stages. Accept only explicitly linked evidence for the selected candidate. Test rejection of missing hardware, mixed revisions, hidden fallback, one duplicated texture, leaked lease, artificial 100 ms gap, dropped cue and 11% regression. Repeat the assessment on identical input. Capture expected nonzero verdicts separately. A crash or invalid input is never a valid decision.

~~~powershell
& $py presentation/tests/r4.py assess --work $work --baseline $baseline --self-test
& $py presentation/tests/r4.py assess --work $work --baseline $baseline --out "$work/decision-a.json"
& $py presentation/tests/r4.py assess --work $work --baseline $baseline --out "$work/decision-b.json"
if ((Get-FileHash "$work/decision-a.json").Hash -ne (Get-FileHash "$work/decision-b.json").Hash) { throw 'Unstable assessment' }
~~~

Publish `p6-r4-assessment.md`, sanitized evidence index and portable paired observations beside this plan. Include reproducer commands, control and finalist identities, thresholds, intervals, stage failures, outstanding evidence and rollback. Verify ordinary builds and saves remain unaffected when selectors are absent. Leave #60 and #62 for owner review.

**REVISE** for unresolved confirmed failures or exhausted rejected variants. **HOLD** for incomplete or inconclusive mandatory evidence without a known failure. **PROCEED** only when every mandatory gate passes on the same finalist. This remains an adoption recommendation. Report architecture, correctness, performance, hardware and adoption separately. Finish with checkpoint SHAs, verified local/remote state, retained runtime and smallest next action.
