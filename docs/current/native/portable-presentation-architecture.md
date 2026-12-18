# Dungeon Drifters | Portable presentation architecture

17 December 2026 · Decision proposal · Investigation only

**Recommendation.** Prove a small shared C++ evaluator compiled natively and to WebAssembly, with build-time preparation of static data. Keep the browser's DOM painter and SDL3's texture backend. Start by capturing the current browser's decisions before drawing. Promote the shared evaluator only if it reproduces those decisions within the budgets in the [proof plan](portable-presentation-proof.md).

The unit of reuse is the answer to “given this encounter, accepted events and visible time, what is on screen and which cues just occurred?” A shared file cannot answer that question by itself. Equally, sharing every widget, input device and texture implementation would expand the port beyond the demonstrated problem.

## Evidence and scope

Local Git snapshots at review. All paths below are repository-relative. Line ranges refer to these snapshots, including files that exist only on native.

| Branch | Commit | Use |
| --- | --- | --- |
| master | 1a6849d | Release comparison |
| dungeon | 6f6b5b1 | [Native milestone plan](native-platform-plan.md) and browser audit |
| graphics | a71ca71 | Browser reference comparison |
| native | ff664d4 | Local SDL3 candidate, one commit ahead of the observed origin/native e89d9ca |

All four commits have the same Git trees for `root/web/play/woodland` (df1f961) and `root/tests_graphics` (376efae). This permits one pinned reference today. Recheck on integration. The native worktree also contains an uncommitted update to `root/native/GAME-QUALIFICATION.md`. Its owner playtests are supplemental evidence and must stay distinct from results in the commit.

**Checks performed.** Read the production paths below, compared Git objects, counted source records, ran the existing Node projection and movement tests (10 passed, 0 failed) and queried the exported route solver for the single-Goblin case. Timing examples below are derived from that solver and the source, not captured playback. No new evaluator, device test, browser capture or performance benchmark was run.

### What already works

`root/native/N0-qualification.md`, `GAME.md` and `GAME-QUALIFICATION.md` in the same directory document the embedded baseline and subsequent candidate. The latter reports 17 runtime checkpoints, 8 game-host tests, 3 Windows CTests, four starters through first Hub arrival in software journeys with playback skipped, plus Android package and emulator checks. The working-copy addendum reports real Windows controller and Android touch journeys, Continue on both and Android resume. This supports playability. Skipping playback cannot establish choreography. A Windows controller test says nothing about a PS5 build.

The candidate reports a 32 MiB VM heap, a smallest sampled contiguous free block of 594,592 bytes and software frame p95 of 153.37–265.72 ms. These are diagnostic observations under specific conditions. They motivate host-owned presentation memory and hardware profiling. Do not extrapolate GPU speed from software runs. Signed Android upgrade remains deferred, physical reconnect unverified and first Hub arrival is the candidate boundary. Keep the existing device and release dispositions separate from visual acceptance.

## Execution audit

### Source data and build

| Evidence | Authored responsibility | Computed or coupled responsibility |
| --- | --- | --- |
| `root/web/play/woodland/catalog.json` and `catalog.mjs:1–5` | 123 source clips, 9 actors, 34 actions, 9 scenes before environment expansion. Clip paths, cells, pivots, columns, duration lists, actor roles, movement footprints, encounter and route bindings. | Browser module imports JSON and resolves encoded asset URLs. Scene and actor identity are mixed with artwork paths and route policy. |
| Same catalog, actions | 20 actions declare 26 effect layers, comprising 19 actor, 3 target, 2 projectile and 2 standard placements. Includes offset, flight, impact, reach, strike height, lift and shifts where applicable. | Meaning of these fields lives principally in JavaScript. Counts describe declared layers, not verified playback. |
| `root/res/environments/environments.json` and `root/tools/build_browser_site.py:70–146,199–277` | Environment assets, placements, before/after lists, timing and still alternatives. | Resolver checks version 1, 1920 × 1080, contained paths, PNG dimensions, loop geometry and placements. It lowers active layers to clips with top-left pivot and explicit origin/size/opacity/offset. Empty times represents a still. The resolver accepts a subset of manifest features. Do not infer that every mask, tint or still is active. |
| `root/native/tools/package_game.py:28–78` | Reads that same browser catalog and uses the browser build's environment resolver. | Removes hub-portal, selects referenced clips including action layers, checks sheet capacity and maps non-ASCII paths to hashed filenames. Assets can ship even when the draw code never uses their behavior. Keep IDs independent of these physical names. |
| `root/res/Hub/Vendor Animation Handoff.md` and vendor Animation.json files | A separate authoring convention for track origins, local cells, indices, gain, tint and draw order. | Treat as later import candidates. They are outside the Approach proof. Do not silently flatten these features into the narrower environment format. |

