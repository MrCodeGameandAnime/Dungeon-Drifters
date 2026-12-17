# Dungeon Drifters | Native platform working plan for X

16 December 2026 · Engineering handoff · N0–N5 · Proposed, no native results claimed

## X — Autonomous implementation order for this branch

When the owner hands you this file to execute, implement **N0 through its evidence report**. Start work immediately. The earlier “first return” below is a progress checkpoint, not a pause. Continue through all independent N0 tasks and fix failures you can reproduce. N1–N5 and PS5 are planning context for later branches. Deliver real code, tests and run evidence. Do not stop after writing another proposal.

### 1. Isolate the work

Run the setup from any existing DD checkout. Git identifies the primary checkout. Its parent directory anchors the sibling layout below.

| Folder | Purpose |
| --- | --- |
| Primary checkout (any folder name) | Preserve the active branch and local edits on master or dungeon. |
| DD-Graphics | Existing graphics worktree. Leave it untouched. |
| DD-Native | Native implementation worktree on branch native. Commit here. |
| .Dungeon Drifters | Shared scratchpad for every DD worktree. Keep model plans, .superpowers, .codex, remote attachments, scratch files and review evidence here. |

Keep model support files in the shared sibling scratchpad. Use repository-relative paths in committed reports. Redact local paths, account names, device identifiers and secrets from published logs and screenshots.

