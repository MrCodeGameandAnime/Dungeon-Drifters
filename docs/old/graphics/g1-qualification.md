# Dungeon Drifters G1 qualification

**G1.4 accepted · G1 closeout · December 5, 2026**

G1.3 was accepted after independent review and owner playtesting. The owner accepted the complete Woodland Road foundation and G1.4 evidence with the deferrals below. No further graphical refinement package is required for G2.0. The closeout is local on `graphics`. G2.0 contract design is authorized. Shared implementation requires owner approval.

## Disposition

| Check | Status | Evidence |
| --- | --- | --- |
| G1.1 renderer and G1.2 composition | Accepted | Positioned DOM with a shared 1920×1080 coordinate system. The four formation sizes, ground anchors, foliage registration and overlap are established. |
| G1.3 interaction | Accepted | Owner-tested Commands → Targeting → Abilities → Execution. G1.3A is folded into bounded G1.4 qualification corrections. |
| G1.4.1 visual and interaction consistency | Verified in the mock lab | Initiative, party HP and ability details identify the same active Drifter. Green HP, blue MP and gold Super retain text values. A full Super gauge can remain unavailable. Actors without MP omit it. Four allied and four enemy options, disabled choices and back focus are covered. |
| G1.4.2 animation and lifecycle | Verified in the mock lab | Independent ambient and actor epochs, idle, approach, attack, reaction, return, melee, magic, grouped effects, Super, ground-depth order, final holds, interruption and missing-art recovery. Stable cleanup counters are recorded below. |
| G1.4.3 performance | Verified in measured profiles | Three cold starts and nine dense actions at each viewport. Fixture-specific regression guardrails are accepted below. |
| G1.4.4 input and platform | Verified in the test environment | Keyboard, mouse, emulated touch and a simulated standard gamepad D-pad. The A/B bindings remain unverified on physical hardware. Safe-inset simulation, orientation round-trip and focus recovery passed. |
| G1.4.5 regression and preservation | Verified | Shipped browser build and cumulative browser smoke passed. Existing Python terminal, browser and persistence tests passed. Canonical artwork, shipped runtime and engine contracts remained untouched. |
| G1.4.6 G2 handoff | Completed and deferred | Engine X completed a read-only compatibility review. The [G2 dependency register and proposed acceptance plan](g2-readiness.md) record the limits and next gate. |
| Physical-device and controller qualification | Blocked and deferred | Physical mobile and controller qualification remain open. Native Android/PC and PS5 release qualification remains outside this stage. |
| Full-application measurement and narrow landscape readability | Deferred | Measure performance and application memory with the Python runtime active, plus actual browser-process and GPU memory. Review dense silhouette overlap at narrow landscape sizes. |

## Visual and lifecycle evidence

Desktop 1440×900 and wide landscape 844×390 were measured. Narrow 667×375 was tested for context fit, a simulated left 30 px/right 20 px/bottom 14 px safe area and portrait-to-landscape recovery. The ability panel stayed outside the battlefield. The safe-area pass also checks the lab title and last tool stay inside the rail. The tested physical environment was one Windows host running desktop Edge. Mobile viewports and the controller were emulated. Dense enemy silhouettes still overlap in the narrow view. Numbered markers and matching selections provide the primary identification in that case.

Use the sibling project support folder, G1.4 Foundation Qualification, for evidence-index.md, the eight contextual state captures, dense impact and safe-inset stills, and updated H.264 recordings of the melee finisher and magical multi-target reaction. The Super impact still is included. Original measurements remain with the historical evidence. The benchmark, interaction capture, mock-model check, retention and detached-node diagnostic runners are maintained in [the dedicated graphics suite](../../../root/tests_graphics/README.md).

Qualification reproduced two cleanup defects and corrected them within the lab. Disposing during execution could leave stale interface state and break remount. Detached images and rebuilt buttons also grew in repeated traces. The loader now aborts unused fetches, closes its decode bitmap, and revokes unused object URLs. Contextual events are delegated at a stable root, with one reusable Interrupt control and notice. No change was made to approved artwork or Python.

Across six interrupted unmount/remount cycles, the mounted scene held 13 artwork references and one animation callback. Disposal cleared all scene nodes, asset references and callbacks. Connected nodes stayed at 86 mounted and 41 disposed. Detached-tree diagnostics held at 134 process DOM nodes and 21 listeners in the disposed samples, with the same bounded reusable notice and button and no detached image growth. These are browser inspector measurements on this run.

## Performance and resources

