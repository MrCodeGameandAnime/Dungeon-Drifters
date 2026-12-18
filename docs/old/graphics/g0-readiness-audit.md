# Dungeon Drifters G0 readiness audit procedure

**G0.0 accepted · December 4, 2026**

Use this procedure after explicit owner authorization. [Roadmap](../../current/graphics/development-roadmap.md) governs scope and ownership. Record progress in the [production checklist](../../current/graphics/checklist.md). G0.0 source checks support planning. G0 execution will collect evidence against an authorized, qualified baseline. Record the exact SHA, sources and commands, environment, scenarios and seed where relevant, expected and observed results, status and unresolved dependencies. Keep profile fixtures isolated and remove private data from shared evidence. Pause the affected deliverable at its stop condition, continue authorized independent reviews where useful, and carry each blocker into G0.6.

## G0.1 · Workspace qualification

**Scope and procedure.** Confirm plan disposition, workspace/setup authority and G0 authority. From the existing checkout inspect `git status --short --branch`, `git worktree list --porcelain`, branch and remote identity, and the proposed path and available permissions. When authorized to check the live upstream, compare `dungeon`, `graphics` and `master` refs with local/cached observations. Use the [roadmap's placement and setup sequence](../../current/graphics/development-roadmap.md#placement-and-proposed-setup-sequence) before creating the worktree. Confirm the engine-coordinated commit includes only the three planning documents in `docs/current/graphics/` and is present in the selected starting revision. Compare that exact candidate against hosted qualification. Establish or attach to the approved isolated workspace only after setup authorization. Verify its branch, SHA, status, effective isolation, and access to committed and owner-approved local material.

**Evidence and acceptance.** The G0.0 independent review confirmed remote `dungeon` HEAD `ee2edba5ce82175ef312d8a6bd25cd706288ecbf`, exact-HEAD Tests `47351573281` PASS and export `47351573405` PASS. The delta from qualified implementation `0508a2edf886be96f3714a4cb8a30e16837914a5` changes documentation and qualification evidence only. Record the documentation commit, remote, checked-out path, pinned starting SHA and ancestry, exact-SHA evidence, worktree assignments, status and any pre-existing items, and verified source/asset access. Accept when the owner-approved workspace and qualified source are unambiguous and engine files are preserved. A later starting candidate requires its own exact-SHA evidence. Use the same SHA pinning rule for subsequent `dungeon` synchronization merges.

**Dependencies and stop.** Requires owner authorization for any setup, an engine-coordinated documentation commit, a confirmed path, access and current qualification evidence. Stop setup on pending commit coordination, a path collision, conflicting branch assignment, unexplained changes in the target worktree, missing permissions, or unclear upstream qualification. Preserve existing engine-workspace changes.

## G0.2 · Graphical source audit

**Scope and procedure.** Trace startup, user input, focus, runtime boot, Python command decode, authoritative session, projection, render, completion refresh, scene transitions and save handoff. Map HTML/CSS and JavaScript module responsibility, then inspect asset inclusion, build URLs and existing browser and terminal validation. Identify integration entry points and limitations with exact paths and symbols.

| Inspect | Purpose |
| --- | --- |
| `root/web/play/index.html`, `root/web/play/styles.css`, `root/web/play/python/boot.py` | Shell, layout, runtime boundary |
| `root/web/play/js/pyd4.js`, `pyd4_runtime.js`, `pyd4_startup.js`, `pyd4_audio.js`, `pyd4_viewport.js` | Input, runtime, lifecycle, audio and viewport. Subsequent bare JS filenames in this table resolve within `root/web/play/js/`. |
| `pyd4_renderer_shared.js`, `pyd4_battle_renderer.js`, `pyd4_character_renderer.js`, `pyd4_hub_renderer.js`, `pyd4_overworld_renderer.js`, `pyd4_route_renderer.js` | Existing renderers, state consumed and command expectations |
| `root/web/python/dd_bridge.py`, `root/src/app/browser/commands.py`, `root/src/app/browser/projection.py`, `root/src/app/browser/profile_store.py` | `BrowserRuntime`, decoded commands, JSON projection and profile persistence |
| `root/tools/build_browser_site.py`, `root/web_tests/package-lock.json`, `root/web_tests/browser_smoke.mjs` | Packaging boundary, locked dependencies and built-site smoke |

**Evidence and acceptance.** Produce a source map and lifecycle trace through first Hub arrival, with baseline version and test/build references. Note that G0.0 observed Pyodide `314.0.7` and explicit packaging for browser scripts, music, icons, Drifter selection assets and M8 artwork. Verify the coverage and limitations against the selected baseline, including asset access and terminal compatibility.

**Dependencies and stop.** Requires G0.1 and access to application and test sources. Record inaccessible or changed entry points. Stop before replacing any renderer, changing dependencies, or implementing an asset pipeline. Carry evidenced limitations into G0.4 and G0.5.

## G0.3 · Asset readiness register

**Scope and procedure.** Inventory everything needed from startup through first Hub arrival against actual node/encounter/move sources and the roadmap scene register. Compare committed and owner-approved local production files. Verify each required file and actual dimensions/grid without altering it. Read the following entry points:

- Use the [environment manifest](../../../root/res/environments/environments.json) for current scene and animation references. The [M9 consolidation record](m9-environment-consolidation.md) records where the original readiness inputs were archived.
- Under `root/res/sprites/`, `Ser Branoc/Ser_Branoc_Animation_Timings.md` and `Animation Timings.md` under `Azhvielle/`, `Zhaivra Kelyth/`, and `Joruun Veyr/`. Read `Animation Timings.md` in each goblinoid directory under `root/res/sprites/_enemies/goblinoids/`. Check the Lord’s `props/Battle Standard.png` within `goblin lord/`.
- `root/res/Hub/Vendor Animation Handoff.md`, `root/res/Hub/Vendor Animation Layers.md` and each vendor’s `Animations/Animation.json` for source conventions and Hub scope awareness.
- Check the original local production workspace for the reported `Environment Review Gallery.jpg`, `Encounter VFX Review.jpg`, and `Production Checklist.md` under the Approach directory, and `Environmental Animation Gallery.md`, `Environmental Animation Inventory.md`, and `Environmental Animation Checklist.md` under `root/res/environments/`. Use the supplied Woodland Road PNG for composition guidance. Seek any distinct original staggered reference, HTML prototypes, remaining Sprite Pop reviews and owner-accepted timing addenda. These local/review artifacts are discovery targets until verified. Preserve original artwork and keep review assets separate from runtime assets.

**Evidence and acceptance.** Register row per required asset or documented dependency. Include canonical ID, path and provenance (tracked/local/review), node/actor/move association, actual dimensions, grid/count, pivot/anchor, orientation/scale, alpha/mask, layer, timing and approval status, VFX/audio marker, availability and missing dependency. For environments include authored registration, effects, clean plates and variants. For actors include base and independent FX/props, movement offsets and persistent effects. Track artwork, proposed timing, reviewed offline playback and qualified in-game playback separately. Reconcile every required association or name the gap, impact and owning workspace. Missing metadata and missing art receive distinct dispositions.

**Dependencies and stop.** Requires the candidate source and local/review access where available. Stop using a disputed asset or timing for acceptance until the owner or art workspace resolves provenance. Leave missing art, canon and timings for owner disposition, including preapproval for any essential new static HUD art. G0 ends with inventory evidence and dependencies.

## G0.4 · Presentation-contract register

**Scope and procedure.** Inspect `root/src/app/presentation/battle_models.py`, `root/src/app/presentation/battle_presenter.py`, `root/src/app/presentation/battle_session.py`, `root/src/app/presentation/overworld_models.py`, `root/src/app/presentation/overworld_presenter.py`, `root/src/app/presentation/visual_assets.py`, and `root/src/app/combat/result.py`. Trace browser JSON through G0.2 sources. Capture pre-command view, offered action or selection identity, exact `BrowserRuntime` command, response, and any subsequent view/save evidence. Use normal opening scenarios and supplemental `H01B` and `F01BA` in `root/src/app/game/browser_test_scenarios.py` when helpful. Record repeatable cases for New Game/profile, initial combat, move/heal/item selection and confirmation/cancel, identical enemies, multiple legal targets, enemy response, Super offered/denied, persistent status application and removal, Momentum disabled/enabled-neutral, victory/defeat, checkpoints, Rest, transition, save/reload and first Hub arrival.

Cover `actions`, `regular_moves`, `healing_moves`, `super_moves`, `inventory`, `inventory_item`, `inventory_inspect`, `inventory_combination`, `inventory_confirmation`, `targets`, `healing_targets` and `complete`. Ground fixtures in offered values. Use `action` with `intent`, `move` with `key`, `target` with `target_id`, `healing_target` with `target_id` and the applicable `item_id`, `inventory_item` and `inventory_companion` with `item_id`, `inventory_command` with `command`, `inventory_confirm` with `confirmed`, and `back`. Include phase-specific fields required by the decoder. Use `party_members`, `enemies`, `super_meter`, `momentum`, `action_options`, `move_options`, `target_options`, `healing_target_options`, inventory fields and `log_entries` as applicable.

| Review item | Evidence to capture and evaluate |
| --- | --- |
| Initiative | `BattleView` has active party identity at the observed revision and lacks a complete ordered queue. Identify what upcoming and suppressed/defeated actors can be represented authoritatively. |
| Event ordering and retention | The display log has a default 12-entry bound. Trace reset and truncation, typed outcomes, multi-target turns and enemy responses. Determine whether additional ordered records are needed for one-time playback. |
| Stable identities | Options have target IDs. `BattleLogEntry` uses actor, target and action names and lacks direct stable IDs for every event. Exercise repeats and changed order before proposing stable identity fields. |
| Super and statuses | Preserve `super_meter.activation_offered` separately from `action_options`. Trace authoritative resource eligibility and distinguish stateful visual effects, expiry and consumptions. |
| Momentum | At G0.0 `MomentumView.enabled` was present, projected by the generic JSON adapter and consumed by the battle renderer. Verify disabled and enabled-neutral responses, including non-Surface. Reopen a gap only on evidence from the selected baseline. |
| Completion and persistence | `pyd4.js` refreshes a submitted `complete` view. Reproduce victory/defeat and checkpoint handling. Establish what resolved state can be retained without delaying required writes, reissuing a command or replaying a settled response. |
| Asset identities | Determine how far `visual_assets.py` covers scene, actor and move associations. Identify authoring metadata and engine identity gaps independently. |

**Evidence and acceptance.** Mark each requirement supported, partially supported, missing or pending evidence. For a gap use one row with **Finding**, **Source**, **Evidence**, **Impact**, **Requirement**, **Proposed contract**, **Compatibility** and **Disposition**. Propose only the minimum renderer-neutral additions backed by evidence. Include terminal, browser, persistence and portable-runtime implications. Present the register to the owner and primary DD engine development chat through authorized coordination. Acceptance requires reproducible evidence, explicit coverage or gaps, and an owner/engine disposition or pending dependency for each finding.

**Dependencies and stop.** Requires G0.1–G0.2, representative scenarios and safe test profiles. Stop before shared contract changes or implementing rules in graphics. If identity, sequence or settlement evidence is missing, gate the affected integrated behavior on engine review. Use mock fixtures only for an explicitly authorized visual milestone, clearly labeled as mock.

## G0.5 · Graphical architecture proposal

**Scope and procedure.** Compare existing renderer extension and any justified scene-layer alternative using the same Woodland Road composition, actual expected asset dependencies and platform constraints. Propose responsibilities and seams for scene stacking, formations and pivots, visual sequencing, TTL/stateful effects, audio/VFX sync, programmatic HUD, keyboard/mouse/touch/directional input, responsive scaling, asset delivery, recovery, authority synchronization and regression testing. Identify which decisions can wait until performance evidence. Describe a measurement plan covering cold start, transfer, memory, frame cadence, input, transitions and cleanup. Distinguish current evidence, risks, owner decisions and dependencies. Explain how the slice can extend later without duplicating engine behavior or breaking established clients.

**Evidence and acceptance.** Provide a bounded options comparison, source and evidence links, proposed component responsibilities, milestone/interface dependencies, a risk and qualification matrix, and a decision record with an owner-reviewed recommendation. Define candidate measures and device classes. Final budgets require measurement and owner approval. Proposal acceptance does not authorize implementation.

**Dependencies and stop.** Uses G0.2–G0.4 evidence and the Woodland Road reference. Mark any missing approved references or contract inputs and their effects on confidence or scope. Stop before final renderer selection, framework adoption, implementation or generation. Bring technology and styling decisions to owner review.

## G0.6 · G1 entry recommendation

**Scope and procedure.** Summarize verified readiness and outstanding, blocked and owner-decision items from G0.1–G0.5. Identify dependency owners, minimum evidence needed to unblock, and whether G1 should proceed, proceed with explicitly approved limitations, or wait. Propose implementation order for Woodland Road: scene stack and viewport, formation and playback, then programmatic HUD, command/focus interaction and regression. Any isolated mock playback is provisional and labeled.

**Evidence and acceptance.** Include the audit results, source SHA and blockers, owner decision list, measurable G1 checks and proposed sequence. G1 criteria should include layer/leaf registration, one-on-one and multi-enemy presentation with staggered four-on-four capacity, corridor and HUD clearance, responsive keyboard/mouse/touch with directional focus, timing/impact and refresh cases, missing-asset recovery, and existing browser/terminal regression. Define which cases use mock evidence and which require real runtime at G2. An acceptable recommendation names the first slice boundary from the roadmap and records dispositions for any unresolved risk that affects G1.

**Dependencies and stop.** Requires the five prior deliverables or explicit findings that explain why a dependent item cannot proceed. Stop for owner review. G1 requires separate authorization. Scope expansion, shared contract changes, essential new static HUD artwork and release each retain their own approval gate.

G4 qualification applies to the integrated initial playable slice from startup through first Hub arrival. Full campaign graphical expansion and commercial release require separate authorization.

## Qualification reference for authorized stages

From `root/` with the project Python environment, use applicable checks and coordinate hosted qualification with the engine workspace:

```text
python -m tools.validate_content
python tools/generate_content_catalog.py --check
python tools/generate_dataclass_manifest.py --check
python -m pytest
python -m pytest web_tests
python -m compileall src tests web_tests tools
python tools/build_browser_site.py --output web/dist
```

Use the locked Playwright environment in `root/web_tests/` and follow the built-site smoke workflow in `.github/workflows/tests.yml`. The workflow installs the locked dependencies and Chromium, serves `web/dist`, and runs `node web_tests/browser_smoke.mjs http://127.0.0.1:8765` from `root/`. Review `test_browser_bridge_contract.py`, `test_browser_site_build_contract.py`, `test_browser_smoke_contract.py`, `test_pyodide_shell_contract.py`, `test_pyodide_mobile_contract.py` and `test_pyodide_route_contract.py` in `root/web_tests/`. Include actual save/reload, existing-profile behavior, authored route and terminal equivalence in relevant qualification. Use the roadmap for triggered profile-service, migration and pinned-runtime checks.

## G0.0 documentation traceability

| Onboarding source and coverage | Where addressed |
| --- | --- |
| Original §§1–6 · role, identity, baseline, workspace split, branch workflow and authority | Roadmap R1, R6; checklist ON and WS; G0.1–G0.2 |
| Original §§7–10 · concept, art direction, Approach and HUD/feedback | Roadmap R2–R3; checklist ENV and UI; G0.3–G0.6 |
| Original §§11–13 · approved art, playback and platforms | Roadmap R3–R5; checklist ENV, DR, EN, FX and PLAT; G0.3–G0.5 |
| Original §§14–17 · stages, portability, partnership and authorization | Roadmap R1, R5–R6; checklist CT, REG and REL; G0.1, G0.5–G0.6 |
| Handoff §§1–6 · baseline, ownership, approved composition, vertical slice and route | Roadmap R1–R2, R6; checklist WS, ENV and INT; G0.1–G0.3 |
| Handoff §§7–9, 16, 21 · environment and sprite sources, Lord prop, Hub and missing references | Roadmap R4, R6; checklist ON, ENV, DR, EN and FX; G0.3 |
| Handoff §§10–15, 17–19 · browser, contracts, outcomes, B2, assets, runtime and tests | Roadmap R1, R3–R5; checklist SRC, CT, PKG, SAVE and REG; G0.2, G0.4–G0.5 and qualification reference |
| Handoff §§20, 22 and clarifications §§1–6 · readiness deliverables, timing and coordination, stop | Roadmap R1, R4–R6; checklist WS, CT, FX and REL; G0.1–G0.6 |
| Woodland Road clearance PNG and owner programmatic HUD instruction | Roadmap R2–R4; checklist ON-02, UI-01, UI-04 and FX-03; G0.3, G0.5–G0.6 |
| G0.0 directive · three documents, source verification, independent review, authorization | Roadmap R6; checklist ON-01 and WS-02; this traceability table and G0.6 |
| G0.0 acceptance refinements · exact-HEAD evidence, SHA-pinned merges, coordinated placement commit and G4 boundaries | Roadmap R1 and R6; checklist WS and REL; G0.1 and G0.6 |

The three requested documents cover the planning structure. During authorized G0, the asset and contract registers, reproducible state captures and qualification evidence are audit outputs. Choose their storage with the owner when workspace setup is approved. G0.0 creates no additional document or execution artifact.