~~~powershell
$worktrees = git -c core.quotePath=false worktree list --porcelain
if ($LASTEXITCODE -ne 0 -or @($worktrees)[0] -notmatch '^worktree (.+)$') { throw 'Run from a DD checkout' }
$repo = $Matches[1]
$parent = Split-Path -Parent $repo
$wt = Join-Path $parent 'DD-Native'
$scratch = Join-Path $parent '.Dungeon Drifters'
$branch = 'native'
$base = 'f530e17fe78592ad952b9f6d8875212beb73a8de'
git -C $repo status --short --branch
git -C $repo rev-parse --verify "$base^{commit}"
if ($LASTEXITCODE -ne 0) { throw 'Pinned DD baseline unavailable' }
if ($worktrees -notcontains ('worktree ' + $wt.Replace('\','/'))) {
    if (Test-Path -LiteralPath $wt) { throw 'DD-Native exists outside the registered worktrees' }
    git -C $repo worktree add -b $branch $wt $base
    if ($LASTEXITCODE -ne 0) { throw 'Inspect native branch and worktree ownership before retrying' }
}
if ((git -C $wt branch --show-current) -ne $branch) { throw 'Unexpected DD-Native branch' }
git -C $wt merge-base --is-ancestor $base HEAD
if ($LASTEXITCODE -ne 0) { throw 'Unexpected DD-Native ancestry' }
Set-Location -LiteralPath $wt -ErrorAction Stop
git status --short --branch
~~~

Resume a verified native checkout after inspecting local changes. If native already exists without a worktree, verify history and ownership before attaching it with `git -C $repo worktree add $wt native`. Preserve the exact names. Report unresolved conflicts without renaming, forcing or resetting anything. The base was the committed dungeon and origin/dungeon tip at review. Record later divergence. Never stash, clean or copy primary checkout changes. Attach DD-Native to the execution chat where supported.

### 2. Establish the build environment and evidence record

- [ ] Start a local run log under the sibling `.Dungeon Drifters/.codex/native-n0/` with a unique run ID. Record commands, exit codes, inputs, hashes, failures and fixes. Keep source-controlled build instructions in `root/native/README.md`.
- [ ] Discover tools on PATH and in installed Visual Studio, Android Studio, SDK, NDK and JDK locations. Check Python, C/C++, linker, CMake, Ninja, Make, Gradle and adb. Use isolated build directories and a worktree-local test environment. Prefer project-local pinned dependencies from official sources. Avoid global environment changes. Follow actual permission prompts. Never silently accept an SDK license or bypass device authorization.
- [ ] Locate the historical MicroPython probe executable and verify SHA-256 `6345EFFEE0DE9B5F8B1F7291C12F464D719900E5B1B703708B4591D22D78FDEA` against the ledger. Keep it separate from the new embedded library. If absent, record the unverified reference run and proceed with CPython, source provenance research and host work. The existing matrix success marker is `MYP20|RESULT|CLOSURE_COMPLETE`.
- [ ] Check physical device availability immediately with `adb devices -l` when available. Use only the owner's designated test device. Use a distinct debug application ID and synthetic profiles. If no device is authorized, continue Windows qualification, Android compilation, package inspection and available emulator checks. Report the physical run as pending with the exact command to resume.

### 3. Implement in independently testable slices

Each slice below implements the detailed N0 requirements later in this document. Write a failing test or negative control first, implement, rerun, then commit only the reviewed files in the dedicated branch. Keep builds and downloaded source out of commits. The names below define a proposed reproducible interface to create, not pre-existing commands.

1. **Reference fixture.** Add `root/native/tests/reference.py` and `compare.py`. Drive the real session and existing operations through a valid Approach encounter. Record normalized JSON Lines with action index, accepted/reason, ordered result events and state checkpoints. Compare a second run, then deliberately alter one reward in a temporary copy. The comparator must fail at the exact checkpoint. Document allowed normalization fields. No ignored gameplay differences.
2. **VM owner.** Add the CMake project, pinned dependency generation, `runtime/dd_vm.c`, its C header and a C++ diagnostic executable. Test boot, import, forced GC, exception recovery and repeated init/deinit. Prove the interpreter identity in-process. An external interpreter process may generate a reference only. Run the first actual DD import before adding graphics.
3. **Portable package and Android startup.** Package the same DD source and overlays with a manifest. Add the Gradle/NDK shell now. Verify packaged imports from an unrelated working directory on Windows and from app assets on Android. Test a missing required module. Log the failing module and exit cleanly.
4. **Session bridge.** Add `python/dd_native_bridge.py` and host tests. Use one VM owner and a bounded request/response interface. A practical first API is create, call and destroy, with explicit lengths, caller-owned output and a separate transport status. If output is too small, retain the serialized response for retrieval under the same request ID. Never re-execute a command to resize a buffer. Stress this with a terminal battle action, forced GC and a duplicate request.
5. **Round trip and parity.** Execute the same scenario and comparator on both targets. Start a fresh process for restore. Prove inventory, progression, rewards and next legal action survive. Add invalid input, stale intent, storage failure and recovery cases. Preserve raw traces for failed comparisons.
6. **Soak and report.** Run the N0.2 stress cases below. Include toolchain lock information, device identity without private serials, build and reproduction commands, measured results and outstanding blockers. Commit a concise reproducible N0 report under `root/native/`. Keep large artifacts in the external run directory.

### 4. Verify the deliverable

Provide these commands or document tested equivalents in the native README. Run from the new worktree root. Test discovery must fail if zero tests are found.

~~~powershell
cmake -S root/native -B root/native/out/windows
cmake --build root/native/out/windows --config Release
ctest --test-dir root/native/out/windows -C Release --no-tests=error --output-on-failure
Push-Location root/native/platform/android
try { .\gradlew.bat assembleDebug } finally { Pop-Location }
git diff --check $base HEAD
git status --short --branch
git log --oneline "$base..HEAD"
~~~

Check each exit status before claiming success. Include actual device install, launch, evidence extraction, trace comparison and soak invocations for the implemented app. Re-run the existing baseline checks on the final tree where available. Confirm the diff contains only N0 work. Leave commits local unless the owner explicitly requests publication. Do not merge, release or modify required CI checks.

**Final return to owner** — branch, worktree, base and final SHA, commit list, evidence directory, exact commands, per-target results, first unresolved divergence, and a recommendation to proceed, revise or hold. A partial implementation is useful when a genuine dependency is unavailable. A physical Android pass remains mandatory for N0 completion. Do not substitute a successful build for device execution.

---


## Decision and first assignment

Prove that one C++ application can run DD's Python gameplay through embedded MicroPython on Windows x64 and a physical Android device. Start with one real battle and a save round trip in a small diagnostic host. The first decision is whether both builds can run the same packaged game through the same bridge. The graphical Approach comes later.

**First return from X** — Deliver the N0.0 dependency comparison, a reproducible Windows embedding build, the first real DD import result and the Android device/toolchain inventory. Report the first failing import or operation precisely. Keep the physical Android run in N0 even if Windows passes immediately.

| Responsibility | Selected direction |
| --- | --- |
| Rules, eligibility, RNG, state, settlement, save semantics | Existing DD Python source |
| Native runtime | Embedded MicroPython on both targets first |
| Application and presentation | C++ host, SDL3 for display, input and audio |
| Browser and reference | Preserve Pyodide/JS, CPython development and reference tests, existing MicroPython probes |
| Platform services | Small adapters for storage, identity, credentials, lifecycle, packaging and distribution |
| Alternatives | Chaquopy only for a demonstrated Android blocker. Keep a CPython desktop comparison available for diagnosis. |
| PS5 | Design target with a separate licensed feasibility track |
| 404 Engine | Retain evidence and reusable boundaries inside DD. Defer extraction until a second consumer demonstrates the need. |

### Scope and release authority

The local review used dungeon at f530e17fe78592ad952b9f6d8875212beb73a8de with active working-tree edits. At kickoff record the actual branch, commit, tree, uncommitted inputs, toolchain versions and asset revision. Preserve parallel work. Use the same game tree and content manifest for comparisons.

Read `docs/future/exe/exe-plan.md` before choosing a release path. It controls the first Windows executable, specifies a console-enabled CPython/PyInstaller onedir build and has a SAVE-ARCH prerequisite. Keep this experimental host separately named and packaged. Before N5 Windows release work, document whether the native GUI ships alongside that plan or supersedes it through an explicit revision. Preserve the offline, credential and profile requirements either way. Steam packaging is a separate release decision.

No changes to gameplay, persistence schema, browser behavior, existing CI gates or memory thresholds are implied. Keep the normal browser and terminal distributions functional. Avoid moving test directories or extracting 404 Engine during these gates.

## Working structure

Proposed paths relative to the repository. Introduce each path with its first working test. Reuse equivalent existing modules when available.

| Path | Responsibility |
| --- | --- |
| `root/native/CMakeLists.txt` and `root/native/cmake/` | Reproducible dependency pins, generated embed sources, shared targets and platform entry points |
| `root/native/runtime/` | C translation unit for VM lifecycle, roots, exception containment and data copying. C++ owner around the C boundary. |
| `root/native/python/` | Thin DD adapter and packaging manifest referencing existing source and compatibility modules |
| `root/native/platform/{windows,android}/` | Executable, Gradle/NDK shell, platform callbacks and services |
| `root/native/presentation/` | Shared scene, UI, input actions, animation and SDL3 backend from N1 |
| `root/native/tests/` | Reference capture, bridge tests, device scenarios, comparison tools and fixtures |
| `root/tools/` | Shared build-time asset validators only where existing tools need extension |

Keep generated dependencies and builds out of source control. Keep benchmark logs, captures and device reports in the sibling DD support directory. Make each gate independently reviewable. Include exact build, install, run and reproduction commands with each implementation.

## N0 — Can the same embedded runtime execute DD?

### N0.0 — Establish a trustworthy reference

- [ ] Read `docs/current/milestones/m9-release-evidence-ledger.md`, `root/tools/runtime_qualification_matrix.py`, `root/tools/micropython_probe_bootstrap.py`, `root/tools/micropython_probe.py` and `root/portability/micropython/`. Identify the exact MicroPython source revision, probe executable hash, build features and overlay precedence. Record unknowns.
- [ ] From root/ run the existing baseline with the qualified interpreters. Substitute the actual pinned executable paths in PowerShell.

~~~powershell
& $CPython -m pytest tests/test_battle_operations.py
& $CPython tools/runtime_qualification_matrix.py --python $CPython --micropython $MicroPython
~~~

- [ ] Preserve the existing matrix classification. M9 recorded MicroPython 1.29.0 with 1488 KiB stable and 1216 KiB expected pressure failure. Those are standalone probe observations. Report any baseline drift separately. A host with a different word size, port or frozen module set needs its own measurements.
- [ ] Inventory required imports, built-ins, filesystem reads and startup assumptions. Compare the pinned embed configuration with the Windows probe. The upstream example uses a minimal configuration with sys disabled. DD's bootstrap uses os, sys.path, argv, file reads, exec, a regex proxy and collections compatibility. Separate harness-only needs from production dependencies. Test the real import order, including dataclasses, enum, typing and UUID behavior.
- [ ] Capture a CPython reference journey with legal commands, initial state, selected content, controlled randomness, per-action outcomes and final normalized state. Reuse existing deterministic test seams. Check that random outcomes actually match before using cross-runtime traces. Equal numeric seeds alone are insufficient. Keep a separate unmodified runtime smoke.

### N0.1 — Build a repeatable embedded host

- [ ] Pin the upstream source and generate the official embed example with `make -f micropython_embed.mk` in a documented build environment. Set MICROPYTHON_TOP for out-of-tree generation. Compile generated C as C into the host build. Record generation dependencies and target-specific configuration. Smoke-test initialize, invoke, catch an intentional exception, recover and shut down.
- [ ] Package DD modules from the authoritative tree. Compare source imports through a controlled read-only package with frozen bytecode where useful. Pin any mpy-cross tool to the runtime and verify target compatibility. Record the package manifest, feature flags and hashes. Do not depend on a developer checkout, ambient Python installation or process working directory.
- [ ] Run the smallest real session startup in the Windows host. Then build the same runtime and adapter immediately in an Android ARM64 diagnostic application with an NDK/CMake target. Install on a physical device and verify packaged asset access. Preserve first-failure logs for each target.
- [ ] Give one execution context exclusive VM ownership. Initialize stack and GC tracking for that context. Keep session references rooted across calls. Catch MicroPython exceptions within the C boundary before returning to C++ and avoid unwinding through live C++ resources. Copy results before collection. Prove a retained result survives forced GC and VM teardown.

### N0.2 — Prove the actual gameplay boundary

Use `root/web/python/dd_bridge.py` as a behavioral reference. Trace `root/src/app/game/battle_session_operations.py`, `root/src/app/combat/battle_operations.py`, `root/src/app/commands/battle_intent.py` and `root/tests/test_battle_operations.py`. Share underlying operations while keeping browser dependencies outside the VM.

Proposed host calls are start, current_view, submit, save at a legal boundary, restore and close. Keep mutable session state inside Python. For N0 use a small versioned primitive envelope with explicit buffer ownership. Choose the encoding after measuring available modules and allocations. Use the existing battle response fields below.

~~~text
C++ input → complete DD intent → submit_session_battle_intent(session, intent)
         ← accepted, rejection_reason, result_batch, view
~~~

- [ ] Start with a valid Drifter, enter a real Approach encounter through normal session operations, obtain eligibility and submit offered intents through completion. Compare accepted and rejected outcomes, event order, actors, targets, HP, resources, progression, rewards and post-battle view against the reference.
- [ ] Preserve the returned terminal result batch immediately. The session operation can settle a completed battle before returning. A subsequent active-battle lookup can lose the final presentation evidence. Replay a completed intent and prove no duplicate settlement or rewards. Exercise pending settlement recovery where supported.
- [ ] Distinguish rejected gameplay commands from transport or VM failure. Test malformed input, missing module, forced collection and unavailable storage. If copying an accepted response fails, reconcile state before any retry. Never blindly resubmit a mutating action.
- [ ] At a supported save point use DD's existing save contract. Destroy the session and VM, reload in a fresh process and compare normalized state plus the next legal action. Run on both hosts. Test cross-reading authorized test fixtures using the same save version and test profile. Exclude device credentials.
- [ ] On both targets run a proposed initial 100-session loop and a 30-minute mixed-session soak. Exercise a large Hub inventory, save/restore, battle settlement and repeated scene entry where available. Measure warm-up, retained heap after collection, peak live heap, allocation failures, stack margin, native allocations, process memory and GC pauses. Record failure stage and requested size. Investigate retained growth and fragmentation separately.

**N0 exit** — Windows and physical Android run the same gameplay source and bridge scenarios with parity, correct recovery and reproducible builds. Explain all trace differences. Report memory trends and latency tails. A device unavailable for testing leaves Android unverified. If Android fails, first distinguish packaging, ABI, VM configuration and gameplay incompatibility. Compare Chaquopy only against a reproducible blocker using the same tests. A fallback success establishes a separate runtime path.

## N1 — Shared SDL3 foundation

- [ ] Launch the same production Hub campfire on Windows and Android. Begin with the plate and static flame, then use the existing animated assets. Exercise the portal's masked interior as a second scene. Use `root/res/Hub/areas/` and `root/res/Hub/Vendor Animation Handoff.md` for authored data. Check current manifests before assuming timing or placement.
- [ ] Compile canonical assets into target packages with shared IDs, frame order, pivots, timing, draw order, alpha and paths. Validate case-sensitive names, missing assets and sheet bounds. Verify a Joruun asset correction reaches both builds without hand edits.
- [ ] Use a 1920 × 1080 logical scene with one transformation for drawing and inverse hit testing. Handle letterboxing, display insets, font metrics and readable mobile controls. Demonstrate controller-only menu navigation on Windows and touch on hardware. Test audio pause/resume.
- [ ] Run the animation clock independently of gameplay. Draw from host-owned snapshots with zero VM calls during idle frames. Measure frame-time tails, upload stalls and memory before and after repeated scene changes. Compare captures at 1080p, 720p and device-native resolution.

**N1 exit** — Both devices show registered layers and usable controls. Record static and animated captures, input mapping, build size and resource lifetime. A stalled or paused gameplay request cannot advance gameplay by drawing extra frames.

## N2 — One authentic graphical battle

- [ ] Replay N0's real encounter with the canonical sprites, effects, HUD and audio. Start with Branoc and an actual available Approach enemy. Drive every action from eligibility. Cover movement, contact, resource changes, defeat, return where appropriate, and settlement.
- [ ] Queue immutable result batches for playback. Exercise skip, fast-forward, scene interruption and duplicate input. Compare identical final gameplay state across playback speeds. Test an unavailable asset and verify the player can continue using an explicit fallback.
- [ ] Measure command-to-result and command-to-first-visible-feedback separately. Compare the ordered trace against CPython and corresponding browser evidence.

**N2 exit** — One controller-driven Windows battle and one touch-driven physical Android battle complete with correct presentation, settlement and state. Retain video and trace together.

## N3 — Persistence, controller and device lifecycle

- [ ] Map storage through `root/src/app/persistence/ports.py` and the existing coordinator. Keep identity, schema, migration, offline behavior, conflicts and entitlements authoritative. Store credentials using platform facilities outside saves and logs. Never bundle the profile server.
- [ ] Model pending, successful and failed writes. Test interruption during a write, low storage, corrupt data, offline restart, profile switching and recovery. Verify the last committed save survives. Save only at permitted checkpoints.
- [ ] Test focus loss, background/resume, process death, audio interruption, surface recreation and controller disconnect/reconnect during a turn and during playback. Reconstruct the view from committed state without duplicate commands. Confirm complete controller navigation and focus restoration.

**N3 exit** — Both clients recover safely, disclose unsaved progress correctly and remain operable without a mouse.

## N4 — Graphical Dungeon Approach parity

- [ ] Inventory the actual browser journey and expected evidence from `root/tests_graphics/run.mjs`, its Approach and location checks, and `root/web_tests/browser_smoke.mjs`. Map each relevant case to a native scenario. Keep browser-specific tests in their own suite.
- [ ] Qualify the continuous Approach through Goblin Lord and Dungeon Entrance on both targets. Cover all four Drifters across the scenario set, branching locations, rest/continue, overlays, save/reload and applicable defeat and recovery paths. Exercise a real uninterrupted campaign separately from targeted fixture cases.
- [ ] Compare canonical state and event order at checkpoints. Review visual differences at matched times with tolerances for platform fonts and sampling. Record frame pacing, long-session memory and any outstanding differences.

**N4 exit** — Every mapped case has evidence or a documented unresolved gap. Require closure of gameplay, persistence and progression gaps before claiming parity.

## N5 — Distribution qualification

- [ ] Test Windows x64 on the designated development PC and a clean environment without installed Python or repository access. Resolve the executable-plan decision, test offline start, updates, save retention, dependency notices and controller play.
- [ ] Android signed release candidate. Validate ABI contents, 16 KB alignment of every native dependency and packaged artifact, test on a 16 KB environment, and verify physical-device install, upgrade, suspend and cold restart. Record SDK, NDK, Gradle, device and OS. Keep signing material outside the repository.
- [ ] Rebuild from pinned sources, record hashes and explain differences. Verify only intended assets and licenses ship. Re-run the complete native journey against packaged builds.

**N5 exit** — Deliver installable candidates, reproducible instructions, rollback notes and platform evidence. Store submission and publication are separate actions.

## PS5 feasibility track

Once licensed access is available, independently verify the restricted SDL3 port's supported renderer, audio, controller, dependency and toolchain features. Build the smallest embedded DD session on authorized hardware before porting presentation. Repeat N0 parity and recovery tests, then N1 and N2. Validate user-specific storage, lifecycle, platform services and submission requirements through Sony's documentation. Keep restricted code and records separate from public DD sources.

Tibor demonstrates a shipped MicroPython game hosted through Unreal Engine 5. SDL documents a separate commercial PS5 port. Neither establishes DD's direct SDL3 plus MicroPython combination. If direct embedding fails, record the specific barrier and compare alternate hosting costs before changing the shared design. Keep the PC and Android milestones independently deliverable.

## Evidence X returns at each gate

| Record | Minimum contents |
| --- | --- |
| Identity | DD commit and tree, local changes, asset and runtime hashes, VM options, toolchain, device, OS, ABI, build mode |
| Reproduction | Commands, starting save or journey, deterministic inputs, expected observations, actual results and first divergence |
| Measurements | Cold/warm launch, trial counts, median and p95 when supported, worst GC and frame stalls, heap and process peaks, retained growth, package size |
| Disposition | Per-target pass, fail or untested, evidence paths, remaining risks, next smallest experiment and decision to proceed or revise |

Set production budgets from observed target hardware and agreed player experience. Distinguish a tested limitation from a hypothesis. Keep the existing qualification matrix and CI coverage intact. Record which boundaries were actually reused on two hosts for eventual 404 Engine consideration.

## Public engineering references

- [MicroPython embedding example](https://github.com/micropython/micropython/tree/master/examples/embedding) and [sample configuration](https://github.com/micropython/micropython/blob/master/examples/embedding/mpconfigport.h). Check the pinned source before relying on current defaults.
- [SDL3 Android platform guide](https://wiki.libsdl.org/SDL3/README-android) and [Android 16 KB page-size guidance](https://developer.android.com/guide/practices/page-sizes).
- [SDL3 PS5 port](https://wiki.libsdl.org/SDL3/README-ps5), [Tibor developer account](https://github.com/orgs/micropython/discussions/18291) and [Sony developer onboarding](https://sonyinteractive.com/en/news/blog/showing-your-game-to-playstation/).