### Browser execution

Paths in this table are under `root/web/play/` unless specified. Production Woodland is the reference. The graphics lab supplies supporting tests and prototypes.

| Stage and source | Current behavior |
| --- | --- |
| `js/pyd4.js:79–98,142–158,203–223`, `woodland/projection.mjs:10–73` | Lazy route/battle mount, surface encounter and roster checks, formation slots by side/count and a Goblin Lord exception. Instance IDs distinguish duplicate content. |
| `root/web/python/dd_bridge.py:188–220`, `woodland/battle.mjs:379–467,483–end`, `projection.mjs:257–264` | A complete intent returns accepted/reason, result_batch and view. Batch validation checks battle, sequence and event identity. Mount admits revision-zero opening playback. Seen-batch protection, busy stage, abort signal and attachment checks bracket sequential play. Feedback updates text, announcements and woodland-result. Reconcile refreshes eligibility or exits. Error recovery reads current state without retrying the action. |
| `woodland/projection.mjs:75–240`, `scene.mjs:17–31` | Ground limits, expanded footprint exclusions, escape from initial overlap, contact bands, reach and silhouette penalties determine a route. No destination falls back to home. Interpolate by cumulative distance. Entry and settle are planted, only middle strides repeat, once per started 640 units. Return retraces the route. These are visual collisions only. |
| `woodland/scene.mjs:42–143,317–end` | ResizeObserver supplies a centered projection allowing side crop, shared with targeting. Fetch once, decode per image instance, abort and release assets. Initial load failure can return to Classic. Optional action loads may fail while time advances. Reconcile rebuilds held down poses from current alive flags. |
| `woodland/scene.mjs:144–247` | requestAnimationFrame builds pictures, then DOM paint independently picks a cell, pivot-adjusted origin, scale, CSS order and sheet translation. Woodland Road uses the browser clock across mounts, other scenes use scene age. Ground Y sorts actors even when lift changes drawn Y. Behind/front effects surround their owner, then foreground scenery. |
| `woodland/scene.mjs:248–315` | play loads sheets, computes lead, contact and maximum tail, and uses timed waits for feedback and completion. Damage enables hit reaction. Terminal winner/down tracks hold the last frame. Reduced motion takes a shorter route. A timer firing and a display refresh are distinct observations. |
| `woodland/battle.mjs:392–466,483–end`, `js/pyd4_audio.js` | Gamepad focus, commands, unavailable states, settlement recovery, announcements and music belong to the shell. A semantic feedback event is not proof that each move already has a sound binding. |

### Native execution

Paths are under `root/native/`.

| Stage and source | Current behavior and consequence |
| --- | --- |
| `python/dd_native_game.py:67–132`, `presentation/game_client.cpp:8–47`, `root/src/app/game/battle_session_operations.py:28–end` | Wrapper projects state and exposes batch for opening or submitted actions. Python can settle a completed battle inside submission. Preserve returned events and previous actor positions even if the new view has left combat. |
| `presentation/game_main.cpp:795–837` | Stores latest response separately from shown state. Discards events without action IDs and combines consecutive equal actor/action pairs. Duration is clip sum with 300 ms floor or 700 ms fallback. This can lose terminal beats and distinct targets. It is a structural risk, not a claim that every live batch contains those cases. Skip reconciles shown state without another submission. |
| `presentation/scene_renderer.cpp:130–end` | Iterates before/after layers. Chooses slots, compresses X by 0.62 plus 25, sorts by home Y, picks idle/down from alive, and interpolates melee toward a fixed 170-unit gap by impact. Resizes/clamps per cell for the right panel. No corresponding action-layer loop, obstacle solver, authored return, hit timing or victory sequence in this path. A looping down clip can differ from a held final pose. |
| `presentation/scene_renderer.cpp:45–129` | Surface scene lookup, synchronous PNG load and texture creation on a miss, linear sampling, source/destination math and alpha. A 320 MiB estimated cache trims unused textures after drawing. It cannot evict the current working set. Missing texture entries can persist until reset. Measure uploads separately from evaluation. |
| `presentation/game_main.cpp:46–72,107–200,271–289,882–910,989` | SDL audio stream, focus/background flags, input conversion, controller lifecycle, skip, device reset and letterboxing. Resume shifts playback_start_ while scenery uses now minus epoch_. Explicit clock policy is needed to prevent unintended jumps. |