Headless Microsoft Edge 159.0.4402.43 on Windows over loopback. Each profile used three new contexts with 4v4 and three Cinderlung interactions per context. The first action loaded clips on demand. The second and third replayed after a mock reset and could reuse the HTTP cache. Artwork ready is time through network and decode preparation. Navigation-to-ready is observed at the readiness probe and includes its polling. Input timing starts at the accepted mock click handler. First scene callback ends after draw bookkeeping. First impact feedback includes the script’s 680 ms cue and excludes presentation to the monitor.

| Profile | Observed navigation → ready median | Artwork ready median | Idle rAF p95 median | Action rAF p95 median | Cold/warm first draw median | Cold/warm first feedback median |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Desktop | 578 ms | 360 ms | 16.9 ms | 16.9 ms | 154/124 ms | 838/807 ms |
| Wide landscape, touch emulation | 683 ms | 411 ms | 16.8 ms | 16.8 ms | 172/140 ms | 855/824 ms |

| Profile | Idle long frames >25 ms | Action long frames >25 ms | Median JS heap cold / after 3 actions / disposed |
| --- | ---: | ---: | ---: |
| Desktop | 6/181 | 4/836 | 1.540/2.536/2.582 MiB |
| Wide landscape, touch emulation | 4/189 | 6/810 | 1.579/2.578/2.624 MiB |

Each cold 4v4 transferred 13 assets and 19.05 MiB. Estimated decoded artwork was 102.48 MiB at rest. The first Cinderlung exchange added 5 transfers and 5.99 MiB, with 144.10 MiB of simultaneously referenced PNG-equivalent artwork. Warm transfer counts and formation swaps are recorded in benchmark.json. These byte estimates are width × height × 4 per unique referenced sheet, including active effects. They are not actual renderer or GPU memory. JS heap was sampled with the browser protocol after forced GC and excludes decoded textures. Long frames are rAF intervals above 25 ms. The raw file also counts frames above 50 ms.

The wide mobile landscape run 1, action 1 reached **33.4 ms p95** with 4 of 60 frame intervals over 25 ms. The desktop idle aggregate had **6 of 181 long frames (3.31%)**, slightly above the 3% review threshold. Both findings remain part of the accepted record.

### Accepted fixture-specific regression guardrails

- Use 20 MiB cold 4v4 transfer and 6.5 MiB incremental Cinderlung transfer as loopback guardrails with the current asset set. Require zero additional transfers on cached repeats where the same cache policy applies.
- Use 105 MiB resting and 150 MiB active decoded-reference estimates as G1 regression guardrails for this fixture. Require release to the resting set after playback and zero lab asset refs on disposal.
- On this comparable test host, review results above 750 ms artwork ready, 300 ms click to first draw callback or 1000 ms click to the scripted Cinderlung impact. Target p95 frame intervals ≤20 ms and review long-frame frequency above 3% during representative runs. Apply these review thresholds to this fixture on a comparable host. Production release budgets require full-application and physical-device evidence.
- Establish device-specific startup, texture memory, frame and latency targets after physical-device measurement. Retain source artwork and tune scope or approved derivatives before trading visual quality for a budget.

## Regression and candidate identity

- 512 existing browser, terminal, save and profile-related tests passed. Authored content validation and generated catalog and dataclass manifest checks passed.
- The normal browser build passed and excluded the lab. The repository's cumulative Playwright smoke ran against the built site and real Python bridge through the campaign, including save/reload, full-route, multiple targets and Momentum.
- The local `graphics` closeout descends from `695609f45e09b1a741606581330a05186f5601c0`. All six worktree sources match the original fingerprints below, including the omitted `index.html`. The byte-for-byte review copy and exact local commit verification are in the historical evidence folder under `g1-closeout/`. A lab-scoped Git attribute preserves the original line endings so fresh checkouts retain the accepted hashes. Engine and canonical artwork are unchanged.

| Candidate file under root/web/play/graphics-lab/ | SHA-256 |
| --- | --- |
| combat-interface.js | f70286082c66320d36bf8b4840c50309aaadf3c7a3edc2f08655086a5c15991c |
| index.html | 2e175cca9ff43165e1bb17fce7b0075dc00767ba020c2a466dd38edd807614fe |
| lab.css | b4919e8f63547d4138b0be323f2c9016b41ec04809a9d7e270fe8418492fb568 |
| lab.js | 88e6f03cf0496a1668b8ea5dce929a884ca929097dd52199b067ee37fe4e6a85 |
| mock-battle.js | 693c4877afd71bc1c32a5365e347b3f753c63dbedbc0af2bc4d648a84b619595 |
| woodland.js | ee0c796a20f77f53f9ac6b49ba0b454ef6e603d55afb29083c5d2210d0feaa98 |

**Disposition.** The Woodland Road foundation is accepted with the documented deferrals. The G2.0 contract proposal requires independent review and owner approval before shared implementation.