**Two defects a manifest alone cannot fix.** A projectile asset can already be packaged without being drawn. A fully correct pose can still miss visually if every frame is clamped to a different panel-safe origin. Resolve timing and geometry before handing the frame to either painter.

### A reproducible discrepancy

For a single Branoc against one Goblin, `actorLayout` gives (530,829) and (1340,829). Calling `planMeleeRoute` with Crestgrave Reaping's reach 155 and strike height 100 returned (530,829) to (1058,829), length 528. The browser's timing gives:

| Beat | Time from playback start |
| --- | ---: |
| Two planted approach frames end | 240 ms |
| One 600 ms moving stride ends | 840 ms |
| Approach settles and action begins | 1080 ms |
| Impact and zero-based action frame 4 | 1540 ms |
| Action ends, return begins | 1920 ms |
| Return completes | 3000 ms |

This assumes loaded assets, normal motion and no longer concurrent tail. The native queue budgets 840 ms total for this clip and resolves contact at 460 ms. At 840 ms one client is ready to advance while the other is still approaching. The 2160 ms gap is authored movement omitted by the current queue. It cannot be fixed by changing animation playback speed globally.

## Alternatives and decision

All costs below are engineering forecasts. There are no newly measured Wasm or native performance claims.

| Approach | Reuse and platform fit | CPU, memory, latency | Tooling, authoring, migration and maintenance |
| --- | --- | --- | --- |
| A. Same data, two evaluators | Easiest immediate browser preservation. C++ on Windows/Android, potential console host. Math, scheduling and cancellation remain duplicated. | No JS/Wasm crossing. Two optimizers and two performance profiles. | Low setup, high ongoing fixture and debugging cost. One edit can demand two code changes. Useful control and fallback for a small stable subset. |
| B. Shared C++ evaluator | One dynamic implementation for SDL and Wasm. Existing DOM can paint results. Portable native code is plausible on consoles. | Extra Wasm module alongside Pyodide, startup and buffer cost. Avoid per-sprite calls. Parsing all source data at runtime wastes memory. | New compiler and browser debugging path. Strong headless tests. Directly translating every JS rule risks entrenching DD constants in reusable code. |
| C. Compiled timelines | Excellent for fixed frames, markers and environmental loops. Runtime player still needed. Arbitrary formations, missing targets and interrupts require runtime decisions. | Cheap lookup. Baking paths for formation combinations scales poorly and increases package size. | Easy scrubbing, portable artifacts. Precomputed trajectories become stale if geometry changes. Poor fit as sole solution. |
| D. Compiled static data plus shared dynamic evaluator | Single planner and sampler across desktop, Android and browser. Console review isolated to host/toolchain. | One plan per event, bounded sample per frame. Costs include compiler output, Wasm boundary and version skew. | Moderate migration. Separate compiler, evaluator and adapter tests. Strong Studio reuse if the proof wins. |
| E. Extract pure JS and embed [QuickJS](https://bellard.org/quickjs/) natively | Highest initial JS reuse once DOM, timers and fetch are removed. Native builds acquire another VM beside MicroPython. | Measure interpreter, GC, conversion and peak memory tails. | Preserves web debugging. Adds native runtime, packaging and console maintenance. Consider only if Wasm integration fails and retaining JS has a measured advantage. |
| F. Plan on Python action boundaries | One planner through existing runtimes. Draw adapters still need identical interpolation and interruption semantics. | No per-frame Python required. Route search, allocations and transferring plans compete with gameplay on constrained heaps. | Easy reference experimentation. Harder resource isolation and parity across Python runtimes. Worth testing for tiny plans if D is too costly. |

Choose **D as a hypothesis**. Compile constants into data, plan target-dependent paths once, sample with explicit time. A binary format, a new scene graph, custom scripting, a worker and a new renderer all need separate evidence. Begin with versioned JSON for load/debug and bounded flat buffers for per-frame output. The browser remains the control until both parity and deployment cost are demonstrated.

[Emscripten modular output](https://emscripten.org/docs/compiling/Modularized-Output.html) supports an isolated asynchronous ES module. [Compiled-code interop](https://emscripten.org/docs/porting/connecting_cpp_and_javascript/Interacting-with-code.html) supports explicit exports. Use a single-threaded evaluator with no SDL, filesystem, Python, DOM or network imports. Load it independently of Pyodide. Keep separate memories, never pass pointers between them. Start without [pthread deployment requirements](https://emscripten.org/docs/porting/pthreads.html). [SDL's PS5 port](https://wiki.libsdl.org/SDL3/README-ps5) offers a future path under restricted access. This combination remains unqualified there. Steam can consume the desktop backend with separate platform services.

## Ownership and proposed contract v1

| Owner | Responsibilities |
| --- | --- |
| Python | Gameplay session, identity, eligibility, RNG, damage, hits, status, settlement, save/recovery and final view. Only explicit gameplay input reaches this owner. |
| DD content and build tools | Stable IDs, actor/action bindings, layout profiles, media metadata, normalized clips, cue definitions, compiler diagnostics and per-target resource maps. |
| Shared evaluator | Immutable plans plus a playback cursor per scene generation. Formation, visual paths, phases, lift, visibility, target selection from supplied IDs, held poses, depth, time mapping, marker crossings and cleanup. |
| Render packet | Ordered logical pictures, optional hit regions and semantic cue records. No renderer handles or gameplay references. |
| Host and adapters | Monotonic clock input, lifecycle, intent gating, focus, accessible feedback, resource readiness, audio output, transforms, textures, DOM, UI and services. |

A **gameplay event** records an already resolved fact, such as damage applied to a named instance. A **presentation event** requests that the UI display that fact at a particular marker. Missing a frame cannot remove damage. Crossing a marker cannot inflict it again. Gameplay may be several beats ahead of what is shown.

### Data flow

1. DD adapter converts browser result_batch or native batch into a validated envelope. Include session generation, battle ID, batch ID, action revision, ordered event IDs/sequences, instance/content IDs, relevant outcome fields, prior actor view and final snapshot reference. Copy values out of VM memory once. Keep the final view with the host. Normalize by field name and explicit units. Never use array position as actor identity.
2. Validate battle identity, contiguous one-based sequences and unique event IDs. Deduplicate deliveries by generation, battle and batch. Reject a conflicting duplicate payload. Preserve events without an action. If a move should animate once for several targets, require an explicit grouping basis and preserve each target's feedback. Until proven, follow browser event order. On malformed input discard presentation and reconcile the already accepted state. Never repeat submission.
3. Resolve dependencies and freeze a readiness set for the beat. Compile a plan using immutable prior positions and the accepted event. Plan spatial work once, independent of display frequency. Recompute only on a new formation or explicit replan. A viewport resize changes the projection, not the route.
4. Sample the plan into logical instructions. A stateful advance operation emits newly crossed markers separately. The host presents the last complete packet and consumes cues once. Reconcile with the latest authoritative state at completion, including recovery and terminal route changes.

| Record | Required meaning |
| --- | --- |
| Bundle | schema major/minor, evaluator compatibility, feature flags, canonical semantic digest, build provenance and target pack digest. Fail incompatible major/required features visibly. |
| Asset and clip | Stable ID, content hash, dimensions, grid, explicit source cells, durations, pivot in unscaled cell pixels, loop/hold/still behavior. Record import index base. Resolve paths or packed offsets in a separate target map. |
| Scene and formation | Logical canvas, named placements, ambient clock domain and phase, fixed before/after tracks, per-instance key, side/slot tables, ground bounds and footprint bands. Explicit placement can occur twice with the same asset. |
| Action | Binding by content ID, approach/action/return roles, reach, strike height, movement stride range, lift samples, impact marker, actor/target/projectile/standard tracks, start, duration, condition, shift, order, fallback and optional audio ID. |
| Planned beat | Stable source event identity, integer phase boundaries, route points and cumulative lengths, target references, effect lifetimes, terminal policy and cue list. No executable strings. |
| Sample | Logical time, instance key, clip/asset index, zero-based frame, source rectangle, logical destination rectangle, ground point, opacity, visibility, stable order, blend mode and optional clip rect. Diagnostic traces add phase, progress and pivot. |
| Cue | Generation, batch, event, marker ID and ordinal, scheduled time, semantic payload reference. The host maps these to text, accessibility, sound or haptics. |

### Behavioral rules to freeze before porting

- Use integer milliseconds on the presentation timeline, half-open intervals and cumulative end times. Loop by modulo, clamp one-shots, hold static cell zero. Reject zero durations on animated clips. Explicitly lower empty static lists. Use session ambience for Woodland Road and local age elsewhere. Feed an injected clock. Freeze active playback when suspended and rebase once on resume. Specify ambient continuation per scene. Document differences from legacy wall time.
- Resolve layout in 1920 × 1080 world units. Preserve the browser's floor bounds, target contact bands, initial-overlap escape, silhouette penalties and route enumeration. Use binary64 for solving, stable candidate order and explicit ties. Test near-equal scores before changing arithmetic. Sort by **ground** Y then original formation ordinal. Keep behind, actor and front tracks adjacent. Airborne lift never changes depth.
- Preserve the distinction between scaled offsets and world constants. In scene.mjs the projectile starts 108 world units toward the target and 150 above the actor, ending 145 above the target. A layer shift uses actor scale. Encode those as defaults or sockets. Follow the reference's moving owner where applicable. A target effect requires a hit. A projectile can fly on a miss. A missing target suppresses its dependent tracks.
- Reconcile at the same boundary as the browser. Damage alone cannot prove death. Use supplied outcomes and final alive flags, play terminal animations once and hold the last frame. Clear held poses on a living replacement or recovery. Keep settlement recovery in the shell. Do not invent intermediate revivals or infer rules from artwork.
- Let the adapter reserve a battle rectangle and use one uniform world-to-screen transform with its inverse for targeting. First compare identical world packets. Then compare actual DOM crop and SDL panel layouts separately. If uniform fitting makes characters unreadable, change the panel or introduce an explicit validated layout profile. Never silently squeeze X, clamp individual attack frames or solve contacts in display pixels.
- Separate pure seek from playback. Advance emits markers in (previous, current] with a defined initial cursor before zero. Repeated samples emit nothing. Fast-forward crosses all required feedback in order, coalescing optional audio only by stated policy. Skip cancels remaining effects and audio, exposes a final accessible summary once and reconciles. Disposal invalidates the generation and discards callbacks. A new view gets its own generation. No synthetic success cue on a failed action.
- The host locks gameplay input during unresolved requests and blocking playback. Consume the skip gesture through release so it cannot confirm the next command. On focus loss freeze once across overlapping reasons. On device reset recreate textures and resample, without repeating sounds or advancing Python. Route reduced-motion and fallback through the same reconciliation rules.
- Preflight the selected beat's art. Cache by asset, draw by instance. Missing optional VFX produces a diagnostic and omission, retaining timing. Missing core art uses available idle plus feedback or the existing fallback view. A failed load or late callback must leave a usable next state. Keep a bounded retry policy for device restoration. No synchronous file reads in the sampler.

## Authoring and build

Keep existing authoring files in place for the proof. Separate semantic ownership from physical relocation. A single common importer reads the catalog and environment sources and produces a normalized bundle. Both packagers consume it. Retain current browser output as a compatibility export until migrated. Move ownership out of the browser builder once both consumers have equivalence tests.

1. Author one change to a clip, placement or action binding. Keep a source pointer per field. Normalize sheet indices, pivots, units and timing. Compile frame end arrays, phase constants, dependencies and stable resource indices. Leave actors, paths and target motion dynamic.
2. Validate unique IDs and placements, case and path containment, PNG bounds, finite coordinates, positive durations, full stride windows, slot capacity, allowed alpha, references, legal marker ranges, conditional targets and missing fallbacks. Flag unexplained impact/arrival mismatches. Preserve intentional delayed or multi-hit effects as explicit exceptions. Reject unsupported operations instead of dropping them.
3. Build deterministically from sorted stable IDs while preserving authored draw and tie order. Emit a mapping back to source fields. Check two builds and compare semantic digests for the shared scene subset across targets. Browser URLs and Android-safe hashed filenames may legitimately differ. Validate packaged bytes against each target map.
4. Run the same scenario traces for affected bindings and render representative captures. Keep visual reviews for style and adapter differences. A change to a shared pivot should update every package without editing renderer code. A new behavior outside the vocabulary needs evaluator and conformance work.
5. Eventually Studio can edit a scene, scrub a beat without audio, move a pivot, inspect a path and footprint overlays, preview a failed hit or missing asset, and diff two backend captures. Save back to the same sources via stable IDs and source maps. The actual compiler and evaluator serve preview. No editor, plugin language or second preview simulator in this initiative.

## Roadmap and ownership

Insert the proof as a **presentation parity investigation alongside the existing N2 candidate, before N4 visual sign-off**. It uses the working host. Repeating N0 or rebuilding N1 would waste evidence. N3 storage and lifecycle work can proceed with shared interruption tests. Retain N4 route completion as one result and require separate choreography evidence. Leave N5 signing and release criteria independent. Resolve differences between the planning document and owner scope in the next explicit roadmap revision.

- **native** supplies the existing executable, resource map and SDL adapter. Preserve the current playtest as a selectable control. Keep the uncommitted report out of unrelated changes.
- **graphics** supplies reference cases, DOM and viewport review. **dungeon** coordinates content schema, compiler ownership and evidence after parity. Assign one integrator for the shared module. Never port the same feature separately on both branches.
- **master** receives reviewed changes through normal integration. Check actual ancestry and input hashes at execution. Do not base the study on a remote missing the native candidate.
- After the proof, migrate by feature family with a single evaluator selected per scene generation. Order fixed ambience, contact/return, projectile and target layers, boss standard and multi-target sequences, then broader locations. Keep the old path for comparison until that family qualifies. Switch back at a scene boundary on failure and discard stale cues. Retire each replaced calculation after coverage and rollback evidence. Leave menus and unrelated scenes alone.

## Decision risks and extraction

| Risk or unknown | Decision rule |
| --- | --- |
| Legacy behavior contains a bug | Separate observed and intended goldens. Document the failing example and explicitly agree on changed behavior before promotion. |
| Wasm cost, packaging or content policy prevents deployment | Keep DOM reference, investigate module loading and buffer copies. If the added cost persists, retain A temporarily with common traces and one authored bundle. Never ship a second Python interpreter to solve presentation. |
| Floating-point route branches differ | Compare candidate topology and costs at the first divergence, stabilize ordering or quantize defined inputs, then rebaseline deliberately. Wider screenshot tolerances cannot repair a different path. |
| Native panel geometry or texture uploads dominate | Test matched viewports first, then isolate layout and resource residency. Attribute hot and cold costs separately. |
| Scope creep into UI, engine or console work | Stop at the proof decision. Keep licensed platform details separate and retain the working distribution. |

Reusable candidates for 404 Engine are time sampling, clip compilation, placement transforms, marker delivery, visual route primitives, replay traces, dependency validation and adapter interfaces. DD owns its event interpretation, battle and settlement semantics, formations, Goblin Lord exceptions, move tuning, branded artwork, accessibility copy and reward flows. Extract only after another game demonstrates a second use. DD may remain on its proven implementation.

**Decision still open:** whether sharing the evaluator saves enough maintenance to justify shipping and debugging Wasm beside Pyodide. The proof must show one authored edit, one mathematical implementation and two working painters, with measured overhead and no change to gameplay.
